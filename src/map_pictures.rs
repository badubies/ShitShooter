//! The pictures of the maps made in Blender, on the lobby's match button
//! and map cards. (The built-in maps' are in `assets/ui/maps`.)
//!
//! A picture beside the map's file, `<name>.jpg` or `<name>.png` next to
//! `<name>.json`, is its picture. A map that ships has one, composed with
//! `--map-picture` (`take_ordered_picture`): the game opens the map, puts a
//! camera where it is told, saves what it sees and quits.
//!
//! A map without one (being made, or somebody's own) has its picture taken
//! by the game, the first time it is behind the lobby, by a camera of its
//! own drawing into an image: from above, at a slant, across the map's
//! length, as close as the whole of it fits (`framing`). That picture is
//! kept in a folder beside the settings (`map pictures`), named after a hash
//! of the map's file, so a map exported again has its picture taken again,
//! and a map sent by whoever hosts has one too.
//!
//! `--map-tour` (`take_tour`) is for whoever makes a map, an agent most of
//! all: the same views of any map, with no code written for it. The whole
//! of it from above, each place players come in, each flag, the hill and
//! the finish, and the way on foot between them, with how fast the game
//! draws from each.

use std::{path::PathBuf, sync::Arc};

use bevy::{
    asset::RenderAssetUsages,
    camera::RenderTarget,
    image::{CompressedImageFormats, ImageSampler, ImageType},
    prelude::*,
    render::{
        render_resource::TextureFormat,
        view::{
            ColorGrading, Msaa,
            screenshot::{Screenshot, ScreenshotCaptured},
        },
    },
};

use crate::{
    AppState,
    map::{BUILT_IN, Map, Spawn},
    world::{GameMap, MainCamera},
};

pub struct MapPicturesPlugin;

impl Plugin for MapPicturesPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<MapPictures>()
            .init_resource::<Shot>()
            .add_systems(Update, (keep_up, take_picture).chain().run_if(in_state(AppState::Lobby)))
            .add_systems(OnExit(AppState::Lobby), stop_shot)
            .add_systems(Update, take_ordered_picture.run_if(resource_exists::<PictureOrder>))
            .add_systems(Update, take_tour.run_if(resource_exists::<TourOrder>));
        if let Some(order) = app.world().resource::<crate::LaunchArgs>().map_picture.clone() {
            app.insert_resource(order);
        }
        if let Some(order) = app.world().resource::<crate::LaunchArgs>().map_tour.clone() {
            app.insert_resource(order).init_resource::<Tour>();
        }
    }
}

/// The size of a picture, as the built-in maps' are.
const SIZE: UVec2 = UVec2::new(640, 360);

/// Changed when pictures are taken another way, so they are all taken again.
const STYLE: u64 = 4;

/// How long a map is behind the lobby before its picture is taken (its
/// scenery built, its textures in), and how long between the looks at the
/// picture until two in a row are alike: until then something is still
/// coming in (a shader the GPU had not got ready).
const SETTLE: f32 = 1.0;
const LOOK_EVERY: f32 = 0.4;
/// It is taken after this many looks even if it never settles (a fire
/// flickering hard in front of the camera).
const MOST_LOOKS: u32 = 12;
/// Two looks are alike when their pixels differ by less than this on average
/// (out of 255): mist drifts and fires waver, so they are never the same.
const ALIKE: f32 = 1.5;

/// The picture of each map made in Blender, by its place in `custom.rs`'s
/// list: a handle that stays the same, whose image is filled in once there
/// is one, so whatever shows it shows it.
#[derive(Resource, Default)]
pub struct MapPictures(Vec<Slot>);

struct Slot {
    handle: Handle<Image>,
    /// The map it was last looked up for: its name, and its file (where the
    /// game holds it: a new one is a new file).
    seen: Option<(String, Option<usize>)>,
    /// There is no picture of this file (its hash) yet: take one.
    wanted: Option<u64>,
}

impl MapPictures {
    /// The picture of map `id`: a built-in one's, or one made in Blender's,
    /// filled in when it is known.
    pub fn get(&mut self, id: u8, asset_server: &AssetServer, images: &mut Assets<Image>) -> Option<Handle<Image>> {
        let Some(index) = id.checked_sub(BUILT_IN) else {
            return crate::browser::map_picture(asset_server, id);
        };
        let index = index as usize;
        while self.0.len() <= index {
            self.0.push(Slot {
                handle: images.add(Image::transparent()),
                seen: None,
                wanted: None,
            });
        }
        self.0[index].look_up(index, images);
        Some(self.0[index].handle.clone())
    }
}

impl Slot {
    /// Fills in the picture of the `index`th map made in Blender, if the map
    /// is not the one it was last time.
    fn look_up(&mut self, index: usize, images: &mut Assets<Image>) {
        let Some(name) = crate::custom::name(index) else { return };
        let bytes = crate::custom::bytes(index);
        let seen = Some((name.clone(), bytes.as_ref().map(|bytes| Arc::as_ptr(bytes) as usize)));
        if self.seen == seen {
            return;
        }
        // Another map in this place (another host's): not this one's picture.
        if self.seen.as_ref().is_some_and(|(old, _)| *old != name) {
            images.insert(&self.handle, Image::transparent()).ok();
        }
        self.seen = seen;
        self.wanted = None;
        if let Some(file) = crate::custom::path(index) {
            for extension in ["jpg", "png"] {
                if let Some(picture) = read(&file.with_extension(extension)) {
                    images.insert(&self.handle, picture).ok();
                    return;
                }
            }
        }
        // Not sent it yet. (A file exported again keeps the old picture until
        // the new one is taken.)
        let Some(bytes) = bytes else { return };
        let hash = hash(&bytes);
        match cache_file(hash).and_then(|path| read(&path)) {
            Some(picture) => {
                images.insert(&self.handle, picture).ok();
            }
            None => self.wanted = Some(hash),
        }
    }
}

/// A picture file, if there is one and it can be read.
fn read(path: &std::path::Path) -> Option<Image> {
    let bytes = std::fs::read(path).ok()?;
    let extension = path.extension()?.to_str()?;
    Image::from_buffer(
        &bytes,
        ImageType::Extension(extension),
        CompressedImageFormats::NONE,
        true,
        ImageSampler::Default,
        RenderAssetUsages::RENDER_WORLD,
    )
    .inspect_err(|err| warn!("map picture {}: {err}", path.display()))
    .ok()
}

/// FNV-1a over the way pictures are taken and the map's file.
fn hash(bytes: &[u8]) -> u64 {
    let mut hash = 0xcbf2_9ce4_8422_2325u64;
    for byte in STYLE.to_le_bytes().iter().chain(bytes) {
        hash = (hash ^ *byte as u64).wrapping_mul(0x0100_0000_01b3);
    }
    hash
}

/// Where the picture the game took of the file with this hash is kept.
fn cache_file(hash: u64) -> Option<PathBuf> {
    let settings = crate::settings::settings_path()?;
    Some(settings.parent()?.join("map pictures").join(format!("{hash:016x}.jpg")))
}

/// Keeps the pictures up with the maps: a map sent by the host, or read again
/// at the start of a match, is a new file.
fn keep_up(mut pictures: ResMut<MapPictures>, mut images: ResMut<Assets<Image>>) {
    for (index, slot) in pictures.0.iter_mut().enumerate() {
        slot.look_up(index, &mut images);
    }
}

/// The picture being taken: of the map behind the lobby, or the one ordered
/// with `--map-picture`.
#[derive(Resource, Default)]
struct Shot {
    /// The map behind the lobby, if it is one made in Blender built from its
    /// file: its place in the list and its file's hash; and how long it has
    /// been there.
    shown: Option<(usize, u64)>,
    shown_for: f32,
    camera: Option<Entity>,
    target: Handle<Image>,
    /// Until the next look at the picture; one is being looked at.
    look_in: f32,
    looking: bool,
    looks: u32,
    most_looks: u32,
    last: Option<Vec<u8>>,
    /// The picture, once it has settled.
    taken: Option<Image>,
}

impl Shot {
    /// Puts a camera at `from`, drawing into an image `size` big, with the
    /// map's fog and mist as the main camera has them.
    fn start(
        &mut self,
        commands: &mut Commands,
        images: &mut Assets<Image>,
        main: (Option<&DistanceFog>, bool),
        size: UVec2,
        from: Transform,
        fov: f32,
        exposure: f32,
    ) {
        self.stop(commands);
        let (fog, volumetric) = main;
        self.target = images.add(Image::new_target_texture(
            size.x,
            size.y,
            TextureFormat::Rgba8Unorm,
            Some(TextureFormat::Rgba8UnormSrgb),
        ));
        let mut grading = ColorGrading::default();
        grading.global.exposure = exposure;
        let mut camera = commands.spawn((
            Camera3d::default(),
            Camera {
                order: -20,
                ..default()
            },
            RenderTarget::Image(self.target.clone().into()),
            Projection::from(PerspectiveProjection {
                fov,
                aspect_ratio: size.x as f32 / size.y as f32,
                ..default()
            }),
            Msaa::Sample4,
            grading,
            from,
        ));
        if let Some(fog) = fog {
            camera.insert(fog.clone());
        }
        if volumetric {
            camera.insert(bevy::light::VolumetricFog {
                ambient_intensity: 0.0,
                step_count: crate::fog::STEPS,
                ..default()
            });
        }
        self.camera = Some(camera.id());
        self.look_in = LOOK_EVERY;
        self.looking = false;
        self.looks = 0;
        self.last = None;
        self.taken = None;
    }

    fn stop(&mut self, commands: &mut Commands) {
        if let Some(camera) = self.camera.take() {
            commands.entity(camera).despawn();
        }
        self.last = None;
    }

    /// Looks at the picture now and then, until two looks in a row are
    /// alike (or it has looked `most_looks` times): then it is `taken`.
    fn look(&mut self, commands: &mut Commands, time: &Time) {
        let Some(camera) = self.camera else { return };
        self.look_in -= time.delta_secs();
        if self.looking || self.look_in > 0.0 {
            return;
        }
        self.looking = true;
        self.look_in = LOOK_EVERY;
        commands.spawn(Screenshot::image(self.target.clone())).observe(
            move |captured: On<ScreenshotCaptured>, mut commands: Commands, mut shot: ResMut<Shot>| {
                // Taken by a camera that has gone since.
                if shot.camera != Some(camera) {
                    return;
                }
                shot.looking = false;
                shot.looks += 1;
                let pixels = captured.image.data.clone().unwrap_or_default();
                let alike = shot.last.as_ref().is_some_and(|last| difference(last, &pixels) < ALIKE);
                if !alike && shot.looks < shot.most_looks {
                    shot.last = Some(pixels);
                    return;
                }
                shot.stop(&mut commands);
                shot.taken = Some(captured.image.clone());
            },
        );
    }
}

fn take_picture(
    mut commands: Commands,
    time: Res<Time>,
    map: Res<GameMap>,
    mut pictures: ResMut<MapPictures>,
    mut shot: ResMut<Shot>,
    mut images: ResMut<Assets<Image>>,
    // The main camera's fog and mist, for the picture's camera to have too.
    main: Single<(Option<&DistanceFog>, Has<bevy::light::VolumetricFog>), With<MainCamera>>,
) {
    if map.is_changed() {
        shot.stop(&mut commands);
        // The map is built from the file the game has when it changes: one
        // not sent yet is a stand-in until it is.
        shot.shown = map.0.id.checked_sub(BUILT_IN).and_then(|index| {
            let bytes = crate::custom::bytes(index as usize)?;
            Some((index as usize, hash(&bytes)))
        });
        shot.shown_for = 0.0;
    }
    let Some((index, hash)) = shot.shown else { return };
    shot.shown_for += time.delta_secs();
    let wanted = pictures.0.get(index).is_some_and(|slot| slot.wanted == Some(hash));
    if !wanted {
        shot.stop(&mut commands);
        return;
    }
    if let Some(taken) = shot.taken.take() {
        let Ok(picture) = taken.try_into_dynamic() else { return };
        let mut picture = picture.to_rgb8();
        brighten(&mut picture);
        if let Some(path) = cache_file(hash) {
            let saved = path.parent().map_or(Ok(()), std::fs::create_dir_all).map_err(|err| err.to_string());
            match saved.and_then(|()| picture.save(&path).map_err(|err| err.to_string())) {
                Ok(()) => info!("map picture of {} taken: {}", crate::map::name(BUILT_IN + index as u8), path.display()),
                Err(err) => warn!("map picture {}: {err}", path.display()),
            }
        }
        let slot = &mut pictures.0[index];
        slot.wanted = None;
        images.insert(&slot.handle, Image::from_dynamic(picture.into(), true, RenderAssetUsages::RENDER_WORLD)).ok();
        return;
    }
    if shot.camera.is_none() {
        if shot.shown_for >= SETTLE {
            shot.most_looks = MOST_LOOKS;
            let main = *main;
            shot.start(&mut commands, &mut images, main, SIZE, framing(&map.0), crate::player::BASE_FOV, 0.0);
        }
        return;
    }
    shot.look(&mut commands, &time);
}

// ---------------------------------------------------------------- --map-picture

/// A picture of a map from where it is asked for (`--map-picture`), to ship
/// with it: the game opens the map, puts a camera there, waits for the
/// picture to settle, saves it and quits.
#[derive(Resource, Clone, Debug)]
pub struct PictureOrder {
    pub file: PathBuf,
    pub map: u8,
    pub mode: u8,
    /// Where from and where at, in the game's metres (Y up).
    pub from: Vec3,
    pub at: Vec3,
    /// The height of the picture's view, in radians.
    pub fov: f32,
    /// Brighter (or darker) by this many stops.
    pub exposure: f32,
}

/// Drawn twice as big as it is saved, and shrunk, for smooth edges.
const ORDER_SCALE: u32 = 2;
/// A shipped picture is looked at longer before it is taken, as it is kept.
const ORDER_SETTLE: f32 = 2.5;
const ORDER_MOST_LOOKS: u32 = 30;

fn take_ordered_picture(
    mut commands: Commands,
    time: Res<Time>,
    order: Res<PictureOrder>,
    mut map: ResMut<GameMap>,
    mut shot: ResMut<Shot>,
    mut images: ResMut<Assets<Image>>,
    // The main camera's fog and mist, for the picture's camera to have too.
    main: Single<(Option<&DistanceFog>, Has<bevy::light::VolumetricFog>), With<MainCamera>>,
    mut exit: MessageWriter<AppExit>,
) {
    if map.0.id != order.map {
        map.0 = crate::map::Map::for_game(order.map, order.mode);
        shot.shown_for = 0.0;
        return;
    }
    shot.shown_for += time.delta_secs();
    if let Some(taken) = shot.taken.take() {
        let result = save_order(taken, &order.file);
        match &result {
            Ok(()) => println!("[map-picture] {} saved: {}", crate::map::name(order.map), order.file.display()),
            Err(err) => eprintln!("[map-picture] error: {}: {err}", order.file.display()),
        }
        exit.write(if result.is_ok() { AppExit::Success } else { AppExit::error() });
        return;
    }
    if shot.camera.is_none() {
        if shot.shown_for >= ORDER_SETTLE {
            shot.most_looks = ORDER_MOST_LOOKS;
            let from = Transform::from_translation(order.from).looking_at(order.at, Vec3::Y);
            let main = *main;
            shot.start(&mut commands, &mut images, main, SIZE * ORDER_SCALE, from, order.fov, order.exposure);
        }
        return;
    }
    shot.look(&mut commands, &time);
}

// ---------------------------------------------------------------- --map-tour

/// A tour of a map (`--map-tour <dir> --map <name>`): pictures of it from
/// every place that matters, saved into `dir` with a list of them
/// (`tour.txt`), and the game quits.
#[derive(Resource, Clone, Debug)]
pub struct TourOrder {
    pub dir: PathBuf,
    pub map: u8,
    pub mode: u8,
}

/// One stop of a tour: what it shows, in a word or two, and the camera.
struct Stop {
    name: String,
    from: Vec3,
    at: Vec3,
    /// Straight down, with north (-z) at the top.
    plan: bool,
}

#[derive(Resource, Default)]
struct Tour {
    stops: Option<Vec<Stop>>,
    next: usize,
    /// Frames drawn at this stop, and over how long.
    frames: (u32, f32),
    /// What `tour.txt` says of each stop, and how fast it drew.
    lines: Vec<(String, f32)>,
}

/// A tour's pictures are this big: enough to look round in.
const TOUR_SIZE: UVec2 = UVec2::new(1280, 720);
/// A stop is no more looked at than this before its picture is taken.
const TOUR_MOST_LOOKS: u32 = 6;
/// A stop that draws slower than this share of the tour's middle rate has
/// too much in view. (The rate is the tour's own camera's, which draws more
/// finely than the game does and is slower for it: it tells one stop from
/// another, and one map from another on the same machine, not what a
/// player gets.)
const TOUR_SLOW: f32 = 0.6;
/// A stop this often along the way on foot from one place to the next.
const STRIDE: f32 = 30.0;

/// Where a tour of `map` stops: the whole of it from above, straight down
/// and at a slant; each place players come in (one of each cluster of
/// spawns) and what they see from there; each flag, the hill and the finish
/// from the air; and along the way on foot from where the first comes in
/// to each of them.
fn tour_stops(map: &Map) -> Vec<Stop> {
    use crate::map::{PLAYER_HALF, STAND_EYE, look_dir};
    let mut stops = Vec::new();
    let slanted = framing(map);
    let middle = {
        let [lo, hi] = map.bounds;
        let flat = (lo + hi) / 2.0;
        Vec3::new(flat.x, map.ground(flat.x, flat.y).unwrap_or(slanted.translation.y.min(0.0)), flat.y)
    };
    // Straight down on the middle, from as high as all of it fits.
    let [lo, hi] = map.bounds;
    let half = ((hi.x - lo.x) / 2.0 / (SIZE.x as f32 / SIZE.y as f32)).max((hi.y - lo.y) / 2.0) + 14.0;
    let above = middle + Vec3::Y * (half / HALF_FOV.tan()).max(20.0);
    stops.push(Stop { name: "above".into(), from: above, at: middle, plan: true });
    stops.push(Stop { name: "overview".into(), from: slanted.translation, at: slanted.translation + slanted.forward() * 10.0, plan: false });

    let eye = |spawn: &Spawn| spawn.pos + Vec3::Y * (STAND_EYE - PLAYER_HALF.y);
    let look = |stops: &mut Vec<Stop>, name: String, spawn: &Spawn| {
        stops.push(Stop { name, from: eye(spawn), at: eye(spawn) + look_dir(spawn.yaw, -0.03) * 10.0, plan: false });
    };
    // From the air, out from the middle and a little round: looking in at
    // a place with the map behind it.
    let over = |place: Vec3, back: f32, up: f32| {
        let out = (place - middle).with_y(0.0).normalize_or(Vec3::Z);
        place + (out + Vec3::new(out.z, 0.0, -out.x) * 0.5) * back + Vec3::Y * up
    };
    // Where anybody comes in: one of each cluster of spawns.
    let mut seen: Vec<Vec3> = Vec::new();
    let based: Vec<&Spawn> = map.bases.iter().flatten().collect();
    for spawn in map.spawns.iter().filter(|spawn| !based.iter().any(|other| other.pos == spawn.pos)) {
        if map.flags.iter().any(|flag| flag.spawns.iter().any(|other| other.pos == spawn.pos)) || seen.iter().any(|other| other.distance(spawn.pos) < 12.0) {
            continue;
        }
        seen.push(spawn.pos);
        look(&mut stops, format!("spawn {}", seen.len()), spawn);
    }
    for (role, spawn) in &map.posts {
        look(&mut stops, format!("spawn {role}"), spawn);
    }
    for (team, base) in map.bases.iter().enumerate().filter(|(_, base)| !base.is_empty()) {
        let name = ["blue", "red"][team];
        let yard = base.iter().map(|spawn| spawn.pos).sum::<Vec3>() / base.len() as f32;
        stops.push(Stop { name: format!("base {name} from the air"), from: over(yard, 34.0, 26.0), at: yard, plan: false });
        look(&mut stops, format!("base {name} first spawn"), &base[0]);
        look(&mut stops, format!("base {name} last spawn"), &base[base.len() - 1]);
    }
    for flag in &map.flags {
        stops.push(Stop { name: format!("flag {} from the air", flag.name), from: over(flag.pos, 42.0, 26.0), at: flag.pos, plan: false });
        if let Some(spawn) = flag.spawns.first() {
            look(&mut stops, format!("flag {} first spawn", flag.name), spawn);
        }
    }
    let hill = (map.hill != Vec3::ZERO && !map.flags.iter().any(|flag| flag.pos.distance(map.hill) < 5.0)).then_some(map.hill);
    if let Some(hill) = hill {
        stops.push(Stop { name: "hill from the air".into(), from: over(hill, 30.0, 20.0), at: hill, plan: false });
    }
    let finish = map.zone(crate::custom::FINISH_ZONE).map(|zone| zone.center).or(map.course.as_ref().map(|course| course.finish.center));
    if let Some(finish) = finish {
        stops.push(Stop { name: "finish from the air".into(), from: over(finish, 30.0, 20.0), at: finish, plan: false });
    }
    if let Some(course) = &map.course {
        for (index, (gate, _)) in course.gates.iter().enumerate() {
            stops.push(Stop { name: format!("checkpoint {} from the air", index + 1), from: over(gate.center, 40.0, 24.0), at: gate.center, plan: false });
        }
        return stops;
    }

    // The way on foot from where the first comes in to each of those, a
    // stop every so far, looking where the way goes.
    let start = map.bases[0].first().or(map.spawns.first()).map(|spawn| spawn.pos - Vec3::Y * PLAYER_HALF.y);
    let mut goals: Vec<(String, Vec3)> = map.flags.iter().map(|flag| (format!("flag {}", flag.name), flag.spawns.first().map_or(flag.pos, |spawn| spawn.pos - Vec3::Y * PLAYER_HALF.y))).collect();
    goals.extend(hill.map(|hill| ("the hill".to_string(), hill)));
    goals.extend(finish.map(|finish| ("the finish".to_string(), finish)));
    if let Some(spawn) = map.bases[1].first() {
        goals.push(("base red".to_string(), spawn.pos - Vec3::Y * PLAYER_HALF.y));
    }
    let Some(mut from) = start else { return stops };
    if goals.is_empty() {
        return stops;
    }
    let nav = crate::nav::NavGrid::new(map);
    // Feet on whatever is under a point of the way.
    let floor = |at: Vec3| {
        let top = at + Vec3::Y * 2.0;
        top - Vec3::Y * map.raycast(top, Vec3::NEG_Y, 8.0).unwrap_or(2.0)
    };
    for (name, goal) in goals {
        let Some(way) = nav.path(map, from, goal) else {
            stops.push(Stop { name: format!("NO WAY ON FOOT to {name}"), from: over(goal, 30.0, 20.0), at: goal, plan: false });
            continue;
        };
        let mut line = vec![from];
        line.extend(way);
        let mut walked = STRIDE / 2.0;
        let mut count = 0;
        for pair in line.windows(2) {
            let (a, b) = (pair[0], pair[1]);
            let length = (b - a).with_y(0.0).length();
            // Not right at its end: there is a view of that already.
            while walked < length && (b != goal || length - walked > 6.0) {
                let feet = floor(a.lerp(b, walked / length));
                let ahead = floor(b);
                let towards = (ahead - feet).with_y(0.0).normalize_or(Vec3::Z);
                count += 1;
                stops.push(Stop {
                    name: format!("way to {name} {count}"),
                    from: feet + Vec3::Y * STAND_EYE,
                    at: feet + Vec3::Y * (STAND_EYE - 0.3) + towards * 10.0,
                    plan: false,
                });
                walked += STRIDE;
            }
            walked -= length;
        }
        from = goal;
    }
    stops
}

fn take_tour(
    mut commands: Commands,
    time: Res<Time>,
    order: Res<TourOrder>,
    mut tour: ResMut<Tour>,
    mut map: ResMut<GameMap>,
    mut shot: ResMut<Shot>,
    mut images: ResMut<Assets<Image>>,
    // The main camera's fog and mist, for the tour's camera to have too. It
    // draws nothing meanwhile, so the frame rate is the tour's view's.
    main: Single<(Option<&DistanceFog>, Has<bevy::light::VolumetricFog>, &mut Camera), With<MainCamera>>,
    mut exit: MessageWriter<AppExit>,
) {
    let (fog, volumetric, mut main_camera) = main.into_inner();
    if map.0.id != order.map || tour.stops.is_none() {
        if map.0.id != order.map {
            map.0 = Map::for_game(order.map, order.mode);
        }
        tour.stops = Some(tour_stops(&map.0));
        shot.shown_for = 0.0;
        if let Err(err) = std::fs::create_dir_all(&order.dir) {
            eprintln!("[map-tour] error: {}: {err}", order.dir.display());
            exit.write(AppExit::error());
        }
        return;
    }
    shot.shown_for += time.delta_secs();
    let count = tour.stops.as_ref().map_or(0, Vec::len);
    if tour.next >= count {
        let name = crate::map::name(order.map);
        let solids = map.0.ramps.len() + map.0.blocks.len();
        let mut rates: Vec<f32> = tour.lines.iter().map(|(_, rate)| *rate).collect();
        rates.sort_by(f32::total_cmp);
        let middle = rates.get(rates.len() / 2).copied().unwrap_or(0.0);
        let slow: Vec<&str> = tour.lines.iter().filter(|(_, rate)| *rate < middle * TOUR_SLOW).map(|(line, _)| line.split(':').next().unwrap_or(line)).collect();
        let mut text = format!(
            "{name} in {}: {count} pictures, {solids} solids, {} models, {middle:.0} frames a second at the middle stop (the tour's camera's, not a player's)\n",
            crate::modes::name(order.mode).to_lowercase(),
            map.0.props.len()
        );
        for (line, rate) in &tour.lines {
            text += &format!("{line}{}\n", if *rate < middle * TOUR_SLOW { " SLOW" } else { "" });
        }
        let file = order.dir.join("tour.txt");
        if let Err(err) = std::fs::write(&file, text) {
            eprintln!("[map-tour] error: {}: {err}", file.display());
        }
        println!("[map-tour] {name}: {count} pictures in {}, {middle:.0} frames a second at the middle stop", order.dir.display());
        if !slow.is_empty() {
            println!("[map-tour] much slower than the rest: {}", slow.join(", "));
        }
        exit.write(AppExit::Success);
        return;
    }
    if shot.camera.is_some() {
        tour.frames.0 += 1;
        tour.frames.1 += time.delta_secs();
    }
    if let Some(taken) = shot.taken.take() {
        let stop = &tour.stops.as_ref().unwrap()[tour.next];
        let file = format!("{:02} {}.jpg", tour.next + 1, stop.name);
        // The first frames at a stop are the move's: left out.
        let (frames, seconds) = tour.frames;
        let rate = frames.saturating_sub(1) as f32 / seconds.max(1e-3);
        let saved = taken.try_into_dynamic().map_err(|err| err.to_string()).and_then(|picture| {
            let out = std::fs::File::create(order.dir.join(&file)).map_err(|err| err.to_string())?;
            image::codecs::jpeg::JpegEncoder::new_with_quality(std::io::BufWriter::new(out), 85).encode_image(&picture.to_rgb8()).map_err(|err| err.to_string())
        });
        if let Err(err) = saved {
            eprintln!("[map-tour] error: {file}: {err}");
        }
        let game = |v: Vec3| format!("{:.0},{:.0},{:.0}", v.x, -v.z, v.y);
        let line = format!("{file}: {rate:.0} frames a second, from {} at {} (Blender's x,y,z)", game(stop.from), game(stop.at));
        println!("[map-tour] {line}");
        tour.lines.push((line, rate));
        tour.next += 1;
        shot.shown_for = ORDER_SETTLE;
        return;
    }
    if shot.camera.is_none() {
        // The first waits for the map to be built and its textures to be in.
        if shot.shown_for >= ORDER_SETTLE {
            main_camera.is_active = false;
            let stop = &tour.stops.as_ref().unwrap()[tour.next];
            let up = if stop.plan { Vec3::NEG_Z } else { Vec3::Y };
            let from = Transform::from_translation(stop.from).looking_at(stop.at, up);
            shot.most_looks = TOUR_MOST_LOOKS;
            shot.start(&mut commands, &mut images, (fog, volumetric), TOUR_SIZE, from, crate::player::BASE_FOV, 0.0);
            tour.frames = (0, 0.0);
        }
        return;
    }
    shot.look(&mut commands, &time);
}

/// Shrinks the picture to `SIZE`, each pixel the mean of the ones it covers,
/// and saves it: a JPEG of good quality, or a PNG.
fn save_order(taken: Image, file: &std::path::Path) -> Result<(), String> {
    let big = taken.try_into_dynamic().map_err(|err| err.to_string())?.to_rgb8();
    let picture = image::RgbImage::from_fn(SIZE.x, SIZE.y, |x, y| {
        let mut sum = [0u32; 3];
        for dy in 0..ORDER_SCALE {
            for dx in 0..ORDER_SCALE {
                let pixel = big.get_pixel(x * ORDER_SCALE + dx, y * ORDER_SCALE + dy);
                for (total, value) in sum.iter_mut().zip(pixel.0) {
                    *total += value as u32;
                }
            }
        }
        image::Rgb(sum.map(|total| (total / (ORDER_SCALE * ORDER_SCALE)) as u8))
    });
    if let Some(dir) = file.parent().filter(|dir| !dir.as_os_str().is_empty()) {
        std::fs::create_dir_all(dir).map_err(|err| err.to_string())?;
    }
    let jpeg = file.extension().is_some_and(|ext| ext.eq_ignore_ascii_case("jpg") || ext.eq_ignore_ascii_case("jpeg"));
    if jpeg {
        let out = std::fs::File::create(file).map_err(|err| err.to_string())?;
        image::codecs::jpeg::JpegEncoder::new_with_quality(std::io::BufWriter::new(out), 92)
            .encode_image(&picture)
            .map_err(|err| err.to_string())
    } else {
        picture.save(file).map_err(|err| err.to_string())
    }
}

/// How far the camera looks down, and how far round from straight across
/// the map's length it stands.
const PITCH: f32 = 0.85;
const TURN: f32 = 0.5;
/// The picture's half-width and half-height at a distance of 1, and how much
/// of them the map fills.
const HALF_FOV: f32 = crate::player::BASE_FOV / 2.0;
const FILL: f32 = 0.92;

/// Where a picture of `map` is taken from: looking down at it at a slant,
/// across its length (so a long map lies along the picture), as close as all
/// of what can be seen of it fits, and with it in the middle.
fn framing(map: &Map) -> Transform {
    let mut points: Vec<Vec3> = map.ramps.iter().filter(|ramp| ramp.visible).flat_map(|ramp| ramp.corners.iter().copied()).collect();
    for block in map.blocks.iter().filter(|block| block.visible) {
        for i in 0..8 {
            points.push(Vec3::select(BVec3::new(i & 1 != 0, i & 2 != 0, i & 4 != 0), block.max, block.min));
        }
    }
    // A map with ground: the part of it that is played in, and what stands there.
    if let Some(terrain) = &map.terrain {
        let [lo, hi] = map.bounds;
        for (x, z) in [(lo.x, lo.y), (hi.x, lo.y), (lo.x, hi.y), (hi.x, hi.y), ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)] {
            points.push(Vec3::new(x, terrain.height(x, z), z));
        }
        let inside = |pos: Vec3| pos.x >= lo.x && pos.x <= hi.x && pos.z >= lo.y && pos.z <= hi.y;
        points.extend(map.props.iter().filter(|prop| inside(prop.pos)).map(|prop| prop.pos + Vec3::Y * 5.0));
    }
    if points.is_empty() {
        let (middle, distance, height) = map.look.orbit;
        return Transform::from_translation(middle + Vec3::new(-0.62, 0.0, 0.78) * distance + Vec3::Y * height)
            .looking_at(middle, Vec3::Y);
    }
    let middle = points.iter().sum::<Vec3>() / points.len() as f32;
    // The way the map is longest, along the ground.
    let (mut xx, mut xz, mut zz) = (0.0, 0.0, 0.0);
    for point in &points {
        let d = *point - middle;
        xx += d.x * d.x;
        xz += d.x * d.z;
        zz += d.z * d.z;
    }
    let along = 0.5 * f32::atan2(2.0 * xz, xx - zz);
    // Across it, turned a little, and down.
    let yaw = along + std::f32::consts::FRAC_PI_2 + TURN;
    let look = Vec3::new(yaw.cos() * PITCH.cos(), -PITCH.sin(), yaw.sin() * PITCH.cos());
    let right = look.cross(Vec3::Y).normalize();
    let up = right.cross(look);
    let (half_y, half_x) = (HALF_FOV.tan() * FILL, HALF_FOV.tan() * FILL * SIZE.x as f32 / SIZE.y as f32);
    // Back until everything is inside, then over to put it in the middle,
    // and back again for that.
    let back = |target: Vec3| {
        points
            .iter()
            .map(|point| {
                let d = *point - target;
                (d.dot(right).abs() / half_x).max(d.dot(up).abs() / half_y) - d.dot(look)
            })
            .fold(1.0, f32::max)
    };
    let mut target = middle;
    for _ in 0..3 {
        let distance = back(target);
        let eye = target - look * distance;
        let (mut lo, mut hi) = (Vec2::splat(f32::MAX), Vec2::splat(f32::MIN));
        for point in &points {
            let d = *point - eye;
            let depth = d.dot(look).max(0.1);
            let at = Vec2::new(d.dot(right), d.dot(up)) / depth;
            lo = lo.min(at);
            hi = hi.max(at);
        }
        let off = (lo + hi) / 2.0 * distance;
        target += right * off.x + up * off.y;
    }
    Transform::from_translation(target - look * back(target)).looking_at(target, Vec3::Y)
}

/// Lifts a dark picture (a map by night) so it can be made out at the size
/// it is shown: its brightest parts as bright as a picture by day's, at most
/// two and a half times as bright as they were.
fn brighten(picture: &mut [u8]) {
    let mut counts = [0usize; 256];
    for pixel in picture.chunks_exact(3) {
        counts[*pixel.iter().max().unwrap() as usize] += 1;
    }
    // The brightest but for the brightest 2% (lamps, windows).
    let mut left = picture.len() / 3 / 50;
    let mut bright = 255;
    while bright > 0 && left > counts[bright] {
        left -= counts[bright];
        bright -= 1;
    }
    let gain = (220.0 / bright.max(1) as f32).clamp(1.0, 2.5);
    if gain > 1.01 {
        for value in picture.iter_mut() {
            *value = (*value as f32 * gain).min(255.0) as u8;
        }
    }
}

/// How much two pictures differ: the mean difference of their bytes.
fn difference(a: &[u8], b: &[u8]) -> f32 {
    if a.len() != b.len() || a.is_empty() {
        return f32::MAX;
    }
    let total: u64 = a.iter().zip(b).map(|(x, y)| x.abs_diff(*y) as u64).sum();
    total as f32 / a.len() as f32
}

/// Out of the lobby (into a match, or back to the menu): no picture now.
/// It is taken the next time the map is behind the lobby, a while after.
fn stop_shot(mut commands: Commands, mut shot: ResMut<Shot>) {
    shot.stop(&mut commands);
    shot.shown_for = 0.0;
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::map::{Block, Map};

    /// Where `point` is in the picture taken from `from`: -1 to 1 across and up.
    fn in_picture(from: &Transform, point: Vec3) -> Vec2 {
        let d = point - from.translation;
        let (look, right, up) = (*from.forward(), *from.right(), *from.up());
        let depth = d.dot(look);
        assert!(depth > 0.0, "{point} is behind the camera");
        let half_y = HALF_FOV.tan();
        Vec2::new(d.dot(right) / (depth * half_y * SIZE.x as f32 / SIZE.y as f32), d.dot(up) / (depth * half_y))
    }

    #[test]
    fn a_map_fills_its_picture_with_its_length_across_it() {
        // A street 200 m long along z, and a tower at one end.
        let mut map = Map::empty(BUILT_IN);
        let block = |min: Vec3, max: Vec3| Block { min, max, color: [0.5; 3], visible: true };
        map.blocks.push(block(Vec3::new(-10.0, 0.0, -100.0), Vec3::new(10.0, 1.0, 100.0)));
        map.blocks.push(block(Vec3::new(-5.0, 1.0, 90.0), Vec3::new(5.0, 40.0, 100.0)));
        // Hidden ones (invisible walls) are not in the picture.
        let mut wall = block(Vec3::new(-500.0, 0.0, 0.0), Vec3::new(-499.0, 50.0, 1.0));
        wall.visible = false;
        map.blocks.push(wall);
        let from = framing(&map);
        let corners: Vec<Vec2> = map.blocks[..2]
            .iter()
            .flat_map(|b| (0..8).map(move |i| Vec3::select(BVec3::new(i & 1 != 0, i & 2 != 0, i & 4 != 0), b.max, b.min)))
            .map(|point| in_picture(&from, point))
            .collect();
        let lo = corners.iter().fold(Vec2::MAX, |a, b| a.min(*b));
        let hi = corners.iter().fold(Vec2::MIN, |a, b| a.max(*b));
        // All of it in, filling the picture one way or the other, in the middle.
        assert!(lo.min_element() >= -FILL - 1e-3 && hi.max_element() <= FILL + 1e-3, "{lo} {hi}");
        assert!((hi.x - lo.x).max(hi.y - lo.y) > 2.0 * FILL - 0.02, "{lo} {hi}");
        assert!(((lo + hi) / 2.0).abs().max_element() < 0.02, "{lo} {hi}");
        // Longer across than up: the street lies along the picture.
        assert!(hi.x - lo.x > hi.y - lo.y);
    }

    #[test]
    fn a_dark_picture_is_lifted_and_a_bright_one_left() {
        let mut dark = vec![40u8; 300];
        dark[..3].copy_from_slice(&[255, 200, 100]);
        brighten(&mut dark);
        assert_eq!(dark[10], 100, "at most two and a half times");
        let mut bright = vec![230u8; 300];
        brighten(&mut bright);
        assert!(bright.iter().all(|v| *v == 230));
    }

    #[test]
    fn exporting_again_is_another_picture() {
        assert_ne!(hash(b"{\"solids\":[]}"), hash(b"{\"solids\":[1]}"));
        assert_eq!(hash(b"same"), hash(b"same"));
    }
}
