//! The static scene: map geometry, lighting, the camera and shared assets.

use bevy::{
    camera::ShadowLodOrigin,
    light::{CascadeShadowConfigBuilder, NotShadowCaster},
    prelude::*,
    render::render_resource::Face,
};

use crate::{
    grenade::{HeldGrenade, HeldGrenadeModel, held_grenade_transform},
    map::Map,
    net::Session,
    protocol::{GRENADE_KINDS, HILL_CONTESTED, HILL_EMPTY, HILL_HELD, HILL_RADIUS, MODE_HILL},
    textures::{Textured, block_look, block_mesh, ramps_mesh},
    ui::{BLUE, RED},
};

pub struct WorldPlugin;

impl Plugin for WorldPlugin {
    fn build(&self, app: &mut App) {
        app.insert_resource(GameMap(Map::arena()))
            .insert_resource(ClearColor(Color::srgb(0.03, 0.04, 0.07)))
            .insert_resource(GlobalAmbientLight {
                color: Color::srgb(0.75, 0.82, 1.0),
                brightness: 350.0,
                ..default()
            })
            .add_systems(Startup, setup)
            .add_systems(
                Update,
                (build_map.run_if(resource_changed::<GameMap>), (show_hill, show_armor, waver)).chain(),
            );
    }
}

/// How thick a zipline's cable and its poles are drawn.
const CABLE: f32 = 0.07;
const POLE: f32 = 0.18;

/// The map being shown and played. Replacing it rebuilds the scenery.
#[derive(Resource)]
pub struct GameMap(pub Map);

/// A block or jump pad of the current map.
#[derive(Component)]
struct MapGeometry;

/// A lamp or a fire of a map made in Blender (`Map::lamps`).
#[derive(Component)]
pub struct MapLamp;

/// A fire's light on a map made in Blender, which wavers about this
/// brightness, each fire out of step with the others.
#[derive(Component)]
struct Fire {
    power: f32,
    phase: f32,
}

/// The one light that casts shadows.
#[derive(Component)]
pub struct Sun;

/// The one camera. It orbits the arena in menus and is the player's eyes in a match.
#[derive(Component)]
pub struct MainCamera;

/// The gun in the corner of the screen.
#[derive(Component)]
pub struct ViewModel;

/// The boxes the weapon in hand is made of, for weapons without a model.
/// `player.rs` sizes and places them for whichever weapon it is.
#[derive(Component)]
pub enum ViewModelPart {
    /// Receiver and barrel, or the knife's blade.
    Body,
    Grip,
    Sight,
    /// Drops out during a reload.
    Magazine,
}

/// The plate floating over `map.armor_spots[index]`, shown while it is there to take.
#[derive(Component)]
struct ArmorPickup(usize);

/// The glowing column that marks the hill in king of the hill.
#[derive(Component)]
struct HillZone;

/// Meshes and materials that are reused all over the place.
#[derive(Resource)]
pub struct SharedAssets {
    pub cube: Handle<Mesh>,
    /// A sphere 1 m across; scale it to size.
    pub sphere: Handle<Mesh>,
    pub tracer: Handle<StandardMaterial>,
    pub enemy_tracer: Handle<StandardMaterial>,
    pub explosion: Handle<StandardMaterial>,
    /// The white-hot flash of a flashbang.
    pub flash: Handle<StandardMaterial>,
    /// The model of each kind of grenade, indexed by `GrenadeKind`.
    pub grenades: [Handle<WorldAsset>; GRENADE_KINDS],
    /// The throwing knife's model, drawn for each one in flight.
    pub thrown_knife: Handle<WorldAsset>,
    pad: Handle<StandardMaterial>,
    /// A zipline's cable, bright enough to pick out from across the map.
    cable: Handle<StandardMaterial>,
    armor: Handle<StandardMaterial>,
    /// The faint mark under an armor pickup, there even while it is taken.
    armor_base: Handle<StandardMaterial>,
    hill_mesh: Handle<Mesh>,
    /// Empty, held by our team, held by the enemy, contested.
    hill_materials: [Handle<StandardMaterial>; 4],
    pub dark: Handle<StandardMaterial>,
    /// The outline around teammates: drawn on the inside of a copy of the
    /// model a little larger than it, so only a rim shows around the edge.
    pub ally_outline: Handle<StandardMaterial>,
}

/// The grenade models, indexed by `GrenadeKind`. Made by `art/grenades.py`.
pub const GRENADE_MODELS: [&str; GRENADE_KINDS] = [
    "models/grenades/frag.glb",
    "models/grenades/flash.glb",
    "models/grenades/smoke.glb",
];

fn setup(
    mut commands: Commands,
    asset_server: Res<AssetServer>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let cube = meshes.add(Cuboid::new(1.0, 1.0, 1.0));
    let sphere = meshes.add(Sphere::new(0.5).mesh().ico(4).expect("valid sphere"));
    let mut glowing = |color: LinearRgba| {
        materials.add(StandardMaterial {
            base_color: Color::BLACK,
            emissive: color,
            unlit: false,
            ..default()
        })
    };
    let tracer = glowing(LinearRgba::rgb(12.0, 9.0, 2.0));
    let enemy_tracer = glowing(LinearRgba::rgb(12.0, 2.5, 1.5));
    let explosion = glowing(LinearRgba::rgb(30.0, 13.0, 3.0));
    let pad = glowing(LinearRgba::rgb(0.4, 5.0, 3.0));
    // Not so bright that the glow washes its colour out from close by.
    let cable = glowing(LinearRgba::rgb(2.2, 1.35, 0.12));
    let armor = glowing(LinearRgba::rgb(0.8, 2.6, 9.0));
    let armor_base = glowing(LinearRgba::rgb(0.05, 0.25, 0.9));
    let flash = glowing(LinearRgba::rgb(40.0, 40.0, 36.0));
    let grenades = GRENADE_MODELS.map(|path| asset_server.load(GltfAssetLabel::Scene(0).from_asset(path)));
    let thrown_knife = crate::weapons::weapon(crate::weapons::THROWING_KNIFE).model.as_ref().map_or_else(Handle::default, |model| {
        asset_server.load(GltfAssetLabel::Scene(0).from_asset(model.path))
    });
    let dark = materials.add(StandardMaterial {
        base_color: Color::srgb(0.05, 0.05, 0.06),
        perceptual_roughness: 0.4,
        ..default()
    });
    let gun_material = materials.add(StandardMaterial {
        base_color: Color::srgb(0.16, 0.17, 0.2),
        perceptual_roughness: 0.5,
        ..default()
    });
    let ally_outline = materials.add(StandardMaterial {
        base_color: BLUE,
        unlit: true,
        cull_mode: Some(Face::Front),
        ..default()
    });

    // Where it shines from and how brightly is up to the map (`scenery.rs`).
    commands.spawn((
        Sun,
        DirectionalLight {
            illuminance: 9000.0,
            shadow_maps_enabled: true,
            ..default()
        },
        // Shadows reach far enough for the outdoor maps.
        CascadeShadowConfigBuilder {
            num_cascades: 4,
            first_cascade_far_bound: 14.0,
            maximum_distance: 220.0,
            ..default()
        }
        .build(),
        Transform::from_xyz(30.0, 60.0, 18.0).looking_at(Vec3::ZERO, Vec3::Y),
    ));

    commands.spawn((
        MainCamera,
        Camera3d::default(),
        // The detail of point lights' shadows is decided from here, also
        // when it draws into an image (see `graphics.rs`) and not the window.
        ShadowLodOrigin,
        Projection::from(PerspectiveProjection {
            fov: crate::player::BASE_FOV,
            near: 0.01,
            ..default()
        }),
        Transform::from_xyz(0.0, 30.0, 50.0).looking_at(Vec3::ZERO, Vec3::Y),
        children![(
            ViewModel,
            crate::gun_model::GunHolder {
                weapon: crate::weapons::KESTREL,
                sight: crate::weapons::IRON_SIGHTS,
                shadows: false,
            },
            Transform::from_translation(crate::player::hip_position(
                crate::weapons::weapon(crate::weapons::KESTREL).size[2],
            )),
            Visibility::Hidden,
            children![
                gun_part(ViewModelPart::Body, &cube, &gun_material),
                gun_part(ViewModelPart::Grip, &cube, &dark),
                gun_part(ViewModelPart::Sight, &cube, &dark),
                gun_part(ViewModelPart::Magazine, &cube, &dark),
            ],
        ), (
            // The grenade in the other hand: one model of each kind, the one
            // in the loadout shown.
            HeldGrenade,
            held_grenade_transform(0.0),
            Visibility::Hidden,
            Children::spawn(SpawnIter(grenades.clone().into_iter().enumerate().map(|(kind, scene)| {
                (HeldGrenadeModel(kind as u8), WorldAssetRoot(scene), Visibility::Hidden)
            }))),
        )],
    ));

    let hill_materials = [
        Color::srgba(0.9, 0.9, 0.9, 0.04),
        BLUE.with_alpha(0.11),
        RED.with_alpha(0.11),
        Color::srgba(1.0, 0.8, 0.1, 0.11),
    ]
    .map(|color| {
        materials.add(StandardMaterial {
            base_color: color,
            alpha_mode: AlphaMode::Blend,
            unlit: true,
            // Visible from the inside too.
            cull_mode: None,
            double_sided: true,
            ..default()
        })
    });

    commands.insert_resource(SharedAssets {
        hill_mesh: meshes.add(Cylinder::new(HILL_RADIUS, HILL_HEIGHT)),
        hill_materials,
        sphere: sphere.clone(),
        cube,
        tracer,
        enemy_tracer,
        explosion,
        flash,
        grenades: grenades.clone(),
        thrown_knife,
        pad,
        cable,
        armor,
        armor_base,
        dark,
        ally_outline,
    });
}

const HILL_HEIGHT: f32 = 12.0;

fn gun_part(part: ViewModelPart, cube: &Handle<Mesh>, material: &Handle<StandardMaterial>) -> impl Bundle {
    (
        part,
        Mesh3d(cube.clone()),
        MeshMaterial3d(material.clone()),
        NotShadowCaster,
    )
}

/// The hill's column is shown in king of the hill, in the colour of whoever
/// holds it: us or the enemy.
fn show_hill(
    session: Res<Session>,
    assets: Res<SharedAssets>,
    mut zone: Query<(&mut Visibility, &mut MeshMaterial3d<StandardMaterial>), With<HillZone>>,
) {
    for (mut visibility, mut material) in &mut zone {
        let wanted = if session.mode == MODE_HILL {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        };
        if *visibility != wanted {
            *visibility = wanted;
        }
        let shade = match session.hill() {
            HILL_EMPTY => 0,
            HILL_CONTESTED => 3,
            held => 1 + ((held - HILL_HELD) ^ session.team_of(session.my_id)) as usize & 1,
        };
        let holder = &assets.hill_materials[shade];
        if material.0 != *holder {
            material.0 = holder.clone();
        }
    }
}

/// Armor pickups spin and bob while they are there, and vanish while taken.
fn show_armor(
    time: Res<Time>,
    session: Res<Session>,
    map: Res<GameMap>,
    mut pickups: Query<(&ArmorPickup, &mut Transform, &mut Visibility)>,
) {
    let t = time.elapsed_secs();
    for (pickup, mut transform, mut visibility) in &mut pickups {
        let taken = session.armor_taken & (1 << (pickup.0 % 32)) != 0;
        let wanted = if taken { Visibility::Hidden } else { Visibility::Inherited };
        if *visibility != wanted {
            *visibility = wanted;
        }
        let Some(spot) = map.0.armor_spots.get(pickup.0) else {
            continue;
        };
        // Each one a little out of step with the others.
        let phase = t * 2.0 + pickup.0 as f32;
        transform.translation = *spot + Vec3::Y * (0.75 + 0.12 * phase.sin());
        transform.rotation = Quat::from_rotation_y(t * 1.8 + pickup.0 as f32);
    }
}

/// Fires waver: a slow swell with a quick tremble on it.
fn waver(time: Res<Time>, mut fires: Query<(&Fire, &mut PointLight)>) {
    let t = time.elapsed_secs();
    for (fire, mut light) in &mut fires {
        let p = fire.phase;
        let swell = (t * 2.3 + p).sin() * 0.5 + (t * 5.1 + p * 1.7).sin() * 0.3;
        let tremble = (t * 13.0 + p * 2.9).sin() * (t * 7.7 + p).sin() * 0.2;
        light.intensity = fire.power * (1.0 + 0.22 * (swell + tremble));
    }
}

/// Replaces the scenery whenever the map changes (and builds it the first time).
fn build_map(
    mut commands: Commands,
    map: Res<GameMap>,
    assets: Res<SharedAssets>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    (mut meshes, mut images, mut textured): (ResMut<Assets<Mesh>>, ResMut<Assets<Image>>, ResMut<Textured>),
    old: Query<Entity, With<MapGeometry>>,
) {
    for entity in &old {
        commands.entity(entity).despawn();
    }

    // One material per distinct colour.
    let mut block_materials: Vec<([f32; 3], Handle<StandardMaterial>)> = Vec::new();
    let mut material_for = |color: [f32; 3]| -> Handle<StandardMaterial> {
        match block_materials.iter().find(|(c, _)| *c == color) {
            Some((_, handle)) => handle.clone(),
            None => {
                let [r, g, b] = color;
                let mut material = StandardMaterial {
                    base_color: Color::srgb(r, g, b),
                    perceptual_roughness: 0.9,
                    ..default()
                };
                // A lit window, a fire: it shows in the dark.
                if let Some((_, glow)) = map.0.glows.iter().find(|(c, _)| *c == color) {
                    material.emissive = Color::srgb(r, g, b).to_linear() * *glow;
                }
                // A map made in Blender names its textures; the rest go by colour.
                let named = map.0.textures.iter().find(|(c, _)| *c == color).and_then(|(_, name)| crate::textures::named(name));
                let (pattern, tile) = named.unwrap_or_else(|| block_look(color));
                textured.dress(&mut material, pattern, tile, &mut images);
                let handle = materials.add(material);
                block_materials.push((color, handle.clone()));
                handle
            }
        }
    };
    for block in map.0.blocks.iter().filter(|b| b.visible) {
        let material = material_for(block.color);
        // A mesh of its own, so its texture is in metres and meets its
        // neighbours'.
        commands.spawn((
            MapGeometry,
            Mesh3d(meshes.add(block_mesh(block.min, block.max))),
            MeshMaterial3d(material),
            Transform::from_translation((block.min + block.max) / 2.0),
        ));
    }
    // The ramps of a colour are one mesh, in pieces of the map so that what
    // is out of sight is not drawn.
    const PIECE: f32 = 48.0;
    let mut pieces: Vec<(([f32; 3], i32, i32), Vec<&crate::ramp::Ramp>)> = Vec::new();
    for ramp in map.0.ramps.iter().filter(|ramp| ramp.visible) {
        let middle = (ramp.min + ramp.max) / 2.0;
        let key = (ramp.color, (middle.x / PIECE).floor() as i32, (middle.z / PIECE).floor() as i32);
        match pieces.iter_mut().find(|(known, _)| *known == key) {
            Some((_, ramps)) => ramps.push(ramp),
            None => pieces.push((key, vec![ramp])),
        }
    }
    for ((color, ..), ramps) in pieces {
        let material = material_for(color);
        let mut piece = commands.spawn((MapGeometry, Mesh3d(meshes.add(ramps_mesh(ramps))), MeshMaterial3d(material), Transform::default()));
        // What glows casts no shadow of its own light.
        if map.0.glows.iter().any(|(c, _)| *c == color) {
            piece.insert(NotShadowCaster);
        }
    }

    for (index, lamp) in map.0.lamps.iter().enumerate() {
        let [r, g, b] = lamp.color;
        let color = Color::srgb(r, g, b);
        if let Some(cone) = lamp.cone {
            // A spot lamp: `fog.rs` has it cast shadows and light the fog.
            let up = if cone.towards.y.abs() > 0.99 { Vec3::X } else { Vec3::Y };
            commands.spawn((
                MapGeometry,
                MapLamp,
                SpotLight {
                    color,
                    intensity: lamp.power,
                    range: lamp.range,
                    outer_angle: cone.outer,
                    inner_angle: cone.inner,
                    ..default()
                },
                Transform::from_translation(lamp.pos).looking_to(cone.towards, up),
            ));
            continue;
        }
        let mut light = commands.spawn((
            MapGeometry,
            MapLamp,
            PointLight {
                color,
                intensity: lamp.power,
                range: lamp.range,
                ..default()
            },
            Transform::from_translation(lamp.pos),
        ));
        if lamp.flicker {
            light.insert(Fire {
                power: lamp.power,
                phase: index as f32 * 2.4,
            });
        }
    }

    for pad in &map.0.pads {
        commands.spawn((
            MapGeometry,
            Mesh3d(assets.cube.clone()),
            MeshMaterial3d(assets.pad.clone()),
            Transform::from_translation(pad.center + Vec3::Y * 0.03).with_scale(Vec3::new(
                pad.half_size * 2.0,
                0.06,
                pad.half_size * 2.0,
            )),
            NotShadowCaster,
        ));

        // Arrow pads get two dark chevrons pointing where they throw you.
        let Some(dir) = pad.direction() else {
            continue;
        };
        const ARM: f32 = 0.7;
        for tip in [0.5, -0.1] {
            let tip = pad.center + dir * tip * pad.half_size + Vec3::Y * 0.07;
            for angle in [std::f32::consts::FRAC_PI_4, -std::f32::consts::FRAC_PI_4] {
                let arm = Quat::from_rotation_y(angle) * dir;
                commands.spawn((
                    MapGeometry,
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(assets.dark.clone()),
                    Transform::from_translation(tip - arm * ARM / 2.0)
                        .looking_to(arm, Vec3::Y)
                        .with_scale(Vec3::new(0.18, 0.02, ARM)),
                    NotShadowCaster,
                ));
            }
        }
    }

    // Ziplines: the cable, and a pole under each end that has one, on a
    // foot plate.
    for line in &map.0.ziplines {
        let (dir, length) = (line.dir(), line.length());
        commands.spawn((
            MapGeometry,
            Mesh3d(assets.cube.clone()),
            MeshMaterial3d(assets.cable.clone()),
            Transform::from_translation((line.ends[0] + line.ends[1]) / 2.0)
                .looking_to(dir, Vec3::Y)
                .with_scale(Vec3::new(CABLE, CABLE, length)),
            NotShadowCaster,
        ));
        for (end, pole) in line.ends.iter().zip(line.poles) {
            // The fixing the cable ends in.
            commands.spawn((
                MapGeometry,
                Mesh3d(assets.cube.clone()),
                MeshMaterial3d(assets.dark.clone()),
                Transform::from_translation(*end).looking_to(dir, Vec3::Y).with_scale(Vec3::new(0.22, 0.22, 0.4)),
            ));
            if pole > 0.0 {
                commands.spawn((
                    MapGeometry,
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(assets.dark.clone()),
                    Transform::from_translation(*end - Vec3::Y * (pole / 2.0 - 0.1)).with_scale(Vec3::new(POLE, pole + 0.2, POLE)),
                ));
                commands.spawn((
                    MapGeometry,
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(assets.dark.clone()),
                    Transform::from_translation(*end - Vec3::Y * pole).with_scale(Vec3::new(POLE * 2.5, 0.12, POLE * 2.5)),
                ));
            }
        }
    }

    // A course's start line, checkpoints and finish, and a finish to run for
    // on a map with no course: a glowing frame round each, with a faint
    // curtain across it.
    {
        let mut gate = |zone: &crate::course::Zone, forward: f32, color: LinearRgba| {
            let frame = materials.add(StandardMaterial {
                base_color: Color::BLACK,
                emissive: color * 4.0,
                ..default()
            });
            let curtain = materials.add(StandardMaterial {
                base_color: Color::LinearRgba(color.with_alpha(0.08)),
                emissive: color * 0.25,
                alpha_mode: AlphaMode::Blend,
                unlit: true,
                cull_mode: None,
                ..default()
            });
            let turn = Quat::from_rotation_y(zone.yaw);
            let center = zone.center + turn * Vec3::NEG_Z * zone.half.z * forward;
            let (across, up) = (turn * Vec3::X * zone.half.x, Vec3::Y * zone.half.y);
            const BAR: f32 = 0.35;
            let bars = [
                (center + up, Vec3::new(zone.half.x * 2.0 + BAR, BAR, BAR)),
                (center - up, Vec3::new(zone.half.x * 2.0 + BAR, BAR, BAR)),
                (center + across, Vec3::new(BAR, zone.half.y * 2.0, BAR)),
                (center - across, Vec3::new(BAR, zone.half.y * 2.0, BAR)),
            ];
            for (at, size) in bars {
                commands.spawn((
                    MapGeometry,
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(frame.clone()),
                    Transform::from_translation(at).with_rotation(turn).with_scale(size),
                    NotShadowCaster,
                ));
            }
            commands.spawn((
                MapGeometry,
                Mesh3d(assets.cube.clone()),
                MeshMaterial3d(curtain),
                Transform::from_translation(center)
                    .with_rotation(turn)
                    .with_scale(Vec3::new(zone.half.x * 2.0, zone.half.y * 2.0, 0.02)),
                NotShadowCaster,
            ));
        };
        const FINISH: LinearRgba = LinearRgba::rgb(1.0, 0.75, 0.15);
        if let Some(course) = &map.0.course {
            // The start's front, where you leave it.
            gate(&course.start, 1.0, LinearRgba::rgb(0.2, 1.0, 0.35));
            for (zone, _) in &course.gates {
                gate(zone, 0.0, LinearRgba::rgb(0.2, 0.75, 1.0));
            }
            gate(&course.finish, 0.0, FINISH);
        }
        if let Some(zone) = map.0.zone(crate::custom::FINISH_ZONE) {
            gate(zone, 0.0, FINISH);
        }
    }

    for (index, spot) in map.0.armor_spots.iter().enumerate() {
        commands.spawn((
            MapGeometry,
            Mesh3d(assets.cube.clone()),
            MeshMaterial3d(assets.armor_base.clone()),
            Transform::from_translation(*spot + Vec3::Y * 0.02).with_scale(Vec3::new(1.1, 0.04, 1.1)),
            NotShadowCaster,
        ));
        // A chest plate: a thick slab with a raised strip down the middle.
        commands.spawn((
            MapGeometry,
            ArmorPickup(index),
            Transform::from_translation(*spot + Vec3::Y * 0.75),
            Visibility::Inherited,
            children![
                (
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(assets.armor.clone()),
                    Transform::from_scale(Vec3::new(0.6, 0.7, 0.14)),
                    NotShadowCaster,
                ),
                (
                    Mesh3d(assets.cube.clone()),
                    MeshMaterial3d(assets.dark.clone()),
                    Transform::from_scale(Vec3::new(0.12, 0.72, 0.18)),
                    NotShadowCaster,
                ),
            ],
        ));
    }

    commands.spawn((
        MapGeometry,
        HillZone,
        Mesh3d(assets.hill_mesh.clone()),
        MeshMaterial3d(assets.hill_materials[0].clone()),
        Transform::from_translation(map.0.hill + Vec3::Y * HILL_HEIGHT / 2.0),
        NotShadowCaster,
        Visibility::Hidden,
    ));
}
