//! Other players: spawned from server snapshots and smoothly interpolated.

use std::collections::{HashMap, VecDeque};

use bevy::{light::NotShadowCaster, prelude::*, window::PrimaryWindow};

use crate::{
    AppState,
    map::{CROUCH_HALF, PLAYER_HALF, STAND_EYE},
    net::{NetMsg, Session, SnapshotMsg},
    paint::{BODY_HEIGHT, BODY_RADIUS, BODY_Y, HEAD_RADIUS, HEAD_Y, NECK, PlayerModel, Skins},
    player::{GRAVITY, LocalPlayer, PlayerSystems, magazine_out},
    gun_model::{FittedModels, GunHolder, GunModelSystems, GunPart, PartKind},
    protocol::*,
    ui::{BLUE, RED},
    weapons::{SightId, WeaponId, weapon},
    world::{GameMap, MainCamera, SharedAssets},
};

/// Remote players are drawn this far in the past, so there are always two
/// snapshots to blend between (snapshots arrive every ~33 ms).
const INTERP_DELAY: f64 = 0.075;

/// How far the outline around a teammate stands out from them.
const OUTLINE: f32 = 0.035;
/// How see-through the outline round an enemy is, fully aimed through a sight.
const ENEMY_OUTLINE_ALPHA: f32 = 0.35;
/// A teammate's name floats this far above the middle of their box.
const TAG_HEIGHT: f32 = 1.3;

/// On a course others start to fade once they are this close to our eyes
/// (metres, to the nearest point of them)...
const FADE_FROM: f32 = 4.0;
/// ...and are this see-through by the time they are this close.
const FADE_TO: f32 = 1.0;
const FADE_MIN: f32 = 0.15;

pub struct RemotePlugin;

impl Plugin for RemotePlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<RemoteIndex>()
            .init_resource::<Spectate>()
            .add_systems(OnExit(AppState::Playing), clear_index)
            .add_systems(
                Update,
                (apply_snapshots, reset_on_spawn, interpolate)
                    .chain()
                    .in_set(RemoteSystems)
                    .run_if(in_state(AppState::Playing)),
            )
            .add_systems(
                Update,
                (
                    size_gun_boxes.after(GunModelSystems::Show),
                    show_guns.after(RemoteSystems),
                    settle_corpses,
                    spawn_own_corpse.after(PlayerSystems::Simulate).before(spectate),
                    spectate
                        .after(RemoteSystems)
                        .after(PlayerSystems::Simulate)
                        .before(PlayerSystems::Camera),
                    (show_outlines, draw_ally_tags)
                        .chain()
                        .after(RemoteSystems)
                        .after(PlayerSystems::Camera),
                    fade_close.after(RemoteSystems).after(PlayerSystems::Camera),
                )
                    .run_if(in_state(AppState::Playing)),
            );
    }
}

#[derive(SystemSet, Debug, Clone, PartialEq, Eq, Hash)]
pub struct RemoteSystems;

#[derive(Component)]
pub struct RemotePlayer {
    pub id: PlayerId,
    pub alive: bool,
    /// Their collision box is the short one (crouching or sliding).
    pub crouching: bool,
    reloading: bool,
    /// The weapon in their hands, and the sight on it.
    weapon: WeaponId,
    sight: SightId,
    yaw: f32,
    pitch: f32,
    /// Aiming down sights, and 0 -> 1 eased towards it.
    aiming: bool,
    aim: f32,
    /// Zoomed in closer through a scope, and 0 -> 1 eased towards it.
    scope_close: bool,
    scope_close_by: f32,
    /// Nothing in hand this life: no gun is shown.
    unarmed: bool,
    health: i32,
    armor: i32,
    /// 0 = standing, 1 = crouched; eased so the model does not snap.
    crouch_pose: f32,
    /// 0 = gun up, 1 = gun lowered for a reload.
    reload_pose: f32,
    /// Seconds since they started reloading (0 when they are not).
    reload_for: f32,
    samples: VecDeque<Sample>,
}

struct Sample {
    time: f64,
    pos: Vec3,
    yaw: f32,
    pitch: f32,
}

impl RemotePlayer {
    /// The way they look, as we draw them: (yaw, pitch).
    pub fn aim(&self) -> (f32, f32) {
        (self.yaw, self.pitch)
    }
}

/// The part of a remote player that tilts up and down with their aim: head and gun.
#[derive(Component)]
struct HeadPivot;

#[derive(Component)]
struct Body;

/// Holds the gun of the player it names: its model, or `GunBox` for weapons
/// without one.
#[derive(Component)]
pub struct Gun(pub PlayerId);

#[derive(Component)]
struct GunBox;

/// Whoever has nothing in hand this life (a racer, a runner) is seen
/// carrying nothing.
fn show_guns(remotes: Query<&RemotePlayer>, mut guns: Query<(&Gun, &mut Visibility)>) {
    for (gun, mut visibility) in &mut guns {
        let unarmed = remotes.iter().any(|remote| remote.id == gun.0 && remote.unarmed);
        visibility.set_if_neq(if unarmed { Visibility::Hidden } else { Visibility::Inherited });
    }
}

/// The rim drawn around another player (see `SharedAssets::ally_outline`),
/// one on the body and one on the head: in our team's colour on a teammate,
/// faint red on an enemy while we aim through a sight (`show_outlines`).
#[derive(Component)]
struct Outline(PlayerId);

/// A teammate's name over their head, seen through walls.
#[derive(Component)]
struct AllyTag(PlayerId);

#[derive(Resource, Default)]
struct RemoteIndex(HashMap<PlayerId, Entity>);

fn clear_index(mut index: ResMut<RemoteIndex>) {
    index.0.clear();
}

fn apply_snapshots(
    mut commands: Commands,
    mut snapshots: MessageReader<SnapshotMsg>,
    time: Res<Time<Real>>,
    session: Res<Session>,
    assets: Res<SharedAssets>,
    model: Res<PlayerModel>,
    mut skins: ResMut<Skins>,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut index: ResMut<RemoteIndex>,
    mut local: ResMut<LocalPlayer>,
    mut remotes: Query<(&mut RemotePlayer, &mut Visibility, &Transform)>,
) {
    let Some(SnapshotMsg(snapshot)) = snapshots.read().last() else {
        return;
    };
    let now = time.elapsed_secs_f64();

    for snap in &snapshot.players {
        if snap.id == session.my_id {
            // The server owns our health and armor.
            if local.alive && local.health != snap.health {
                local.health = snap.health;
            }
            if local.alive && local.armor != snap.armor {
                local.armor = snap.armor;
            }
            continue;
        }
        let sample = Sample {
            time: now,
            pos: Vec3::from(snap.pos),
            yaw: snap.yaw,
            pitch: snap.pitch,
        };
        if let Some((mut remote, mut visibility, transform)) = index
            .0
            .get(&snap.id)
            .and_then(|entity| remotes.get_mut(*entity).ok())
        {
            // They just died: their body stays behind where they fell, apart
            // from them, so it stays put when they respawn.
            if remote.alive && !snap.alive
                // Unless they are only out of play: nobody fell.
                && snap.flags & FLAG_AWAY == 0
                && let Some(info) = session.roster.iter().find(|p| p.id == snap.id)
            {
                let material = skins.material(snap.id, info.color, &model, &mut images, &mut materials);
                spawn_corpse(&mut commands, &model, &assets, material, transform, remote.crouching);
            }
            if !snap.alive {
                remote.samples.clear();
            } else {
                remote.samples.push_back(sample);
                if remote.samples.len() > 16 {
                    remote.samples.pop_front();
                }
            }
            remote.alive = snap.alive;
            remote.crouching = snap.flags & FLAG_CROUCH != 0;
            remote.reloading = snap.flags & FLAG_RELOAD != 0;
            remote.aiming = snap.flags & FLAG_AIM != 0;
            remote.scope_close = snap.flags & FLAG_SCOPE_CLOSE != 0;
            remote.health = snap.health;
            remote.armor = snap.armor;
            remote.weapon = snap.weapon;
            remote.sight = snap.sight;
            remote.unarmed = snap.flags & FLAG_UNARMED != 0;
            let wanted = if snap.alive {
                Visibility::Inherited
            } else {
                Visibility::Hidden
            };
            if *visibility != wanted {
                *visibility = wanted;
            }
        } else if !index.0.contains_key(&snap.id)
            && let Some(info) = session.roster.iter().find(|p| p.id == snap.id)
        {
            // Their paint job (or a plain coat until it arrives).
            let material = skins.material(snap.id, info.color, &model, &mut images, &mut materials);
            // The outline sits OUTLINE outside the surface all round.
            let body_outline = Vec3::new(
                (BODY_RADIUS + OUTLINE) / BODY_RADIUS,
                (BODY_HEIGHT / 2.0 + OUTLINE) / (BODY_HEIGHT / 2.0),
                (BODY_RADIUS + OUTLINE) / BODY_RADIUS,
            );
            let outline = |mesh: &Handle<Mesh>, scale: Vec3| {
                (
                    Outline(snap.id),
                    Mesh3d(mesh.clone()),
                    MeshMaterial3d(assets.ally_outline.clone()),
                    Transform::from_scale(scale),
                    NotShadowCaster,
                    Visibility::Hidden,
                )
            };
            let entity = commands
                .spawn((
                    RemotePlayer {
                        id: snap.id,
                        alive: snap.alive,
                        crouching: snap.flags & FLAG_CROUCH != 0,
                        reloading: snap.flags & FLAG_RELOAD != 0,
                        weapon: snap.weapon,
                        sight: snap.sight,
                        yaw: snap.yaw,
                        pitch: snap.pitch,
                        aiming: snap.flags & FLAG_AIM != 0,
                        unarmed: snap.flags & FLAG_UNARMED != 0,
                        aim: 0.0,
                        scope_close: snap.flags & FLAG_SCOPE_CLOSE != 0,
                        scope_close_by: 0.0,
                        health: snap.health,
                        armor: snap.armor,
                        crouch_pose: 0.0,
                        reload_pose: 0.0,
                        reload_for: 0.0,
                        samples: VecDeque::from([sample]),
                    },
                    Transform::from_translation(Vec3::from(snap.pos)),
                    if snap.alive {
                        Visibility::Inherited
                    } else {
                        Visibility::Hidden
                    },
                    DespawnOnExit(AppState::Playing),
                    children![
                        (
                            Body,
                            Mesh3d(model.body.clone()),
                            MeshMaterial3d(material.clone()),
                            Transform::from_xyz(0.0, BODY_Y, 0.0),
                            children![outline(&model.body, body_outline)],
                        ),
                        (
                            HeadPivot,
                            Transform::from_xyz(0.0, HEAD_Y, 0.0),
                            Visibility::default(),
                            children![
                                (
                                    Mesh3d(model.head.clone()),
                                    MeshMaterial3d(material),
                                    children![outline(
                                        &model.head,
                                        Vec3::splat((HEAD_RADIUS + OUTLINE) / HEAD_RADIUS)
                                    )],
                                ),
                                // Visor: shows which way they are facing.
                                (
                                    Mesh3d(assets.cube.clone()),
                                    MeshMaterial3d(assets.dark.clone()),
                                    Transform::from_xyz(0.0, 0.03, -0.17)
                                        .with_scale(Vec3::new(0.36, 0.11, 0.2)),
                                ),
                                (
                                    Gun(snap.id),
                                    GunHolder {
                                        weapon: snap.weapon,
                                        sight: snap.sight,
                                        shadows: true,
                                    },
                                    Transform::from_translation(GUN_REST)
                                        .with_scale(Vec3::splat(REMOTE_GUN_SCALE)),
                                    Visibility::default(),
                                    children![(
                                        GunBox,
                                        Mesh3d(assets.cube.clone()),
                                        MeshMaterial3d(assets.dark.clone()),
                                        Transform::default(),
                                        Visibility::Hidden,
                                    )],
                                ),
                            ],
                        ),
                    ],
                ))
                .id();
            index.0.insert(snap.id, entity);
        }
    }

    // Players that left.
    index.0.retain(|id, entity| {
        let present = snapshot.players.iter().any(|snap| snap.id == *id);
        if !present {
            commands.entity(*entity).despawn();
        }
        present
    });
}

/// Seconds a body lies where it fell before it sinks into the floor...
const CORPSE_TIME: f32 = 8.0;
/// ...which takes this long.
const CORPSE_SINK: f32 = 1.5;
/// Seconds it takes to tip over onto the floor.
const CORPSE_FALL: f32 = 0.45;

/// A dead player's body. Only for show: it blocks nobody and no bullets.
#[derive(Component)]
pub struct Corpse {
    /// Seconds since they died.
    pub age: f32,
    /// Their collision box when they died, which drops until it lands: shot in
    /// the air, the body falls to the floor instead of lying on nothing.
    half: Vec3,
    center: Vec3,
    vel: Vec3,
    landed: bool,
}

/// The part of a body that tips over, about its feet.
#[derive(Component)]
struct CorpsePivot;

/// Our own body, which the camera looks down on while we are dead.
#[derive(Component)]
struct OwnCorpse;

/// A copy of a player's body and head, standing where they died, that
/// `settle_corpses` then tips over onto its back. `transform` is the middle
/// of their box, turned the way they faced.
fn spawn_corpse(
    commands: &mut Commands,
    model: &PlayerModel,
    assets: &SharedAssets,
    material: Handle<StandardMaterial>,
    transform: &Transform,
    crouching: bool,
) -> Entity {
    // The reported position is the middle of their box; the body stands on its floor.
    let half = if crouching { CROUCH_HALF } else { PLAYER_HALF };
    let feet = transform.translation - Vec3::Y * half.y;
    commands.spawn((
        Corpse {
            age: 0.0,
            half,
            center: transform.translation,
            vel: Vec3::ZERO,
            landed: false,
        },
        Transform::from_translation(feet).with_rotation(transform.rotation),
        Visibility::default(),
        DespawnOnExit(AppState::Playing),
        children![(
            CorpsePivot,
            Transform::default(),
            Visibility::default(),
            children![
                (
                    Mesh3d(model.body.clone()),
                    MeshMaterial3d(material.clone()),
                    Transform::from_xyz(0.0, BODY_HEIGHT / 2.0, 0.0),
                ),
                (
                    Transform::from_xyz(0.0, BODY_HEIGHT + NECK, 0.0),
                    Visibility::default(),
                    children![
                        (Mesh3d(model.head.clone()), MeshMaterial3d(material)),
                        (
                            Mesh3d(assets.cube.clone()),
                            MeshMaterial3d(assets.dark.clone()),
                            Transform::from_xyz(0.0, 0.03, -0.17).with_scale(Vec3::new(0.36, 0.11, 0.2)),
                        ),
                    ],
                ),
            ],
        )],
    ))
    .id()
}

/// We just died: our body falls where we stood, as anybody else's does for us.
#[allow(clippy::too_many_arguments)]
fn spawn_own_corpse(
    mut commands: Commands,
    session: Res<Session>,
    assets: Res<SharedAssets>,
    model: Res<PlayerModel>,
    player: Res<LocalPlayer>,
    mut skins: ResMut<Skins>,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    old_corpses: Query<Entity, With<OwnCorpse>>,
    mut spawned: Local<bool>,
) {
    // Out of play without having died, there is no body.
    if !player.on_death_screen() || player.killed_by.is_none() {
        *spawned = false;
        return;
    }
    if *spawned {
        return;
    }
    *spawned = true;
    let Some(info) = session.roster.iter().find(|p| p.id == session.my_id) else {
        return;
    };
    let material = skins.material(session.my_id, info.color, &model, &mut images, &mut materials);
    let transform = Transform::from_translation(player.pos).with_rotation(Quat::from_rotation_y(player.yaw));
    let corpse = spawn_corpse(&mut commands, &model, &assets, material, &transform, player.crouching);
    commands.entity(corpse).insert(OwnCorpse);
    // A body from a life cut short may still lie about: it is not the one to watch.
    for old in &old_corpses {
        commands.entity(old).remove::<OwnCorpse>();
    }
}

/// Bodies tip over backwards, as if falling, then lie there a while, then
/// sink into the floor and are gone.
fn settle_corpses(
    mut commands: Commands,
    time: Res<Time>,
    map: Res<GameMap>,
    mut corpses: Query<(Entity, &mut Corpse, &mut Transform, &Children)>,
    mut pivots: Query<&mut Transform, (With<CorpsePivot>, Without<Corpse>)>,
) {
    let dt = time.delta_secs();
    for (entity, mut corpse, mut transform, children) in &mut corpses {
        let before = corpse.age;
        corpse.age += dt;
        if corpse.age >= CORPSE_TIME + CORPSE_SINK {
            commands.entity(entity).despawn();
            continue;
        }
        // Falls with the same gravity and collision as a player, until it
        // lands (or gives up when it starts sinking, e.g. off the map).
        if !corpse.landed && corpse.age < CORPSE_TIME {
            let Corpse { half, center, vel, landed, .. } = &mut *corpse;
            vel.y -= GRAVITY * dt;
            *landed = map.0.move_and_slide(center, vel, *half, dt);
            transform.translation.y = center.y - half.y;
        }
        if before <= CORPSE_FALL {
            // Speeds up as it goes, like a fall, and lies on its back at the end,
            // lifted by the body's thickness so it rests on the floor.
            let fall = (corpse.age / CORPSE_FALL).min(1.0).powi(2);
            for child in children.iter() {
                if let Ok(mut pivot) = pivots.get_mut(child) {
                    pivot.rotation = Quat::from_rotation_x(fall * std::f32::consts::FRAC_PI_2);
                    pivot.translation.y = BODY_RADIUS * fall;
                }
            }
        }
        let sinking = (corpse.age - CORPSE_TIME).max(0.0) - (before - CORPSE_TIME).max(0.0);
        transform.translation.y -= sinking / CORPSE_SINK * (BODY_RADIUS * 2.0 + 0.1);
    }
}

/// A respawn is a teleport: do not blend from the place they died.
fn reset_on_spawn(
    mut messages: MessageReader<NetMsg>,
    index: Res<RemoteIndex>,
    mut remotes: Query<&mut RemotePlayer>,
) {
    for NetMsg(msg) in messages.read() {
        if let ServerMsg::Spawn { id, .. } = msg
            && let Some(mut remote) = index.0.get(id).and_then(|e| remotes.get_mut(*e).ok())
        {
            remote.samples.clear();
        }
    }
}

/// How fast the view through a teammate's eyes follows theirs (1/s): a
/// little smoothing over the steps between snapshots.
const POV_FOLLOW: f32 = 30.0;

/// Seconds the view takes to rise out of our eyes to over our body.
const DEATH_CAM_RISE: f32 = 0.6;
/// Over our body, the camera stands this high and this far off at first...
const DEATH_CAM_LIFT: f32 = 1.6;
const DEATH_CAM_BACK: f32 = 1.2;
/// ...then drifts up and away, a little faster as it goes (m/s, m/s²).
const DEATH_CAM_LIFT_SPEED: (f32, f32) = (0.7, 0.06);
const DEATH_CAM_BACK_SPEED: (f32, f32) = (0.45, 0.04);
/// ...and slowly circles round it (rad/s: once round in about a minute).
const DEATH_CAM_ORBIT: f32 = 0.1;
/// It keeps this far off walls and ceilings in its way.
const DEATH_CAM_MARGIN: f32 = 0.3;

/// Who we watch while dead, and how they are doing (for the death screen).
#[derive(Resource, Default)]
pub struct Spectate {
    /// The teammate we see through; none while the camera is over our own body.
    pub watching: Option<PlayerId>,
    pub health: i32,
    pub armor: i32,
    pub weapon: WeaponId,
    pub sight: SightId,
    /// In a team mode with no teammate alive to watch.
    pub alone: bool,
    /// Over our own body, with teammates alive to step to.
    pub can_watch: bool,
    /// Steps to take through the teammates, asked for by clicks.
    pub step: i32,
}

/// The view while we are dead.
#[derive(Default)]
struct PovState {
    /// Where we died, and the way we were looking (yaw, pitch).
    fell: Option<(Vec3, f32, f32)>,
    /// The middle of our body, last we saw it (it sinks away before we respawn).
    body: Option<Vec3>,
    /// The teammate seen through last frame, and their smoothed (eye, yaw, pitch).
    seen: Option<(PlayerId, Vec3, f32, f32)>,
}

/// While we are dead the camera first hangs over our body, looking down at
/// it, and floats up and away. A click or the wheel steps on to see through
/// a living teammate's eyes, with their gun in hand, then on through the rest
/// and back round to our body; when the one we watch dies it cuts to another.
#[allow(clippy::too_many_arguments)]
fn spectate(
    time: Res<Time>,
    session: Res<Session>,
    map: Res<GameMap>,
    wheel: Res<crate::settings::WheelSteps>,
    mut messages: MessageReader<NetMsg>,
    mut player: ResMut<LocalPlayer>,
    mut remotes: Query<(&RemotePlayer, &Transform, &mut Visibility), Without<MainCamera>>,
    own_corpse: Query<&Transform, (With<OwnCorpse>, Without<MainCamera>)>,
    mut camera: Single<&mut Transform, With<MainCamera>>,
    mut spectate: ResMut<Spectate>,
    mut state: Local<PovState>,
) {
    if !player.on_death_screen() {
        if state.fell.is_some() {
            *state = PovState::default();
            *spectate = Spectate::default();
            player.pov = None;
            for (remote, _, mut visibility) in &mut remotes {
                visibility.set_if_neq(if remote.alive { Visibility::Inherited } else { Visibility::Hidden });
            }
        }
        messages.clear();
        return;
    }
    let (fell_at, fell_yaw, fell_pitch) = *state.fell.get_or_insert((camera.translation, player.yaw, player.pitch));
    // The living on our side, in a fixed order to step through.
    let mut team: Vec<_> = remotes
        .iter()
        .filter(|(remote, ..)| remote.alive && session.allies(session.my_id, remote.id))
        .map(|(remote, transform, _)| (remote.id, transform.translation))
        .collect();
    team.sort_by_key(|(id, _)| *id);
    let step = spectate.step
        + match wheel.step() {
            Some(crate::settings::Bind::WheelUp) => -1,
            Some(crate::settings::Bind::WheelDown) => 1,
            _ => 0,
        };
    spectate.step = 0;
    // The stops to step through: our own body (0), then each teammate.
    let stops = team.len() as isize + 1;
    let stop = match spectate.watching {
        None => (step as isize).rem_euclid(stops) as usize,
        Some(id) => match team.iter().position(|(mate, _)| *mate == id) {
            Some(i) => (i as isize + 1 + step as isize).rem_euclid(stops) as usize,
            // The one we watched is gone: the next one after them, or the
            // first, or our body when there is none.
            None if team.is_empty() => 0,
            None => team.iter().position(|(mate, _)| *mate > id).unwrap_or(0) + 1,
        },
    };
    spectate.watching = stop.checked_sub(1).map(|i| team[i].0);
    spectate.alone = crate::modes::info(session.mode).sides != crate::modes::Sides::Solo && team.is_empty();
    spectate.can_watch = spectate.watching.is_none() && !team.is_empty();

    // Their body is not in the way of their eyes; everybody else shows as usual.
    for (remote, _, mut visibility) in &mut remotes {
        let shown = remote.alive && spectate.watching != Some(remote.id);
        visibility.set_if_neq(if shown { Visibility::Inherited } else { Visibility::Hidden });
    }

    let watched = spectate.watching.and_then(|id| remotes.iter().find(|(remote, ..)| remote.id == id));
    let Some((remote, transform, _)) = watched else {
        state.seen = None;
        if player.pov.is_some() {
            player.stop_seeing_through(fell_yaw, fell_pitch);
        }
        // Over the middle of our body as it lies on its back (see `settle_corpses`).
        if let Ok(body) = own_corpse.single() {
            state.body = Some(body.translation + body.rotation * Vec3::new(0.0, BODY_RADIUS, BODY_HEIGHT / 2.0));
        }
        let body = state.body.unwrap_or(fell_at - Vec3::Y * (STAND_EYE - BODY_RADIUS));
        let (cam, yaw, pitch) = death_cam(&map, body, fell_yaw, player.dead_for);
        // Out of our eyes, up to over the body.
        let rise = (player.dead_for / DEATH_CAM_RISE).clamp(0.0, 1.0);
        let rise = rise * rise * (3.0 - 2.0 * rise);
        camera.translation = fell_at.lerp(cam, rise);
        player.yaw = lerp_angle(fell_yaw, yaw, rise);
        player.pitch = fell_pitch + (pitch - fell_pitch) * rise;
        messages.clear();
        return;
    };
    // Their eyes, over the middle of their box (lower when they crouch).
    let eye = transform.translation + Vec3::Y * (STAND_EYE - PLAYER_HALF.y);
    let (eye, yaw, pitch) = match state.seen {
        // Eased towards where they are; a new teammate is cut to at once.
        Some((id, seen_eye, seen_yaw, seen_pitch)) if id == remote.id => {
            let follow = 1.0 - (-time.delta_secs() * POV_FOLLOW).exp();
            (
                seen_eye.lerp(eye, follow),
                lerp_angle(seen_yaw, remote.yaw, follow),
                seen_pitch + (remote.pitch - seen_pitch) * follow,
            )
        }
        _ => (eye, remote.yaw, remote.pitch),
    };
    state.seen = Some((remote.id, eye, yaw, pitch));
    spectate.health = remote.health;
    spectate.armor = remote.armor;
    spectate.weapon = remote.weapon;
    spectate.sight = remote.sight;
    player.see_through(
        eye,
        yaw,
        pitch,
        remote.weapon,
        remote.sight,
        remote.aim,
        remote.scope_close_by,
        remote.reloading.then_some(remote.reload_for),
    );
    for NetMsg(msg) in messages.read() {
        if let ServerMsg::Fire { shooter, .. } = msg
            && *shooter == remote.id
        {
            player.watched_fired();
        }
    }
}

/// Where the camera hangs over our body `dead_for` seconds after we died,
/// and the way it looks (yaw, pitch): down at the body from out past our
/// feet, the way we faced, higher and further off and slowly circling round
/// as time goes on. It stops short of anything in its way.
fn death_cam(map: &GameMap, body: Vec3, facing: f32, dead_for: f32) -> (Vec3, f32, f32) {
    let t = dead_for.max(0.0);
    let lift = DEATH_CAM_LIFT + DEATH_CAM_LIFT_SPEED.0 * t + DEATH_CAM_LIFT_SPEED.1 * t * t;
    let back = DEATH_CAM_BACK + DEATH_CAM_BACK_SPEED.0 * t + DEATH_CAM_BACK_SPEED.1 * t * t;
    let around = facing + DEATH_CAM_ORBIT * t;
    let ahead = Vec3::new(-around.sin(), 0.0, -around.cos());
    let offset = ahead * back + Vec3::Y * lift;
    let (dir, far) = (offset.normalize(), offset.length());
    let reach = match map.0.raycast(body, dir, far + DEATH_CAM_MARGIN) {
        Some(hit) => (hit - DEATH_CAM_MARGIN).max(0.2),
        None => far,
    };
    // Looking back down the way it rose (see `map::look_dir`).
    let (yaw, pitch) = (dir.x.atan2(dir.z), -dir.y.asin());
    (body + dir * reach, yaw, pitch)
}

/// Where the gun is held, relative to the head...
const GUN_REST: Vec3 = Vec3::new(0.3, -0.3, -0.45);
/// ...and where, aimed down its sights: under the eye.
const GUN_AIMED: Vec3 = Vec3::new(0.0, -0.17, -0.5);
/// Twice the size it has in first person, so it reads at a distance.
const REMOTE_GUN_SCALE: f32 = 2.1;

type Part<T> = (With<T>, Without<RemotePlayer>);

fn interpolate(
    time: Res<Time<Real>>,
    mut remotes: Query<(&mut RemotePlayer, &mut Transform, &Children)>,
    mut pivots: Query<(&mut Transform, &Children), (Part<HeadPivot>, Without<Body>, Without<Gun>)>,
    mut bodies: Query<&mut Transform, (Part<Body>, Without<HeadPivot>, Without<Gun>)>,
    mut guns: Query<(&mut Transform, &mut GunHolder), (Part<Gun>, Without<HeadPivot>, Without<Body>)>,
    mut gun_parts: Query<
        (&GunPart, &mut Transform, &mut Visibility),
        (Part<GunPart>, Without<HeadPivot>, Without<Body>, Without<Gun>),
    >,
    // How far out each remote gun's magazine is: (gun, weapon, 0 -> 1).
    mut magazines: Local<Vec<(Entity, WeaponId, f32)>>,
) {
    magazines.clear();
    let render_time = time.elapsed_secs_f64() - INTERP_DELAY;
    let ease = (time.delta_secs() * 12.0).min(1.0);
    let crouch_drop = PLAYER_HALF.y - CROUCH_HALF.y;
    // (body height, head height) when fully crouched: both shrink by twice the
    // drop of the box centre, because the feet stay where they are.
    let crouched_body = (BODY_HEIGHT - 2.0 * crouch_drop) / BODY_HEIGHT;
    for (mut remote, mut transform, children) in &mut remotes {
        let samples = &remote.samples;
        let Some(newest) = samples.back() else {
            continue;
        };
        // Find the pair of samples around the render time.
        let after = samples.iter().position(|s| s.time >= render_time);
        let (pos, yaw, pitch) = match after {
            Some(0) => (samples[0].pos, samples[0].yaw, samples[0].pitch),
            Some(i) => {
                let (a, b) = (&samples[i - 1], &samples[i]);
                let t = ((render_time - a.time) / (b.time - a.time).max(1e-6)) as f32;
                (
                    a.pos.lerp(b.pos, t),
                    lerp_angle(a.yaw, b.yaw, t),
                    a.pitch + (b.pitch - a.pitch) * t,
                )
            }
            // Everything is older than the render time: hold the newest sample.
            None => (newest.pos, newest.yaw, newest.pitch),
        };
        transform.translation = pos;
        transform.rotation = Quat::from_rotation_y(yaw);
        remote.yaw = yaw;
        remote.pitch = pitch;
        let aiming = (remote.aiming && remote.weapon != crate::weapons::KNIFE) as u8 as f32;
        remote.aim += (aiming - remote.aim) * ease;
        remote.scope_close_by += (remote.scope_close as u8 as f32 - remote.scope_close_by) * ease;
        let (crouch, reload) = (remote.crouching as u8 as f32, remote.reloading as u8 as f32);
        remote.crouch_pose += (crouch - remote.crouch_pose) * ease;
        remote.reload_pose += (reload - remote.reload_pose) * ease;
        remote.reload_for = if remote.reloading { remote.reload_for + time.delta_secs() } else { 0.0 };
        // Their magazine comes out and goes back in, as ours does (we are only
        // told that they are reloading, so it is timed from when that started).
        let stats = weapon(remote.weapon);
        let progress = if stats.reload_per_round { 0.0 } else { remote.reload_for / stats.reload.max(0.01) };
        let magazine_out = magazine_out(progress);

        // The reported position is the centre of their collision box, which is
        // the short one while they crouch. Pose the model around it.
        let pose = remote.crouch_pose;
        // How far the model's feet sit below the reported centre.
        let feet = -(PLAYER_HALF.y - crouch_drop * remote.crouching as u8 as f32);
        let body_scale = 1.0 + (crouched_body - 1.0) * pose;
        let body_height = BODY_HEIGHT * body_scale;
        for child in children.iter() {
            if let Ok(mut body) = bodies.get_mut(child) {
                body.translation.y = feet + body_height / 2.0;
                body.scale.y = body_scale;
            } else if let Ok((mut pivot, parts)) = pivots.get_mut(child) {
                pivot.translation.y = feet + body_height + NECK;
                pivot.rotation = Quat::from_rotation_x(remote.pitch);
                for part in parts.iter() {
                    if let Ok((mut gun, mut holder)) = guns.get_mut(part) {
                        magazines.push((part, remote.weapon, magazine_out));
                        holder.weapon = remote.weapon;
                        holder.sight = remote.sight;
                        gun.translation = GUN_REST.lerp(GUN_AIMED, remote.aim * (1.0 - remote.reload_pose))
                            + Vec3::new(0.0, -0.12, 0.1) * remote.reload_pose;
                        gun.rotation = Quat::from_rotation_x(-0.9 * remote.reload_pose);
                    }
                }
            }
        }
    }
    for (part, mut transform, mut visibility) in &mut gun_parts {
        if part.kind != PartKind::Magazine {
            continue;
        }
        let Some(&(_, _, out)) = magazines.iter().find(|(gun, weapon, _)| *gun == part.holder && *weapon == part.weapon)
        else {
            continue;
        };
        part.pose_magazine(&mut transform, &mut visibility, out);
    }
}

/// Teammates get an outline, in our team's colour. Enemies get a faint red
/// one, only while we aim through a sight (`LocalPlayer::sight_view`).
fn show_outlines(
    session: Res<Session>,
    player: Res<LocalPlayer>,
    assets: Res<SharedAssets>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut outlines: Query<(&Outline, &mut MeshMaterial3d<StandardMaterial>, &mut Visibility)>,
) {
    let color = BLUE;
    if materials.get(&assets.ally_outline).is_some_and(|material| material.base_color != color)
        && let Some(mut material) = materials.get_mut(&assets.ally_outline)
    {
        material.base_color = color;
    }
    let sighted = player.sight_view();
    let enemy_color = RED.with_alpha(ENEMY_OUTLINE_ALPHA * sighted);
    if materials.get(&assets.enemy_outline).is_some_and(|material| material.base_color != enemy_color)
        && let Some(mut material) = materials.get_mut(&assets.enemy_outline)
    {
        material.base_color = enemy_color;
    }
    for (outline, mut material, mut visibility) in &mut outlines {
        let ally = session.team_mode() && !session.enemies(session.my_id, outline.0);
        let enemy = !ally && session.enemies(session.my_id, outline.0);
        let wanted = if ally { &assets.ally_outline } else { &assets.enemy_outline };
        if material.0 != *wanted {
            material.0 = wanted.clone();
        }
        visibility.set_if_neq(if ally || (enemy && sighted > 0.0) {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
    }
}

/// Puts every living teammate's name over their head, through walls.
fn draw_ally_tags(
    mut commands: Commands,
    session: Res<Session>,
    window: Single<&Window, With<PrimaryWindow>>,
    ui_scale: Res<UiScale>,
    camera: Single<(&Transform, &Projection), With<MainCamera>>,
    remotes: Query<(&RemotePlayer, &Transform), Without<MainCamera>>,
    spectate: Res<Spectate>,
    mut tags: Query<(Entity, &AllyTag, &mut Node, &mut Visibility)>,
) {
    const WIDTH: f32 = 200.0;
    let (camera, projection) = camera.into_inner();
    let fov = match projection {
        Projection::Perspective(perspective) => perspective.fov,
        _ => 1.0,
    };
    let size = crate::ui::ui_size(&window, &ui_scale);
    let color = BLUE;

    let mut shown = Vec::new();
    for (remote, transform) in &remotes {
        // Not over the one whose eyes we see through.
        if !remote.alive
            || !session.team_mode()
            || session.enemies(session.my_id, remote.id)
            || spectate.watching == Some(remote.id)
        {
            continue;
        }
        let above = transform.translation + Vec3::Y * TAG_HEIGHT;
        let Some(at) = crate::ping::on_screen(camera, fov, size, above) else {
            continue;
        };
        shown.push(remote.id);
        let (left, top) = (px(at.x - WIDTH / 2.0), px(at.y - 20.0));
        if let Some((_, _, mut node, mut visibility)) = tags.iter_mut().find(|(_, tag, ..)| tag.0 == remote.id) {
            if node.left != left || node.top != top {
                node.left = left;
                node.top = top;
            }
            visibility.set_if_neq(Visibility::Inherited);
            continue;
        }
        let name = session.name_of(remote.id).trim_start_matches("[bot] ").to_string();
        commands.spawn((
            AllyTag(remote.id),
            Node {
                position_type: PositionType::Absolute,
                left,
                top,
                width: px(WIDTH),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(3),
                ..default()
            },
            Pickable::IGNORE,
            DespawnOnExit(AppState::Playing),
            children![
                (
                    crate::ui::label(name, 14.0, color),
                    TextLayout::justify(Justify::Center),
                    TextShadow {
                        offset: Vec2::splat(1.5),
                        color: Color::srgba(0.0, 0.0, 0.0, 0.8),
                    },
                ),
                // A small diamond just over their head.
                (
                    Node {
                        width: px(7),
                        height: px(7),
                        ..default()
                    },
                    UiTransform::from_rotation(Rot2::degrees(45.0)),
                    BackgroundColor(color.with_alpha(0.8)),
                ),
            ],
        ));
    }
    for (entity, tag, _, mut visibility) in &mut tags {
        if shown.contains(&tag.0) {
            continue;
        }
        if session.roster.iter().any(|p| p.id == tag.0) {
            visibility.set_if_neq(Visibility::Hidden);
        } else {
            commands.entity(entity).despawn();
        }
    }
}

/// A remote player's own see-through copies of their materials, worn while
/// they are faded (see `fade_close`).
#[derive(Component)]
struct Ghost {
    /// Their paint job, and its copy.
    skin: Handle<StandardMaterial>,
    coat: Handle<StandardMaterial>,
    /// The copy of the visor's material (`SharedAssets::dark`).
    visor: Handle<StandardMaterial>,
    /// Wearing the copies.
    faded: bool,
    alpha: f32,
}

/// How solid someone is whose nearest point is `distance` from our eyes.
fn fade_alpha(distance: f32) -> f32 {
    let t = ((distance - FADE_TO) / (FADE_FROM - FADE_TO)).clamp(0.0, 1.0);
    FADE_MIN + (1.0 - FADE_MIN) * t * t * (3.0 - 2.0 * t)
}

/// A see-through copy of `material`.
fn see_through(material: &StandardMaterial, alpha: f32) -> StandardMaterial {
    StandardMaterial {
        base_color: material.base_color.with_alpha(alpha),
        alpha_mode: AlphaMode::Blend,
        ..material.clone()
    }
}

/// In a race or a time trial the others fade out as they come close, so
/// someone right in front of us does not hide the course. They wear copies
/// of their materials while they do, and their own again once clear.
fn fade_close(
    mut commands: Commands,
    session: Res<Session>,
    assets: Res<SharedAssets>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut changes: MessageReader<AssetEvent<StandardMaterial>>,
    camera: Single<&Transform, With<MainCamera>>,
    mut remotes: Query<(Entity, &RemotePlayer, &Transform, Option<&mut Ghost>), Without<MainCamera>>,
    children: Query<&Children>,
    bodies: Query<(), With<Body>>,
    mut meshes: Query<&mut MeshMaterial3d<StandardMaterial>>,
) {
    let eye = camera.translation;
    let course = is_course_mode(session.mode);
    // A paint job that arrived: copied into the coat of whoever wears it.
    let repainted: Vec<_> =
        changes.read().filter_map(|event| if let AssetEvent::Modified { id } = event { Some(*id) } else { None }).collect();
    for (entity, remote, transform, ghost) in &mut remotes {
        let alpha = if course && remote.alive {
            // The nearest point of them: on the line from their feet to the top of their head.
            let half = if remote.crouching { CROUCH_HALF.y } else { PLAYER_HALF.y };
            let centre = transform.translation;
            let nearest = Vec3::new(centre.x, eye.y.clamp(centre.y - half, centre.y + half), centre.z);
            fade_alpha(eye.distance(nearest))
        } else {
            1.0
        };
        let faded = alpha < 0.99;
        let mut ghost = match ghost {
            Some(ghost) => ghost,
            None if faded => {
                let Some(skin) = children
                    .get(entity)
                    .into_iter()
                    .flatten()
                    .filter(|child| bodies.contains(**child))
                    .find_map(|child| meshes.get(*child).ok())
                    .map(|material| material.0.clone())
                else {
                    continue;
                };
                let (Some(coat), Some(visor)) = (materials.get(&skin), materials.get(&assets.dark)) else {
                    continue;
                };
                let (coat, visor) = (see_through(coat, alpha), see_through(visor, alpha));
                commands.entity(entity).insert(Ghost {
                    skin,
                    coat: materials.add(coat),
                    visor: materials.add(visor),
                    faded: false,
                    alpha,
                });
                // Worn from the next frame on.
                continue;
            }
            None => continue,
        };
        if faded && (repainted.contains(&ghost.skin.id()) || (alpha - ghost.alpha).abs() > 0.01) {
            ghost.alpha = alpha;
            if let Some(skin) = materials.get(&ghost.skin).cloned() {
                materials.insert(&ghost.coat, see_through(&skin, alpha)).ok();
            }
            if let Some(mut visor) = materials.get_mut(&ghost.visor) {
                visor.base_color.set_alpha(alpha);
            }
        }
        if faded == ghost.faded {
            continue;
        }
        ghost.faded = faded;
        // Swap their body, head and visor over to (or back from) the copies.
        let swaps = if faded {
            [(ghost.skin.clone(), ghost.coat.clone()), (assets.dark.clone(), ghost.visor.clone())]
        } else {
            [(ghost.coat.clone(), ghost.skin.clone()), (ghost.visor.clone(), assets.dark.clone())]
        };
        for part in children.iter_descendants(entity) {
            if let Ok(mut material) = meshes.get_mut(part)
                && let Some((_, to)) = swaps.iter().find(|(from, _)| *from == material.0)
            {
                material.0 = to.clone();
            }
        }
    }
}

/// Weapons without a model are a single box the size of the gun.
fn size_gun_boxes(
    fitted_models: Res<FittedModels>,
    guns: Query<(&GunHolder, &Children), With<Gun>>,
    mut boxes: Query<(&mut Transform, &mut Visibility), With<GunBox>>,
) {
    for (holder, children) in &guns {
        let modelled = fitted_models.get(holder.weapon).is_some();
        for child in children.iter() {
            if let Ok((mut transform, mut visibility)) = boxes.get_mut(child) {
                transform.scale = Vec3::from(weapon(holder.weapon).size);
                visibility.set_if_neq(if modelled {
                    Visibility::Hidden
                } else {
                    Visibility::Inherited
                });
            }
        }
    }
}

fn lerp_angle(a: f32, b: f32, t: f32) -> f32 {
    let diff = (b - a + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
    a + diff * t
}
