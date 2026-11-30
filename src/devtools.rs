//! Developer helpers: F12 screenshots, and a scripted self-test (`--selftest <dir>`)
//! that plays a short match against bots by itself and saves screenshots.

use std::{collections::VecDeque, path::PathBuf, time::SystemTime};

use bevy::{
    camera::{ImageRenderTarget, NormalizedRenderTarget, RenderTarget, visibility::RenderLayers},
    render::render_resource::{TextureFormat, TextureUsages},
    picking::pointer::{Location, PointerAction, PointerButton, PointerId, PointerInput},
    prelude::*,
    window::{PrimaryWindow, WindowRef},
    ui_widgets::{SetSliderValue, Slider, SliderValueChange},
    render::view::screenshot::{Screenshot, save_to_disk},
};

use crate::{
    AppState, LaunchArgs,
    menu::MenuPage,
    net::{Connection, MenuStatus, Session},
    paint::{MyPaint, PlayerModel},
    paint_editor::PaintEditor,
    player::{Controls, DroppedMagazine, GunSlot, LocalPlayer, PlayerSystems},
    protocol::{ClientMsg, MODE_CONQUEST, MODE_SNIPER, is_course_mode},
    map::PLAYER_HALF,
    custom::{FINISH_ZONE, SNIPER_ROLE},
    loadout::{Choice, LoadoutScreen},
    remote::{Corpse, RemotePlayer, Spectate},
    weapons::{Class, GUN_COUNT, IRON_SIGHTS, KESTREL, LONGBOW, SCOPE, THRESHER, TWO_X, WeaponId, weapon},
    ui::{FinalScoresOpen, MatchChoice, PickerOpen},
    world::GameMap,
    settings::{Settings, SettingsMenu, SettingsTab},
    graphics::ScreenTarget,
};

pub struct DevToolsPlugin;

impl Plugin for DevToolsPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(Update, screenshot_key);

        let launch = app.world().resource::<LaunchArgs>();
        let selftest = launch.selftest.clone();
        // Without `--bots` it adds three; with it, the host starts with them.
        let add_bots = if launch.bots.is_some() { 0 } else { 3 };
        let bots_hold_fire = launch.server.bots_hold_fire;
        let mode = launch.server.mode;
        // Depot, or where the mode is not played there, the first map it is.
        let map = launch.map.unwrap_or_else(|| {
            let played = |id: &u8| crate::map::plays(*id, mode);
            Some(1).filter(played).or_else(|| (0..crate::map::count()).find(played)).unwrap_or(1)
        });
        if let Some(dir) = selftest {
            let dir = PathBuf::from(dir);
            let _ = std::fs::create_dir_all(&dir);
            app.insert_resource(SelfTest {
                dir,
                clock: 0.0,
                top_speed: 0.0,
                step: 0,
                canvas: None,
                pictures: VecDeque::new(),
                add_bots,
                bots_hold_fire,
                mode,
                map,
                hide_hud: false,
            })
            .add_systems(First, draw_to_canvas)
            .add_systems(PostUpdate, hide_hud)
            .add_systems(Last, take_picture)
            // Sounds are still created and decoded, just not heard.
            .insert_resource(GlobalVolume::new(bevy::audio::Volume::SILENT))
            .init_resource::<CueCount>()
            .add_systems(Update, count_cues)
            .add_systems(OnEnter(AppState::Playing), restart_clock)
            .add_systems(OnEnter(AppState::Lobby), restart_clock)
            .add_systems(
                Update,
                (
                    selftest_menu.run_if(in_state(AppState::Menu)),
                    selftest_lobby.run_if(in_state(AppState::Lobby)),
                    selftest_play
                        .before(PlayerSystems::Simulate)
                        .run_if(in_state(AppState::Playing)),
                ),
            );
        }
    }
}

fn screenshot_key(mut commands: Commands, keys: Res<ButtonInput<KeyCode>>) {
    if keys.just_pressed(KeyCode::F12) {
        let stamp = SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .map_or(0, |d| d.as_millis());
        let _ = std::fs::create_dir_all("screenshots");
        let path = format!("screenshots/shot-{stamp}.png");
        info!("saving {path}");
        commands
            .spawn(Screenshot::primary_window())
            .observe(save_to_disk(path));
    }
}

#[derive(Resource)]
struct SelfTest {
    dir: PathBuf,
    /// Seconds spent in the current state.
    clock: f32,
    top_speed: f32,
    /// How far through the current state's script we are.
    step: u32,
    /// What the main camera draws into instead of the window (see
    /// `draw_to_canvas`), once the window's size is known.
    canvas: Option<ImageRenderTarget>,
    /// Pictures asked for and not yet taken: one is taken a frame, as a
    /// second picture of the same frame would be dropped.
    pictures: VecDeque<String>,
    /// Bots it adds in the lobby.
    add_bots: usize,
    /// Whether it leaves the lobby with the bots holding their fire
    /// (`--bots-hold-fire`): for pictures that being shot would spoil.
    bots_hold_fire: bool,
    /// The mode it leaves the lobby with (`--mode`).
    mode: u8,
    /// The map it leaves the lobby with (`--map`, or Depot).
    map: u8,
    /// Hides everything on the screen but the world, for a map's picture.
    hide_hud: bool,
}

/// While asked to, nothing is drawn over the world; afterwards, what was
/// hidden for it shows again.
fn hide_hud(
    test: Res<SelfTest>,
    mut roots: Query<(Entity, &mut Visibility), (With<Node>, Without<ChildOf>)>,
    mut hidden: Local<Vec<(Entity, Visibility)>>,
) {
    if test.hide_hud {
        for (entity, mut visibility) in &mut roots {
            if *visibility != Visibility::Hidden {
                if !hidden.iter().any(|(known, _)| *known == entity) {
                    hidden.push((entity, *visibility));
                }
                *visibility = Visibility::Hidden;
            }
        }
    } else {
        for (entity, was) in hidden.drain(..) {
            if let Ok((_, mut visibility)) = roots.get_mut(entity) {
                *visibility = was;
            }
        }
    }
}

impl SelfTest {
    /// True once, the first time the clock passes `at` for script step `step`.
    fn reached(&mut self, step: u32, at: f32) -> bool {
        if self.step == step && self.clock >= at {
            self.step += 1;
            true
        } else {
            false
        }
    }

    /// Takes a picture, saved as `name`, this frame or soon after.
    fn capture(&mut self, name: &str) {
        self.pictures.push_back(name.to_string());
    }

    /// Where the pointer's clicks go: the canvas, where the menus are drawn.
    fn pointer_target(&self, window: Entity) -> NormalizedRenderTarget {
        match &self.canvas {
            Some(canvas) => NormalizedRenderTarget::Image(canvas.clone()),
            None => NormalizedRenderTarget::Window(WindowRef::Primary.normalize(Some(window)).expect("a window")),
        }
    }
}

/// Shows the canvas in the window, to watch the self-test by: a sprite the
/// size of the window, seen by a camera of its own on a layer of its own.
#[derive(Component)]
struct CanvasView;

const CANVAS_VIEW_LAYER: usize = 30;

/// Draws the picture, the HUD and the menus included, into an image the
/// size of the window, which the pictures are taken from, and shows that
/// image in the window. `graphics.rs` points the camera that draws it there
/// (the main camera, or the screen camera at another render scale). A window that cannot be seen is not drawn (macOS
/// skips one that is covered), so the pictures come out whatever is on
/// screen.
fn draw_to_canvas(
    mut commands: Commands,
    mut test: ResMut<SelfTest>,
    mut images: ResMut<Assets<Image>>,
    window: Single<&Window, With<PrimaryWindow>>,
    mut screen: ResMut<ScreenTarget>,
    mut view: Query<&mut Sprite, With<CanvasView>>,
) {
    let size = window.physical_size();
    let scale_factor = window.scale_factor();
    let same = test.canvas.as_ref().is_some_and(|canvas| {
        canvas.scale_factor == scale_factor && images.get(&canvas.handle).is_some_and(|image| image.size() == size)
    });
    if same || size.min_element() == 0 {
        return;
    }
    let mut image = Image::new_target_texture(size.x, size.y, TextureFormat::Rgba8Unorm, Some(TextureFormat::Rgba8UnormSrgb));
    // So the pictures can be read back from it.
    image.texture_descriptor.usage |= TextureUsages::COPY_SRC;
    let canvas = ImageRenderTarget {
        handle: images.add(image),
        scale_factor,
    };
    screen.0 = Some(canvas.clone());
    // A 2D camera's units are the window's logical pixels.
    let sprite = Sprite {
        image: canvas.handle.clone(),
        custom_size: Some(Vec2::new(window.width(), window.height())),
        ..default()
    };
    if let Ok(mut view) = view.single_mut() {
        *view = sprite;
    } else {
        let layer = RenderLayers::layer(CANVAS_VIEW_LAYER);
        commands.spawn((Camera2d, Camera { order: 1, ..default() }, layer.clone()));
        // The real pointer, on the window, clicks nothing: the menus are on the canvas.
        commands.spawn((CanvasView, sprite, layer, Pickable::IGNORE));
    }
    test.canvas = Some(canvas);
}

fn take_picture(mut commands: Commands, mut test: ResMut<SelfTest>) {
    let Some(canvas) = test.canvas.clone() else {
        return;
    };
    if let Some(name) = test.pictures.pop_front() {
        // The camera's target exactly, scale factor and all: the picture is
        // taken from the camera that draws into it.
        commands
            .spawn(Screenshot(RenderTarget::Image(canvas)))
            .observe(save_to_disk(test.dir.join(name)));
    }
}

fn restart_clock(mut test: ResMut<SelfTest>) {
    test.clock = 0.0;
    test.step = 0;
}

fn selftest_menu(
    time: Res<Time>,
    status: Res<MenuStatus>,
    mut page: ResMut<MenuPage>,
    mut settings_menu: ResMut<SettingsMenu>,
    mut test: ResMut<SelfTest>,
    mut exit: MessageWriter<AppExit>,
) {
    test.clock += time.delta_secs();
    if test.reached(0, 1.5) {
        println!("[selftest] menu status: '{}'", status.0);
        test.capture("menu.png");
    }
    // Each of the other pages, a moment after it is put up.
    let pages = [
        (MenuPage::Online, "menu_online.png"),
        (MenuPage::Host, "menu_host.png"),
        (MenuPage::Join, "menu_join.png"),
    ];
    for (index, (to, file)) in pages.into_iter().enumerate() {
        let at = 2.0 + index as f32 * 0.8;
        if test.reached(1 + 2 * index as u32, at) {
            *page = to;
        }
        if test.reached(2 + 2 * index as u32, at + 0.6) {
            test.capture(file);
        }
    }
    // The settings' controls and graphics pages (the match takes a picture
    // of the general one).
    let end = 2.0 + pages.len() as f32 * 0.8;
    let step = 1 + 2 * pages.len() as u32;
    if test.reached(step, end) {
        *page = MenuPage::Home;
        settings_menu.tab = SettingsTab::Controls;
        settings_menu.open = true;
    }
    if test.reached(step + 1, end + 0.6) {
        test.capture("settings_controls.png");
    }
    // And the graphics page.
    if test.reached(step + 2, end + 0.8) {
        settings_menu.tab = SettingsTab::Graphics;
    }
    if test.reached(step + 3, end + 1.4) {
        test.capture("settings_graphics.png");
    }
    if test.reached(step + 4, end + 1.8) {
        settings_menu.open = false;
        settings_menu.tab = SettingsTab::General;
        exit.write(AppExit::Success);
    }
}

fn selftest_lobby(
    mut commands: Commands,
    time: Res<Time>,
    session: Res<Session>,
    mut test: ResMut<SelfTest>,
    mut connection: ResMut<Connection>,
    mut exit: MessageWriter<AppExit>,
    mut paint: ResMut<MyPaint>,
    mut editor: ResMut<PaintEditor>,
    model: Res<PlayerModel>,
    sliders: Query<Entity, With<Slider>>,
    (settings, map, mut picker, mut final_scores): (Res<Settings>, Res<GameMap>, ResMut<PickerOpen>, ResMut<FinalScoresOpen>),
    (mut loadout, mut hovered, mut answered_at): (ResMut<LoadoutScreen>, Local<Option<Vec2>>, Local<Option<f32>>),
    choices: Query<(&Choice, &UiGlobalTransform, &ComputedNode)>,
    match_choices: Query<(&MatchChoice, &UiGlobalTransform)>,
    window: Single<(Entity, &Window), With<PrimaryWindow>>,
    mut pointer: MessageWriter<PointerInput>,
) {
    test.clock += time.delta_secs();
    // The second visit to the lobby is after the match was ended: we are done.
    if session.last_result.is_some() {
        if test.reached(0, 1.0) {
            test.capture("lobby_after.png");
        }
        // The scoreboard the match ended on, opened from the lobby.
        if test.reached(1, 1.2) {
            final_scores.0 = true;
        }
        if test.reached(2, 1.8) {
            test.capture("lobby_final_scores.png");
        }
        if test.reached(3, 2.4) {
            final_scores.0 = false;
            let last = session.last_match.as_ref().map(|last| (last.roster.len(), last.team_scores));
            println!("[selftest] last match: (players, team scores) {last:?}");
            println!("[selftest] finished: {:?}", session.last_result);
            exit.write(AppExit::Success);
        }
        return;
    }
    if test.reached(0, 0.5) {
        for _ in 0..test.add_bots {
            connection.send(&ClientMsg::AddBot);
        }
        // Play on the second map, which also exercises switching maps.
        connection.send(&ClientMsg::NextMap);
        // The lobby's picture shows the two teams.
        connection.send(&ClientMsg::SetMode(1));
    }
    if test.reached(1, 1.5) {
        test.capture("lobby.png");
    }
    // The mode and map are picked in the match picker, open while they are
    // clicked and pictured. Not closed by the clock: picking a big map
    // (Valley, Hamlet) stalls a frame for a quarter of a second, which once
    // made the last click land after the picker had shut.
    picker.0 = test.clock >= 1.6 && test.step <= 15;
    // The lobby's chips and cards, clicked: team deathmatch on Arena with
    // the bots' fire the other way, then back to the mode asked for (free
    // for all unless `--mode`) on Depot (unless `--map`) with the bots'
    // fire as asked.
    let scale = window.1.scale_factor();
    let card_at = |target: Choice| {
        choices.iter().find(|(choice, ..)| **choice == target).map(|(_, at, _)| at.translation / scale)
    };
    let chip_at = |target: MatchChoice| {
        match_choices.iter().find(|(choice, _)| **choice == target).map(|(_, at)| at.translation / scale)
    };
    let hold = test.bots_hold_fire;
    // The racing modes have no bots, nor their chips to click.
    let course = is_course_mode(test.mode);
    let clicks = [
        MatchChoice::Mode(1),
        MatchChoice::Map(0),
        MatchChoice::BotsHoldFire(!hold),
        MatchChoice::Mode(test.mode),
        MatchChoice::Map(test.map),
        if course { MatchChoice::Mode(test.mode) } else { MatchChoice::BotsHoldFire(hold) },
    ];
    for (index, target) in clicks.into_iter().enumerate() {
        let at = 1.7 + index as f32 * 0.2;
        // Picking sees where the pointer is a frame after it moves there.
        if test.reached(2 + 2 * index as u32, at) {
            if index == 3 {
                println!(
                    "[selftest] after clicking Team deathmatch, Arena and the bots' fire: mode {} map {} bots hold fire {}",
                    session.mode, map.0.id, session.bots_hold_fire
                );
            }
            *hovered = chip_at(target);
            point(&test.pointer_target(window.0), &mut pointer, *hovered, false);
        }
        let click = 3 + 2 * index as u32;
        if test.step == click && test.clock >= at + 0.1 {
            // The picker's chips are not where they end up the first frame it
            // is shown: if the chip has moved since the pointer went to it,
            // go to it again and click next frame.
            let now = chip_at(target);
            if now != *hovered {
                *hovered = now;
                point(&test.pointer_target(window.0), &mut pointer, now, false);
            } else if test.reached(click, at + 0.1) {
                point(&test.pointer_target(window.0), &mut pointer, now, true);
            }
        }
    }
    // Once the server has answered the clicks (or it is clearly not going
    // to), and the chips have faded to their new colours.
    if test.step == 14
        && answered_at.is_none()
        && session.mode == test.mode
        && map.0.id == test.map
        && (course || session.bots_hold_fire == test.bots_hold_fire)
    {
        *answered_at = Some(test.clock);
    }
    let settled = answered_at.is_some_and(|at| test.clock >= at + 0.25);
    if (settled || test.clock >= 4.0) && test.reached(14, 2.9) {
        println!(
            "[selftest] after clicking the chips and cards: mode {} map {} bots hold fire {}",
            session.mode, map.0.id, session.bots_hold_fire
        );
        // The match is played as asked even when the clicks did not land.
        if session.mode != test.mode || map.0.id != test.map || (!course && session.bots_hold_fire != test.bots_hold_fire) {
            println!("[selftest] the picker's clicks did not land: asking the server for the mode and map directly");
            connection.send(&ClientMsg::SetMode(test.mode));
            connection.send(&ClientMsg::SetMap(test.map));
            if !course {
                connection.send(&ClientMsg::SetBotsHoldFire(test.bots_hold_fire));
            }
        }
        point(&test.pointer_target(window.0), &mut pointer, None, false);
        test.capture("lobby_picker.png");
        // The picture is of this frame: the picker shuts and the paint
        // screen opens no sooner than the next.
        return;
    }
    // Stripes on the paint job, and a look at them on the paint screen.
    if test.reached(15, 3.2) {
        let mut canvas = paint.canvas.clone();
        for (pixel, texel) in canvas.0.iter_mut().zip(&model.texels) {
            if let Some((point, _)) = texel
                && (point.y * 6.0).floor() as i32 % 2 == 0
            {
                *pixel = 1;
            }
        }
        paint.set(canvas);
        editor.open = true;
    }
    // The brush size slider (the only slider there is) moved to 12 cm.
    if test.reached(16, 3.7) {
        for entity in &sliders {
            commands.trigger(SetSliderValue {
                entity,
                change: SliderValueChange::Absolute(12.0),
            });
        }
    }
    if test.reached(17, 4.2) {
        test.capture("paint.png");
    }
    if test.reached(18, 4.5) {
        editor.open = false;
    }
    // The loadout screen, with the pointer: a click on the shotguns' tab, on
    // the Thresher's card (the stage and stats show it), a click on it, and
    // back to the Kestrel by the rifles' tab. Picking sees where the pointer
    // is a frame after it moves there, so each click is pointed at first.
    if test.reached(19, 4.8) {
        loadout.open = true;
    }
    let target = test.pointer_target(window.0);
    if test.reached(20, 5.1) {
        point(&target, &mut pointer, card_at(Choice::Class(0, Class::Shotgun)), false);
    }
    if test.reached(21, 5.3) {
        point(&target, &mut pointer, card_at(Choice::Class(0, Class::Shotgun)), true);
    }
    if test.reached(22, 5.6) {
        point(&target, &mut pointer, card_at(Choice::Gun(0, THRESHER)), false);
    }
    if test.reached(23, 5.9) {
        test.capture("loadout_hover.png");
    }
    if test.reached(24, 6.0) {
        point(&target, &mut pointer, card_at(Choice::Gun(0, THRESHER)), true);
    }
    if test.reached(25, 6.3) {
        println!("[selftest] after a click on the Thresher's card: {}", weapon(settings.primary).name);
        test.capture("loadout_clicked.png");
        point(&target, &mut pointer, card_at(Choice::Class(0, Class::Rifle)), false);
    }
    if test.reached(26, 6.5) {
        point(&target, &mut pointer, card_at(Choice::Class(0, Class::Rifle)), true);
    }
    if test.reached(27, 6.8) {
        point(&target, &mut pointer, card_at(Choice::Gun(0, KESTREL)), false);
    }
    if test.reached(28, 7.0) {
        point(&target, &mut pointer, card_at(Choice::Gun(0, KESTREL)), true);
    }
    if test.reached(29, 7.3) {
        println!("[selftest] and on the Kestrel's: {}", weapon(settings.primary).name);
        point(&target, &mut pointer, None, false);
        loadout.open = false;
        println!("[selftest] roster: {:?}", session.roster.iter().map(|p| &p.name).collect::<Vec<_>>());
        connection.send(&ClientMsg::StartMatch);
    }
}

/// Moves the pointer to `position` (in the window's pixels; or off to a
/// corner, for `None`), and clicks there if `click`. A click only lands on
/// what was under the pointer the frame before.
fn point(target: &NormalizedRenderTarget, pointer: &mut MessageWriter<PointerInput>, position: Option<Vec2>, click: bool) {
    let position = position.unwrap_or(Vec2::splat(5.0));
    let location = Location {
        target: target.clone(),
        position,
    };
    let mut actions = vec![PointerAction::Move { delta: Vec2::ZERO }];
    if click {
        actions.extend([PointerAction::Press(PointerButton::Primary), PointerAction::Release(PointerButton::Primary)]);
    }
    for action in actions {
        pointer.write(PointerInput::new(PointerId::Mouse, location.clone(), action));
    }
}

/// Runs around, aims at the nearest bot and holds the trigger, and tries
/// every other move once along the way.
fn selftest_play(
    time: Res<Time>,
    session: Res<Session>,
    mut test: ResMut<SelfTest>,
    mut keys: ResMut<ButtonInput<KeyCode>>,
    mut mouse: ResMut<ButtonInput<MouseButton>>,
    mut player: ResMut<LocalPlayer>,
    mut controls: ResMut<Controls>,
    mut settings_menu: ResMut<SettingsMenu>,
    mut connection: ResMut<Connection>,
    remotes: Query<(&RemotePlayer, &Transform)>,
    (corpses, dropped): (Query<(Entity, &Corpse, &Transform)>, Query<(&DroppedMagazine, &Transform)>),
    map: Res<GameMap>,
    (cue_count, spectate, death_loadout, mut wheel): (
        Res<CueCount>,
        Res<Spectate>,
        Res<crate::loadout::DeathLoadoutOpen>,
        MessageWriter<bevy::input::mouse::MouseWheel>,
    ),
    camera: Query<&Transform, With<crate::world::MainCamera>>,
    mut last_target: Local<Option<(u64, Vec3)>>,
    mut captured: Local<Captured>,
) {
    if is_course_mode(session.mode) {
        selftest_course(&time, &session, &mut test, &mut player, &map, &mut connection, &mut captured);
        return;
    }
    if session.mode == MODE_SNIPER {
        selftest_sniper(&time, &session, &mut test, &mut player, &map, &mut mouse, &mut connection, &mut captured);
        return;
    }
    // The script starts once the countdown is over.
    if session.frozen() {
        if session.countdown < 2.5 && !captured.countdown {
            captured.countdown = true;
            println!("[selftest] countdown {:.1}, alive {}", session.countdown, player.alive);
            test.capture("countdown.png");
        }
        // Nothing can happen before the match starts: a look at every gun in
        // the first slot with the 2x sight (if it takes one), from the hip,
        // aimed, aimed down its iron sights, and part way through a reload from
        // empty (a magazine coming out, or a shell going in), a few frames each.
        if session.countdown < 2.6 && player.alive && !session.team_mode() {
            const FRAMES: u32 = 4;
            const VIEWS: [&str; 4] = ["hip", "aimed", "irons", "reload"];
            let picture = (captured.gallery / FRAMES) as usize;
            let gun = (picture / VIEWS.len()) as WeaponId;
            let view = VIEWS[picture % VIEWS.len()];
            let first = *captured.gallery_gun.get_or_insert(player.guns[0]);
            if gun < GUN_COUNT {
                let stats = weapon(gun);
                player.slot = 0;
                player.guns[0].weapon = gun;
                player.guns[0].sight = if view == "irons" { IRON_SIGHTS } else { TWO_X };
                player.guns[0].ammo = if view == "reload" { 0 } else { stats.magazine };
                player.aim = (view == "aimed" || view == "irons") as u8 as f32;
                let progress = if stats.reload_per_round { 0.3 } else { 0.175 };
                player.reload = if view == "reload" { stats.reload * (1.0 - progress) } else { 0.0 };
                player.reload_empty = view == "reload";
                if captured.gallery % FRAMES == FRAMES - 3 {
                    test.capture(&format!("gun_{}_{view}.png", stats.name.to_lowercase()));
                }
                captured.gallery += 1;
            } else {
                player.guns[0] = first;
                player.aim = 0.0;
                player.reload = 0.0;
                player.reload_empty = false;
            }
        }
        // In the team modes, a look at the nearest teammate: outlined, named.
        let eye = player.eye();
        let mate = remotes
            .iter()
            .filter(|(remote, _)| remote.alive && session.team_mode() && !session.enemies(session.my_id, remote.id))
            .map(|(_, transform)| transform.translation)
            .min_by(|a, b| a.distance(eye).total_cmp(&b.distance(eye)));
        if let Some(mate) = mate
            && session.countdown < 1.8
        {
            let to = mate - eye;
            player.yaw = (-to.x).atan2(-to.z);
            player.pitch = to.y.atan2(to.with_y(0.0).length());
            if session.countdown < 1.2 && !captured.ally {
                captured.ally = true;
                println!("[selftest] nearest teammate {:.1} m away", to.length());
                test.capture("teammate.png");
            }
        }
        // The nearest enemy, aimed at through the 2x sight and then the
        // scope from a free spot a few metres off with a clear view of them:
        // a red rim round them, inside the sight's window only. Before the look at every gun in the solo modes, after the look
        // at a teammate in the team modes; then back where we were.
        let when = if session.team_mode() { session.countdown < 0.9 } else { session.countdown >= 2.6 };
        if when && player.alive && captured.sighted < SIGHTED_LOOKS.len() as u32 * FRAMES_SIGHTED {
            let enemy = remotes
                .iter()
                .filter(|(remote, _)| remote.alive && session.enemies(session.my_id, remote.id))
                .map(|(_, transform)| transform.translation)
                .min_by(|a, b| a.distance(eye).total_cmp(&b.distance(eye)));
            let spot = enemy.and_then(|enemy| {
                [9.0, 6.0, 4.0].into_iter().find_map(|distance| {
                    (0..16)
                        .map(|i| enemy + Quat::from_rotation_y(i as f32 * std::f32::consts::TAU / 16.0) * Vec3::Z * distance)
                        .find(|spot| map.0.is_free(*spot, PLAYER_HALF) && map.0.line_of_sight(*spot + Vec3::Y * 0.6, enemy))
                        .map(|spot| (spot, enemy))
                })
            });
            match spot {
                Some((spot, enemy)) => {
                    let (gun, from) = *captured.sighted_from.get_or_insert((player.guns[0], player.pos));
                    player.teleport(spot);
                    let to = enemy - player.eye();
                    player.yaw = (-to.x).atan2(-to.z);
                    player.pitch = to.y.atan2(to.with_y(0.0).length());
                    player.slot = 0;
                    let (weapon, sight, file) = SIGHTED_LOOKS[(captured.sighted / FRAMES_SIGHTED) as usize];
                    player.guns[0] = GunSlot { weapon, sight, ..gun };
                    player.aim = 1.0;
                    captured.sighted += 1;
                    if captured.sighted % FRAMES_SIGHTED == FRAMES_SIGHTED - 1 {
                        println!(
                            "[selftest] an enemy {:.1} m away through the {}, sight view {:.2}, scope view {:.2}",
                            to.length(),
                            crate::weapons::sight(sight).name,
                            player.sight_view(),
                            player.scope_view()
                        );
                        test.capture(file);
                    }
                    if captured.sighted == SIGHTED_LOOKS.len() as u32 * FRAMES_SIGHTED {
                        player.guns[0] = gun;
                        player.aim = 0.0;
                        player.teleport(from);
                    }
                }
                // Nobody here yet: wait for them.
                None if enemy.is_none() => {}
                None => {
                    captured.sighted = u32::MAX;
                    println!("[selftest] no clear view of an enemy to look at through a sight");
                }
            }
        }
        return;
    }
    if player.hit_marker > 0.0 && !captured.marker {
        captured.marker = true;
        test.capture("hit.png");
    }
    // Not while the scoreboard is held (below), which hides the death screen.
    let scores_held = (5.0..6.6).contains(&test.clock);
    // Nor while the game is paused or the settings are open (below), over
    // the death screen too.
    let covered = scores_held || !controls.captured || settings_menu.open;
    if player.on_death_screen() && player.dead_for > 2.0 && !covered && !captured.dead {
        captured.dead = true;
        captured.dead_at = player.dead_for;
        test.capture("dead.png");
        println!(
            "[selftest] dead at clock {:.2}, watching {:?} through their eyes {}, camera at {:?}",
            test.clock,
            spectate.watching.map(|id| session.name_of(id)),
            player.pov.is_some(),
            camera.single().ok().map(|camera| camera.translation),
        );
    }
    // The rest of the death screen is timed from that picture, which can be
    // late: from the death itself, the scroll and the look at what it did
    // could fall in one frame. Its clock stops while the screen is covered,
    // where L would do nothing and Escape would pause.
    if captured.dead && covered {
        captured.dead_at += time.delta_secs();
    }
    let since = player.dead_for - captured.dead_at;
    // A notch of the wheel moves the camera off our body to a teammate.
    if captured.dead && player.on_death_screen() && (spectate.can_watch || captured.watched.is_some()) {
        if since > 0.2 && captured.watched.is_none() {
            captured.watched = Some(spectate.watching);
            wheel.write(bevy::input::mouse::MouseWheel {
                unit: bevy::input::mouse::MouseScrollUnit::Line,
                x: 0.0,
                y: -1.0,
                window: Entity::PLACEHOLDER,
                phase: bevy::input::touch::TouchPhase::Moved,
            });
        }
        if since > 1.2 && !captured.scrolled {
            captured.scrolled = true;
            test.capture("dead_scrolled.png");
            println!(
                "[selftest] after a scroll, watching {:?} (was {:?}){}",
                spectate.watching.map(|id| session.name_of(id)),
                captured.watched.flatten().map(|id| session.name_of(id)),
                // Back over our body: the one we watched died since.
                if spectate.alone { ", no teammate left alive" } else { "" }
            );
            println!(
                "[selftest] then through their eyes {} with {} aim {:.2}",
                player.pov.is_some(),
                player.weapon().name,
                player.aim
            );
        }
    }
    // With no teammate alive there is nobody to scroll to: on to the loadout.
    if captured.dead
        && player.on_death_screen()
        && captured.watched.is_none()
        && spectate.alone
        && since > 1.2
        && !captured.scrolled
    {
        captured.scrolled = true;
        println!("[selftest] no teammate alive to scroll to");
    }
    // L opens the loadout over the death screen, and Escape shuts it.
    if captured.scrolled && player.on_death_screen() {
        match captured.loadout {
            0 if since > 1.4 => keys.press(KeyCode::KeyL),
            1 if since > 1.5 => keys.release(KeyCode::KeyL),
            2 if since > 1.9 => {
                test.capture("dead_loadout.png");
                println!("[selftest] after L, loadout open {}", death_loadout.0);
                keys.press(KeyCode::Escape);
            }
            3 if since > 2.0 => keys.release(KeyCode::Escape),
            4 if since > 2.3 => {
                println!("[selftest] after Escape, loadout open {} paused {}", death_loadout.0, !controls.captured);
            }
            _ => {}
        }
        let step = match captured.loadout {
            0 => since > 1.4,
            1 => since > 1.5,
            2 => since > 1.9,
            3 => since > 2.0,
            4 => since > 2.3,
            _ => false,
        };
        captured.loadout += step as u8;
    }
    if let Some(arc) = player.damage_arcs.first()
        && !captured.hurt
    {
        captured.hurt = true;
        println!(
            "[selftest] hurt from {:?}, {:.0} degrees off our aim",
            arc.from,
            player.bearing(arc.at).to_degrees()
        );
        test.capture("hurt.png");
    }
    test.clock += time.delta_secs();
    let t = test.clock;
    test.top_speed = test.top_speed.max(player.horizontal_speed());

    // Standing still on a conquest flag, at the end.
    let on_flag = session.mode == MODE_CONQUEST && test.step >= 14;
    if on_flag {
        keys.release(KeyCode::KeyW);
        keys.release(KeyCode::KeyD);
        if let Some(flag) = map.0.flags.iter().find(|flag| flag.holds(player.pos)) {
            let to = flag.pos + Vec3::Y * 6.0 - player.eye();
            player.yaw = (-to.x).atan2(-to.z);
            player.pitch = to.y.atan2(to.with_y(0.0).length());
        }
    } else {
        keys.press(KeyCode::KeyW);
        keys.press(KeyCode::KeyD);
    }
    // Run for a while, then bunny hop, so both footsteps and landings happen.
    if t > 3.5 && !on_flag {
        keys.press(KeyCode::Space);
    } else {
        keys.release(KeyCode::Space);
    }
    if (2.2..2.3).contains(&t) {
        keys.press(KeyCode::ShiftLeft);
    } else {
        keys.release(KeyCode::ShiftLeft);
    }
    // The trigger is held, except with the pistol, which wants a click per
    // shot, and around the clicks that cook and throw grenades.
    let pistol_click = (4.4..5.0).contains(&t) && (t * 4.0).fract() > 0.5;
    let grenade_click = [1.0..1.2, 1.45..1.5, 1.6..2.0, 2.05..2.1].iter().any(|window| window.contains(&t));
    // Near the end, the shotgun is aimed and held there until it is choked.
    let shotgun_aim = (9.3..10.9).contains(&t);
    if pistol_click || grenade_click || shotgun_aim || on_flag {
        mouse.release(MouseButton::Left);
    } else {
        mouse.press(MouseButton::Left);
    }
    if (5.0..6.5).contains(&t) {
        keys.press(KeyCode::Tab);
    } else {
        keys.release(KeyCode::Tab);
    }
    let mut hold = |key: KeyCode, held: bool| {
        if held {
            keys.press(key);
        } else {
            keys.release(key);
        }
    };
    // A frag early on (taken out, a click to pull the pin, and lobbed with a
    // right-click), then the second one cooked and thrown with clicks, a
    // crouch that turns into a slide, a ping, and a reload by hand.
    hold(KeyCode::KeyG, (1.0..1.1).contains(&t) || (1.6..1.75).contains(&t));
    hold(KeyCode::KeyF, (3.0..3.05).contains(&t));
    hold(KeyCode::ControlLeft, (2.35..3.3).contains(&t));
    hold(KeyCode::KeyR, (6.6..6.7).contains(&t));
    // Every weapon of the default loadout in turn: pistol, knife, back to the rifle.
    hold(KeyCode::Digit2, (4.4..4.5).contains(&t));
    hold(KeyCode::Digit3, (5.0..5.1).contains(&t));
    hold(KeyCode::Digit1, (5.6..5.7).contains(&t));
    hold(KeyCode::Digit2, (9.35..9.45).contains(&t));
    if (1.4..2.1).contains(&t) || (9.4..10.9).contains(&t) {
        mouse.press(MouseButton::Right);
    } else {
        mouse.release(MouseButton::Right);
    }
    if test.reached(0, 1.9) {
        println!("[selftest] aim {:.2} ammo {} grenades {:.2?}", player.aim, player.guns[0].ammo, player.grenades);
        test.capture("aim.png");
    }
    if test.reached(1, 2.7) {
        println!(
            "[selftest] crouching {} sliding {} speed {:.1} eye height {:.2}",
            player.crouching,
            player.sliding,
            player.horizontal_speed(),
            player.eye().y - player.feet().y
        );
        test.capture("slide.png");
    }

    let eye = player.eye();
    let nearest = remotes
        .iter()
        .filter(|(remote, _)| remote.alive && session.enemies(session.my_id, remote.id))
        .map(|(remote, transform)| (remote.id, transform.translation))
        .min_by(|a, b| a.1.distance(eye).total_cmp(&b.1.distance(eye)));
    if let Some((id, target)) = nearest
        && !on_flag
    {
        // Bullets take time to arrive: aim where the target will be by then.
        let velocity = match *last_target {
            Some((last_id, last_pos)) if last_id == id && time.delta_secs() > 0.0 => {
                ((target - last_pos) / time.delta_secs()).clamp_length_max(12.0)
            }
            _ => Vec3::ZERO,
        };
        *last_target = Some((id, target));
        let flight = target.distance(eye) / player.weapon().speed.max(1.0);
        let to = target + velocity * flight - eye;
        player.yaw = (-to.x).atan2(-to.z);
        player.pitch = to.y.atan2(to.with_y(0.0).length());
    }

    // The first body to fall: we stand next to it while it falls, while it
    // lies there and while it sinks.
    const SHOTS: [(f32, &str); 3] = [(0.25, "body_falling.png"), (1.5, "body.png"), (8.9, "body_sinking.png")];
    let first = captured.body.or_else(|| {
        corpses
            .iter()
            .find(|(_, corpse, _)| corpse.age < 0.1 && player.alive)
            .map(|(entity, ..)| entity)
    });
    captured.body = first;
    if first.is_some() && !player.alive && captured.body_shots < SHOTS.len() {
        // The camera stays where we died: no more pictures of it.
        println!("[selftest] died while looking at a body");
        captured.body_shots = SHOTS.len();
    }
    if let Some((_, corpse, transform)) = first.and_then(|entity| corpses.get(entity).ok()) {
        // Where it fell: it sinks below the floor at the end.
        let lies = *captured.body_at.get_or_insert(transform.translation);
        // The rest of the script waits until the pictures are taken.
        if captured.body_shots < SHOTS.len() {
            test.clock -= time.delta_secs();
        }
        if let Some(&(at, name)) = SHOTS.get(captured.body_shots)
            && corpse.age > at - 0.2
        {
            // A free spot a few metres to one side of it, with a clear view of it.
            let side = transform.rotation * Vec3::X;
            let spot = (0..16)
                .map(|i| {
                    let around = Quat::from_rotation_y(i as f32 * std::f32::consts::TAU / 16.0);
                    lies + around * side * 3.5 + Vec3::Y * (PLAYER_HALF.y + 0.05)
                })
                .find(|spot| map.0.is_free(*spot, PLAYER_HALF) && map.0.line_of_sight(*spot, lies + Vec3::Y * 0.3));
            if let Some(spot) = spot {
                player.teleport(spot);
                let to = lies + Vec3::Y * 0.3 - player.eye();
                player.yaw = (-to.x).atan2(-to.z);
                player.pitch = to.y.atan2(to.with_y(0.0).length());
            }
            if corpse.age > at {
                captured.body_shots += 1;
                let seen = if spot.is_some() { "seen" } else { "no clear view" };
                println!("[selftest] body {:.1} s old, {seen}", corpse.age);
                test.capture(name);
            }
        }
    }

    // The weapon panel: its strip of slots just after a switch, and the ring
    // while reloading.
    if t > 5.75 && !captured.switch {
        captured.switch = true;
        test.capture("panel_switch.png");
    }
    if dropped.iter().any(|(magazine, _)| !magazine.landed) && !captured.drop {
        captured.drop = true;
        test.capture("magazine_drop.png");
    }
    if t > 7.0 && player.reloading() && !captured.reload {
        captured.reload = true;
        test.capture("panel_reload.png");
    }

    if test.reached(2, 3.3) {
        test.capture("ping.png");
    }
    if test.reached(3, 3.6) {
        test.capture("play.png");
    }
    if test.reached(4, 6.0) {
        test.capture("scores.png");
    }
    if test.reached(5, 7.5) {
        controls.captured = false;
    }
    if test.reached(6, 8.0) {
        test.capture("pause.png");
    }
    // A screenshot is taken a frame or two after it is asked for, so the
    // settings open a moment later, not at once.
    if test.reached(7, 8.3) {
        settings_menu.open = true;
    }
    if test.reached(8, 8.8) {
        test.capture("settings.png");
    }
    if test.reached(9, 9.2) {
        settings_menu.open = false;
    }
    if test.reached(10, 9.3) {
        controls.captured = true;
        player.guns[1].weapon = THRESHER;
        player.guns[1].ammo = weapon(THRESHER).magazine;
    }
    if test.reached(11, 10.0) {
        println!("[selftest] shotgun aim {:.2} choke {:.2} spread {:.3}", player.aim, player.choke(), player.spread());
        test.capture("choke_open.png");
    }
    if test.reached(12, 10.6) {
        println!("[selftest] shotgun aim {:.2} choke {:.2} spread {:.3}", player.aim, player.choke(), player.spread());
        test.capture("choke.png");
    }
    // Conquest outdoors: the map from the air first, with nothing over it.
    // The whole of it from where the menu's camera circles (the map's
    // picture in the lobby), then each flag's surroundings.
    let conquest = session.mode == MODE_CONQUEST;
    let (mut step, mut at) = (13, 10.9);
    if conquest && map.0.terrain.is_some() {
        let (middle, distance, height) = map.0.look.orbit;
        let mut views = vec![("overview.png".to_string(), middle + Vec3::new(-0.62, 0.0, 0.78) * distance + Vec3::Y * height, middle)];
        for flag in &map.0.flags {
            let out = flag.pos.with_y(0.0).normalize_or(Vec3::Z);
            let from = flag.pos + (out + Vec3::new(out.z, 0.0, -out.x) * 0.5) * 42.0 + Vec3::Y * 26.0;
            views.push((format!("over_{}.png", flag.name.to_ascii_lowercase()), from, flag.pos));
        }
        for (team, base) in map.0.bases.iter().enumerate().filter(|(_, base)| !base.is_empty()) {
            let yard = base.iter().map(|spawn| spawn.pos).sum::<Vec3>() / base.len() as f32;
            let out = yard.with_y(0.0).normalize_or(Vec3::Z);
            let from = yard + (out + Vec3::new(out.z, 0.0, -out.x) * 0.6) * 34.0 + Vec3::Y * 26.0;
            views.push((format!("over_base_{team}.png"), from, yard));
        }
        // And from the ground: out of the first base towards the middle.
        if let Some(spawn) = map.0.bases[0].first() {
            let yard = map.0.bases[0].iter().map(|spawn| spawn.pos).sum::<Vec3>() / map.0.bases[0].len() as f32;
            views.push(("from_base.png".to_string(), spawn.pos + Vec3::Y * 0.5, yard.with_y(yard.y + 1.0) * 0.7));
        }
        for (name, from, target) in views {
            if test.reached(step, at) {
                player.teleport(from);
                let to = target - player.eye();
                player.yaw = (-to.x).atan2(-to.z);
                player.pitch = to.y.atan2(to.with_y(0.0).length());
                player.unarmed = true;
                test.hide_hud = true;
            }
            if test.reached(step + 1, at + 0.4) {
                test.capture(&name);
            }
            step += 2;
            at += 0.5;
        }
        if test.reached(step, at) {
            player.unarmed = false;
            test.hide_hud = false;
        }
        step += 1;
        at += 0.1;
    }
    // Conquest: onto the nearest flag, looking at its pole, and a look once
    // it is partly ours.
    if test.reached(step, at)
        && conquest
        && let Some(flag) = map.0.flags.iter().min_by(|a, b| a.pos.distance(player.pos).total_cmp(&b.pos.distance(player.pos)))
    {
        // From the side: the cloth hangs out towards +x.
        let side = flag.spawns.iter().max_by(|a, b| (a.pos.z - flag.pos.z).abs().total_cmp(&(b.pos.z - flag.pos.z).abs()));
        player.teleport(side.map_or(flag.spawns[0].pos, |spawn| spawn.pos));
        let to = flag.pos + Vec3::Y * 4.0 - player.eye();
        player.yaw = (-to.x).atan2(-to.z);
        player.pitch = to.y.atan2(to.with_y(0.0).length());
    }
    if test.reached(step + 1, at + if conquest { 6.1 } else { 0.1 }) && conquest {
        println!("[selftest] flags {:?}", session.flags());
        test.capture("flag.png");
    }
    // The death screen with its map to pick where to come back in (only on
    // our side: the server still has us alive).
    // In the other team modes, the camera going to a teammate and on to the
    // next with the wheel (above), if no bot has killed us yet.
    let teams = session.team_mode() && !conquest;
    // Not when a bot has killed us and we are still dead: that would start
    // the death over, out of step with the server bringing us back.
    if test.reached(step + 2, at + if conquest { 6.4 } else { 0.2 })
        && (conquest || teams && captured.loadout < 5)
        && !player.on_death_screen()
    {
        player.alive = false;
        player.killed_by = Some("[bot] Clanker".to_string());
        player.dead_for = 0.0;
    }
    if test.reached(step + 3, at + if conquest { 7.1 } else { 0.25 }) && conquest {
        test.capture("deploy.png");
    }
    let end = match () {
        _ if conquest => at + 7.6,
        _ if teams && player.on_death_screen() && captured.loadout < 5 => 16.0,
        _ => 11.2,
    };
    if test.reached(step + 4, end) {
        let me = session.roster.iter().find(|p| p.id == session.my_id);
        println!(
            "[selftest] pos {:.1?} top speed {:.1} health {} armor {} me (kills, assists, deaths) {:?} ping {:.1}ms",
            player.pos,
            test.top_speed,
            player.health,
            player.armor,
            me.map(|p| (p.kills, p.assists, p.deaths)),
            connection.ping_ms()
        );
        println!(
            "[selftest] ammo {} reloading {} grenades {:.2?}",
            player.guns[0].ammo,
            player.reloading(),
            player.grenades
        );
        println!("[selftest] sound cues (own, others): {:?}", *cue_count);
        println!("[selftest] dropped magazines: {:?}", dropped.iter().map(|(magazine, at)| (magazine.landed, at.translation.y)).collect::<Vec<_>>());
        println!("[selftest] mode {} team scores {:?} my team {}", session.mode, session.team_scores, session.team_of(session.my_id));
        connection.send(&ClientMsg::EndMatch);
    }
}

/// The racing modes' script, with no guns and no bots: the start, a run
/// through the first checkpoint (which the server takes), the view down the
/// course from each checkpoint, the finish, and the whole course from
/// above and behind the start.
fn selftest_course(
    time: &Time,
    session: &Session,
    test: &mut SelfTest,
    player: &mut LocalPlayer,
    map: &GameMap,
    connection: &mut Connection,
    captured: &mut Captured,
) {
    let Some(course) = &map.0.course else {
        return;
    };
    if session.frozen() {
        if session.countdown < 2.5 && !captured.countdown {
            captured.countdown = true;
            println!("[selftest] countdown {:.1}, alive {}, unarmed {}", session.countdown, player.alive, player.unarmed);
            test.capture("course_countdown.png");
        }
        return;
    }
    test.clock += time.delta_secs();
    let gates = course.gates.len();
    // Somewhere `back` metres before zone `zone`, moving through it at `speed`.
    let through = |player: &mut LocalPlayer, zone: &crate::course::Zone, back: f32, speed: f32| {
        let along = Quat::from_rotation_y(zone.yaw) * Vec3::NEG_Z;
        player.teleport(zone.center - Vec3::Y * 4.0 - along * back);
        player.vel = along * speed;
        player.yaw = zone.yaw;
        player.pitch = -0.2;
    };
    if test.reached(0, 0.4) {
        player.pitch = -0.12;
        test.capture("course_start.png");
    }
    // Off the front of the start (which starts a time trial's clock), then
    // across the first checkpoint: the client times it, the server takes it.
    if test.reached(1, 0.5) {
        let along = Quat::from_rotation_y(course.start.yaw) * Vec3::NEG_Z;
        let middle = course.start.center.with_y(course.start_point.pos.y);
        player.teleport(middle + along * (course.start.half.z - 0.3));
        player.vel = along * 10.0;
    }
    if test.reached(2, 0.6) {
        println!("[selftest] off the start: run {:?}", player.run.clock);
        // Through the first checkpoint, if the course has any.
        if let Some((gate, _)) = course.gates.first() {
            through(player, gate, 6.0, 30.0);
        }
    }
    if test.reached(3, 0.9) {
        test.capture("course_checkpoint.png");
    }
    if test.reached(4, 1.6) {
        let me = session.roster.iter().find(|p| p.id == session.my_id);
        println!(
            "[selftest] run {:?} through {}, the server has us through {:?}",
            player.run.clock,
            player.run.passed,
            me.map(|p| p.gates())
        );
    }
    // The view down the course from each checkpoint.
    for index in 0..gates {
        let at = 1.8 + index as f32 * 0.8;
        if test.reached(5 + 2 * index as u32, at) {
            let respawn = course.gates[index].1;
            player.run.passed = index + 1;
            player.teleport(respawn.pos);
            player.vel = respawn.vel;
            player.yaw = respawn.yaw;
            player.pitch = -0.25;
        }
        if test.reached(6 + 2 * index as u32, at + 0.5) {
            test.capture(&format!("course_gate_{}.png", index + 1));
        }
    }
    let step = 5 + 2 * gates as u32;
    let at = 1.8 + gates as f32 * 0.8;
    // Through the finish, as far as our own game goes (the server has not
    // seen the other checkpoints), and the deck it comes down on.
    if test.reached(step, at) {
        player.run.passed = gates;
        through(player, &course.finish, 6.0, 30.0);
    }
    if test.reached(step + 1, at + 1.2) {
        println!("[selftest] finished {:?}", player.run.finished);
        test.capture("course_finish.png");
    }
    // The whole course, from high behind the start, with nothing over it:
    // the map's picture in the lobby.
    if test.reached(step + 2, at + 1.4) {
        let [lo, hi] = map.0.bounds;
        // Looking down at the middle of it from high behind the start.
        let start = course.start_point.pos;
        let (top, bottom) = (start.y, course.finish_point.pos.y);
        let middle = Vec3::new((lo.x + hi.x) / 2.0, (top + bottom) / 2.0 - 20.0, (lo.y + hi.y) / 2.0);
        let away = (start - middle).with_y(0.0).normalize_or_zero();
        player.teleport((start + away * 80.0).with_y(top + 64.0));
        let to = middle - player.eye();
        player.yaw = (-to.x).atan2(-to.z);
        player.pitch = to.y.atan2(to.with_y(0.0).length());
        test.hide_hud = true;
    }
    if test.reached(step + 3, at + 1.6) {
        test.capture("course_overview.png");
    }
    if test.reached(step + 4, at + 1.9) {
        test.hide_hud = false;
        connection.send(&ClientMsg::EndMatch);
    }
}

/// The sniper mode's script. Alone, we are the sniper: the view from the
/// platform as we come in, down over its wall and through the scope; then
/// the map as the runners see it, from where they come in to under the
/// platform, with how fast it draws from each place; one of its spot
/// lamps, if it has any; and the whole of it from above.
fn selftest_sniper(
    time: &Time,
    session: &Session,
    test: &mut SelfTest,
    player: &mut LocalPlayer,
    map: &GameMap,
    mouse: &mut ButtonInput<MouseButton>,
    connection: &mut Connection,
    captured: &mut Captured,
) {
    if session.frozen() {
        if session.countdown < 2.5 && !captured.countdown {
            captured.countdown = true;
            println!("[selftest] countdown {:.1}, alive {}, unarmed {}", session.countdown, player.alive, player.unarmed);
            test.capture("sniper_countdown.png");
        }
        return;
    }
    let (Some(post), Some(finish), Some(start)) = (map.0.posts(SNIPER_ROLE).next(), map.0.zone(FINISH_ZONE), map.0.spawns.first()) else {
        return;
    };
    test.clock += time.delta_secs();
    captured.frames.0 += 1;
    captured.frames.1 += time.delta_secs();
    // The way the runners go, and the middle of the line they start on.
    let along = (finish.center - start.pos).with_y(0.0).normalize_or_zero();
    let across = Vec3::new(-along.z, 0.0, along.x);
    let middle = start.pos + across * (finish.center - start.pos).dot(across);
    let run = (finish.center - middle).with_y(0.0).length();
    let towards = |dir: Vec3| (-dir.x).atan2(-dir.z);
    if test.reached(0, 0.6) {
        println!("[selftest] on the platform at {:.1?}, {:.0} m from the runners", player.pos, post.pos.distance(start.pos));
        player.pitch = -0.12;
        test.capture("sniper_post.png");
    }
    // Up to the wall, looking down at the nearest cover.
    if test.reached(1, 0.9) {
        player.teleport(post.pos - along * 3.1);
        player.yaw = towards(-along);
        player.pitch = -0.36;
    }
    if test.reached(2, 1.3) {
        test.capture("sniper_down.png");
    }
    // Through the scope, at the far end.
    if test.reached(3, 1.7) {
        player.pitch = -0.085;
        mouse.press(MouseButton::Right);
    }
    if test.reached(4, 2.5) {
        test.capture("sniper_scope.png");
    }
    if test.reached(5, 2.8) {
        mouse.release(MouseButton::Right);
    }
    // The runners' side: from behind where they come in, then every so far
    // down the map, looking at the platform.
    const STOPS: [f32; 8] = [-0.02, 0.05, 0.2, 0.34, 0.5, 0.64, 0.8, 0.93];
    for (index, part) in STOPS.into_iter().enumerate() {
        let at = 3.0 + index as f32 * 0.9;
        if test.reached(6 + 2 * index as u32, at) {
            let side = [0.0, 2.5, -3.0, 4.0, -1.0, -5.5, 6.5, 1.5][index];
            let mut feet = middle + along * run * part + across * side;
            // Out of whatever stands there.
            for _ in 0..40 {
                if map.0.is_free(feet.with_y(start.pos.y + 0.3), PLAYER_HALF) {
                    break;
                }
                feet += across * 0.5;
            }
            player.teleport(feet.with_y(start.pos.y + 0.3));
            player.yaw = towards(along);
            player.pitch = 0.06;
            captured.frames = (0, 0.0);
        }
        if test.reached(7 + 2 * index as u32, at + 0.6) {
            // How fast it draws from here, the frame of the move left out.
            let (frames, seconds) = captured.frames;
            println!("[selftest] street {}: {:.0} frames a second", index + 1, frames.saturating_sub(1) as f32 / seconds.max(1e-3));
            test.capture(&format!("sniper_street_{}.png", index + 1));
        }
    }
    let mut step = 6 + 2 * STOPS.len() as u32;
    let mut at = 3.0 + STOPS.len() as f32 * 0.9;
    // A spot lamp, if the map has one, from a little way off: its light on
    // the ground, and in the mist if there is any.
    if let Some(lamp) = map.0.lamps.iter().find(|lamp| lamp.cone.is_some()) {
        if test.reached(step, at) {
            let mut feet = (lamp.pos - along * 11.0 - across * 2.0).with_y(start.pos.y + 0.3);
            for _ in 0..40 {
                if map.0.is_free(feet, PLAYER_HALF) {
                    break;
                }
                feet -= along * 0.5;
            }
            player.teleport(feet);
            let to = lamp.pos.with_y(lamp.pos.y * 0.45) - player.eye();
            player.yaw = towards(to);
            player.pitch = to.y.atan2(to.with_y(0.0).length());
        }
        if test.reached(step + 1, at + 0.6) {
            test.capture("sniper_lamp.png");
        }
        step += 2;
        at += 0.9;
    }
    // The whole map, from high behind the runners, with nothing over it.
    if test.reached(step, at) {
        let from = middle - along * 28.0 + Vec3::Y * 46.0 + across * 10.0;
        player.teleport(from);
        let to = middle + along * run * 0.42 - player.eye();
        player.yaw = towards(to);
        player.pitch = to.y.atan2(to.with_y(0.0).length());
        test.hide_hud = true;
    }
    if test.reached(step + 1, at + 0.5) {
        test.capture("sniper_overview.png");
    }
    // And from over the platform, back the way they come.
    if test.reached(step + 2, at + 0.6) {
        let from = post.pos + along * 10.0 + Vec3::Y * 22.0 - across * 6.0;
        player.teleport(from);
        let to = middle + along * run * 0.6 - player.eye();
        player.yaw = towards(to);
        player.pitch = to.y.atan2(to.with_y(0.0).length());
    }
    if test.reached(step + 3, at + 1.1) {
        test.capture("sniper_overview_back.png");
    }
    if test.reached(step + 4, at + 1.3) {
        test.hide_hud = false;
        connection.send(&ClientMsg::EndMatch);
    }
}

/// The screenshots of `selftest_play` taken when something first happens.
#[derive(Default)]
struct Captured {
    marker: bool,
    countdown: bool,
    ally: bool,
    hurt: bool,
    dead: bool,
    /// How long we had been dead when the death screen's picture was taken.
    dead_at: f32,
    /// Who the camera was on when the wheel turned while we were dead (none:
    /// our own body), once it has.
    watched: Option<Option<crate::protocol::PlayerId>>,
    scrolled: bool,
    /// How far through opening and shutting the loadout on the death screen.
    loadout: u8,
    switch: bool,
    reload: bool,
    drop: bool,
    /// The first body to fall, and how many pictures of it have been taken.
    body: Option<Entity>,
    body_shots: usize,
    body_at: Option<Vec3>,
    /// Frames drawn, and the seconds they took, since the last move.
    frames: (u32, f32),
    /// Frames into the look at every gun, and the gun to put back after it.
    gallery: u32,
    gallery_gun: Option<GunSlot>,
    /// Frames into the look at an enemy through a sight, and the gun and
    /// place to put back after it.
    sighted: u32,
    sighted_from: Option<(GunSlot, Vec3)>,
}

/// Frames each look at an enemy through a sight lasts...
const FRAMES_SIGHTED: u32 = 4;
/// ...with these guns and sights, and the pictures taken.
const SIGHTED_LOOKS: [(WeaponId, crate::weapons::SightId, &str); 2] =
    [(KESTREL, TWO_X, "enemy_sighted.png"), (LONGBOW, SCOPE, "enemy_scoped.png")];

/// Tallies the sound cues of a self-test run: (own, others') per kind.
#[derive(Resource, Default, Debug)]
struct CueCount {
    gunshots: (u32, u32),
    hits: (u32, u32),
    /// Bullets heard going past us or striking near us.
    near_misses: (u32, u32),
    kills: (u32, u32),
    footsteps: (u32, u32),
    landings: (u32, u32),
    reloads: (u32, u32),
    throws: (u32, u32),
    bounces: (u32, u32),
    explosions: (u32, u32),
    armor: (u32, u32),
    /// Countdown beeps, pings and a choke closing.
    signals: (u32, u32),
}

fn count_cues(mut cues: MessageReader<crate::audio::SoundCue>, mut count: ResMut<CueCount>) {
    use crate::audio::Sound;
    for cue in cues.read() {
        let slot = match cue.sound {
            Sound::Gunshot(_) => &mut count.gunshots,
            Sound::Hit | Sound::Headshot => &mut count.hits,
            Sound::Whiz(..) | Sound::Impact(_) => &mut count.near_misses,
            Sound::Kill => &mut count.kills,
            Sound::Footstep(_) => &mut count.footsteps,
            Sound::Land(_) => &mut count.landings,
            Sound::Draw
            | Sound::Rustle
            | Sound::MagOut(_)
            | Sound::MagIn(_)
            | Sound::BoltPull(_)
            | Sound::Bolt(_)
            | Sound::MagDrop(..)
            | Sound::ShellIn
            | Sound::Pump
            | Sound::BoltBack
            | Sound::BoltHome => {
                &mut count.reloads
            }
            Sound::Pin | Sound::Throw => &mut count.throws,
            Sound::Bounce(..) | Sound::Roll(..) => &mut count.bounces,
            Sound::Explosion | Sound::Flashbang | Sound::SmokePop => &mut count.explosions,
            Sound::Ringing => &mut count.explosions,
            Sound::ArmorBreak | Sound::ArmorBroken | Sound::ArmorPickup => &mut count.armor,
            Sound::Countdown | Sound::Go | Sound::Ping | Sound::Choke => &mut count.signals,
        };
        if cue.at.is_none() {
            slot.0 += 1;
        } else {
            slot.1 += 1;
        }
    }
}
