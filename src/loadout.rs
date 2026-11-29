//! The loadout card, shown in the lobby, the pause menu and on the death
//! screen, and the pictures of guns and grenades it and the HUD show.
//!
//! Each picture is drawn by a camera of its own that renders into an image
//! rather than the window, looking at a copy of the gun far below the map, on
//! a render layer of its own so nothing else shows in it:
//!
//! - `Thumbnails`: a side view of every gun with every sight it takes, and of
//!   every grenade. Each camera runs until its picture is taken, then it and
//!   the copy of the gun go; the image keeps the picture. Only a few are
//!   taken at a time (see `THUMBS_AT_ONCE`).
//! - The stage: a live 3D view at the top of the card, of what the pointer is
//!   on, or else of the slot last changed. Pointing at an arrow shows what it
//!   would give.

use std::collections::{HashMap, VecDeque};

use bevy::{
    app::{HierarchyPropagatePlugin, Propagate, PropagateSet},
    camera::{
        RenderTarget,
        primitives::Aabb,
        visibility::{RenderLayers, VisibilitySystems},
    },
    math::Affine3A,
    picking::hover::Hovered,
    prelude::*,
    render::render_resource::TextureFormat,
    render::view::screenshot::{Screenshot, ScreenshotCaptured},
    ui_widgets::{Activate, Button, observe},
};

use crate::{
    AppState,
    gun_model::{FittedModels, GunHolder},
    protocol::{GRENADE_KINDS, GrenadeKind, grenade},
    settings::{Action, Settings},
    ui::{self, DIM, KeyHint, TEXT, label, section, set_text},
    weapons::{
        Class, FAR, GUN_COUNT, IRON_SIGHTS, KNIFE, SightId, Weapon, WeaponId, sight, sight_on, sights_for, takes_sights, weapon,
    },
    world::GRENADE_MODELS,
};

/// Thumbnails are this many pixels, larger than they are shown so they stay
/// sharp on a big screen, where the interface is scaled up (see `ui::scale_ui`).
pub const THUMB_SIZE: UVec2 = UVec2::new(640, 240);
const STAGE_SIZE: UVec2 = UVec2::new(960, 360);
/// Width over height of both: the stage on the card keeps the same shape.
const ASPECT: f32 = 8.0 / 3.0;
/// The render layer of the stage. Thumbnails take the ones after it. (The
/// paint screen has one below it.)
const STAGE_LAYER: usize = 8;
/// Where the copies of the guns are, far below the map.
const PREVIEW_ORIGIN: Vec3 = Vec3::new(0.0, -500.0, 0.0);
/// Vertical field of view of the stage camera, in radians.
const STAGE_FOV: f32 = 0.45;
/// The thumbnails' cameras look from far off, so the guns look nearly flat.
const THUMB_FOV: f32 = 0.12;
/// How many thumbnails are taken at a time. Every camera that is drawing
/// takes tens of megabytes in Bevy, however small its picture, and slows
/// every frame: with all 85 at once the game took 6.5 GB as it started and
/// drew 4 frames a second, against 1.5 GB this way.
const THUMBS_AT_ONCE: usize = 4;

pub struct LoadoutPlugin;

impl Plugin for LoadoutPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins(HierarchyPropagatePlugin::<RenderLayers>::new(PostUpdate))
            // Models spawned this frame are on their layer before anything is drawn.
            .configure_sets(
                PostUpdate,
                PropagateSet::<RenderLayers>::default().before(VisibilitySystems::CheckVisibility),
            )
            .init_resource::<LoadoutFocus>()
            .init_resource::<LoadoutScreen>()
            .init_resource::<DeathLoadoutOpen>()
            .add_systems(Startup, setup)
            .add_systems(
                Update,
                (
                    close_on_state_change.run_if(state_changed::<AppState>),
                    escape_key.run_if(not(in_state(AppState::Playing))),
                    sync_screen,
                    fill_choices,
                    style_choices,
                    point_choices,
                    start_thumbnails,
                    frame_thumbnails,
                    update_cards,
                    update_choice_texts,
                    update_loadout_keys,
                    show_stage,
                    show_stats,
                )
                    .chain(),
            );
    }
}

/// Something to take a picture of: a gun with a sight, or a grenade.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Preview {
    Gun(WeaponId, SightId),
    Grenade(GrenadeKind),
}

impl Preview {
    /// A gun with the sight it really carries when `wanted` is asked for.
    pub fn gun(weapon_id: WeaponId, wanted: SightId) -> Preview {
        Preview::Gun(weapon_id, sight_on(weapon_id, wanted))
    }

    /// Every gun with each sight it takes, the knife, and every grenade.
    fn all() -> Vec<Preview> {
        let guns = (0..GUN_COUNT).chain([KNIFE]).flat_map(|gun| {
            std::iter::once(IRON_SIGHTS)
                .chain(sights_for(gun).iter().copied())
                .map(move |sight| Preview::Gun(gun, sight))
        });
        let grenades = (0..GRENADE_KINDS as GrenadeKind).map(Preview::Grenade);
        guns.chain(grenades).collect()
    }

    /// What the stage says under it.
    fn caption(self) -> String {
        match self {
            Preview::Gun(gun, sight_id) if takes_sights(gun) => {
                format!("{}  -  {}", weapon(gun).name, sight(sight_id).name)
            }
            Preview::Gun(KNIFE, _) => weapon(KNIFE).name.to_string(),
            Preview::Gun(gun, _) => format!("{}  -  no sight mount", weapon(gun).name),
            Preview::Grenade(kind) => format!("{} grenade", grenade(kind).name),
        }
    }
}

/// A side view of every `Preview::all`, the barrel pointing right, on a
/// see-through background.
#[derive(Resource)]
pub struct Thumbnails(HashMap<Preview, Handle<Image>>);

impl Thumbnails {
    /// The picture of a gun or grenade (empty until its model has loaded).
    pub fn get(&self, preview: Preview) -> Option<Handle<Image>> {
        self.0.get(&preview).cloned()
    }
}

/// The image the stage camera draws into.
#[derive(Resource)]
struct Stage(Handle<Image>);

/// What the stage shows when the pointer is on none of the card: the slot last
/// changed. A click leaves the pointer on the arrow, but until it moves off it
/// the stage shows what was picked, not what a second click would give.
#[derive(Resource)]
struct LoadoutFocus {
    slot: Slot,
    clicked: Option<Entity>,
    /// What the card of the loadout screen under the pointer would give.
    hover: Option<Preview>,
}

impl Default for LoadoutFocus {
    fn default() -> Self {
        LoadoutFocus {
            slot: Slot::Gun(0),
            clicked: None,
            hover: None,
        }
    }
}

/// The thumbnails not yet started on, each with its place in `Preview::all`,
/// the next one first.
#[derive(Resource)]
struct ThumbnailQueue {
    waiting: VecDeque<(usize, Preview)>,
    /// Whether the ones the player sees first have been put first.
    sorted: bool,
}

/// The camera of one thumbnail, until it is taken.
#[derive(Component)]
struct ThumbnailCamera {
    preview: Preview,
    subject: Entity,
    /// The visible bounds of the subject last frame, and how many frames in a
    /// row they have stayed the same.
    bounds: Option<(Vec3, Vec3)>,
    still_for: u32,
    /// Seconds until the picture is next read back to be checked.
    check_in: f32,
    /// A read back is on its way.
    checking: bool,
    /// What the last picture read back held, and how many in a row have held
    /// the same (with something in them).
    last_picture: Option<u64>,
    same_pictures: u32,
}

#[derive(Component)]
struct StageCamera;
/// What the stage camera looks at: turns slowly to show it is 3D.
#[derive(Component)]
struct StageSubject;
#[derive(Component)]
struct StageGun;
#[derive(Component)]
struct StageGrenade(GrenadeKind);

fn target_image(size: UVec2) -> Image {
    Image::new_target_texture(size.x, size.y, TextureFormat::Rgba8Unorm, Some(TextureFormat::Rgba8UnormSrgb))
}

/// The model of a kind of grenade.
fn grenade_scene(asset_server: &AssetServer, kind: GrenadeKind) -> Handle<WorldAsset> {
    asset_server.load(GltfAssetLabel::Scene(0).from_asset(GRENADE_MODELS[kind as usize]))
}

fn setup(mut commands: Commands, asset_server: Res<AssetServer>, mut images: ResMut<Assets<Image>>) {
    let previews = Preview::all();
    let layers = RenderLayers::from_layers(&(STAGE_LAYER..=STAGE_LAYER + previews.len()).collect::<Vec<_>>());
    // A key light from above in front, and a softer fill from behind, for
    // every picture and nothing else.
    commands.spawn((
        DirectionalLight {
            illuminance: 7000.0,
            shadow_maps_enabled: false,
            ..default()
        },
        Transform::from_xyz(1.0, 2.0, -0.8).looking_at(Vec3::ZERO, Vec3::Y),
        layers.clone(),
    ));
    commands.spawn((
        DirectionalLight {
            illuminance: 2500.0,
            shadow_maps_enabled: false,
            ..default()
        },
        Transform::from_xyz(-1.0, 0.3, 1.5).looking_at(Vec3::ZERO, Vec3::Y),
        layers,
    ));

    // The images now, for the interface to show; `start_thumbnails` sets
    // about drawing them.
    let thumbnails: HashMap<_, _> = previews.iter().map(|preview| (*preview, images.add(target_image(THUMB_SIZE)))).collect();
    commands.insert_resource(Thumbnails(thumbnails));
    commands.insert_resource(ThumbnailQueue {
        waiting: previews.into_iter().enumerate().collect(),
        sorted: false,
    });

    // The stage: one gun holder, and each grenade, shown one at a time.
    let layer = RenderLayers::layer(STAGE_LAYER);
    let stage = images.add(target_image(STAGE_SIZE));
    let subject = commands
        .spawn((
            StageSubject,
            Transform::from_translation(PREVIEW_ORIGIN),
            Visibility::default(),
            Propagate(layer.clone()),
            children![(
                StageGun,
                GunHolder {
                    weapon: 0,
                    sight: IRON_SIGHTS,
                    shadows: false,
                },
                Transform::default(),
                Visibility::default(),
            )],
        ))
        .id();
    for kind in 0..GRENADE_KINDS as GrenadeKind {
        commands.spawn((
            StageGrenade(kind),
            WorldAssetRoot(grenade_scene(&asset_server, kind)),
            Transform::default(),
            Visibility::Hidden,
            ChildOf(subject),
        ));
    }
    commands.spawn((
        StageCamera,
        Camera3d::default(),
        Camera {
            order: -1,
            is_active: false,
            clear_color: ClearColorConfig::Custom(Color::NONE),
            ..default()
        },
        RenderTarget::Image(stage.clone().into()),
        Projection::from(PerspectiveProjection {
            fov: STAGE_FOV,
            near: 0.01,
            aspect_ratio: ASPECT,
            ..default()
        }),
        Transform::from_translation(PREVIEW_ORIGIN + Vec3::X).looking_at(PREVIEW_ORIGIN, Vec3::Y),
        layer,
    ));
    commands.insert_resource(Stage(stage));
}

/// The bounds of the parts of `root` that are shown, in the space `to_space`
/// takes world points to. `None` while any part is still missing its bounds,
/// or nothing is shown yet.
fn visible_bounds(
    root: Entity,
    to_space: Affine3A,
    descendants: &Query<&Children>,
    meshes: &Query<(&GlobalTransform, Option<&Aabb>, &InheritedVisibility), With<Mesh3d>>,
) -> Option<(Vec3, Vec3)> {
    let (mut low, mut high) = (Vec3::MAX, Vec3::MIN);
    for entity in descendants.iter_descendants(root) {
        let Ok((global, bounds, visible)) = meshes.get(entity) else {
            continue;
        };
        let bounds = bounds?;
        if !visible.get() {
            continue;
        }
        let (min, max) = (Vec3::from(bounds.min()), Vec3::from(bounds.max()));
        for corner in 0..8 {
            let pick = |bit: u32, low: f32, high: f32| if corner & bit == 0 { low } else { high };
            let corner = Vec3::new(pick(1, min.x, max.x), pick(2, min.y, max.y), pick(4, min.z, max.z));
            let point = to_space.transform_point3(global.transform_point(corner));
            low = low.min(point);
            high = high.max(point);
        }
    }
    (low.x <= high.x).then_some((low, high))
}

/// Starts on the thumbnails still to take, `THUMBS_AT_ONCE` at a time: a copy
/// of the gun or grenade, and a camera looking at it. The ones the player
/// sees first come first, and one whose model has not loaded yet (or never
/// does) waits without holding up the rest.
fn start_thumbnails(
    mut commands: Commands,
    asset_server: Res<AssetServer>,
    settings: Res<Settings>,
    thumbnails: Res<Thumbnails>,
    fitted: Res<FittedModels>,
    mut queue: ResMut<ThumbnailQueue>,
    running: Query<(), With<ThumbnailCamera>>,
) {
    if queue.waiting.is_empty() {
        return;
    }
    if !queue.sorted {
        queue.sorted = true;
        // First what the player carries, on the HUD in every match; then
        // every gun as its card on the loadout screen and the kill feed
        // show it, and the grenades; then the other sights.
        let carried = [Slot::Gun(0), Slot::Gun(1), Slot::Grenade].map(|slot| slot.preview(&settings));
        queue.waiting.make_contiguous().sort_by_key(|(_, preview)| match *preview {
            preview if carried.contains(&preview) => 0,
            Preview::Gun(KNIFE, _) => 0,
            Preview::Grenade(_) => 1,
            Preview::Gun(gun, sight) if sight == IRON_SIGHTS || sight == sight_on(gun, settings.sight_for(gun)) => 1,
            Preview::Gun(..) => 2,
        });
    }
    for _ in running.iter().count()..THUMBS_AT_ONCE {
        let loaded = |(_, preview): &(usize, Preview)| match *preview {
            Preview::Gun(gun, _) => fitted.get(gun).is_some(),
            Preview::Grenade(kind) => asset_server.is_loaded_with_dependencies(&grenade_scene(&asset_server, kind)),
        };
        let Some((index, preview)) = queue.waiting.iter().position(loaded).and_then(|next| queue.waiting.remove(next)) else {
            return;
        };
        let Some(image) = thumbnails.get(preview) else {
            continue;
        };
        // Past the 64 a `layer` can make: there is one for every gun with each sight.
        let layer = RenderLayers::none().with(STAGE_LAYER + 1 + index);
        let at = PREVIEW_ORIGIN + Vec3::new(0.0, 0.0, 4.0 * (index + 1) as f32);
        let subject = commands
            .spawn((Transform::from_translation(at), Visibility::default(), Propagate(layer.clone())))
            .id();
        match preview {
            Preview::Gun(gun, sight) => {
                commands.entity(subject).insert(GunHolder {
                    weapon: gun,
                    sight,
                    shadows: false,
                });
            }
            Preview::Grenade(kind) => {
                commands.spawn((WorldAssetRoot(grenade_scene(&asset_server, kind)), ChildOf(subject)));
            }
        }
        commands.spawn((
            ThumbnailCamera {
                preview,
                subject,
                bounds: None,
                still_for: 0,
                check_in: 0.0,
                checking: false,
                last_picture: None,
                same_pictures: 0,
            },
            Camera3d::default(),
            Camera {
                order: -2 - index as isize,
                // Until there is something to take a picture of.
                is_active: false,
                clear_color: ClearColorConfig::Custom(Color::NONE),
                ..default()
            },
            RenderTarget::Image(image.into()),
            Projection::from(PerspectiveProjection {
                fov: THUMB_FOV,
                near: 0.05,
                aspect_ratio: ASPECT,
                ..default()
            }),
            Transform::from_translation(at + Vec3::X).looking_at(at, Vec3::Y),
            layer,
        ));
    }
}

/// Frames each thumbnail's subject once it has loaded, and keeps its camera
/// running until the picture is surely taken: a model is not drawn at all
/// until the GPU has its shaders ready, which can take a while after it has
/// loaded. So the picture is read back now and then, and once a few in a row
/// have something in them and are the same, the camera and its subject go.
/// The image keeps the picture.
fn frame_thumbnails(
    mut commands: Commands,
    time: Res<Time>,
    thumbnails: Res<Thumbnails>,
    fitted: Res<FittedModels>,
    mut cameras: Query<(Entity, &mut ThumbnailCamera, &mut Camera, &mut Transform)>,
    descendants: Query<&Children>,
    meshes: Query<(&GlobalTransform, Option<&Aabb>, &InheritedVisibility), With<Mesh3d>>,
    names: Query<(&Name, &InheritedVisibility)>,
) {
    for (entity, mut thumb, mut camera, mut transform) in &mut cameras {
        let ready = match thumb.preview {
            Preview::Gun(gun, sight_id) => {
                fitted.get(gun).is_some()
                    // A sight is in once its dot is there to be seen.
                    && (sight_id == IRON_SIGHTS
                        || descendants.iter_descendants(thumb.subject).any(|part| {
                            names.get(part).is_ok_and(|(name, shown)| name.as_str() == "AimPoint" && shown.get())
                        }))
            }
            Preview::Grenade(_) => true,
        };
        let bounds = visible_bounds(thumb.subject, Affine3A::IDENTITY, &descendants, &meshes).filter(|_| ready);
        let Some((low, high)) = bounds else {
            thumb.still_for = 0;
            continue;
        };
        if thumb.bounds != bounds {
            thumb.bounds = bounds;
            thumb.still_for = 0;
            thumb.last_picture = None;
            thumb.same_pictures = 0;
            camera.is_active = true;
            // From the side, from far off through a narrow lens so it is
            // nearly flat, filling the picture with a small margin.
            let center = (low + high) / 2.0;
            let size = high - low;
            let half = (THUMB_FOV / 2.0).tan();
            let distance = (size.z * 0.54 / (half * ASPECT)).max(size.y * 0.54 / half) + size.x / 2.0;
            *transform = Transform::from_translation(center + Vec3::X * distance).looking_at(center, Vec3::Y);
            continue;
        }
        thumb.still_for += 1;
        thumb.check_in -= time.delta_secs();
        if thumb.still_for < 3 || thumb.checking || thumb.check_in > 0.0 {
            continue;
        }
        let Some(image) = thumbnails.get(thumb.preview) else {
            continue;
        };
        thumb.checking = true;
        thumb.check_in = 0.3;
        commands.spawn(Screenshot::image(image)).observe(
            move |captured: On<ScreenshotCaptured>, mut commands: Commands, mut cameras: Query<&mut ThumbnailCamera>| {
                let Ok(mut thumb) = cameras.get_mut(entity) else {
                    return;
                };
                thumb.checking = false;
                let pixels = captured.image.data.as_deref().unwrap_or_default();
                let drawn = pixels.chunks_exact(4).any(|pixel| pixel[3] > 0);
                let picture = drawn.then(|| {
                    let mut hasher = std::hash::DefaultHasher::new();
                    std::hash::Hash::hash(pixels, &mut hasher);
                    std::hash::Hasher::finish(&hasher)
                });
                thumb.same_pictures = if picture.is_some() && picture == thumb.last_picture {
                    thumb.same_pictures + 1
                } else {
                    0
                };
                thumb.last_picture = picture;
                if thumb.same_pictures >= 2 {
                    debug!("thumbnail of {:?} taken", thumb.preview);
                    commands.entity(thumb.subject).despawn();
                    commands.entity(entity).despawn();
                }
            },
        );
    }
}

// ---------------------------------------------------------------- the card

/// One of the three things a loadout holds.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Slot {
    /// 0 = primary, 1 = secondary.
    Gun(usize),
    Grenade,
}

impl Slot {
    fn preview(self, settings: &Settings) -> Preview {
        match self {
            Slot::Gun(slot) => {
                let gun = settings.gun(slot);
                Preview::gun(gun, settings.sight_for(gun))
            }
            Slot::Grenade => Preview::Grenade(settings.grenade),
        }
    }

    fn action(self) -> Action {
        match self {
            Slot::Gun(0) => Action::Primary,
            Slot::Gun(_) => Action::Secondary,
            Slot::Grenade => Action::Grenade,
        }
    }

    fn caption(self) -> &'static str {
        match self {
            Slot::Gun(0) => "PRIMARY",
            Slot::Gun(_) => "SECONDARY",
            Slot::Grenade => "GRENADE",
        }
    }
}

/// The name of what is in a slot.
#[derive(Component)]
struct SlotName(Slot);
/// The picture of what is in a slot.
#[derive(Component)]
struct SlotImage(Slot);
/// The 3D view on the loadout screen.
#[derive(Component)]
struct StageView;
#[derive(Component)]
struct StageCaption;

fn stage_view() -> impl Bundle {
    (
        StageView,
        Node {
            width: percent(100),
            aspect_ratio: Some(ASPECT),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(6)),
            overflow: Overflow::clip(),
            ..default()
        },
        BackgroundColor(Color::srgba(1.0, 1.0, 1.0, 0.07)),
        BorderColor::all(ui::HUD_EDGE),
        Pickable::IGNORE,
        children![
            (
                ImageNode::default().with_color(Color::NONE),
                Node {
                    width: percent(100),
                    height: percent(100),
                    ..default()
                },
                Pickable::IGNORE,
            ),
            (
                StageCaption,
                label("", 13.0, TEXT),
                TextShadow {
                    offset: Vec2::splat(1.0),
                    color: Color::srgba(0.0, 0.0, 0.0, 0.8),
                },
                Node {
                    position_type: PositionType::Absolute,
                    left: px(9),
                    bottom: px(6),
                    ..default()
                },
                Pickable::IGNORE,
            ),
        ],
    )
}

/// ---------------------------------------------------------------- the stats

/// The gun on the stage's class, what it is good and bad at, and a bar for
/// each of `STATS`. Hidden for a grenade or the knife.
#[derive(Component)]
struct StatsPanel;
#[derive(Component)]
struct StatsClass;
#[derive(Component)]
struct StatsBlurb;
/// The filled part of a stat's bar, its value, and a tick on the bar where
/// the gun in the slot is, when the stage shows another.
#[derive(Component)]
struct StatFill(usize);
#[derive(Component)]
struct StatValue(usize);
#[derive(Component)]
struct StatMark(usize);

/// What the stats panel shows of a gun: a name, a bar (longer is better)
/// and its value in words.
struct Stat {
    name: &'static str,
    /// What the bars are drawn by, bigger better: each gun's bar is where it
    /// falls between the guns lowest and highest in it.
    measure: fn(&Weapon) -> f32,
    value: fn(&Weapon) -> String,
}

const STATS: [Stat; 9] = [
    Stat {
        name: "Damage",
        measure: |gun| (gun.per_shot() as f32).ln(),
        value: |gun| match gun.pellets {
            1 => format!("{}", gun.damage),
            pellets => format!("{pellets} × {}", gun.damage),
        },
    },
    Stat {
        name: "Kills in",
        // From the first shot to the last, plus a little, so that a gun
        // that kills in one is not off the end.
        measure: |gun| -(gun.time_to_kill() + 0.1).ln(),
        value: |gun| match gun.shots_to_kill(false) {
            1 => "1 hit".to_string(),
            hits => format!("{hits} hits, {:.2} s", gun.time_to_kill()),
        },
    },
    Stat {
        name: "Fire rate",
        measure: |gun| gun.rounds_per_minute().ln(),
        value: |gun| match &gun.burst {
            Some(burst) => format!("{}-round bursts", burst.rounds),
            None if gun.auto => format!("{:.0} rpm", gun.rounds_per_minute()),
            None => format!("{:.0} rpm, semi", gun.rounds_per_minute()),
        },
    },
    Stat {
        name: "Range",
        measure: |gun| gun.range.1,
        value: |gun| {
            if gun.range.1 >= FAR {
                format!("{:.0} m and on", gun.range.0)
            } else {
                format!("{:.0} to {:.0} m", gun.range.0, gun.range.1)
            }
        },
    },
    Stat {
        name: "Accuracy",
        // Aimed spread counts most; from the hip, a little.
        measure: |gun| -(gun.aim_spread + 0.15 * gun.hip_spread + 0.002).ln(),
        value: |gun| {
            if gun.aim_spread == 0.0 {
                "pinpoint aimed".to_string()
            } else {
                format!("{:.1} m wide at 50 m", 2.0 * 50.0 * gun.aim_spread)
            }
        },
    },
    Stat {
        name: "Control",
        measure: |gun| -(gun.kick_up + 0.5 * gun.kick_side).ln(),
        value: |gun| {
            match gun.kick_up {
                kick if kick < 0.015 => "light kick",
                kick if kick < 0.03 => "kicks",
                kick if kick < 0.08 => "kicks hard",
                _ => "kicks very hard",
            }
            .to_string()
        },
    },
    Stat {
        name: "Handling",
        measure: |gun| -(gun.aim_time() + gun.draw),
        value: |gun| format!("aims in {:.2} s", gun.aim_time()),
    },
    Stat {
        name: "Mobility",
        measure: |gun| gun.mobility,
        value: |gun| format!("{:.0}% speed", gun.mobility * 100.0),
    },
    Stat {
        name: "Magazine",
        // Rounds, less a little for the time it takes to fill. Endless is
        // past the end of the bar.
        measure: |gun| {
            if gun.endless() {
                return f32::INFINITY;
            }
            let fill = if gun.reload_per_round { gun.reload * gun.magazine as f32 } else { gun.reload };
            (gun.magazine as f32).ln() - 0.15 * fill
        },
        value: |gun| {
            if gun.endless() {
                "endless, no reload".to_string()
            } else if gun.reload_per_round {
                format!("{}, {:.1} s a shell", gun.magazine, gun.reload)
            } else {
                format!("{}, {:.1} s reload", gun.magazine, gun.reload)
            }
        },
    },
];

/// Where a gun falls in a stat between the guns lowest and highest in it,
/// from a sliver (lowest) to full (highest).
fn stat_bar(stat: &Stat, gun: WeaponId) -> f32 {
    let measure = |id: WeaponId| (stat.measure)(weapon(id));
    let (low, high) = (0..GUN_COUNT)
        .map(measure)
        .filter(|m| m.is_finite())
        .fold((f32::MAX, f32::MIN), |(low, high), m| (low.min(m), high.max(m)));
    let share = if high > low { (measure(gun) - low) / (high - low) } else { 1.0 };
    0.06 + 0.94 * share.clamp(0.0, 1.0)
}

fn stats_panel() -> impl Bundle {
    (
        StatsPanel,
        Node {
            flex_direction: FlexDirection::Column,
            row_gap: px(5),
            margin: UiRect::top(px(2)),
            ..default()
        },
        Pickable::IGNORE,
        Children::spawn((
            Spawn((StatsClass, ui::weighted("", 11.0, 700, ui::ACCENT), Pickable::IGNORE)),
            Spawn((
                StatsBlurb,
                label("", 13.0, DIM),
                Node {
                    margin: UiRect::bottom(px(4)),
                    ..default()
                },
                Pickable::IGNORE,
            )),
            SpawnIter((0..STATS.len()).map(stat_row)),
        )),
    )
}

fn stat_row(index: usize) -> impl Bundle {
    (
        Node {
            align_items: AlignItems::Center,
            column_gap: px(10),
            ..default()
        },
        Pickable::IGNORE,
        children![
            (
                label(STATS[index].name, 12.0, DIM),
                Node {
                    width: px(64),
                    flex_shrink: 0.0,
                    ..default()
                },
                Pickable::IGNORE,
            ),
            (
                Node {
                    flex_grow: 1.0,
                    height: px(6),
                    border_radius: BorderRadius::all(px(3)),
                    ..default()
                },
                BackgroundColor(ui::FIELD),
                Pickable::IGNORE,
                children![
                    (
                        StatFill(index),
                        Node {
                            width: percent(0),
                            height: percent(100),
                            border_radius: BorderRadius::all(px(3)),
                            ..default()
                        },
                        BackgroundColor(ui::ACCENT),
                        Pickable::IGNORE,
                    ),
                    (
                        StatMark(index),
                        Node {
                            position_type: PositionType::Absolute,
                            width: px(2),
                            top: px(-3),
                            bottom: px(-3),
                            ..default()
                        },
                        BackgroundColor(TEXT),
                        Visibility::Hidden,
                        Pickable::IGNORE,
                    ),
                ],
            ),
            (
                StatValue(index),
                label("", 12.0, TEXT),
                Node {
                    width: px(126),
                    flex_shrink: 0.0,
                    ..default()
                },
                Pickable::IGNORE,
            ),
        ],
    )
}

/// Fills in the stats of the gun on the stage, with a tick on each bar where
/// the gun in the slot is when that is another.
fn show_stats(
    settings: Res<Settings>,
    focus: Res<LoadoutFocus>,
    mut shown: Local<Option<(Preview, Option<WeaponId>)>>,
    mut panels: Query<&mut Node, With<StatsPanel>>,
    mut texts: ParamSet<(
        Query<&mut Text, With<StatsClass>>,
        Query<&mut Text, With<StatsBlurb>>,
        Query<(&StatValue, &mut Text)>,
    )>,
    mut fills: Query<(&StatFill, &mut Node), Without<StatsPanel>>,
    mut marks: Query<(&StatMark, &mut Node, &mut Visibility), (Without<StatsPanel>, Without<StatFill>)>,
    added: Query<(), Added<StatsPanel>>,
) {
    let preview = focus.hover.unwrap_or_else(|| focus.slot.preview(&settings));
    let in_slot = match focus.slot {
        Slot::Gun(slot) => Some(settings.gun(slot)),
        Slot::Grenade => None,
    };
    if *shown == Some((preview, in_slot)) && added.is_empty() {
        return;
    }
    *shown = Some((preview, in_slot));
    let gun = match preview {
        Preview::Gun(gun, _) if gun < GUN_COUNT => Some(gun),
        _ => None,
    };
    for mut node in &mut panels {
        node.display = if gun.is_some() { Display::Flex } else { Display::None };
    }
    let Some(gun) = gun else {
        return;
    };
    let stats = weapon(gun);
    for mut text in &mut texts.p0() {
        set_text(&mut text, stats.class.name().to_uppercase());
    }
    for mut text in &mut texts.p1() {
        set_text(&mut text, stats.blurb.to_string());
    }
    for (value, mut text) in &mut texts.p2() {
        set_text(&mut text, (STATS[value.0].value)(stats));
    }
    for (fill, mut node) in &mut fills {
        node.width = percent(stat_bar(&STATS[fill.0], gun) * 100.0);
    }
    let compare = in_slot.filter(|other| *other != gun);
    for (mark, mut node, mut visibility) in &mut marks {
        match compare {
            Some(other) => {
                node.left = percent(stat_bar(&STATS[mark.0], other) * 100.0);
                visibility.set_if_neq(Visibility::Inherited);
            }
            None => {
                visibility.set_if_neq(Visibility::Hidden);
            }
        }
    }
}

// A small box with the key an action is bound to.
fn key_chip(action: Action) -> impl Bundle {
    (
        Node {
            min_width: px(18),
            height: px(16),
            padding: UiRect::axes(px(4), px(0)),
            justify_content: JustifyContent::Center,
            align_items: AlignItems::Center,
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(4)),
            ..default()
        },
        BackgroundColor(ui::FIELD),
        BorderColor::all(ui::BUTTON_EDGE),
        Pickable::IGNORE,
        children![(label("", 11.0, TEXT), KeyHint(action), Pickable::IGNORE)],
    )
}

/// Keeps the names and pictures of what is in each slot in step with the loadout.
fn update_cards(
    settings: Res<Settings>,
    thumbnails: Res<Thumbnails>,
    mut texts: Query<(&SlotName, &mut Text)>,
    mut images: Query<(&SlotImage, &mut ImageNode)>,
    added: Query<(), Added<SlotName>>,
) {
    // The thumbnails fill in over the first frames, so those are checked always.
    for (slot, mut image) in &mut images {
        if let Some(handle) = thumbnails.get(slot.0.preview(&settings))
            && image.image != handle
        {
            image.image = handle;
            image.color = Color::WHITE;
        }
    }
    if !settings.is_changed() && added.is_empty() {
        return;
    }
    for (slot, mut text) in &mut texts {
        let name = match slot.0 {
            Slot::Gun(slot) => weapon(settings.gun(slot)).name,
            Slot::Grenade => grenade(settings.grenade).name,
        };
        set_text(&mut text, name.to_string());
    }
}

/// Shows on the stage the card the pointer is on, or else the slot last
/// changed; and runs its camera only while the loadout screen is up.
fn show_stage(
    time: Res<Time>,
    settings: Res<Settings>,
    stage: Res<Stage>,
    focus: Res<LoadoutFocus>,
    views: Query<(&ComputedNode, &InheritedVisibility, &Children), With<StageView>>,
    mut view_images: Query<&mut ImageNode>,
    mut captions: Query<&mut Text, With<StageCaption>>,
    camera: Single<(&mut Camera, &mut Transform), With<StageCamera>>,
    subject: Single<(Entity, &mut Transform), (With<StageSubject>, Without<StageCamera>)>,
    mut gun: Single<&mut GunHolder, With<StageGun>>,
    mut grenades: Query<(&StageGrenade, &mut Visibility)>,
    descendants: Query<&Children>,
    meshes: Query<(&GlobalTransform, Option<&Aabb>, &InheritedVisibility), With<Mesh3d>>,
    globals: Query<&GlobalTransform>,
) {
    let (mut camera, mut camera_at) = camera.into_inner();
    let on_screen = views.iter().any(|(node, visible, _)| visible.get() && node.size().x > 0.0);
    if camera.is_active != on_screen {
        camera.is_active = on_screen;
    }
    if !on_screen {
        return;
    }
    for (.., children) in &views {
        for child in children.iter() {
            if let Ok(mut image) = view_images.get_mut(child)
                && image.image != stage.0
            {
                image.image = stage.0.clone();
                image.color = Color::WHITE;
            }
        }
    }

    let preview = focus.hover.unwrap_or_else(|| focus.slot.preview(&settings));

    for mut caption in &mut captions {
        set_text(&mut caption, preview.caption());
    }
    let (gun_id, sight_id, kind) = match preview {
        Preview::Gun(gun_id, sight_id) => (Some(gun_id), sight_id, None),
        Preview::Grenade(kind) => (None, IRON_SIGHTS, Some(kind)),
    };
    // A weapon id no holder shows hides the gun.
    let shown_gun = gun_id.unwrap_or(WeaponId::MAX);
    if gun.weapon != shown_gun || gun.sight != sight_id {
        gun.weapon = shown_gun;
        gun.sight = sight_id;
    }
    for (grenade, mut visibility) in &mut grenades {
        visibility.set_if_neq(if Some(grenade.0) == kind {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
    }

    // It sways from side to side, and the camera keeps all of it in view:
    // measured unturned, so the view does not breathe in and out as it turns.
    let (subject, mut turn) = subject.into_inner();
    turn.rotation = Quat::from_rotation_y((time.elapsed_secs() * 0.7).sin() * 0.35);
    let Ok(subject_global) = globals.get(subject) else {
        return;
    };
    let Some((low, high)) = visible_bounds(subject, subject_global.affine().inverse(), &descendants, &meshes) else {
        return;
    };
    let center = turn.translation + (low + high) / 2.0;
    let size = (high - low).max(Vec3::splat(0.02));
    let half = (STAGE_FOV / 2.0).tan();
    let across = size.x.max(size.z);
    let distance = (across * 0.54 / (half * ASPECT)).max(size.y * 0.6 / half) + size.x / 2.0;
    let from = Vec3::new(1.0, 0.16, -0.22).normalize();
    *camera_at = Transform::from_translation(center + from * distance).looking_at(center, Vec3::Y);
}

// ---------------------------------------------------------------- the loadout screen

/// The loadout screen: the three slots across the top, every choice for the
/// slot picked as a card with its picture, and the stage beside them showing
/// what the pointer is on. It opens over whatever is on screen.
#[derive(Resource)]
pub struct LoadoutScreen {
    pub open: bool,
    /// The slot whose choices show.
    slot: Slot,
    /// The class whose guns show, picked by its tab while the slot held the
    /// gun with it. Otherwise (or once that gun is changed) it is the class
    /// of the gun in the slot.
    browsing: Option<(Class, WeaponId)>,
}

impl Default for LoadoutScreen {
    fn default() -> Self {
        LoadoutScreen {
            open: false,
            slot: Slot::Gun(0),
            browsing: None,
        }
    }
}

impl LoadoutScreen {
    /// The class whose guns show for a gun slot.
    fn class_shown(&self, settings: &Settings, slot: usize) -> Class {
        let gun = settings.gun(slot);
        match self.browsing {
            Some((class, with)) if with == gun => class,
            _ => weapon(gun).class,
        }
    }
}

/// Observer for any button that opens the loadout screen.
pub fn on_open_loadout(_: On<Activate>, mut screen: ResMut<LoadoutScreen>) {
    screen.open = true;
}

/// Something to click on the loadout screen.
#[derive(Component, Clone, Copy, PartialEq, Debug)]
pub enum Choice {
    /// Shows a slot's choices.
    Slot(Slot),
    /// Shows a class's guns for slot 0 or 1.
    Class(usize, Class),
    /// A gun for slot 0 or 1.
    Gun(usize, WeaponId),
    /// A sight for the gun in slot 0 or 1.
    Sight(usize, SightId),
    Grenade(GrenadeKind),
}

impl Choice {
    /// What its picture shows.
    fn preview(self, settings: &Settings) -> Preview {
        match self {
            Choice::Slot(slot) => slot.preview(settings),
            // The gun in the slot if it is one of the class's, or else the first.
            Choice::Class(slot, class) => {
                let gun = Some(settings.gun(slot)).filter(|gun| weapon(*gun).class == class).unwrap_or(class.first());
                Preview::gun(gun, settings.sight_for(gun))
            }
            Choice::Gun(_, gun) => Preview::gun(gun, settings.sight_for(gun)),
            Choice::Sight(slot, sight) => Preview::gun(settings.gun(slot), sight),
            Choice::Grenade(kind) => Preview::Grenade(kind),
        }
    }

    fn picked(self, settings: &Settings, screen: &LoadoutScreen) -> bool {
        match self {
            Choice::Slot(slot) => slot == screen.slot,
            Choice::Class(slot, class) => screen.class_shown(settings, slot) == class,
            Choice::Gun(slot, gun) => settings.gun(slot) == gun,
            Choice::Sight(slot, sight) => settings.sight_for(settings.gun(slot)) == sight,
            Choice::Grenade(kind) => settings.grenade == kind,
        }
    }

    /// A gun can't be in both slots.
    fn blocked(self, settings: &Settings) -> bool {
        matches!(self, Choice::Gun(slot, gun) if settings.gun(1 - slot) == gun)
    }

    /// How it looks when not picked.
    fn rest_kind(self) -> ui::ButtonKind {
        match self {
            Choice::Sight(..) | Choice::Class(..) => ui::ButtonKind::Normal,
            _ => ui::ButtonKind::Tile,
        }
    }
}

#[derive(Component)]
struct ScreenRoot;
/// Where the cards for the slot picked go; rebuilt when the slot, the class
/// browsed, or the gun in it (whose sights show) changes.
#[derive(Component, Default)]
struct ChoicesPanel {
    shown: Option<(Slot, Option<Class>, WeaponId)>,
    /// Smaller cards, for the death screen.
    compact: bool,
}
/// The picture on a card.
#[derive(Component)]
struct ChoiceImage(Choice);
/// The line under a slot's name: the sight on its gun.
#[derive(Component)]
struct SlotSight(Slot);
/// One line on the whole loadout, for the lobby's summary.
#[derive(Component)]
struct LoadoutLine;

fn close_on_state_change(mut screen: ResMut<LoadoutScreen>) {
    screen.open = false;
}

/// In a match, Escape closes it from `player::toggle_pause` instead.
fn escape_key(
    keys: Res<ButtonInput<KeyCode>>,
    settings_menu: Res<crate::settings::SettingsMenu>,
    mut screen: ResMut<LoadoutScreen>,
) {
    if screen.open && !settings_menu.open && keys.just_pressed(KeyCode::Escape) {
        screen.open = false;
    }
}

/// Puts the screen up when it is opened, and takes it down when it is closed.
fn sync_screen(
    mut commands: Commands,
    mut screen: ResMut<LoadoutScreen>,
    mut focus: ResMut<LoadoutFocus>,
    mut input_focus: ResMut<bevy::input_focus::InputFocus>,
    roots: Query<Entity, With<ScreenRoot>>,
) {
    match (screen.open, roots.iter().next()) {
        (true, None) => {
            // Otherwise a menu text field behind it keeps taking the typing.
            input_focus.clear();
            focus.slot = screen.slot;
            screen.browsing = None;
            commands.spawn(screen_bundle());
        }
        (false, Some(root)) => {
            commands.entity(root).despawn();
            focus.hover = None;
        }
        _ => {}
    }
}

fn close(_: On<Activate>, mut screen: ResMut<LoadoutScreen>) {
    screen.open = false;
}

fn screen_bundle() -> impl Bundle {
    (
        ScreenRoot,
        Node {
            position_type: PositionType::Absolute,
            width: percent(100),
            height: percent(100),
            justify_content: JustifyContent::Center,
            ..default()
        },
        // Over the lobby and the pause menu; under the settings panel.
        GlobalZIndex(15),
        BackgroundColor(ui::SCRIM.with_alpha(1.0)),
        children![(
            Node {
                width: percent(100),
                max_width: px(1240),
                height: percent(100),
                min_height: px(0),
                flex_direction: FlexDirection::Column,
                padding: UiRect::axes(px(48), px(36)),
                row_gap: px(20),
                ..default()
            },
            children![
                (
                    Node {
                        align_items: AlignItems::Center,
                        column_gap: px(20),
                        ..default()
                    },
                    children![
                        (ui::button("‹  Back"), observe(close)),
                        ui::heading("Loadout", 40.0, TEXT),
                        (
                            Node {
                                flex_grow: 1.0,
                                justify_content: JustifyContent::FlexEnd,
                                ..default()
                            },
                            children![label("In a match, changes apply the next time you spawn.", 14.0, DIM)],
                        ),
                        // Up here, to leave the panels below the height of the screen.
                        (ui::primary_button("Done"), observe(close)),
                    ],
                ),
                (
                    Node {
                        column_gap: px(16),
                        ..default()
                    },
                    children![
                        slot_card(Slot::Gun(0), false),
                        slot_card(Slot::Gun(1), false),
                        slot_card(Slot::Grenade, false),
                    ],
                ),
                (
                    Node {
                        flex_grow: 1.0,
                        column_gap: px(20),
                        min_height: px(0),
                        ..default()
                    },
                    children![
                        (
                            ChoicesPanel::default(),
                            Node {
                                flex_grow: 1.0,
                                flex_basis: px(0),
                                min_width: px(0),
                                flex_direction: FlexDirection::Column,
                                row_gap: px(12),
                                padding: UiRect::axes(px(22), px(20)),
                                border: UiRect::all(px(1)),
                                border_radius: BorderRadius::all(px(20)),
                                ..default()
                            },
                            BackgroundColor(ui::PANEL),
                            BorderColor::all(ui::PANEL_EDGE),
                            ui::soft_shadow(),
                        ),
                        (
                            Node {
                                width: px(380),
                                flex_shrink: 0.0,
                                flex_direction: FlexDirection::Column,
                                row_gap: px(10),
                                padding: UiRect::all(px(16)),
                                border: UiRect::all(px(1)),
                                border_radius: BorderRadius::all(px(20)),
                                ..default()
                            },
                            BackgroundColor(ui::PANEL),
                            BorderColor::all(ui::PANEL_EDGE),
                            ui::soft_shadow(),
                            children![section("Preview"), stage_view(), stats_panel()],
                        ),
                    ],
                ),
            ],
        )],
    )
}

/// A slot across the top: its key and caption, what is in it, and its picture.
fn slot_card(slot: Slot, compact: bool) -> impl Bundle {
    let choice = Choice::Slot(slot);
    (
        choice,
        Button,
        choice.rest_kind(),
        Hovered::default(),
        Node {
            flex_grow: 1.0,
            flex_basis: px(0),
            min_width: px(0),
            height: px(if compact { 80 } else { 108 }),
            align_items: AlignItems::Center,
            column_gap: px(12),
            padding: UiRect::axes(px(18), px(0)),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(18)),
            ..default()
        },
        BackgroundColor(Color::NONE),
        BorderColor::all(choice.rest_kind().edge()),
        observe(on_choice),
        children![
            (
                Node {
                    width: px(if compact { 96 } else { 120 }),
                    flex_shrink: 0.0,
                    flex_direction: FlexDirection::Column,
                    row_gap: px(5),
                    ..default()
                },
                Pickable::IGNORE,
                children![
                    (
                        Node {
                            align_items: AlignItems::Center,
                            column_gap: px(8),
                            ..default()
                        },
                        Pickable::IGNORE,
                        children![key_chip(slot.action()), (ui::weighted(slot.caption(), 11.0, 700, DIM), Pickable::IGNORE)],
                    ),
                    (SlotName(slot), ui::weighted("", 18.0, 700, TEXT), Pickable::IGNORE),
                    (SlotSight(slot), label("", 13.0, DIM), Pickable::IGNORE),
                ],
            ),
            (
                SlotImage(slot),
                ImageNode::default().with_color(Color::NONE),
                Node {
                    flex_grow: 1.0,
                    flex_basis: px(0),
                    min_width: px(0),
                    max_width: px(200),
                    aspect_ratio: Some(ASPECT),
                    ..default()
                },
                Pickable::IGNORE,
            ),
        ],
    )
}

/// A card with a gun's or grenade's picture and name.
fn picture_card(choice: Choice, name: &str, note: &str, blocked: bool, compact: bool) -> impl Bundle + use<> {
    (
        choice,
        Button,
        choice.rest_kind(),
        Hovered::default(),
        Node {
            flex_grow: 1.0,
            flex_basis: px(0),
            min_width: px(0),
            height: px(if compact { 100 } else { 128 }),
            flex_direction: FlexDirection::Column,
            padding: UiRect::new(px(12), px(12), px(10), px(12)),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(16)),
            ..default()
        },
        BackgroundColor(Color::NONE),
        BorderColor::all(choice.rest_kind().edge()),
        // A gun that is in the other slot can't be picked.
        if blocked { Pickable::IGNORE } else { Pickable::default() },
        observe(on_choice),
        children![
            (
                Node {
                    flex_grow: 1.0,
                    justify_content: JustifyContent::Center,
                    align_items: AlignItems::Center,
                    min_height: px(0),
                    ..default()
                },
                Pickable::IGNORE,
                children![(
                    ChoiceImage(choice),
                    ImageNode::default().with_color(Color::NONE),
                    Node {
                        width: percent(100),
                        max_width: px(180),
                        aspect_ratio: Some(ASPECT),
                        ..default()
                    },
                    Pickable::IGNORE,
                )],
            ),
            (ui::weighted(name.to_string(), 15.0, 700, if blocked { ui::FAINT } else { TEXT }), Pickable::IGNORE),
            // In the top corner, so a row of narrow cards leaves the name room.
            (
                label(note.to_string(), 12.0, DIM),
                Node {
                    position_type: PositionType::Absolute,
                    top: px(10),
                    right: px(12),
                    ..default()
                },
                Pickable::IGNORE,
            ),
        ],
    )
}

fn on_choice(
    activate: On<Activate>,
    choices: Query<&Choice>,
    mut settings: ResMut<Settings>,
    mut screen: ResMut<LoadoutScreen>,
    mut focus: ResMut<LoadoutFocus>,
) {
    let Ok(&choice) = choices.get(activate.entity) else {
        return;
    };
    let slot = match choice {
        Choice::Slot(slot) => {
            screen.slot = slot;
            screen.browsing = None;
            focus.slot = slot;
            return;
        }
        Choice::Class(slot, class) => {
            screen.browsing = Some((class, settings.gun(slot)));
            return;
        }
        Choice::Gun(slot, gun) => {
            settings.set_gun(slot, gun);
            Slot::Gun(slot)
        }
        Choice::Sight(slot, sight) => {
            settings.set_sight(slot, sight);
            Slot::Gun(slot)
        }
        Choice::Grenade(kind) => {
            settings.set_grenade(kind);
            Slot::Grenade
        }
    };
    settings.save();
    focus.slot = slot;
    focus.clicked = Some(activate.entity);
}

/// Fills the panel with the cards for the slot picked: the guns and the
/// sights the one in it takes, or the grenades.
fn fill_choices(
    mut commands: Commands,
    screen: Res<LoadoutScreen>,
    settings: Res<Settings>,
    mut panels: Query<(Entity, &mut ChoicesPanel)>,
) {
    let (gun, class) = match screen.slot {
        Slot::Gun(slot) => (settings.gun(slot), Some(screen.class_shown(&settings, slot))),
        Slot::Grenade => (WeaponId::MAX, None),
    };
    for (entity, mut panel) in &mut panels {
        let compact = panel.compact;
        if panel.shown == Some((screen.slot, class, gun)) {
            continue;
        }
        panel.shown = Some((screen.slot, class, gun));
        commands.entity(entity).despawn_children().with_children(|panel| {
            let row = || Node {
                column_gap: px(10),
                ..default()
            };
            match screen.slot {
                Slot::Gun(slot) => {
                    if !compact {
                        panel.spawn(section(&format!("Gun in slot {}", slot + 1)));
                    }
                    // A tab for each class, then the cards for the guns of the one picked.
                    panel
                        .spawn(Node {
                            column_gap: px(6),
                            row_gap: px(6),
                            flex_wrap: FlexWrap::Wrap,
                            ..default()
                        })
                        .with_children(|tabs| {
                            for class in Class::GUNS {
                                let choice = Choice::Class(slot, class);
                                tabs.spawn((choice, ui::small_button(class.tab()), observe(on_choice)));
                            }
                        });
                    let class = class.unwrap_or(Class::Rifle);
                    panel.spawn(row()).with_children(|cards| {
                        for choice in class.guns().map(|gun| Choice::Gun(slot, gun)) {
                            let blocked = choice.blocked(&settings);
                            let Choice::Gun(_, id) = choice else { continue };
                            let note = if blocked { format!("In slot {}", 2 - slot) } else { String::new() };
                            cards.spawn(picture_card(choice, weapon(id).name, &note, blocked, compact));
                        }
                    });
                    // Nothing to choose for something without sights (the throwing knife).
                    if !takes_sights(gun) {
                        return;
                    }
                    if !compact {
                        panel.spawn((
                            Node {
                                margin: UiRect::top(px(8)),
                                ..default()
                            },
                            children![section(&format!("Sight on the {}", weapon(gun).name))],
                        ));
                    }
                    panel.spawn(row()).with_children(|chips| {
                        let sights = std::iter::once(IRON_SIGHTS).chain(sights_for(gun).iter().copied());
                        for id in sights {
                            let choice = Choice::Sight(slot, id);
                            chips.spawn((choice, ui::button(sight(id).name), observe(on_choice)));
                        }
                    });
                    let missing = sights_not_for(gun);
                    if !missing.is_empty() && !compact {
                        panel.spawn(label(missing, 13.0, ui::FAINT));
                    }
                }
                Slot::Grenade => {
                    if !compact {
                        panel.spawn(section("Grenade"));
                    }
                    panel.spawn(row()).with_children(|cards| {
                        for kind in 0..GRENADE_KINDS as GrenadeKind {
                            cards.spawn(picture_card(Choice::Grenade(kind), grenade(kind).name, "", false, compact));
                        }
                    });
                }
            }
        });
    }
}

/// The sights a gun doesn't take, said so that nobody looks for them.
fn sights_not_for(gun: WeaponId) -> String {
    let missing: Vec<&str> = crate::weapons::SIGHTS
        .iter()
        .enumerate()
        .filter(|(id, _)| *id as SightId != IRON_SIGHTS && !sights_for(gun).contains(&(*id as SightId)))
        .map(|(_, s)| s.name)
        .collect();
    match missing.as_slice() {
        [] => String::new(),
        [one] => format!("The {one} doesn't fit the {}.", weapon(gun).name),
        [rest @ .., last] => format!("The {} and {last} don't fit the {}.", rest.join(", "), weapon(gun).name),
    }
}

/// Marks what is picked, and fills in the cards' pictures.
fn style_choices(
    settings: Res<Settings>,
    screen: Res<LoadoutScreen>,
    thumbnails: Res<Thumbnails>,
    mut choices: Query<(&Choice, &mut ui::ButtonKind, &mut BorderColor)>,
    mut images: Query<(&ChoiceImage, &mut ImageNode)>,
) {
    for (choice, mut kind, mut border) in &mut choices {
        let wanted = if choice.picked(&settings, &screen) { ui::ButtonKind::Picked } else { choice.rest_kind() };
        if *kind != wanted {
            *kind = wanted;
            *border = BorderColor::all(wanted.edge());
        }
    }
    for (image, mut node) in &mut images {
        let alpha = if image.0.blocked(&settings) { 0.3 } else { 1.0 };
        if let Some(handle) = thumbnails.get(image.0.preview(&settings))
            && (node.image != handle || node.color.alpha() != alpha)
        {
            node.image = handle;
            node.color = Color::WHITE.with_alpha(alpha);
        }
    }
}

/// The stage shows the card the pointer is on.
fn point_choices(settings: Res<Settings>, mut focus: ResMut<LoadoutFocus>, choices: Query<(Entity, &Choice, &Hovered)>) {
    // Once the pointer has left the card just clicked, it previews again.
    if let Some(clicked) = focus.clicked
        && choices.get(clicked).is_ok_and(|(_, _, hovered)| !hovered.get())
    {
        focus.clicked = None;
    }
    let hover = choices
        .iter()
        .find(|(entity, choice, hovered)| hovered.get() && focus.clicked != Some(*entity) && !choice.blocked(&settings))
        .map(|(_, choice, _)| choice.preview(&settings));
    if focus.hover != hover {
        focus.hover = hover;
    }
}

/// The sight line under each slot's name, and the lobby's one-line summary.
fn update_choice_texts(
    settings: Res<Settings>,
    mut sights: Query<(&SlotSight, &mut Text), Without<LoadoutLine>>,
    mut lines: Query<&mut Text, With<LoadoutLine>>,
    added: Query<(), Or<(Added<SlotSight>, Added<LoadoutLine>)>>,
) {
    if !settings.is_changed() && added.is_empty() {
        return;
    }
    let sight_of = |slot: usize| {
        let gun = settings.gun(slot);
        takes_sights(gun).then(|| sight(settings.sight_for(gun)).name)
    };
    for (slot, mut text) in &mut sights {
        let line = match slot.0 {
            Slot::Gun(slot) => sight_of(slot).unwrap_or("No sight mount").to_string(),
            Slot::Grenade => String::new(),
        };
        set_text(&mut text, line);
    }
    let gun_line = |slot: usize| {
        let name = weapon(settings.gun(slot)).name;
        match sight_of(slot) {
            Some(on) if settings.sight_for(settings.gun(slot)) != IRON_SIGHTS => format!("{name} + {on}"),
            _ => name.to_string(),
        }
    };
    let line = format!("{}  ·  {}  ·  {}", gun_line(0), gun_line(1), grenade(settings.grenade).name);
    for mut text in &mut lines {
        set_text(&mut text, line.clone());
    }
}

/// For the lobby's bottom bar: what you spawn with, in a line, on a button
/// that opens the loadout screen.
pub fn loadout_summary() -> impl Bundle {
    (summary_button("YOU SPAWN WITH", "Change"), observe(on_open_loadout))
}

/// What you spawn with, in a line under `title` and `action`, on a button
/// that does what it is given to.
pub fn summary_button(title: &'static str, action: &'static str) -> impl Bundle {
    let kind = ui::ButtonKind::Tile;
    (
        Button,
        kind,
        Hovered::default(),
        Node {
            flex_direction: FlexDirection::Column,
            row_gap: px(3),
            // Gives way before the other buttons on the bar do.
            min_width: px(0),
            flex_shrink: 1.0,
            overflow: Overflow::clip(),
            padding: UiRect::axes(px(16), px(8)),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(12)),
            ..default()
        },
        BackgroundColor(Color::NONE),
        BorderColor::all(kind.edge()),
        children![
            (
                Node {
                    column_gap: px(10),
                    ..default()
                },
                Pickable::IGNORE,
                children![
                    (ui::weighted(title, 10.0, 700, DIM), Pickable::IGNORE),
                    (ui::weighted(action, 10.0, 800, ui::ACCENT), Pickable::IGNORE),
                ],
            ),
            (LoadoutLine, ui::weighted("", 15.0, 600, ui::TEXT), TextLayout::no_wrap(), Pickable::IGNORE),
        ],
    )
}

/// The death screen's loadout panel is open over it (L, or a click on the
/// summary; L, Escape or "Close" shuts it).
#[derive(Resource, Default)]
pub struct DeathLoadoutOpen(pub bool);

/// The loadout on the death screen: the same slots and cards as the loadout
/// screen, smaller, for the next life.
#[derive(Component)]
pub struct DeathLoadout;

/// "1 / 2 / G also step through them", with the keys bound.
#[derive(Component)]
struct LoadoutKeys;

pub fn death_loadout() -> impl Bundle {
    (
        DeathLoadout,
        Node {
            width: px(760),
            flex_direction: FlexDirection::Column,
            row_gap: px(12),
            padding: UiRect::axes(px(20), px(18)),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(20)),
            ..default()
        },
        BackgroundColor(ui::PANEL),
        BorderColor::all(ui::PANEL_EDGE),
        ui::soft_shadow(),
        children![
            (
                Node {
                    justify_content: JustifyContent::SpaceBetween,
                    align_items: AlignItems::Baseline,
                    ..default()
                },
                children![section("Next life"), (LoadoutKeys, label("", 13.0, ui::FAINT))],
            ),
            (
                Node {
                    column_gap: px(12),
                    ..default()
                },
                children![
                    slot_card(Slot::Gun(0), true),
                    slot_card(Slot::Gun(1), true),
                    slot_card(Slot::Grenade, true),
                ],
            ),
            (
                ChoicesPanel {
                    shown: None,
                    compact: true,
                },
                Node {
                    flex_direction: FlexDirection::Column,
                    row_gap: px(10),
                    ..default()
                },
            ),
        ],
    )
}

fn update_loadout_keys(settings: Res<Settings>, mut keys: Query<&mut Text, With<LoadoutKeys>>) {
    for mut text in &mut keys {
        let line = format!(
            "{} / {} / {} also step through them",
            settings.key_name(Action::Primary),
            settings.key_name(Action::Secondary),
            settings.key_name(Action::Grenade),
        );
        set_text(&mut text, line);
    }
}
