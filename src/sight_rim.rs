//! A red rim round enemies while we aim through a sight, drawn only inside
//! the sight's window: the glass of a reflex, 2x or 3x sight, or the lens of
//! the scope. Like the teammates' outline (`remote.rs`) it is the inside of a
//! copy of the body and head a little larger than them. It stands out a set
//! distance from them, so it thins with distance like they do, but never to
//! less than a pixel and a half, so it still shows at range. It is depth
//! tested: nobody behind cover is given away.

use bevy::{
    asset::embedded_asset,
    camera::{CameraUpdateSystems, primitives::Aabb},
    mesh::MeshVertexBufferLayoutRef,
    pbr::{MaterialPipeline, MaterialPipelineKey},
    prelude::*,
    render::render_resource::{AsBindGroup, Face, RenderPipelineDescriptor, ShaderType, SpecializedMeshPipelineError},
    shader::ShaderRef,
    transform::TransformSystems,
};

use crate::{
    AppState,
    net::Session,
    paint::{BODY_HEIGHT, BODY_RADIUS, HEAD_RADIUS},
    player::{LocalPlayer, PlayerSystems},
    protocol::PlayerId,
    remote::RemoteSystems,
    ui::SCOPE_LENS_RIM,
    weapons::sight,
    world::{MainCamera, ViewModel},
};

/// How far the rim stands out from them, in metres (about 4 pixels at 1440p
/// for somebody 9 m away through a 2x sight)...
const RIM_WIDTH: f32 = 0.02;
/// ...but never less than this many pixels, however far off they are.
const RIM_MIN_PIXELS: f32 = 1.5;
/// Its colour fully aimed: a strong red, nearly opaque, that holds up on a
/// bright wall or sky.
const RIM_COLOR: LinearRgba = LinearRgba::new(1.0, 0.02, 0.01, 0.9);
/// The name of the node in each sight's model (`art/sights.py`) that is the
/// window seen through.
const GLASS: &str = "Glass";

pub struct SightRimPlugin;

impl Plugin for SightRimPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "sight_rim.wgsl");
        app.add_plugins(MaterialPlugin::<RimMaterial>::default())
            .add_systems(Startup, make_material)
            .add_systems(
                Update,
                size_rims
                    .after(RemoteSystems)
                    .after(PlayerSystems::Camera)
                    .run_if(in_state(AppState::Playing)),
            )
            .add_systems(
                PostUpdate,
                mask_rims
                    .after(TransformSystems::Propagate)
                    .after(CameraUpdateSystems)
                    .run_if(in_state(AppState::Playing)),
            );
    }
}

/// The one material every enemy's rim wears: its colour and the window it
/// shows in change with our aim.
#[derive(Resource)]
pub struct Rims(pub Handle<RimMaterial>);

/// One of a remote player's two rims: on the body, or on the head.
#[derive(Component)]
pub struct EnemyRim {
    pub id: PlayerId,
    pub head: bool,
}

#[derive(Asset, TypePath, AsBindGroup, Clone)]
pub struct RimMaterial {
    #[uniform(0)]
    rim: RimUniform,
}

#[derive(ShaderType, Clone, Copy, Default, PartialEq)]
struct RimUniform {
    color: LinearRgba,
    /// The window's centre (xy) and half its size (zw), in pixels of the view.
    window: Vec4,
    /// The radius of its corners, in pixels.
    corner: f32,
}

impl Material for RimMaterial {
    fn fragment_shader() -> ShaderRef {
        "embedded://shitshooter/sight_rim.wgsl".into()
    }

    fn alpha_mode(&self) -> AlphaMode {
        AlphaMode::Blend
    }

    fn enable_prepass() -> bool {
        false
    }

    fn enable_shadows() -> bool {
        false
    }

    // Only the inside of the larger copy is drawn: the body hides all of it
    // but the rim round its edge.
    fn specialize(
        _pipeline: &MaterialPipeline,
        descriptor: &mut RenderPipelineDescriptor,
        _layout: &MeshVertexBufferLayoutRef,
        _key: MaterialPipelineKey<Self>,
    ) -> Result<(), SpecializedMeshPipelineError> {
        descriptor.primitive.cull_mode = Some(Face::Front);
        Ok(())
    }
}

fn make_material(mut commands: Commands, mut materials: ResMut<Assets<RimMaterial>>) {
    let handle = materials.add(RimMaterial {
        rim: RimUniform::default(),
    });
    commands.insert_resource(Rims(handle));
}

/// How strongly enemies are rimmed, 0 -> 1 as we aim through a sight: through
/// the scope once its lens is up, through the others as the gun comes up.
fn strength(player: &LocalPlayer) -> f32 {
    if sight(player.sight_id()).overlay {
        player.scope_view()
    } else {
        player.sight_view()
    }
}

/// Shows the rims on enemies while we aim through a sight, each grown to
/// stand out by `RIM_WIDTH` of the view from where we see it.
fn size_rims(
    session: Res<Session>,
    player: Res<LocalPlayer>,
    camera: Single<(&Camera, &Transform, &Projection), With<MainCamera>>,
    mut rims: Query<(&EnemyRim, &ChildOf, &GlobalTransform, &mut Transform, &mut Visibility), Without<MainCamera>>,
    parents: Query<&Transform, (Without<EnemyRim>, Without<MainCamera>)>,
) {
    let (camera, eye, projection) = *camera;
    let height = camera.physical_viewport_size().map_or(1080.0, |size| size.y as f32);
    let fov = match projection {
        Projection::Perspective(perspective) => perspective.fov,
        _ => 1.0,
    };
    let shown = strength(&player) > 0.0;
    for (rim, parent, global, mut transform, mut visibility) in &mut rims {
        let enemy = session.enemies(session.my_id, rim.id);
        visibility.set_if_neq(if shown && enemy {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
        if !(shown && enemy) {
            continue;
        }
        let distance = global.translation().distance(eye.translation);
        // How many metres one pixel covers out there.
        let pixel = 2.0 * distance * (fov / 2.0).tan() / height;
        let width = RIM_WIDTH.max(RIM_MIN_PIXELS * pixel);
        let scale = if rim.head {
            Vec3::splat((HEAD_RADIUS + width) / HEAD_RADIUS)
        } else {
            // The body is squashed while they crouch: its rim is not.
            let squash = parents.get(parent.parent()).map_or(1.0, |body| body.scale.y);
            let half = BODY_HEIGHT / 2.0 * squash;
            let side = (BODY_RADIUS + width) / BODY_RADIUS;
            Vec3::new(side, (half + width) / half, side)
        };
        if transform.scale != scale {
            transform.scale = scale;
        }
    }
}

/// Where on the screen the rims may show (the sight's window) and how
/// strongly, from where everything is drawn this frame.
fn mask_rims(
    player: Res<LocalPlayer>,
    rims: Res<Rims>,
    mut materials: ResMut<Assets<RimMaterial>>,
    camera: Single<(&Camera, &GlobalTransform), With<MainCamera>>,
    view_model: Single<Entity, With<ViewModel>>,
    descendants: Query<&Children>,
    names: Query<&Name>,
    parts: Query<(&GlobalTransform, &Aabb, &InheritedVisibility)>,
) {
    let (camera, eye) = *camera;
    let Some(size) = camera.physical_viewport_size().map(|size| size.as_vec2()) else {
        return;
    };
    let window = if sight(player.sight_id()).overlay {
        // The scope's lens: a circle as tall as the screen, in the middle.
        let radius = SCOPE_LENS_RIM * size.y / 2.0;
        Some((size / 2.0, Vec2::splat(radius), radius))
    } else {
        // The glass of the sight on the gun in our hands, as it falls on the
        // screen: every gun and sight hangs under the hand, all but the one
        // in use hidden. The housing round it is drawn in front of anything
        // outside it.
        let mut corners = Vec::new();
        let glasses = descendants
            .iter_descendants(*view_model)
            .filter(|entity| names.get(*entity).is_ok_and(|name| name.as_str() == GLASS));
        for glass in glasses {
            for part in std::iter::once(glass).chain(descendants.iter_descendants(glass)) {
                let Ok((global, aabb, visible)) = parts.get(part) else {
                    continue;
                };
                if !visible.get() {
                    continue;
                }
                let (center, half) = (Vec3::from(aabb.center), Vec3::from(aabb.half_extents));
                for i in 0..8 {
                    let sign = Vec3::new(
                        if i & 1 == 0 { -1.0 } else { 1.0 },
                        if i & 2 == 0 { -1.0 } else { 1.0 },
                        if i & 4 == 0 { -1.0 } else { 1.0 },
                    );
                    if let Some(ndc) = camera.world_to_ndc(eye, global.transform_point(center + half * sign)) {
                        corners.push(Vec2::new((ndc.x + 1.0) / 2.0 * size.x, (1.0 - ndc.y) / 2.0 * size.y));
                    }
                }
            }
        }
        let min = corners.iter().copied().reduce(Vec2::min);
        let max = corners.iter().copied().reduce(Vec2::max);
        min.zip(max).map(|(min, max)| {
            let half = (max - min) / 2.0;
            (min + half, half, half.min_element() * 0.3)
        })
    };
    let alpha = if window.is_some() { RIM_COLOR.alpha * strength(&player) } else { 0.0 };
    let (center, half, corner) = window.unwrap_or_default();
    let rim = RimUniform {
        color: RIM_COLOR.with_alpha(alpha),
        window: Vec4::new(center.x, center.y, half.x, half.y),
        corner,
    };
    if materials.get(&rims.0).is_some_and(|material| material.rim != rim)
        && let Some(mut material) = materials.get_mut(&rims.0)
    {
        material.rim = rim;
    }
}
