//! Maps made in Blender. The exporter in `blender/shitshooter_maps.py`
//! writes a map as a JSON file; every `*.json` in a `maps` folder (beside
//! the game, or where it is started from: your own) or in `assets/maps`
//! (shipped with every release) is a map, listed after the built-in ones.
//! One of your own wins over a shipped one of the same name. The host sends the one being played to everybody who
//! joins, so only the host needs the file, and reads it again at the start
//! of each match: export again from Blender, start a match, and you are
//! riding the new version.
//!
//! A map file is in the game's coordinates (metres, Y up). It holds solids,
//! each a convex shape you collide with (the exporter makes each loose part
//! of a mesh one, its convex hull), and markers: where players spawn, and
//! for a course, the start, the checkpoints (each with where a fall after it
//! puts you back), the finish and zones that count as falling off. A map
//! with a start and a finish is a course, raced in the racing modes; any
//! other is played in free for all and team deathmatch. A file can also
//! name the modes it was made for (`modes`), and is then offered in those
//! alone. A spawn can be set aside for a role (`role`: "sniper"), and a
//! finish with no start is somewhere to get to rather than the end of a
//! course: the sniper mode is played on a map with both.
//!
//! A file can also say how it is lit (`light`: how bright the sun is, its
//! colour and where it shines from, the ambient light, the fog), which makes
//! a night of it; where its lamps and fires are (`lamps`); and which of its
//! solids glow (`glow`). What it leaves out is plain daylight. It can have
//! mist lying in boxes (`mist`) and vents that steam comes out of (`steam`).
//!
//! And, since format 2, everything a built-in map has: ground to stand on
//! (`terrain`: a square grid of heights, with a colour at each corner),
//! roads over it (`roads`), models from the library the built-in maps are
//! dressed with (`props`, by name), flags with the spawns round each
//! (`flags`) and a base for each team (`bases`), a hill to hold (`hill`),
//! jump pads (`pads`), ziplines (`ziplines`: where the pole at each end of
//! the cable stands, and how tall each is) and armor to pick up (`armor`). A map with flags and
//! bases is played in conquest, one with a hill in king of the hill. `play`
//! is the part of it that is played in, walled in so nobody leaves it; a map
//! with ground and no `play` is walled in at the ground's edge.

use std::{
    path::{Path, PathBuf},
    sync::{Arc, RwLock},
};

use bevy::math::{Mat3, Vec2, Vec3};
use serde::Deserialize;

use crate::{
    course::{Course, KillBox, Respawn, Zone},
    map::{Block, Cone, FlagPoint, JumpPad, Lamp, Look, Map, Mist, PLAYER_HALF, Road, Spawn, Vent},
    modes::{self, Needs},
    props::{FLAGPOLE, PROPS},
    ramp::Ramp,
    terrain::Terrain,
    zipline::Zipline,
};

/// The file format this game writes and reads (the exporter writes it as
/// `format`), and the oldest it still reads.
pub const FORMAT: u32 = 2;
const OLDEST_FORMAT: u32 = 1;
/// Below the lowest solid by this much, you have fallen off.
const FALL_BELOW: f32 = 10.0;

#[derive(Deserialize)]
struct File {
    format: u32,
    /// The sky's colour (sRGB), and the fog's.
    #[serde(default)]
    sky: Option<[f32; 3]>,
    /// How it is lit, where that is not plain daylight.
    #[serde(default)]
    light: Option<Light>,
    /// Its lamps and fires.
    #[serde(default)]
    lamps: Vec<LampMarker>,
    /// Boxes of mist.
    #[serde(default)]
    mist: Vec<MistBox>,
    /// Vents that steam comes out of.
    #[serde(default)]
    steam: Vec<Steam>,
    #[serde(default)]
    solids: Vec<Solid>,
    /// The ground.
    #[serde(default)]
    terrain: Option<Ground>,
    #[serde(default)]
    roads: Vec<RoadLine>,
    /// Models from the library (`props::PROPS`), by name.
    #[serde(default)]
    props: Vec<PropMarker>,
    /// Conquest: the flags, and where each team starts (blue's, then red's).
    #[serde(default)]
    flags: Vec<Flag>,
    #[serde(default)]
    bases: Vec<Vec<Marker>>,
    /// The middle of the zone to hold in king of the hill.
    #[serde(default)]
    hill: Option<[f32; 3]>,
    #[serde(default)]
    pads: Vec<Pad>,
    /// Cables to ride, between two poles each.
    #[serde(default)]
    ziplines: Vec<Cable>,
    /// Where armor lies.
    #[serde(default)]
    armor: Vec<[f32; 3]>,
    /// The corners (x, z) of the part that is played in.
    #[serde(default)]
    play: Option<[[f32; 2]; 2]>,
    #[serde(default)]
    spawns: Vec<SpawnMarker>,
    #[serde(default)]
    start: Option<Gate>,
    #[serde(default)]
    checkpoints: Vec<Checkpoint>,
    #[serde(default)]
    finish: Option<Gate>,
    /// Where you wait once through the finish of a race (else the first spawn).
    #[serde(default)]
    finish_spawn: Option<Marker>,
    /// Go into one of these and you have fallen off.
    #[serde(default)]
    kills: Vec<Kill>,
    /// The modes it was made for, by their keys ("race", "ffa"). Without
    /// it, every mode the map has what it takes for.
    #[serde(default)]
    modes: Option<Vec<String>>,
    /// The modes it is played in (their ids), worked out by `parse`.
    #[serde(skip)]
    plays: Vec<u8>,
}

#[derive(Deserialize)]
struct Solid {
    corners: Vec<[f32; 3]>,
    /// Each face as indices into `corners`, going round its edge.
    faces: Vec<Vec<usize>>,
    /// sRGB.
    color: [f32; 3],
    /// A texture by name (`textures::Pattern::named`); else one by colour.
    #[serde(default)]
    texture: Option<String>,
    /// An invisible solid still collides.
    #[serde(default = "yes")]
    visible: bool,
    /// It glows, this many times its colour: a lit window, a fire.
    #[serde(default)]
    glow: f32,
}

fn yes() -> bool {
    true
}

/// How a map is lit. What it leaves out is as by day.
#[derive(Deserialize, Default)]
struct Light {
    /// How bright the sun (or the moon) is, in lux: 10000 is daylight.
    #[serde(default)]
    sun: Option<f32>,
    /// Its light's colour (sRGB).
    #[serde(default)]
    sun_color: Option<[f32; 3]>,
    /// Where it shines from, seen from the middle of the map.
    #[serde(default)]
    sun_from: Option<[f32; 3]>,
    #[serde(default)]
    ambient: Option<f32>,
    /// Fog from this far to this far.
    #[serde(default)]
    fog: Option<[f32; 2]>,
}

/// A lamp or a fire: where, its colour (sRGB), how bright (lumens), how far
/// it reaches, and whether it wavers as a fire does.
#[derive(Deserialize)]
struct LampMarker {
    at: [f32; 3],
    color: [f32; 3],
    power: f32,
    #[serde(default = "lamp_range")]
    range: f32,
    #[serde(default)]
    flicker: bool,
    /// A spot lamp.
    #[serde(default)]
    spot: Option<Spot>,
}

/// A spot lamp shines along `to`, in a cone `angle` degrees across from
/// edge to edge, fading over the outer `blend` of it (0 to 1).
#[derive(Deserialize)]
struct Spot {
    to: [f32; 3],
    angle: f32,
    #[serde(default)]
    blend: f32,
}

fn lamp_range() -> f32 {
    25.0
}

/// No more lamps than this are lit: each one costs every frame.
const MOST_LAMPS: usize = 64;

/// Mist in a gate's box: thick at the bottom, nothing at the top. A
/// `density` of 1 is a light mist.
#[derive(Deserialize)]
struct MistBox {
    #[serde(flatten)]
    gate: Gate,
    #[serde(default = "one")]
    density: f32,
}

/// A vent steam comes out of: where its grate is, and how big its plume.
#[derive(Deserialize)]
struct Steam {
    at: [f32; 3],
    #[serde(default = "one")]
    size: f32,
}

fn one() -> f32 {
    1.0
}

/// No more boxes of mist and no more vents than this are drawn.
const MOST_FOG: usize = 16;

/// The ground: a square grid of `size` corners a side, `cell` metres apart,
/// the first at `origin` (x, z), row by row along x. `heights` is every
/// corner's height in centimetres, 16 bits each (signed, low byte first), in
/// base64; `colors`, if there, every corner's colour, three bytes each (sRGB).
#[derive(Deserialize)]
struct Ground {
    origin: [f32; 2],
    cell: f32,
    size: usize,
    heights: String,
    #[serde(default)]
    colors: Option<String>,
}

/// No bigger than this a side: Summit's is 241.
const MOST_GROUND: usize = 1025;
/// The colour of ground that has none of its own (sRGB), and of what a road
/// leaves on it: gravel beside asphalt, dirt for a track.
const GRASS: [f32; 3] = [0.33, 0.45, 0.19];
const GRAVEL: Vec3 = Vec3::new(0.42, 0.41, 0.38);
const DIRT: Vec3 = Vec3::new(0.47, 0.38, 0.26);

impl Ground {
    /// The ground as the game stands on it: `Err` says what is wrong with it.
    fn terrain(&self) -> Result<Terrain, String> {
        let size = self.size;
        if !(2..=MOST_GROUND).contains(&size) {
            return Err(format!("its ground is {size} corners a side (2 to {MOST_GROUND})"));
        }
        if !(self.cell.is_finite() && (0.25..=64.0).contains(&self.cell)) || !self.origin.iter().all(|x| x.is_finite()) {
            return Err("its ground has no size".into());
        }
        let bytes = base64(&self.heights).ok_or("its ground's heights are not base64")?;
        if bytes.len() != size * size * 2 {
            return Err(format!("its ground has {} heights, not {size} x {size}", bytes.len() / 2));
        }
        let heights = bytes.chunks_exact(2).map(|pair| i16::from_le_bytes([pair[0], pair[1]]) as f32 / 100.0).collect();
        let colors = match &self.colors {
            Some(colors) => {
                let bytes = base64(colors).ok_or("its ground's colours are not base64")?;
                if bytes.len() != size * size * 3 {
                    return Err(format!("its ground has {} colours, not {size} x {size}", bytes.len() / 3));
                }
                bytes.chunks_exact(3).map(|c| [c[0] as f32 / 255.0, c[1] as f32 / 255.0, c[2] as f32 / 255.0]).collect()
            }
            None => Vec::new(),
        };
        let mut terrain = Terrain {
            origin: self.origin.into(),
            cell: self.cell,
            size,
            heights,
            max_height: 0.0,
            colors,
        };
        terrain.update_max();
        Ok(terrain)
    }
}

/// What a base64 string holds (the usual alphabet, padded or not); `None`
/// if it is not one.
fn base64(text: &str) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(text.len() * 3 / 4);
    let (mut bits, mut count) = (0u32, 0);
    for byte in text.bytes() {
        let value = match byte {
            b'A'..=b'Z' => byte - b'A',
            b'a'..=b'z' => byte - b'a' + 26,
            b'0'..=b'9' => byte - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            b'=' | b'\n' | b'\r' | b' ' => continue,
            _ => return None,
        };
        bits = bits << 6 | value as u32;
        count += 6;
        if count >= 8 {
            count -= 8;
            out.push((bits >> count) as u8);
        }
    }
    Some(out)
}

/// A road over the ground, along its centre line (x, z).
#[derive(Deserialize)]
struct RoadLine {
    points: Vec<[f32; 2]>,
    #[serde(default = "road_width")]
    width: f32,
    /// Asphalt; without it, a dirt track.
    #[serde(default = "yes")]
    paved: bool,
}

fn road_width() -> f32 {
    6.0
}

/// A model from the library standing on the map: which (its name in
/// `props::PROPS`), where its origin stands, turned this many degrees about
/// the vertical (anticlockwise seen from above), this many times its size.
#[derive(Deserialize)]
struct PropMarker {
    prop: String,
    at: [f32; 3],
    #[serde(default)]
    turn: f32,
    #[serde(default = "one")]
    scale: f32,
}

impl PropMarker {
    /// Which model, and its turn in radians: `Err` says why it cannot stand
    /// there like that.
    fn placed(&self) -> Result<(usize, f32), String> {
        let name = &self.prop;
        let model = PROPS.iter().position(|model| model.name.eq_ignore_ascii_case(name)).ok_or_else(|| {
            format!("it has a model this game does not have ({name}): a map file can only use the game's own")
        })?;
        let finite = self.at.iter().chain([&self.turn, &self.scale]).all(|x| x.is_finite());
        if !finite || !(0.05..=20.0).contains(&self.scale) {
            return Err(format!("its {name} at {:?} has no place or size", self.at));
        }
        // Collision boxes stay square to the map: a model that has them
        // stands square to it too, unless they are only a trunk or a pole.
        let quarters = self.turn / 90.0;
        let square = (quarters - quarters.round()).abs() < 0.01;
        if !square && !crate::map::turns_any_way(model) {
            return Err(format!("its {name} at {:?} is turned {} degrees: a {name} only turns by quarter turns", self.at, self.turn));
        }
        let turn = if square { quarters.round() * 90.0 } else { self.turn };
        Ok((model, turn.to_radians()))
    }
}

/// A flag to take in conquest: its name ("A"), the foot of its pole, how
/// far from it still counts as on it, and where its holders come in.
#[derive(Deserialize)]
struct Flag {
    name: String,
    at: [f32; 3],
    #[serde(default = "flag_radius")]
    radius: f32,
    #[serde(default)]
    spawns: Vec<Marker>,
}

fn flag_radius() -> f32 {
    11.0
}

/// No more flags than this: they are named A to H.
const MOST_FLAGS: usize = 8;
/// No more armor than this lies on a map: which are taken is sent as bits.
const MOST_ARMOR: usize = 32;

/// A jump pad: the middle of it, on the floor, and half its side. With
/// `to` it throws whoever steps on it there, peaking `over` metres above the
/// higher of the two; without, it throws them `up` metres straight up.
#[derive(Deserialize)]
struct Pad {
    at: [f32; 3],
    #[serde(default = "one")]
    half: f32,
    #[serde(default)]
    to: Option<[f32; 3]>,
    #[serde(default = "pad_over")]
    over: f32,
    #[serde(default = "pad_up")]
    up: f32,
}

fn pad_over() -> f32 {
    3.0
}

fn pad_up() -> f32 {
    4.0
}

/// A zipline: where the pole at each end of its cable stands, and how tall
/// each pole is (`zipline::POLE` unless it says). A pole of no height is
/// none: the cable is fixed there, to a wall or a roof's edge.
#[derive(Deserialize)]
struct Cable {
    ends: [[f32; 3]; 2],
    #[serde(default = "poles")]
    poles: [f32; 2],
}

fn poles() -> [f32; 2] {
    [crate::zipline::POLE; 2]
}

/// No more ziplines than this on a map.
const MOST_ZIPLINES: usize = 32;

/// What pulls somebody thrown by a pad back down (`movement`'s gravity).
const GRAVITY: f32 = 22.0;

impl Pad {
    /// The pad with its middle at `center`.
    fn jump_pad(&self, center: Vec3) -> JumpPad {
        let half_size = self.half.clamp(0.5, 5.0);
        let launch = match self.to.map(Vec3::from) {
            Some(to) => {
                let top = center.y.max(to.y) + self.over.clamp(0.5, 60.0);
                let up = (2.0 * GRAVITY * (top - center.y)).sqrt();
                let time = (up + (2.0 * GRAVITY * (top - to.y)).sqrt()) / GRAVITY;
                ((to - center) / time).with_y(up)
            }
            None => Vec3::Y * (2.0 * GRAVITY * self.up.clamp(0.5, 60.0)).sqrt(),
        };
        JumpPad { center, half_size, launch }
    }
}

/// A point to stand at: the feet, the way to face (x, z), and how fast to
/// be going that way.
#[derive(Deserialize, Clone, Copy)]
struct Marker {
    at: [f32; 3],
    facing: [f32; 2],
    #[serde(default)]
    speed: f32,
}

/// Where players come in: a marker, and whose it is ("sniper") if it is not
/// anybody's.
#[derive(Deserialize)]
struct SpawnMarker {
    #[serde(flatten)]
    marker: Marker,
    #[serde(default)]
    role: Option<String>,
}

/// A box turned about the vertical: half its size across, up and along,
/// and the way through it (x, z).
#[derive(Deserialize, Clone, Copy)]
struct Gate {
    center: [f32; 3],
    half: [f32; 3],
    facing: [f32; 2],
}

/// A kill zone: a gate's box, which `axes` (across, up, along: unit
/// vectors) can turn any way, as a slab under a slope. Without them it is
/// only turned about the vertical, by `facing`.
#[derive(Deserialize, Clone, Copy)]
struct Kill {
    #[serde(flatten)]
    gate: Gate,
    #[serde(default)]
    axes: Option<[[f32; 3]; 3]>,
}

impl Kill {
    fn kill_box(self) -> KillBox {
        let flat = KillBox::from(self.gate.zone());
        let Some(axes) = self.axes else { return flat };
        let axes = axes.map(|axis| Vec3::from(axis).try_normalize());
        match axes {
            [Some(across), Some(up), Some(along)] => KillBox {
                axes: Mat3::from_cols(across, up, along),
                ..flat
            },
            _ => flat,
        }
    }
}

#[derive(Deserialize)]
struct Checkpoint {
    gate: Gate,
    respawn: Marker,
}

/// The yaw that looks along `dir` (x, z).
fn yaw_along(dir: Vec2) -> f32 {
    (-dir.x).atan2(-dir.y)
}

fn way(facing: [f32; 2]) -> Vec2 {
    Vec2::from(facing).try_normalize().unwrap_or(Vec2::NEG_Y)
}

impl Marker {
    fn respawn(self) -> Respawn {
        let dir = way(self.facing);
        Respawn {
            pos: Vec3::from(self.at) + Vec3::Y * (PLAYER_HALF.y + 0.05),
            yaw: yaw_along(dir),
            vel: Vec3::new(dir.x, 0.0, dir.y) * self.speed,
        }
    }
}

impl Gate {
    fn zone(self) -> Zone {
        Zone {
            center: self.center.into(),
            half: Vec3::from(self.half).abs(),
            yaw: yaw_along(way(self.facing)),
        }
    }
}

/// What a map file is missing to be played in a mode with these needs, if
/// anything.
fn lacks(file: &File, needs: Needs) -> Option<&'static str> {
    let course = file.start.is_some() && file.finish.is_some();
    match needs {
        Needs::Arena => course.then_some("it is a course"),
        Needs::Course => (!course).then_some("it has no start and finish"),
        Needs::Hill => {
            if course {
                Some("it is a course")
            } else if file.hill.is_none() {
                Some("it has no hill to hold")
            } else {
                None
            }
        }
        Needs::Flags => {
            if course {
                Some("it is a course")
            } else if file.flags.len() < 2 {
                Some("it has fewer than two flags")
            } else if file.flags.iter().any(|flag| flag.spawns.is_empty()) {
                Some("one of its flags has no spawns")
            } else if file.bases.len() != 2 || file.bases.iter().any(|base| base.is_empty()) {
                Some("it has no base for each team")
            } else {
                None
            }
        }
        Needs::Sniper => {
            if file.start.is_some() {
                Some("it is a course")
            } else if file.finish.is_none() {
                Some("it has no finish for the runners to reach")
            } else if !file.spawns.iter().any(|spawn| spawn.role.as_deref().is_some_and(|role| role.eq_ignore_ascii_case(SNIPER_ROLE))) {
                Some("it has no spawn for the sniper")
            } else {
                None
            }
        }
    }
}

/// The role of the spawn the sniper comes in at, and the name of the place
/// the runners run for (a finish with no start).
pub const SNIPER_ROLE: &str = "sniper";
pub const FINISH_ZONE: &str = "finish";

/// The modes a map file is played in: the ones it names, if it has what
/// each needs, or else every mode it has what it takes for.
fn modes_of(file: &File) -> Result<Vec<u8>, String> {
    let Some(keys) = &file.modes else {
        return Ok((0..modes::count()).filter(|mode| lacks(file, modes::info(*mode).needs).is_none()).collect());
    };
    let mut plays = Vec::new();
    for key in keys {
        // A mode this game does not know (the map is from a newer one) is passed over.
        let Some(mode) = modes::by_key(key) else { continue };
        if let Some(why) = lacks(file, modes::info(mode).needs) {
            return Err(format!("it is made for {}, but {why}", modes::name(mode).to_lowercase()));
        }
        if !plays.contains(&mode) {
            plays.push(mode);
        }
    }
    if plays.is_empty() {
        return Err(format!("it is made for modes this game does not have ({})", keys.join(", ")));
    }
    Ok(plays)
}

/// Reads a map file, checking it can be played: `Err` says what is wrong.
fn parse(bytes: &[u8]) -> Result<File, String> {
    let mut file: File = serde_json::from_slice(bytes).map_err(|err| format!("not a map file: {err}"))?;
    if file.format < OLDEST_FORMAT {
        return Err(format!("made for format {}, this game reads format {FORMAT}: export it again", file.format));
    }
    if file.format > FORMAT {
        return Err(format!("made for format {}, this game reads format {FORMAT}: it needs a newer game", file.format));
    }
    if file.solids.is_empty() && file.terrain.is_none() {
        return Err("it has nothing in it".into());
    }
    for (index, solid) in file.solids.iter().enumerate() {
        let finite = solid.corners.iter().flatten().all(|x| x.is_finite());
        let faces_ok = solid.faces.iter().all(|face| face.len() >= 3 && face.iter().all(|i| *i < solid.corners.len()));
        if solid.corners.len() < 4 || solid.faces.len() < 4 || !finite || !faces_ok {
            return Err(format!("solid {index} is not a solid shape"));
        }
    }
    if let Some(ground) = &file.terrain {
        ground.terrain()?;
    }
    for prop in &file.props {
        prop.placed()?;
    }
    for road in &file.roads {
        let finite = road.points.iter().flatten().chain([&road.width]).all(|x| x.is_finite());
        if road.points.len() < 2 || !finite || road.width <= 0.0 {
            return Err("one of its roads is not a line".into());
        }
    }
    if file.flags.len() > MOST_FLAGS {
        return Err(format!("it has {} flags ({MOST_FLAGS} at most)", file.flags.len()));
    }
    for (index, flag) in file.flags.iter().enumerate() {
        let letter = flag.name.chars().next().filter(|c| c.is_ascii_alphabetic() && flag.name.len() == 1);
        if letter.is_none() || !flag.at.iter().chain([&flag.radius]).all(|x| x.is_finite()) || flag.radius <= 0.0 {
            return Err(format!("flag {index} ({}) is not a flag: a letter, a place and how far it reaches", flag.name));
        }
        if file.flags[..index].iter().any(|other| other.name.eq_ignore_ascii_case(&flag.name)) {
            return Err(format!("it has two flags called {}", flag.name));
        }
    }
    if file.bases.len() > 2 {
        return Err("it has more than two bases".into());
    }
    let finite = |marker: &Marker| marker.at.iter().chain(&marker.facing).chain([&marker.speed]).all(|x| x.is_finite());
    let markers = file.spawns.iter().map(|spawn| &spawn.marker).chain(file.flags.iter().flat_map(|flag| &flag.spawns)).chain(file.bases.iter().flatten());
    for marker in markers {
        if !finite(marker) {
            return Err("one of its spawns is nowhere".into());
        }
    }
    let points = file.pads.iter().flat_map(|pad| [Some(pad.at), pad.to]).flatten().chain(file.armor.iter().copied()).chain(file.hill);
    for point in points {
        if !point.iter().all(|x| x.is_finite()) {
            return Err("one of its pads, its armor or its hill is nowhere".into());
        }
    }
    if file.pads.iter().any(|pad| !(pad.half.is_finite() && pad.over.is_finite() && pad.up.is_finite())) {
        return Err("one of its pads is not a pad".into());
    }
    if file.armor.len() > MOST_ARMOR {
        return Err(format!("it has {} armor spots ({MOST_ARMOR} at most)", file.armor.len()));
    }
    if file.ziplines.len() > MOST_ZIPLINES {
        return Err(format!("it has {} ziplines ({MOST_ZIPLINES} at most)", file.ziplines.len()));
    }
    for (index, cable) in file.ziplines.iter().enumerate() {
        let [a, b] = cable.ends.map(Vec3::from);
        let line = Zipline { ends: [a + Vec3::Y * cable.poles[0], b + Vec3::Y * cable.poles[1]], poles: cable.poles };
        if !line.sound() {
            return Err(format!(
                "zipline {index} is not one: its cable is {:.1} m long ({} at least) and climbs {:.0} degrees ({:.0} at most), on poles {} and {} m tall",
                line.length(),
                crate::zipline::SHORTEST,
                line.dir().y.abs().asin().to_degrees(),
                crate::zipline::STEEPEST.asin().to_degrees(),
                cable.poles[0],
                cable.poles[1],
            ));
        }
    }
    if let Some([a, b]) = file.play
        && !(a.iter().chain(&b).all(|x| x.is_finite()) && (a[0] - b[0]).abs() > 4.0 && (a[1] - b[1]).abs() > 4.0)
    {
        return Err("the part of it that is played in has no size".into());
    }
    // Somewhere for anybody to come in: a spawn of nobody's, or, on a map
    // with flags and bases, the spawns round them.
    let conquest = file.bases.len() == 2 && file.bases.iter().all(|base| !base.is_empty());
    if !file.spawns.iter().any(|spawn| spawn.role.is_none()) && !conquest {
        return Err("it has no spawn".into());
    }
    for (index, lamp) in file.lamps.iter().enumerate() {
        if !lamp.at.iter().chain(&lamp.color).chain([&lamp.power, &lamp.range]).all(|x| x.is_finite()) {
            return Err(format!("lamp {index} is not a light"));
        }
    }
    if file.start.is_some() && file.finish.is_none() {
        return Err("it has a start but no finish".into());
    }
    file.plays = modes_of(&file)?;
    // A finish alone is somewhere to get to, in a mode that has one.
    let finish_used = file.plays.iter().any(|mode| modes::info(*mode).needs == Needs::Sniper);
    if file.start.is_none() && file.finish.is_some() && !finish_used {
        return Err("it has a finish but no start".into());
    }
    Ok(file)
}

/// Builds the map from a file `parse` took, as map `id`.
fn build(id: u8, file: &File) -> Map {
    let mut map = Map::empty(id);
    for solid in &file.solids {
        let corners = solid.corners.iter().map(|c| Vec3::from(*c)).collect();
        let mut ramp = Ramp::solid(corners, solid.faces.clone(), solid.color);
        ramp.visible = solid.visible;
        if let Some(texture) = &solid.texture
            && !map.textures.iter().any(|(color, _)| *color == solid.color)
        {
            map.textures.push((solid.color, texture.clone()));
        }
        if solid.glow > 0.0 && solid.glow.is_finite() && !map.glows.iter().any(|(color, _)| *color == solid.color) {
            map.glows.push((solid.color, solid.glow.min(100.0)));
        }
        map.ramps.push(ramp);
    }
    // What was read once is read again: `parse` took it.
    let mut terrain = file.terrain.as_ref().and_then(|ground| ground.terrain().ok());
    let ground = |x: f32, z: f32| terrain.as_ref().map(|terrain| terrain.height(x, z));
    for prop in &file.props {
        if let Ok((model, yaw)) = prop.placed() {
            map.add_prop_turned(model, prop.at.into(), yaw, prop.scale);
        }
    }
    // Each flag's pole, its foot on the ground where there is ground.
    let flag_feet: Vec<Vec3> = file
        .flags
        .iter()
        .map(|flag| {
            let at = Vec3::from(flag.at);
            at.with_y(ground(at.x, at.z).filter(|height| (height - at.y).abs() < SETTLE).unwrap_or(at.y))
        })
        .collect();
    for feet in &flag_feet {
        map.add_prop(FLAGPOLE, *feet, 0.0, 1.0);
    }
    map.roads = file
        .roads
        .iter()
        .map(|road| Road {
            points: road.points.iter().map(|point| Vec2::from(*point)).collect(),
            width: road.width.clamp(0.5, 60.0),
            paved: road.paved,
        })
        .collect();
    if let Some(terrain) = &mut terrain {
        color_roads(terrain, &map.roads);
    }

    // How far it reaches, before the walls round it go in.
    let (mut lo, mut hi) = (Vec3::splat(f32::INFINITY), Vec3::splat(f32::NEG_INFINITY));
    for (min, max) in map.ramps.iter().map(|ramp| (ramp.min, ramp.max)).chain(map.blocks.iter().map(|block| (block.min, block.max))) {
        (lo, hi) = (lo.min(min), hi.max(max));
    }
    // The part that is played in: what the file says, or all of the ground.
    let edge = terrain.as_ref().map(|terrain| {
        let side = (terrain.size - 1) as f32 * terrain.cell;
        [terrain.origin, terrain.origin + Vec2::splat(side)]
    });
    let play = file.play.map(|[a, b]| [Vec2::from(a).min(b.into()), Vec2::from(a).max(b.into())]).or(edge);
    if let (Some(terrain), Some([from, to])) = (&terrain, play) {
        // The ground within it, at its lowest and highest.
        let heights = (0..terrain.size * terrain.size).filter_map(|index| {
            let corner = terrain.vertex(index % terrain.size, index / terrain.size);
            (corner.x >= from.x && corner.x <= to.x && corner.z >= from.y && corner.z <= to.y).then_some(corner.y)
        });
        let (low, high) = heights.fold((f32::INFINITY, f32::NEG_INFINITY), |(low, high), y| (low.min(y), high.max(y)));
        if low.is_finite() {
            lo = lo.min(Vec3::new(from.x, low, from.y));
            hi = hi.max(Vec3::new(to.x, high, to.y));
        }
    }
    if let Some([from, to]) = play {
        // Invisible walls round it.
        const THICK: f32 = 5.0;
        for (min, max) in [
            ([from.x - THICK, from.y - THICK], [from.x, to.y + THICK]),
            ([to.x, from.y - THICK], [to.x + THICK, to.y + THICK]),
            ([from.x, from.y - THICK], [to.x, from.y]),
            ([from.x, to.y], [to.x, to.y + THICK]),
        ] {
            map.blocks.push(Block {
                min: Vec3::new(min[0], lo.y - 100.0, min[1]),
                max: Vec3::new(max[0], hi.y + 400.0, max[1]),
                color: [0.0; 3],
                visible: false,
            });
        }
    }
    map.terrain = terrain;
    // Indexed now, so what follows can be stood on what is there.
    let mut map = map.finish();
    let on_ground = map.terrain.is_some();
    // Where somebody put down at `at` stands: on a map with ground, on
    // whatever is under them there, if it is near.
    let settle = |map: &Map, at: Vec3| {
        if !on_ground {
            return at;
        }
        let from = at + Vec3::Y * 1.0;
        match map.raycast(from, Vec3::NEG_Y, 1.0 + SETTLE) {
            Some(drop) => from - Vec3::Y * drop,
            None => at,
        }
    };
    let stood = |map: &Map, marker: &Marker| {
        let at = Marker { at: settle(map, marker.at.into()).into(), ..*marker }.respawn();
        Spawn { pos: at.pos, yaw: at.yaw }
    };
    for marker in &file.spawns {
        let spawn = stood(&map, &marker.marker);
        match &marker.role {
            Some(role) => map.posts.push((role.to_lowercase(), spawn)),
            None => map.spawns.push(spawn),
        }
    }
    for (flag, feet) in file.flags.iter().zip(flag_feet) {
        let spawns = flag.spawns.iter().map(|marker| stood(&map, marker)).collect();
        map.flags.push(FlagPoint {
            name: flag.name.chars().next().unwrap_or('?').to_ascii_uppercase(),
            pos: feet,
            radius: flag.radius.clamp(2.0, 60.0),
            spawns,
        });
    }
    for (team, base) in file.bases.iter().take(2).enumerate() {
        map.bases[team] = base.iter().map(|marker| stood(&map, marker)).collect();
    }
    // With none of nobody's, anybody comes in round the flags and in the bases.
    if map.spawns.is_empty() {
        map.spawns = map.flags.iter().flat_map(|flag| &flag.spawns).chain(map.bases.iter().flatten()).map(|spawn| Spawn { pos: spawn.pos, yaw: spawn.yaw }).collect();
    }
    if let Some(hill) = file.hill {
        map.hill = settle(&map, hill.into());
    }
    map.pads = file.pads.iter().map(|pad| pad.jump_pad(settle(&map, pad.at.into()))).collect();
    // A pole stands on what is under it; a cable with none is fixed where it says.
    map.ziplines = file
        .ziplines
        .iter()
        .map(|cable| {
            let end = |i: usize| {
                let at = Vec3::from(cable.ends[i]);
                if cable.poles[i] > 0.0 { settle(&map, at) + Vec3::Y * cable.poles[i] } else { at }
            };
            Zipline { ends: [end(0), end(1)], poles: cable.poles }
        })
        .collect();
    map.armor_spots = file.armor.iter().take(MOST_ARMOR).map(|spot| settle(&map, Vec3::from(*spot))).collect();
    if let (None, Some(finish)) = (file.start, file.finish) {
        map.zones.push((FINISH_ZONE.to_string(), finish.zone()));
    }
    map.lamps = file
        .lamps
        .iter()
        .take(MOST_LAMPS)
        .map(|lamp| Lamp {
            pos: lamp.at.into(),
            color: lamp.color.map(|c| c.clamp(0.0, 1.0)),
            power: lamp.power.clamp(0.0, 1.0e8),
            range: lamp.range.clamp(0.5, 200.0),
            flicker: lamp.flicker,
            cone: lamp.spot.as_ref().filter(|spot| spot.angle.is_finite() && spot.blend.is_finite()).and_then(|spot| {
                // No wider than a shadow map can be drawn for.
                let outer = (spot.angle.to_radians() / 2.0).clamp(0.05, 1.4);
                Some(Cone {
                    towards: Vec3::from(spot.to).try_normalize()?,
                    outer,
                    inner: outer * (1.0 - spot.blend.clamp(0.0, 1.0)),
                })
            }),
        })
        .collect();

    map.mists = file
        .mist
        .iter()
        .map(|mist| (mist.gate.zone(), mist.density))
        .filter(|(zone, density)| zone.center.is_finite() && zone.half.is_finite() && zone.half.min_element() > 0.0 && density.is_finite())
        .take(MOST_FOG)
        .map(|(zone, density)| Mist {
            center: zone.center,
            half: zone.half,
            yaw: zone.yaw,
            density: density.clamp(0.0, 20.0),
        })
        .collect();
    map.vents = file
        .steam
        .iter()
        .filter(|vent| vent.at.iter().all(|x| x.is_finite()) && vent.size.is_finite())
        .take(MOST_FOG)
        .map(|vent| Vent {
            pos: vent.at.into(),
            size: vent.size.clamp(0.2, 5.0),
        })
        .collect();

    if let (Some(start), Some(finish)) = (file.start, file.finish) {
        // The first spawn that is anybody's.
        let start_point = file.spawns.iter().find(|spawn| spawn.role.is_none()).unwrap_or(&file.spawns[0]).marker.respawn();
        map.course = Some(Course {
            start: start.zone(),
            start_point,
            gates: file.checkpoints.iter().map(|c| (c.gate.zone(), c.respawn.respawn())).collect(),
            finish: finish.zone(),
            finish_point: file.finish_spawn.map_or(start_point, Marker::respawn),
            floors: vec![lo.y - FALL_BELOW; file.checkpoints.len() + 1],
            kills: file.kills.iter().map(|kill| kill.kill_box()).collect(),
        });
    }
    map.bounds = match play {
        // Bots keep a little off the walls.
        Some([from, to]) => [from + Vec2::splat(3.0), to - Vec2::splat(3.0)],
        None => [Vec2::new(lo.x - 10.0, lo.z - 10.0), Vec2::new(hi.x + 10.0, hi.z + 10.0)],
    };
    let middle = (lo + hi) / 2.0;
    let size = (hi - lo).with_y(0.0).length().max(40.0);
    let sky = file.sky.unwrap_or([0.55, 0.68, 0.88]);
    let light = file.light.as_ref();
    let finite = |x: &f32| x.is_finite();
    let fog = light
        .and_then(|light| light.fog)
        .filter(|[start, end]| start.is_finite() && end.is_finite() && *start >= 0.0 && end > start)
        .map_or((size.max(200.0), size.max(200.0) * 4.0), |[start, end]| (start, end));
    // Never from below, nor from nowhere: there it would light nothing.
    let sun_from = light
        .and_then(|light| light.sun_from)
        .map(Vec3::from)
        .filter(|from| from.is_finite() && from.y > 0.0 && from.length() > 1e-3)
        .map_or(Vec3::new(160.0, 260.0, 90.0), |from| from.normalize() * 300.0);
    map.look = Look {
        sky,
        fog: Some(fog),
        sun_from,
        sun: light.and_then(|light| light.sun).filter(finite).map_or(10000.0, |sun| sun.clamp(0.0, 100_000.0)),
        sun_color: light.and_then(|light| light.sun_color).filter(|color| color.iter().all(finite)).unwrap_or([1.0; 3]),
        ambient: light.and_then(|light| light.ambient).filter(finite).map_or(480.0, |ambient| ambient.clamp(0.0, 5000.0)),
        orbit: (middle, size * 0.6, (hi.y - middle.y) + size * 0.3),
    };
    map
}

/// A marker on a map with ground is put on what is under it, if that is no
/// further below it than this (or above it than a metre).
const SETTLE: f32 = 3.0;

/// Colours the roads into the ground: gravel under and beside asphalt, dirt
/// for a track, fading out over a couple of metres either side.
fn color_roads(terrain: &mut Terrain, roads: &[Road]) {
    if roads.is_empty() {
        return;
    }
    let n = terrain.size;
    if terrain.colors.is_empty() {
        terrain.colors = vec![GRASS; n * n];
    }
    let mut weights = vec![0.0_f32; n * n];
    for road in roads {
        weights.fill(0.0);
        let reach = road.width / 2.0 + 1.5;
        let corner = |v: f32, origin: f32| ((v - origin) / terrain.cell).clamp(0.0, (n - 1) as f32);
        for pair in road.points.windows(2) {
            let (a, b) = (pair[0], pair[1]);
            // The corners of the grid near this stretch of it.
            let (i0, i1) = (corner(a.x.min(b.x) - reach, terrain.origin.x).floor() as usize, corner(a.x.max(b.x) + reach, terrain.origin.x).ceil() as usize);
            let (j0, j1) = (corner(a.y.min(b.y) - reach, terrain.origin.y).floor() as usize, corner(a.y.max(b.y) + reach, terrain.origin.y).ceil() as usize);
            for j in j0..=j1 {
                for i in i0..=i1 {
                    let at = terrain.origin + Vec2::new(i as f32, j as f32) * terrain.cell;
                    let along = ((at - a).dot(b - a) / (b - a).length_squared().max(1e-6)).clamp(0.0, 1.0);
                    let distance = at.distance(a + (b - a) * along);
                    let t = (1.0 - (distance - (road.width / 2.0 - 0.5)) / 2.0).clamp(0.0, 1.0);
                    // A corner two stretches reach takes the stronger.
                    weights[j * n + i] = weights[j * n + i].max(t * t * (3.0 - 2.0 * t));
                }
            }
        }
        let to = if road.paved { GRAVEL } else { DIRT };
        for (color, weight) in terrain.colors.iter_mut().zip(&weights) {
            if *weight > 0.0 {
                *color = Vec3::from(*color).lerp(to, *weight).to_array();
            }
        }
    }
}

/// One map made in Blender, as this game knows it.
pub struct Entry {
    /// Its file's name, without `.json`.
    pub name: String,
    /// The modes it is played in (their ids).
    pub modes: Vec<u8>,
    /// Its file, when this game read it from one (hosting); a game that
    /// joined somebody else's is sent the map instead.
    path: Option<PathBuf>,
    /// The file's contents, once known.
    bytes: Option<Arc<Vec<u8>>>,
}

/// The maps made in Blender, in order: map `map::BUILT_IN + i` is the
/// `i`th. Shared by the hosted server's thread and the game.
static MAPS: RwLock<Vec<Entry>> = RwLock::new(Vec::new());

/// The folders maps are read from, in order (the first map of a name wins):
/// your own, `maps` beside the game and where it was started from; then the
/// ones shipped with the release, `assets/maps` in both.
pub fn folders() -> Vec<PathBuf> {
    let mut bases = Vec::new();
    if let Ok(exe) = std::env::current_exe()
        && let Some(dir) = exe.parent()
    {
        bases.push(dir.to_path_buf());
    }
    if let Ok(dir) = std::env::current_dir() {
        bases.push(dir);
    }
    let mut folders: Vec<PathBuf> = Vec::new();
    for sub in ["maps", "assets/maps"] {
        for base in &bases {
            let folder = base.join(sub);
            if !folders.iter().any(|f| same(f, &folder)) {
                folders.push(folder);
            }
        }
    }
    folders
}

fn same(a: &Path, b: &Path) -> bool {
    match (a.canonicalize(), b.canonicalize()) {
        (Ok(a), Ok(b)) => a == b,
        _ => a == b,
    }
}

/// Reads every map in the maps folders, in order of name; ones that cannot
/// be played are left out, and said why. What is wrong with each, for
/// whoever is told (the log, the console).
pub fn load() -> Vec<String> {
    let mut found: Vec<(String, PathBuf)> = Vec::new();
    for folder in folders() {
        let Ok(dir) = std::fs::read_dir(&folder) else { continue };
        for path in dir.flatten().map(|entry| entry.path()) {
            if path.extension().is_some_and(|ext| ext.eq_ignore_ascii_case("json"))
                && let Some(name) = path.file_stem().and_then(|s| s.to_str())
                && !found.iter().any(|(known, _)| known.eq_ignore_ascii_case(name))
            {
                found.push((name.to_string(), path));
            }
        }
    }
    found.sort_by_key(|(name, _)| name.to_lowercase());
    let mut problems = Vec::new();
    let mut maps = Vec::new();
    for (name, path) in found {
        let read = std::fs::read(&path).map_err(|err| err.to_string());
        match read.and_then(|bytes| parse(&bytes).map(|file| (bytes, file))) {
            Ok((bytes, file)) => maps.push(Entry {
                name,
                modes: file.plays,
                path: Some(path),
                bytes: Some(Arc::new(bytes)),
            }),
            Err(why) => problems.push(format!("map {}: {why}", path.display())),
        }
        if maps.len() >= (u8::MAX - crate::map::BUILT_IN) as usize {
            break;
        }
    }
    *MAPS.write().unwrap() = maps;
    problems
}

/// How many there are.
pub fn count() -> usize {
    MAPS.read().unwrap().len()
}

/// The `index`th one's name.
pub fn name(index: usize) -> Option<String> {
    MAPS.read().unwrap().get(index).map(|entry| entry.name.clone())
}

/// The `index`th one's file, when this game read it from one.
pub fn path(index: usize) -> Option<PathBuf> {
    MAPS.read().unwrap().get(index)?.path.clone()
}

/// True if the `index`th one is played in `mode`.
pub fn plays(index: usize, mode: u8) -> bool {
    MAPS.read().unwrap().get(index).is_some_and(|entry| entry.modes.contains(&mode))
}

/// Every one's name, and the modes it is played in: what a server tells
/// whoever joins.
pub fn list() -> Vec<(String, Vec<u8>)> {
    MAPS.read().unwrap().iter().map(|entry| (entry.name.clone(), entry.modes.clone())).collect()
}

/// Joined somebody's game: theirs are the maps there are. One of ours with
/// the same name in the same place keeps what we know of it until we are
/// sent theirs.
pub fn take_list(list: Vec<(String, Vec<u8>)>) {
    let mut maps = MAPS.write().unwrap();
    let old = std::mem::take(&mut *maps);
    *maps = list
        .into_iter()
        .enumerate()
        .map(|(index, (name, modes))| {
            let kept = old.get(index).filter(|entry| entry.name == name);
            Entry {
                modes,
                path: kept.and_then(|entry| entry.path.clone()),
                bytes: kept.and_then(|entry| entry.bytes.clone()),
                name,
            }
        })
        .collect();
}

/// The `index`th one's file, to send.
pub fn bytes(index: usize) -> Option<Arc<Vec<u8>>> {
    MAPS.read().unwrap().get(index)?.bytes.clone()
}

/// Sent the `index`th one's file: keep it, if it can be played.
pub fn take_bytes(index: usize, bytes: Vec<u8>) -> Result<(), String> {
    let file = parse(&bytes)?;
    let mut maps = MAPS.write().unwrap();
    let entry = maps.get_mut(index).ok_or("no such map")?;
    entry.modes = file.plays;
    entry.bytes = Some(Arc::new(bytes));
    Ok(())
}

/// Reads the `index`th one's file again: true if it changed (and can still
/// be played; if it cannot, the last good one is kept, and said why).
pub fn reload(index: usize) -> Result<bool, String> {
    let path = {
        let maps = MAPS.read().unwrap();
        let Some(path) = maps.get(index).and_then(|entry| entry.path.clone()) else { return Ok(false) };
        path
    };
    let bytes = std::fs::read(&path).map_err(|err| format!("map {}: {err}", path.display()))?;
    let changed = self::bytes(index).is_none_or(|old| *old != bytes);
    if changed {
        take_bytes(index, bytes).map_err(|why| format!("map {}: {why}", path.display()))?;
    }
    Ok(changed)
}

/// The `index`th one built as map `id`, if we have it.
pub fn map(index: usize, id: u8) -> Option<Map> {
    let bytes = bytes(index)?;
    let file = parse(&bytes).ok()?;
    Some(build(id, &file))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::map::STEP_UP;

    /// A cube from `lo` to `hi`, as the exporter writes one.
    fn cube(lo: [f32; 3], hi: [f32; 3]) -> String {
        let c = |x: bool, y: bool, z: bool| [if x { hi[0] } else { lo[0] }, if y { hi[1] } else { lo[1] }, if z { hi[2] } else { lo[2] }];
        let corners: Vec<[f32; 3]> = (0..8).map(|i| c(i & 1 != 0, i & 2 != 0, i & 4 != 0)).collect();
        format!(
            r#"{{"corners": {corners:?}, "faces": [[0,2,3,1],[4,5,7,6],[0,1,5,4],[2,6,7,3],[0,4,6,2],[1,3,7,5]], "color": [0.5, 0.5, 0.5], "texture": "slab"}}"#
        )
    }

    fn course_file() -> String {
        format!(
            r#"{{
                "format": 1,
                "solids": [{}, {}],
                "spawns": [{{"at": [0, 0, -5], "facing": [0, -1]}}],
                "start": {{"center": [0, 2, -5], "half": [5, 2, 5], "facing": [0, -1]}},
                "checkpoints": [{{"gate": {{"center": [0, 2, -30], "half": [5, 4, 0.5], "facing": [0, -1]}},
                                  "respawn": {{"at": [0, 0, -32], "facing": [0, -1], "speed": 20}}}}],
                "finish": {{"center": [0, 2, -50], "half": [5, 4, 0.5], "facing": [0, -1]}},
                "kills": [{{"center": [0, -20, -30], "half": [100, 5, 100], "facing": [0, -1]}},
                          {{"center": [0, -50, -150], "half": [100, 1, 100], "facing": [0, -1],
                            "axes": [[1, 0, 0], [0, 0.7071, -0.7071], [0, -0.7071, -0.7071]]}}]
            }}"#,
            cube([-5.0, -1.0, -60.0], [5.0, 0.0, 0.0]),
            cube([-5.0, -1.0, -100.0], [5.0, 0.0, -70.0]),
        )
    }

    #[test]
    fn a_course_file_builds_a_course() {
        let file = parse(course_file().as_bytes()).unwrap();
        let map = build(9, &file);
        let course = map.course.as_ref().expect("a course");
        assert_eq!(course.gates.len(), 1);
        assert_eq!(map.ramps.len(), 2);
        assert_eq!(map.textures, vec![([0.5, 0.5, 0.5], "slab".to_string())]);
        // Standing on the floor at the spawn, not in it.
        assert!(map.is_free(map.spawns[0].pos, PLAYER_HALF));
        assert!(!map.is_free(map.spawns[0].pos - Vec3::Y * 0.1, PLAYER_HALF));
        assert!(course.start.contains(course.start_point.pos));
        // Back on after the checkpoint moving the way it faces.
        let respawn = course.gates[0].1;
        assert!((respawn.vel - Vec3::new(0.0, 0.0, -20.0)).length() < 1e-4);
        // Through a gate facing -z is going -z.
        assert!(course.finish.entered(Vec3::new(0.0, 2.0, -49.0), Vec3::new(0.0, 2.0, -51.0)).is_some());
        assert!(course.fallen(Vec3::new(0.0, -20.0, -30.0), 1));
        // A course catches a fall before the map's safety net does.
        assert!(course.floors.iter().all(|floor| *floor > map.abyss));
        assert!(!course.fallen(Vec3::new(0.0, 1.0, -30.0), 1));
        // The second kill zone slopes down 45 degrees towards -z: in it 50 m
        // down the slope, but not level with its centre 50 m on.
        assert!(course.kills[1].contains(Vec3::new(0.0, -85.35, -185.35)));
        assert!(!course.kills[1].contains(Vec3::new(0.0, -50.0, -200.0)));
    }

    /// The example made by `blender/example_surf_map.py` is a course.
    #[test]
    fn the_example_map_is_a_course() {
        let bytes = std::fs::read("blender/example surf.json").expect("the example map");
        let map = build(9, &parse(&bytes).unwrap());
        let course = map.course.as_ref().unwrap();
        assert_eq!(course.gates.len(), 1);
        assert_eq!(map.spawns.len(), 16);
        for spawn in &map.spawns {
            assert!(map.is_free(spawn.pos, PLAYER_HALF), "a spawn inside the deck at {}", spawn.pos);
            assert!(!map.is_free(spawn.pos - Vec3::Y * 0.1, PLAYER_HALF), "a spawn in the air at {}", spawn.pos);
            assert!(course.start.contains(spawn.pos));
        }
    }

    #[test]
    fn a_map_is_played_in_the_modes_it_names_or_the_ones_it_can_be() {
        use crate::modes::{MODE_FFA, MODE_GUN_RUN, MODE_RACE, MODE_TEAMS, MODE_TRIAL};
        // A course with nothing said: both racing modes.
        assert_eq!(parse(course_file().as_bytes()).unwrap().plays, [MODE_RACE, MODE_TRIAL]);
        // Somewhere to fight with nothing said: the modes that need no more.
        let arena = format!(r#"{{"format": 1, "solids": [{}], "spawns": [{{"at": [0, 0, -5], "facing": [0, -1]}}]}}"#, cube([-5.0, -1.0, -9.0], [5.0, 0.0, 0.0]));
        assert_eq!(parse(arena.as_bytes()).unwrap().plays, [MODE_FFA, MODE_TEAMS, MODE_GUN_RUN]);
        // Naming them narrows it; one this game does not know is passed over.
        let trial_only = course_file().replace(r#""format": 1,"#, r#""format": 1, "modes": ["TRIAL", "from the future"],"#);
        assert_eq!(parse(trial_only.as_bytes()).unwrap().plays, [MODE_TRIAL]);
        // Made for a mode it has not what it takes for: said, not played.
        let wrong = arena.replace(r#""format": 1,"#, r#""format": 1, "modes": ["race"],"#);
        assert!(parse(wrong.as_bytes()).err().unwrap().contains("made for race, but it has no start and finish"));
        let hill = arena.replace(r#""format": 1,"#, r#""format": 1, "modes": ["hill"],"#);
        assert!(parse(hill.as_bytes()).err().unwrap().contains("made for king of the hill, but it has no hill to hold"));
        let unknown = arena.replace(r#""format": 1,"#, r#""format": 1, "modes": ["from the future"],"#);
        assert!(parse(unknown.as_bytes()).err().unwrap().contains("modes this game does not have"));
    }

    fn sniper_file() -> String {
        format!(
            r#"{{
                "format": 1,
                "modes": ["sniper"],
                "solids": [{}],
                "spawns": [{{"at": [0, 0, -5], "facing": [0, -1]}}, {{"at": [3, 0, -5], "facing": [0, -1]}},
                           {{"at": [0, 0, -90], "facing": [0, 1], "role": "Sniper"}}],
                "finish": {{"center": [0, 2, -80], "half": [5, 2, 3], "facing": [0, -1]}}
            }}"#,
            cube([-10.0, -1.0, -100.0], [10.0, 0.0, 0.0]),
        )
    }

    #[test]
    fn a_sniper_map_has_a_spawn_for_the_sniper_and_a_finish_to_reach() {
        use crate::modes::MODE_SNIPER;
        let file = parse(sniper_file().as_bytes()).unwrap();
        assert_eq!(file.plays, [MODE_SNIPER]);
        let map = build(9, &file);
        assert!(map.course.is_none());
        assert_eq!(map.spawns.len(), 2, "the runners' spawns only");
        assert_eq!(map.posts(SNIPER_ROLE).count(), 1);
        let finish = map.zone(FINISH_ZONE).expect("a finish");
        assert!(finish.contains(Vec3::new(0.0, 0.9, -80.0)) && !finish.contains(map.spawns[0].pos));
        // Without what the mode needs, it says what is missing.
        let no_post = sniper_file().replace(r#", "role": "Sniper""#, "");
        assert!(parse(no_post.as_bytes()).err().unwrap().contains("no spawn for the sniper"));
        let no_finish = sniper_file().replace(r#""finish""#, r#""unused""#);
        assert!(parse(no_finish.as_bytes()).err().unwrap().contains("no finish for the runners"));
        // Nobody's spawn at all: nowhere for the runners.
        let only_post = sniper_file().replace(r#"{"at": [0, 0, -5], "facing": [0, -1]}, {"at": [3, 0, -5], "facing": [0, -1]},"#, "");
        assert!(parse(only_post.as_bytes()).err().unwrap().contains("no spawn"));
    }

    /// The example made by `blender/example_sniper_map.py` is a map for the
    /// sniper mode: runners at one end, the sniper up on the platform at
    /// the other, looking down the yard, with the finish under it.
    #[test]
    fn the_example_sniper_map_is_one() {
        use crate::modes::MODE_SNIPER;
        let bytes = std::fs::read("blender/example sniper.json").expect("the example map");
        let file = parse(&bytes).unwrap();
        assert_eq!(file.plays, [MODE_SNIPER]);
        let map = build(9, &file);
        assert_eq!(map.spawns.len(), 8);
        let post = map.posts(SNIPER_ROLE).next().expect("a spawn for the sniper");
        let finish = map.zone(FINISH_ZONE).expect("a finish");
        for spawn in map.spawns.iter().chain([post]) {
            assert!(map.is_free(spawn.pos, PLAYER_HALF), "a spawn inside something at {}", spawn.pos);
            assert!(!map.is_free(spawn.pos - Vec3::Y * 0.1, PLAYER_HALF), "a spawn in the air at {}", spawn.pos);
            assert!(!finish.contains(spawn.pos), "a spawn in the finish at {}", spawn.pos);
        }
        // The sniper is high up, far from the runners, facing them.
        let runners = map.spawns[0].pos;
        assert!(post.pos.y > runners.y + 10.0 && post.pos.distance(runners) > 150.0);
        let facing = crate::map::look_dir(post.yaw, 0.0);
        assert!(facing.dot((runners - post.pos).with_y(0.0).normalize()) > 0.9, "the sniper looks away from the yard");
        // Nobody is in the sniper's sights where they come in.
        let eye = post.pos + Vec3::Y * (crate::map::STAND_EYE - PLAYER_HALF.y);
        for spawn in &map.spawns {
            let to = spawn.pos - eye;
            assert!(map.raycast(eye, to.normalize(), to.length() - 0.5).is_some(), "the sniper sees the spawn at {}", spawn.pos);
        }
        // The finish is on the ground, under the platform.
        assert!(finish.contains(Vec3::new(post.pos.x, PLAYER_HALF.y, post.pos.z)));
    }

    /// A file can make a night of it: a dim blue moon, close fog, lamps and
    /// fires, and solids that glow. One that says nothing is lit as by day.
    #[test]
    fn a_map_file_says_how_it_is_lit() {
        let day = build(9, &parse(sniper_file().as_bytes()).unwrap());
        assert_eq!((day.look.sun, day.look.sun_color, day.look.ambient), (10000.0, [1.0; 3], 480.0));
        assert!(day.lamps.is_empty() && day.glows.is_empty());
        let night = sniper_file()
            .replace(
                r#""format": 1,"#,
                r#""format": 1, "sky": [0.02, 0.03, 0.06],
                   "light": {"sun": 1500, "sun_color": [0.6, 0.7, 1.0], "sun_from": [10, 40, -200], "ambient": 150, "fog": [30, 260]},
                   "lamps": [{"at": [0, 1.2, -40], "color": [1.0, 0.6, 0.3], "power": 400000, "range": 18, "flicker": true},
                             {"at": [5, 7, -60], "color": [1.0, 0.9, 0.7], "power": 900000,
                              "spot": {"to": [0, -2, 0], "angle": 120, "blend": 0.5}}],
                   "mist": [{"center": [0, 1.5, -50], "half": [10, 1.5, 50], "facing": [0, -1], "density": 1.5},
                            {"center": [0, 1.5, -50], "half": [10, 0, 50], "facing": [0, -1]}],
                   "steam": [{"at": [2, 0, -30]}, {"at": [-4, 0, -70], "size": 1.6}],"#,
            )
            .replace(r#""texture": "slab""#, r#""texture": "slab", "glow": 3.0"#);
        let map = build(9, &parse(night.as_bytes()).unwrap());
        assert_eq!((map.look.sun, map.look.sun_color, map.look.ambient), (1500.0, [0.6, 0.7, 1.0], 150.0));
        assert_eq!(map.look.fog, Some((30.0, 260.0)));
        // The moon is where the file says, far off.
        assert!(map.look.sun_from.normalize().distance(Vec3::new(10.0, 40.0, -200.0).normalize()) < 1e-4);
        assert_eq!(map.lamps.len(), 2);
        assert!(map.lamps[0].flicker && !map.lamps[1].flicker);
        // The second is a spot lamp, shining down in a cone 120 degrees across.
        let cone = map.lamps[1].cone.expect("a spot lamp");
        assert!(map.lamps[0].cone.is_none() && cone.towards == Vec3::NEG_Y);
        assert!((cone.outer.to_degrees() - 60.0).abs() < 1e-3 && (cone.inner.to_degrees() - 30.0).abs() < 1e-3);
        assert_eq!((map.lamps[0].range, map.lamps[1].range), (18.0, 25.0));
        assert_eq!(map.glows, vec![([0.5, 0.5, 0.5], 3.0)]);
        // Mist lies in its box (one with no height is none), and steam comes
        // out of its vents, as big as the file says.
        assert!(day.mists.is_empty() && day.vents.is_empty());
        assert_eq!(map.mists.len(), 1);
        assert_eq!((map.mists[0].center, map.mists[0].half, map.mists[0].density), (Vec3::new(0.0, 1.5, -50.0), Vec3::new(10.0, 1.5, 50.0), 1.5));
        assert_eq!(map.vents.iter().map(|vent| (vent.pos, vent.size)).collect::<Vec<_>>(), [(Vec3::new(2.0, 0.0, -30.0), 1.0), (Vec3::new(-4.0, 0.0, -70.0), 1.6)]);
        // A sun under the ground, or fog that ends before it starts, is left as by day.
        let wrong = night.replace(r#""sun_from": [10, 40, -200]"#, r#""sun_from": [10, -40, -200]"#).replace(r#""fog": [30, 260]"#, r#""fog": [300, 260]"#);
        let map = build(9, &parse(wrong.as_bytes()).unwrap());
        assert_eq!((map.look.sun_from, map.look.fog), (day.look.sun_from, day.look.fog));
        let broken = night.replace(r#""power": 400000"#, r#""power": "bright""#);
        assert!(parse(broken.as_bytes()).is_err());
    }

    /// No map has more solids than this to collide with and to draw (its
    /// own and its models' boxes): Sniper Street, the heaviest shipped, has
    /// some 2300.
    const MOST_SOLIDS: usize = 5000;
    /// How high somebody gets with a jump and the one in the air after it.
    const JUMP: f32 = 3.0;

    /// What is wrong with a map built from a file, whatever it is for: a
    /// spawn in something or in the air; somewhere bots cannot get to from
    /// where they come in (a flag, the hill, the finish); somewhere to fall
    /// off it (but on a course, where that is the game); too many solids.
    fn sound(map: &Map, file: &File) -> Vec<String> {
        let mut problems = Vec::new();
        let stands = |pos: Vec3| map.is_free(pos, PLAYER_HALF) && !map.is_free(pos - Vec3::Y * 0.1, PLAYER_HALF);
        let spawns: Vec<&Spawn> = map
            .spawns
            .iter()
            .chain(map.posts.iter().map(|(_, spawn)| spawn))
            .chain(map.flags.iter().flat_map(|flag| &flag.spawns))
            .chain(map.bases.iter().flatten())
            .collect();
        for spawn in &spawns {
            if !stands(spawn.pos) {
                problems.push(format!("a spawn in something, or in the air, at {}", spawn.pos));
            }
        }
        // Every cable can be ridden from end to end, and lets go over something.
        for index in 0..map.ziplines.len() {
            problems.extend(crate::zipline::problems(map, index));
        }
        let solids = map.ramps.len() + map.blocks.len();
        if solids > MOST_SOLIDS {
            problems.push(format!("{solids} solids ({MOST_SOLIDS} at most)"));
        }
        if map.course.is_some() {
            return problems;
        }
        // Bots get from where they come in to everywhere a mode sends them.
        let mut places: Vec<(String, Vec3)> = map.flags.iter().map(|flag| (format!("flag {}", flag.name), flag.spawns.first().map_or(flag.pos, |spawn| spawn.pos))).collect();
        if file.hill.is_some() {
            places.push(("the hill".to_string(), map.hill));
        }
        if let Some(finish) = map.zone(FINISH_ZONE) {
            places.push(("the finish".to_string(), finish.center));
        }
        if !places.is_empty() {
            let nav = crate::nav::NavGrid::new(map);
            // One of each cluster of spawns: those of a base start together.
            let mut starts: Vec<Vec3> = Vec::new();
            for spawn in map.spawns.iter().chain(map.bases.iter().flatten()) {
                if !starts.iter().any(|start| start.distance(spawn.pos) < 8.0) {
                    starts.push(spawn.pos);
                }
            }
            for start in starts {
                for (name, place) in &places {
                    let way = nav.path(map, start, *place);
                    let last = way.as_ref().and_then(|way| way.last()).copied();
                    if !last.is_some_and(|last| (last - *place).with_y(0.0).length() < 4.0) {
                        problems.push(format!("no way on foot from the spawn at {start} to {name}"));
                    }
                }
            }
        }
        // Nowhere to fall off: everywhere somebody can get to from a spawn,
        // by walking, dropping and jumping, has something under it.
        const STEP: f32 = 0.5;
        // Not on the lines things are built along.
        let at = |i: i32, k: i32| (i as f32 * STEP + 0.137, k as f32 * STEP + 0.171);
        let mut reached = std::collections::HashSet::new();
        let mut to_visit: Vec<(i32, i32, f32)> = Vec::new();
        for spawn in &spawns {
            let (i, k) = ((spawn.pos.x / STEP).round() as i32, (spawn.pos.z / STEP).round() as i32);
            to_visit.push((i, k, spawn.pos.y - PLAYER_HALF.y));
        }
        let mut edge: Option<Vec3> = None;
        while let Some((i, k, feet)) = to_visit.pop() {
            for (di, dk) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                let (x, z) = at(i + di, k + dk);
                // From as high as a jump gets, down to whatever is there.
                let top = Vec3::new(x, feet + JUMP + PLAYER_HALF.y, z);
                if !map.is_free(top, PLAYER_HALF) && !map.is_free(top.with_y(feet + STEP_UP + PLAYER_HALF.y + 0.05), PLAYER_HALF) {
                    continue;
                }
                let from = if map.is_free(top, PLAYER_HALF) { top } else { top.with_y(feet + STEP_UP + PLAYER_HALF.y + 0.05) };
                let landed = match map.raycast(from, Vec3::NEG_Y, from.y - map.abyss) {
                    Some(drop) => from.y - drop,
                    // Nothing right under it: at an edge somebody still
                    // stands, half over it; past it, they fall as far as
                    // a whole player fits.
                    None => {
                        let mut center = from;
                        while center.y > map.abyss && map.is_free(center - Vec3::Y * 0.2, PLAYER_HALF) {
                            center.y -= 0.2;
                        }
                        if center.y <= map.abyss {
                            edge.get_or_insert(Vec3::new(x, feet, z));
                            continue;
                        }
                        center.y - PLAYER_HALF.y
                    }
                };
                if !map.is_free(Vec3::new(x, landed + PLAYER_HALF.y + 0.05, z), PLAYER_HALF) {
                    continue;
                }
                if reached.insert((i + di, k + dk, (landed / 1.0).round() as i32)) {
                    to_visit.push((i + di, k + dk, landed));
                }
            }
            if reached.len() > 4_000_000 {
                problems.push("it goes on for ever: wall in the part that is played in".to_string());
                break;
            }
        }
        if let Some(edge) = edge {
            problems.push(format!("somebody can fall off it, near {edge}"));
        }
        problems
    }

    /// What `base64` reads back, for the tests' ground.
    fn to_base64(bytes: &[u8]) -> String {
        const ALPHABET: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        let mut out = String::new();
        for chunk in bytes.chunks(3) {
            let bits = chunk.iter().enumerate().fold(0u32, |bits, (k, byte)| bits | (*byte as u32) << (16 - 8 * k));
            for k in 0..4 {
                out.push(if k <= chunk.len() { ALPHABET[(bits >> (18 - 6 * k) & 63) as usize] as char } else { '=' });
            }
        }
        out
    }

    /// A map with ground 40 m square, rising 1 m in 10 towards +x, and
    /// everything a built-in map has on it.
    fn country_file() -> String {
        let size = 21;
        let mut heights = Vec::new();
        let mut colors = Vec::new();
        for _ in 0..size {
            for i in 0..size {
                let centimetres = ((i as f32 * 2.0 - 20.0) * 10.0) as i16;
                heights.extend(centimetres.to_le_bytes());
                colors.extend([100u8, 150, 50]);
            }
        }
        format!(
            r#"{{
                "format": 2,
                "terrain": {{"origin": [-20, -20], "cell": 2, "size": {size}, "heights": "{}", "colors": "{}"}},
                "roads": [{{"points": [[-20, 10], [20, 10]], "width": 4}}, {{"points": [[-20, -14], [0, -14], [20, -12]], "width": 3, "paved": false}}],
                "props": [{{"prop": "crate", "at": [5, 0.5, 0], "turn": 90}}, {{"prop": "pine", "at": [-12, -1.2, -6], "turn": 37, "scale": 1.2}}],
                "flags": [{{"name": "a", "at": [-10, 0, 0], "spawns": [{{"at": [-10, -0.6, 4], "facing": [0, -1]}}]}},
                          {{"name": "B", "at": [10, 1, 0], "radius": 6, "spawns": [{{"at": [10, 1.9, 4], "facing": [0, -1]}}]}}],
                "bases": [[{{"at": [0, 0, 16], "facing": [0, -1]}}], [{{"at": [0, 0, -16], "facing": [0, 1]}}]],
                "hill": [0, 0, 0],
                "pads": [{{"at": [-6, -0.6, 14], "to": [6, 0.6, 14], "over": 2}}, {{"at": [14, 1.4, 14], "up": 5, "half": 1.5}}],
                "ziplines": [{{"ends": [[-14, 0, -8], [14, 2, -8]], "poles": [4, 5]}}, {{"ends": [[-10, 5, 8], [10, 6, 8]], "poles": [0, 0]}}],
                "armor": [[0, 0, 5]],
                "play": [[-18, -18], [18, 18]]
            }}"#,
            to_base64(&heights),
            to_base64(&colors),
        )
    }

    /// A file holds what a built-in map has: ground, roads, models from the
    /// library, flags and bases, a hill, jump pads and armor.
    #[test]
    fn a_map_file_holds_what_a_built_in_map_has() {
        use crate::modes::{MODE_CONQUEST, MODE_FFA, MODE_GUN_RUN, MODE_HILL, MODE_TEAMS};
        assert_eq!(base64(&to_base64(&[1, 2, 3, 4, 250])), Some(vec![1, 2, 3, 4, 250]));
        assert_eq!(base64("not base64!"), None);
        let file = parse(country_file().as_bytes()).unwrap();
        assert_eq!(file.plays, [MODE_FFA, MODE_TEAMS, MODE_HILL, MODE_CONQUEST, MODE_GUN_RUN]);
        let map = build(9, &file);
        // The ground, as high as the file says, and painted.
        let terrain = map.terrain.as_ref().expect("ground");
        assert!((map.ground(10.0, 3.0).unwrap() - 1.0).abs() < 1e-3 && (map.ground(-7.0, -11.0).unwrap() + 0.7).abs() < 1e-3);
        assert_eq!(terrain.color(0.0, 0.0), Some([100.0 / 255.0, 150.0 / 255.0, 50.0 / 255.0]));
        // Two roads, each coloured into the ground: gravel under the
        // asphalt, dirt for the track.
        assert_eq!(map.roads.iter().map(|road| (road.points.len(), road.width, road.paved)).collect::<Vec<_>>(), [(2, 4.0, true), (3, 3.0, false)]);
        assert_eq!(terrain.color(0.0, 10.0), Some(GRAVEL.to_array()));
        assert_eq!(terrain.color(-10.0, -14.0), Some(DIRT.to_array()));
        // Its models, where and how the file says, and a pole at each flag:
        // they block the way.
        let crate_ = map.props.iter().find(|prop| PROPS[prop.model].name == "crate").unwrap();
        assert!((crate_.pos, crate_.scale) == (Vec3::new(5.0, 0.5, 0.0), 1.0) && (crate_.yaw - std::f32::consts::FRAC_PI_2).abs() < 1e-5);
        assert!(!map.is_free(Vec3::new(5.0, 1.0, 0.0), PLAYER_HALF) && !map.is_free(Vec3::new(-12.0, 0.0, -6.0), PLAYER_HALF));
        assert!(map.has_flagpoles() && map.props.len() == 4);
        // The flags, each with its foot on the ground and its spawns
        // standing on it, whatever height the file gave them.
        assert_eq!(map.flags.iter().map(|flag| (flag.name, flag.pos, flag.radius)).collect::<Vec<_>>(), [('A', Vec3::new(-10.0, -1.0, 0.0), 11.0), ('B', Vec3::new(10.0, 1.0, 0.0), 6.0)]);
        let stands = |pos: Vec3| map.is_free(pos, PLAYER_HALF) && !map.is_free(pos - Vec3::Y * 0.1, PLAYER_HALF);
        for spawn in map.flags.iter().flat_map(|flag| &flag.spawns).chain(map.bases.iter().flatten()) {
            assert!(stands(spawn.pos), "a spawn in the ground, or in the air, at {}", spawn.pos);
        }
        // With no spawn of nobody's, anybody comes in at those.
        assert_eq!((map.bases[0].len(), map.bases[1].len(), map.spawns.len()), (1, 1, 4));
        assert_eq!(map.hill, Vec3::ZERO);
        assert_eq!(map.armor_spots, [Vec3::new(0.0, 0.0, 5.0)]);
        // The first pad throws you to where it says, the second straight up.
        let (arrow, plain) = (&map.pads[0], &map.pads[1]);
        assert!(arrow.direction().is_some() && plain.direction().is_none() && plain.half_size == 1.5);
        let (mut at, mut vel) = (arrow.center, arrow.launch);
        let mut top = at.y;
        while vel.y > 0.0 || at.y > 0.6 {
            vel.y -= GRAVITY / 600.0;
            at += vel / 600.0;
            top = top.max(at.y);
        }
        assert!((at - Vec3::new(6.0, 0.6, 14.0)).length() < 0.1 && (top - 2.6).abs() < 0.05, "thrown to {at}, {top} high");
        assert!((plain.launch.y * plain.launch.y / (2.0 * GRAVITY) - 5.0).abs() < 1e-3);
        // A cable from the top of one pole to the top of the other, each
        // standing on the ground whatever height the file gave it; one with
        // no poles is fixed where the file says. Both can be ridden.
        let on_poles = map.ziplines[0];
        assert!(on_poles.ends[0].distance(Vec3::new(-14.0, 2.6, -8.0)) < 1e-3 && on_poles.ends[1].distance(Vec3::new(14.0, 6.4, -8.0)) < 1e-3, "{on_poles:?}");
        assert_eq!(on_poles.poles, [4.0, 5.0]);
        assert_eq!(map.ziplines[1], Zipline { ends: [Vec3::new(-10.0, 5.0, 8.0), Vec3::new(10.0, 6.0, 8.0)], poles: [0.0, 0.0] });
        for index in 0..2 {
            assert_eq!(crate::zipline::problems(&map, index), Vec::<String>::new());
        }
        let short = country_file().replace("[14, 2, -8]", "[-11, 0, -8]");
        assert!(parse(short.as_bytes()).is_err_and(|why| why.contains("zipline 0 is not one: its cable is 3.2 m long")));
        // Walled in where it says, and no further: bots keep inside it.
        assert!(!map.is_free(Vec3::new(19.0, 3.0, 0.0), PLAYER_HALF) && map.is_free(Vec3::new(17.0, 3.0, 0.0), PLAYER_HALF));
        assert_eq!(map.bounds, [Vec2::splat(-15.0), Vec2::splat(15.0)]);
        // Out of conquest the flagpoles are not there.
        assert!(!map.for_mode(MODE_FFA).has_flagpoles());

        // What it lacks for a mode it is made for, it says.
        let made_for = |modes: &str, file: String| parse(file.replace(r#""format": 2,"#, &format!(r#""format": 2, "modes": [{modes}],"#)).as_bytes()).err().unwrap_or_default();
        assert!(made_for(r#""conquest""#, country_file().replace(r#""bases""#, r#""spawns": [{"at": [0, 0, 16], "facing": [0, -1]}], "unused""#)).contains("no base for each team"));
        assert!(made_for(r#""conquest""#, country_file().replace(r#""flags""#, r#""unused""#)).contains("fewer than two flags"));
        assert!(made_for(r#""hill""#, country_file().replace(r#""hill""#, r#""unused""#)).contains("no hill to hold"));
        assert_eq!(made_for(r#""conquest", "hill""#, country_file()), "");
        // A model the game has not got, one turned as its boxes cannot be,
        // and ground that is not all there.
        let broken = |from: &str, to: &str| parse(country_file().replace(from, to).as_bytes()).err().unwrap_or_default();
        assert!(broken(r#""prop": "crate""#, r#""prop": "spaceship""#).contains("a model this game does not have (spaceship)"));
        assert!(broken(r#""turn": 90"#, r#""turn": 37"#).contains("only turns by quarter turns"));
        assert!(broken(r#""size": 21"#, r#""size": 22"#).contains("its ground has 441 heights, not 22 x 22"));
        assert!(broken(r#""format": 2"#, r#""format": 3"#).contains("it needs a newer game"));
        assert!(broken(r#""name": "B""#, r#""name": "A""#).contains("two flags called A"));
    }

    /// The add-on knows the library's models by name, and which of them
    /// turn only by quarter turns: as the game does.
    #[test]
    fn the_add_on_knows_the_games_models() {
        let source = std::fs::read_to_string("blender/shitshooter_maps.py").expect("the add-on");
        let table = source.split("PROPS = {").nth(1).and_then(|rest| rest.split('}').next()).expect("its list of models");
        let listed: Vec<(String, bool)> = table
            .split(',')
            .filter_map(|entry| entry.split_once(':'))
            .map(|(name, square)| (name.trim().trim_matches('"').to_string(), square.trim() == "True"))
            .collect();
        let known: Vec<(String, bool)> = PROPS.iter().enumerate().map(|(model, prop)| (prop.name.to_string(), !crate::map::turns_any_way(model))).collect();
        assert_eq!(listed, known);
        // And its noise is the game's, for ground made by a script.
        for ((x, z, octaves, seed), there) in [((1.3, -2.7, 4, 3), -0.062438905671778254), ((-40.1, 12.9, 3, 5), -0.012210394044621589)] {
            assert!((crate::terrain::fractal(x, z, octaves, seed) - there as f32).abs() < 1e-4);
        }
        assert!((crate::terrain::noise(10.25, -3.5, 77) - 0.015728713664454164).abs() < 1e-4);
    }

    /// The example made by `blender/example_conquest_map.py` is a conquest
    /// map, all of it from the file, and bots play a match on it.
    #[test]
    fn the_example_conquest_map_is_played() {
        use crate::modes::{MODE_CONQUEST, MODE_HILL};
        let bytes = std::fs::read("blender/example conquest.json").expect("the example map");
        let file = parse(&bytes).unwrap();
        assert!(file.plays.contains(&MODE_CONQUEST) && file.plays.contains(&MODE_HILL));
        let map = build(9, &file);
        assert_eq!((map.flags.len(), map.bases[0].len(), map.bases[1].len(), map.pads.len(), map.armor_spots.len(), map.roads.len()), (3, 16, 16, 4, 6, 2));
        assert!(map.terrain.is_some() && map.props.len() > 100);
        for problem in sound(&map, &file) {
            panic!("{problem}");
        }
        // The pads that throw you somewhere land you there, on your feet.
        for pad in map.pads.iter().filter(|pad| pad.direction().is_some()) {
            let mut pos = pad.center + Vec3::Y * (PLAYER_HALF.y + 0.05);
            let mut vel = pad.launch;
            let mut landed = false;
            for _ in 0..600 {
                vel.y -= GRAVITY / 60.0;
                if map.move_and_slide(&mut pos, &mut vel, PLAYER_HALF, 1.0 / 60.0) {
                    landed = true;
                    break;
                }
            }
            assert!(landed && (pos - pad.center).with_y(0.0).length() > 15.0, "the pad at {} throws nobody anywhere: {pos}", pad.center);
        }
        // Two minutes of conquest between bots: they take flags.
        let mut server = crate::server::testing::bots_on(build(9, &file), MODE_CONQUEST, 6);
        for _ in 0..60 * 120 {
            server.update_match(1.0 / 60.0);
        }
        let taken = modes::conquest::rules::flags(&server).iter().filter(|flag| flag.owner.is_some()).count();
        assert!(taken >= 2, "bots took {taken} flags in two minutes");
    }

    /// What is wrong with a map is found: a slab with nothing round it to
    /// fall off, a spawn in the air, a wall between a spawn and the finish.
    #[test]
    fn what_is_wrong_with_a_map_is_found() {
        let wrong = |text: String| {
            let file = parse(text.as_bytes()).unwrap();
            sound(&build(9, &file), &file).join("; ")
        };
        let slab = wrong(sniper_file());
        assert!(slab.contains("somebody can fall off it") && !slab.contains("spawn") && !slab.contains("no way"), "{slab}");
        // Walled in, there is nothing wrong with it.
        let walls = [([-11.0, -1.0, -101.0], [-10.0, 30.0, 1.0]), ([10.0, -1.0, -101.0], [11.0, 30.0, 1.0]), ([-11.0, -1.0, -101.0], [11.0, 30.0, -100.0]), ([-11.0, -1.0, 0.0], [11.0, 30.0, 1.0])];
        let walled = |more: &str| {
            let solids: Vec<String> = walls.iter().map(|(lo, hi)| cube(*lo, *hi)).collect();
            sniper_file().replace(r#""solids": ["#, &format!(r#""solids": [{}, {more}"#, solids.join(", ")))
        };
        assert_eq!(wrong(walled("")), "");
        assert!(wrong(walled("").replace(r#""at": [3, 0, -5]"#, r#""at": [3, 2, -5]"#)).contains("a spawn in something, or in the air, at [3, 2.95, -5]"));
        // A wall right across it, too high to jump.
        let cut = wrong(walled(&format!("{}, ", cube([-10.0, 0.0, -50.0], [10.0, 6.0, -49.0]))));
        assert!(cut.contains("no way on foot from the spawn at") && cut.contains("to the finish"), "{cut}");
    }

    /// Every map shipped with the game can be played: it is sound (see
    /// `sound`), whatever it is for. A sniper map among them is laid out
    /// for the mode: the runners come in standing on the
    /// ground and out of the sniper's sight, wherever on the platform the
    /// sniper stands; the sniper is well above them and far away; and there
    /// is a way on foot from where each runner comes in to the finish.
    #[test]
    fn the_shipped_maps_can_be_played() {
        use crate::modes::MODE_SNIPER;
        let mut maps = 0;
        for path in std::fs::read_dir("assets/maps").expect("the shipped maps").flatten().map(|entry| entry.path()) {
            if !path.extension().is_some_and(|ext| ext.eq_ignore_ascii_case("json")) {
                continue;
            }
            let name = path.display();
            let bytes = std::fs::read(&path).unwrap();
            let file = parse(&bytes).unwrap_or_else(|why| panic!("{name}: {why}"));
            let map = build(9, &file);
            maps += 1;
            let problems = sound(&map, &file);
            assert!(problems.is_empty(), "{name}: {}", problems.join("; "));
            if !file.plays.contains(&MODE_SNIPER) {
                continue;
            }
            let post = map.posts(SNIPER_ROLE).next().expect("a spawn for the sniper");
            let finish = map.zone(FINISH_ZONE).expect("a finish");
            let stands = |pos: Vec3| map.is_free(pos, PLAYER_HALF) && !map.is_free(pos - Vec3::Y * 0.1, PLAYER_HALF);
            for spawn in map.spawns.iter().chain([post]) {
                assert!(stands(spawn.pos), "{name}: a spawn in something, or in the air, at {}", spawn.pos);
                assert!(!finish.contains(spawn.pos), "{name}: a spawn in the finish at {}", spawn.pos);
            }
            let runners = map.spawns[0].pos;
            assert!(post.pos.y > runners.y + 5.0 && post.pos.distance(runners) > 60.0, "{name}: the sniper is on top of the runners");
            // Wherever the sniper can walk to from the post, across the
            // platform and up to its edge, no runner shows where they come in.
            let towards = (runners - post.pos).with_y(0.0).normalize();
            let across = Vec3::new(-towards.z, 0.0, towards.x);
            const STEP: f32 = 0.25;
            let mut reached = std::collections::HashSet::from([(0_i32, 0_i32)]);
            let mut to_visit = vec![(0_i32, 0_i32)];
            while let Some((side, forward)) = to_visit.pop() {
                let at = post.pos + across * side as f32 * STEP + towards * forward as f32 * STEP;
                let eye = at + Vec3::Y * (crate::map::STAND_EYE - PLAYER_HALF.y);
                for spawn in &map.spawns {
                    for height in [-0.8, 0.0, 0.85] {
                        let to = spawn.pos + Vec3::Y * height - eye;
                        assert!(
                            map.raycast(eye, to.normalize(), to.length() - 0.3).is_some(),
                            "{name}: from {at} the sniper sees the spawn at {}",
                            spawn.pos
                        );
                    }
                }
                for next in [(side - 1, forward), (side + 1, forward), (side, forward - 1), (side, forward + 1)] {
                    let at = post.pos + across * next.0 as f32 * STEP + towards * next.1 as f32 * STEP;
                    if next.0.abs() < 400 && next.1.abs() < 400 && stands(at) && reached.insert(next) {
                        to_visit.push(next);
                    }
                }
            }
            assert!(reached.len() > 100, "{name}: the sniper has nowhere to walk");
            let nav = crate::nav::NavGrid::new(&map);
            for spawn in &map.spawns {
                let way = nav.path(&map, spawn.pos, finish.center);
                let last = way.as_ref().and_then(|way| way.last()).copied();
                assert!(
                    last.is_some_and(|last| (last - finish.center).with_y(0.0).length() < 4.0),
                    "{name}: no way on foot from the spawn at {} to the finish",
                    spawn.pos
                );
            }
        }
        assert!(maps > 0, "no maps in assets/maps");
    }

    #[test]
    fn broken_files_say_what_is_wrong() {
        assert!(parse(b"{").err().unwrap().contains("not a map file"));
        let no_finish = course_file().replace(r#""finish""#, r#""unused""#);
        assert!(parse(no_finish.as_bytes()).err().unwrap().contains("no finish"));
        let old = course_file().replace(r#""format": 1"#, r#""format": 0"#);
        assert!(parse(old.as_bytes()).err().unwrap().contains("export it again"));
        // A finish with no start is for the sniper mode alone.
        let no_start = course_file().replace(r#""start""#, r#""unused""#).replace(r#""format": 1,"#, r#""format": 1, "modes": ["ffa"],"#);
        assert!(parse(no_start.as_bytes()).err().unwrap().contains("a finish but no start"));
    }
}
