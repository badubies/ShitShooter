//! Summit: a conquest map the size of Valley, fought over a terraced hill
//! fort. The hill stands in the middle with flag C on top, between two
//! bunkers and under a radio mast; a farm, a depot, a village and a quarry
//! hold the other four flags, one in each corner; the teams' walled bases
//! are at the north and south ends, and a sniper ridge looks in from the
//! west and from the east.
//!
//! The ground, the hill, the ridges, the trenches and the bases are the
//! same turned half a turn about the middle, so neither team has the better
//! of them. Only the four corner flags differ, and each team has one built
//! site and one open one on its side.
//!
//! What it is built for is checked by its tests: nobody on the hill or the
//! ridges sees into a base, the launch pads land where they are meant to,
//! and bots get between every flag and base. To see it from above while
//! changing it, run the ignored `preview` test with SUMMIT_PREVIEW set to a
//! .ppm path.
//!
//! Like Valley, everything is laid out here in code, the same on the server
//! and every client.

use std::f32::consts::{FRAC_PI_2, PI};

use bevy::math::{Vec2, Vec3};

use crate::{
    map::{Block, FlagPoint, JumpPad, Look, Map, PLAYER_HALF, Road, Spawn, look_dir},
    props::*,
    terrain::{Terrain, fractal},
    valley::{Pad, Polyline, Rng, RoadShape, footprint, profile, smoothstep},
};

/// Half the side of the square that is played in. Invisible walls stand
/// just outside it; the ground beyond rises into mountains.
const PLAY: f32 = 150.0;
const WALL: f32 = 153.0;
/// The ground grid: 481 m across in 2 m cells. Everything cut into the
/// ground (terraces, ramps, the pit, the trenches) has its edges on even
/// metres, where the grid's corners are.
const GRID: usize = 241;
const CELL: f32 = 2.0;
const GRAVITY: f32 = 22.0;

/// The capture points (x, z). North is -z.
const FLAGS: [(char, f32, f32); 5] = [
    ('A', -95.0, -75.0),
    ('B', 95.0, -75.0),
    ('C', 0.0, 0.0),
    ('D', -95.0, 75.0),
    ('E', 95.0, 75.0),
];
/// The middle of each team's base (x, z): north, then south.
const BASES: [(f32, f32); 2] = [(0.0, -129.0), (0.0, 129.0)];

// ---------------------------------------------------------------- the hill

/// The hill is a square with rounded corners (see `squircle`): its three
/// terraces reach this far out from the middle, and stand this high.
const TERRACE_REACH: [f32; 3] = [46.0, 30.0, 16.0];
const TERRACE_HEIGHT: [f32; 3] = [4.5, 9.0, 13.0];
/// The ground is level this far out round the hill's foot, and eases back
/// into the country by `FOOT_END`. The ring road runs round in between.
const FOOT: f32 = 56.0;
const FOOT_END: f32 = 70.0;
const RING_ROAD: f32 = 59.0;

/// How far (x, z) is from the middle, measured so that the points equally
/// far are a square with rounded corners.
fn squircle(x: f32, z: f32) -> f32 {
    (x.powi(4) + z.powi(4)).sqrt().sqrt()
}

/// How high above the hill's foot the terrace `reach` out from the middle
/// stands, if that is on the hill.
fn terrace(reach: f32) -> Option<f32> {
    (0..3).rev().find(|&k| reach < TERRACE_REACH[k]).map(|k| TERRACE_HEIGHT[k])
}

/// The hill's ramps on its north side, each also on the other three (turned
/// a quarter turn each time): the foot and the head of its centre line, half
/// its width, and the terraces it joins (0 is the ground).
const HILL_RAMPS: [(Vec2, Vec2, f32, usize, usize); 3] = [
    (Vec2::new(0.0, -56.0), Vec2::new(0.0, -40.0), 6.0, 0, 1),
    (Vec2::new(-31.0, -31.0), Vec2::new(-19.0, -19.0), 4.0, 1, 2),
    (Vec2::new(0.0, -24.0), Vec2::new(0.0, -12.0), 4.0, 2, 3),
];

// ---------------------------------------------------------------- ridges, pit, trenches

/// The sniper ridges: a flat-topped shoulder of the mountains at the west
/// and east edges, this far out and this wide (along z, either way from the
/// middle), with a ramp up each end and a launch pad at its foot.
const RIDGE_FACE: f32 = 116.0;
const RIDGE_HALF: f32 = 18.0;
const RIDGE_HEIGHT: f32 = 8.0;
const RIDGE_RAMP_X: f32 = 128.0;
const RIDGE_RAMP_FOOT: f32 = 46.0;

/// True if (x, z) is on top of the west ridge (`side` 0) or the east one.
fn on_ridge(side: usize, x: f32, z: f32) -> bool {
    let out = if side == 0 { -x } else { x };
    out >= RIDGE_FACE && z.abs() <= RIDGE_HALF
}

/// The quarry's pit: its middle, half its size, and how deep it is dug.
const PIT: (Vec2, Vec2) = (Vec2::new(99.0, 77.0), Vec2::new(21.0, 17.0));
const PIT_DEPTH: f32 = 3.0;
/// The ways down into it: the foot (on its floor) and the head (on its rim)
/// of each, and half its width.
const PIT_RAMPS: [(Vec2, Vec2, f32); 3] = [
    (Vec2::new(88.0, 77.0), Vec2::new(74.0, 77.0), 4.0),
    (Vec2::new(100.0, 70.0), Vec2::new(100.0, 56.0), 4.0),
    (Vec2::new(96.0, 84.0), Vec2::new(96.0, 98.0), 4.0),
];

fn in_pit(x: f32, z: f32) -> bool {
    let d = (Vec2::new(x, z) - PIT.0) / PIT.1;
    d.x.powi(4) + d.y.powi(4) <= 1.0
}

/// The trenches between each base and the hill, either side of the road:
/// (x0, z0, x1, z1) of each stretch on the north-east, the same on the other
/// three quarters. Deep enough to hide in crouched and to shoot out of
/// standing; their sides are gentle enough to run up anywhere.
const TRENCH: [(f32, f32, f32, f32); 3] = [(10.0, -88.0, 28.0, -84.0), (26.0, -88.0, 30.0, -78.0), (28.0, -82.0, 46.0, -78.0)];
const TRENCH_DEPTH: f32 = 1.6;

fn in_trench(x: f32, z: f32) -> bool {
    let (x, z) = (x.abs(), -z.abs());
    TRENCH.iter().any(|&(x0, z0, x1, z1)| x >= x0 && x <= x1 && z >= z0 && z <= z1)
}

/// A straight slope cut or banked into the ground: a ramp.
struct Slope {
    foot: Vec2,
    head: Vec2,
    half: f32,
    /// How high it is at its foot and at its head.
    from: f32,
    to: f32,
}

impl Slope {
    /// Its height at `at`, if that is on it.
    fn height(&self, at: Vec2) -> Option<f32> {
        let run = self.head - self.foot;
        let length = run.length();
        let along = (at - self.foot).dot(run) / (length * length);
        let across = (at - self.foot).perp_dot(run / length).abs();
        ((-1e-3..=1.001).contains(&along) && across <= self.half + 1e-3)
            .then(|| self.from + (self.to - self.from) * along.clamp(0.0, 1.0))
    }
}

/// `v` turned `quarters` quarter turns about the middle (north to west to
/// south to east), as `quarter_yaw` turns a model.
fn quarter(v: Vec2, quarters: usize) -> Vec2 {
    (0..quarters).fold(v, |v, _| Vec2::new(v.y, -v.x))
}

// ---------------------------------------------------------------- roads

/// The road from each base's yard out of its gate to the ring road.
const BASE_ROAD: [(f32, f32); 2] = [(0.0, -134.0), (0.0, -RING_ROAD)];
/// Dirt roads from the north base to its two flags, and the same from the
/// south base: they are the same turned half a turn, as the ground between
/// the bases is.
const BASE_LANES: [&[(f32, f32)]; 2] = [
    &[(-8.0, -111.0), (-30.0, -106.0), (-58.0, -93.0), (-76.0, -80.0), (-88.0, -74.0)],
    &[(8.0, -111.0), (30.0, -106.0), (58.0, -93.0), (76.0, -80.0), (88.0, -74.0)],
];
/// Dirt roads out in the corners, each fitted to its site: from every flag
/// to the nearest corner of the hill, and along the west and east edges
/// under the ridges, from flag to flag.
const SITE_LANES: [&[(f32, f32)]; 6] = [
    &[(-88.0, -70.0), (-70.0, -58.0), (-52.0, -50.0)],
    &[(88.0, -70.0), (70.0, -58.0), (52.0, -50.0)],
    &[(-88.0, 70.0), (-70.0, 58.0), (-52.0, 50.0)],
    &[(72.0, 74.0), (64.0, 61.0), (52.0, 50.0)],
    &[(-97.0, -56.0), (-102.0, -30.0), (-100.0, 0.0), (-102.0, 30.0), (-97.0, 56.0)],
    &[(90.0, -45.0), (102.0, -30.0), (100.0, 0.0), (102.0, 30.0), (100.0, 54.0)],
];

fn roads() -> Vec<RoadShape> {
    let shape = |points: Vec<Vec2>, width: f32, paved: bool| {
        let line = Polyline::new(points);
        let profile = profile(&line, rolling);
        RoadShape { line, width, paved, profile }
    };
    let mut roads = Vec::new();
    for turn in [1.0, -1.0] {
        roads.push(shape(BASE_ROAD.iter().map(|&(x, z)| Vec2::new(x, z) * turn).collect(), 7.0, true));
    }
    // The ring road: round the hill's foot and back to where it began.
    let ring = (0..=48).map(|k| {
        let dir = Vec2::from_angle(k as f32 * 2.0 * PI / 48.0);
        dir * RING_ROAD / squircle(dir.x, dir.y)
    });
    let mut ring = shape(ring.collect(), 7.0, true);
    // Level all the way round, at the height of the hill's foot.
    ring.profile.fill(rolling(0.0, 0.0));
    roads.push(ring);
    for points in BASE_LANES {
        for turn in [1.0, -1.0] {
            roads.push(shape(points.iter().map(|&(x, z)| Vec2::new(x, z) * turn).collect(), 4.0, false));
        }
    }
    for points in SITE_LANES {
        roads.push(shape(points.iter().map(|&(x, z)| Vec2::new(x, z)).collect(), 4.0, false));
    }
    roads
}

// ---------------------------------------------------------------- what stands where

const S: f32 = PI;
const E: f32 = FRAC_PI_2;
const W: f32 = -FRAC_PI_2;

/// A model on the map (model, x, z, yaw). Yaw 0 faces its front south (+z),
/// `S` north, `E` east, `W` west.
type Placed = (usize, f32, f32, f32);

/// Where the same thing stands for the other team: half a turn round the middle.
fn other_side((model, x, z, yaw): Placed) -> Placed {
    (model, -x, -z, yaw + PI)
}

/// The farm, round flag A: two barns to run through, set square round the
/// yard, a farmhouse, two silos for a landmark, and a lookout over the lane
/// to the hill.
const FARM: &[Placed] = &[
    (BARN, -100.0, -93.0, 0.0),
    (BARN, -109.0, -70.0, E),
    (HOUSE_WARM, -80.0, -91.0, 0.0),
    (SILO, -112.0, -91.0, 0.0),
    (SILO, -112.0, -84.0, 0.0),
    (SHED, -88.0, -60.0, 0.0),
    (WATCHTOWER, -74.0, -70.0, E),
    (WELL, -87.0, -81.0, 0.0),
    (CAR, -70.0, -85.0, 0.0),
    (CRATES, -92.0, -84.0, 0.0),
    (BARRELS, -106.5, -80.0, 0.0),
    (SANDBAGS, -82.0, -61.5, 0.0),
    (SANDBAGS, -96.0, -62.0, 0.0),
    (SANDBAGS, -72.5, -80.0, E),
    (HAYBALE, -90.0, -69.5, 0.0),
    (HAYBALE, -88.5, -69.9, E),
    (HAYBALE, -93.0, -64.8, 0.0),
    (HAYBALE, -94.5, -64.3, E),
    (HAYBALE, -95.0, -103.0, 0.0),
    (HAYBALE, -93.5, -102.6, E),
    // The paddock.
    (FENCE, -118.0, -58.0, 0.0),
    (FENCE, -114.0, -58.0, 0.0),
    (FENCE, -110.0, -58.0, 0.0),
    (FENCE, -106.0, -58.0, 0.0),
    (FENCE, -120.0, -60.2, E),
    (FENCE, -120.0, -64.2, E),
    (FENCE, -120.0, -68.2, E),
    (FENCE, -120.0, -72.2, E),
    (FENCE, -120.0, -76.2, E),
    (OAK, -119.0, -80.0, 0.0),
    (OAK, -71.0, -98.0, 0.0),
    (BIRCH, -86.0, -98.0, 0.0),
    (BIRCH, -119.0, -99.0, 0.0),
];

/// The depot, round flag B: two warehouses either side of a yard, their
/// roofs reached with launch pads, and aisles of containers west of it.
const DEPOT: &[Placed] = &[
    (WAREHOUSE, 106.0, -94.0, E),
    (WAREHOUSE, 106.0, -56.0, W),
    (WATCHTOWER, 123.0, -75.0, W),
    (CONTAINER, 74.0, -88.0, E),
    (CONTAINER, 74.0, -67.0, E),
    (CONTAINER, 80.0, -96.0, E),
    (CONTAINER, 80.0, -80.0, E),
    (CONTAINER, 80.0, -70.0, E),
    (CONTAINER, 80.0, -54.0, E),
    (CONTAINER, 86.0, -88.0, E),
    (CONTAINER, 86.0, -62.0, E),
    (CONTAINER, 112.0, -68.0, 0.0),
    (CONTAINER, 110.0, -82.0, 0.0),
    (CRATES, 90.0, -80.5, 0.0),
    (CRATES, 104.0, -68.5, E),
    (CRATE, 99.0, -84.5, 0.0),
    (BARRELS, 91.0, -67.0, 0.0),
    (BARRELS, 116.5, -84.0, 0.0),
    (BARRIER, 72.0, -75.0, E),
    (BARRIER, 91.0, -100.0, 0.0),
    (BARRIER, 91.0, -50.0, 0.0),
    (BARRIER, 117.0, -75.0, E),
    (CAR, 88.0, -104.0, 0.0),
    (CAR, 123.0, -60.0, E),
    (LAMP_POST, 93.0, -86.0, 0.0),
    (LAMP_POST, 93.0, -64.0, S),
    (LAMP_POST, 118.5, -86.0, 0.0),
    (LAMP_POST, 118.5, -64.0, S),
    (POWER_POLE, 71.0, -103.0, 0.0),
    (POWER_POLE, 71.0, -47.0, 0.0),
    (SANDBAGS, 76.0, -75.0, E),
];
/// Containers standing on another one (the one at this x and z).
const DEPOT_STACKED: &[Placed] = &[(CONTAINER, 74.0, -88.0, E), (CONTAINER, 80.0, -80.0, E), (CONTAINER, 86.0, -62.0, E)];

/// The village, round flag D: a street of houses running south to the
/// chapel, whose belfry looks over the south of the map.
const VILLAGE: &[Placed] = &[
    (CHAPEL, -95.0, 100.0, S),
    (HOUSE_TALL, -104.0, 74.0, E),
    (HOUSE, -104.5, 60.0, E),
    (HOUSE_WARM, -105.0, 88.0, E),
    (HOUSE_TALL_BRICK, -86.0, 60.0, W),
    (HOUSE_WARM, -85.5, 82.5, W),
    (HOUSE, -85.0, 95.5, W),
    (RUIN, -105.0, 48.0, 0.0),
    (RUIN, -85.0, 48.5, E),
    (WELL, -97.5, 83.0, 0.0),
    (CAR, -93.0, 58.5, 0.0),
    (CAR, -97.0, 68.0, E),
    (CRATES, -91.5, 86.0, 0.0),
    (BARRELS, -98.5, 55.0, 0.0),
    (SANDBAGS, -95.0, 45.0, 0.0),
    (SANDBAGS, -92.0, 79.0, 0.0),
    (LAMP_POST, -99.6, 54.5, E),
    (LAMP_POST, -90.4, 66.0, W),
    (LAMP_POST, -99.6, 67.0, E),
    (LAMP_POST, -90.4, 78.0, W),
    (LAMP_POST, -99.6, 81.0, E),
    // Back gardens.
    (FENCE, -112.0, 58.0, E),
    (FENCE, -112.0, 62.0, E),
    (FENCE, -112.0, 72.0, E),
    (FENCE, -112.0, 76.0, E),
    (FENCE, -113.0, 86.0, E),
    (FENCE, -113.0, 90.0, E),
    (FENCE, -78.0, 58.0, E),
    (FENCE, -78.0, 62.0, E),
    (FENCE, -78.0, 84.0, E),
    (FENCE, -78.0, 88.0, E),
    (OAK, -115.0, 67.0, 0.0),
    (OAK, -74.0, 67.0, 0.0),
    (BIRCH, -114.0, 81.0, 0.0),
    (BIRCH, -75.0, 93.0, 0.0),
    (OAK, -110.0, 108.0, 0.0),
    (BIRCH, -79.0, 106.0, 0.0),
];

/// The quarry, round flag E: a pit with the flag on its floor among the
/// boulders, two smokestacks for a landmark and a lookout on its rim.
const QUARRY: &[Placed] = &[
    (SMOKESTACK, 124.0, 54.0, 0.0),
    (SMOKESTACK, 129.0, 59.0, 0.0),
    (WATCHTOWER, 126.0, 88.0, W),
    (SHED, 71.0, 62.0, E),
    (SHED, 110.0, 101.0, S),
    (CONTAINER, 71.0, 91.0, E),
    (CONTAINER, 113.0, 53.0, 0.0),
    (TENT, 84.0, 54.0, 0.0),
    (POWER_POLE, 68.0, 70.0, 0.0),
    (POWER_POLE, 68.0, 100.0, 0.0),
    (CRATES, 76.0, 68.0, 0.0),
    (BARRELS, 115.5, 57.0, 0.0),
    (SANDBAGS, 76.0, 84.0, E),
    (SANDBAGS, 106.0, 58.0, 0.0),
    (SANDBAGS, 90.0, 96.5, 0.0),
    // Down in the pit.
    (CRATES, 106.0, 72.0, E),
    (BARRELS, 84.0, 85.0, 0.0),
    (CRATE, 109.0, 84.0, 0.0),
    (SANDBAGS, 101.0, 80.5, 0.0),
    (SANDBAGS, 89.0, 70.0, E),
];
/// Rocks in and around the pit: sunk a little, as rocks are.
const QUARRY_ROCKS: &[Placed] = &[
    (ROCK_LARGE, 86.0, 88.5, 0.0),
    (ROCK_LARGE, 109.5, 66.0, E),
    (ROCK_LARGE, 111.0, 78.0, 0.0),
    (ROCK_LARGE, 85.0, 67.0, E),
    (ROCK_MEDIUM, 92.5, 67.0, 0.0),
    (ROCK_MEDIUM, 91.0, 82.0, E),
    (ROCK_MEDIUM, 105.0, 90.0, 0.0),
    (ROCK_MEDIUM, 114.0, 67.5, E),
    (ROCK_FLAT, 106.0, 82.0, 0.0),
    (ROCK_FLAT, 101.5, 75.0, E),
    (ROCK_FLAT, 109.0, 89.5, 0.0),
    (ROCK_LARGE, 124.0, 72.0, 0.0),
    (ROCK_LARGE, 120.0, 99.0, E),
    (ROCK_MEDIUM, 80.0, 99.0, 0.0),
    (ROCK_LARGE, 74.0, 100.0, 0.0),
    (CLIFF, 131.0, 72.0, E),
    (CLIFF, 118.0, 106.0, 0.0),
    (PINE, 128.0, 98.0, 0.0),
    (PINE, 68.0, 82.0, 0.0),
    (PINE_SMALL, 122.0, 48.0, 0.0),
    (PINE_SMALL, 96.0, 51.0, 0.0),
    (PINE, 79.0, 105.0, 0.0),
];

/// The north base: a wall of earth-filled baskets with a gate facing the
/// hill and a way out at each back corner, a screen behind the gate so
/// nobody sees in through it, a lookout inside each front corner, and
/// tents. The south base is the same, half a turn round.
fn base() -> Vec<(Placed, f32)> {
    let mut out: Vec<(Placed, f32)> = vec![((GATE, 0.0, -115.0, 0.0), 0.0)];
    for side in [-1.0, 1.0] {
        // The front and side walls, two rows high: neither the hill nor
        // the ridges see over them.
        for x in [10.5, 16.5, 22.5, 28.5] {
            out.push(((BASTION, side * x, -115.0, 0.0), 0.0));
            out.push(((BASTION, side * x, -115.0, 0.0), BASTION_HEIGHT));
        }
        for z in [-118.75, -124.75, -130.75] {
            out.push(((BASTION, side * 32.25, z, E), 0.0));
            out.push(((BASTION, side * 32.25, z, E), BASTION_HEIGHT));
        }
        for x in [3.0, 9.0] {
            out.push(((BASTION, side * x, SCREEN, 0.0), 0.0));
            out.push(((BASTION, side * x, SCREEN, 0.0), BASTION_HEIGHT));
        }
        out.push(((WATCHTOWER, side * 26.0, -121.0, 0.0), 0.0));
        out.push(((LAMP_POST, side * 14.0, -117.0, if side < 0.0 { 0.0 } else { S }), 0.0));
    }
    for k in -5..=5 {
        out.push(((BASTION, k as f32 * 6.0, -140.0, 0.0), 0.0));
    }
    for placed in [
        (TENT, -22.0, -136.3, 0.0),
        (TENT, 0.5, -136.3, 0.0),
        (TENT, 23.0, -136.3, 0.0),
        (CRATES, -17.0, -118.5, 0.0),
        (BARRELS, 17.0, -118.0, 0.0),
        (CRATE, 10.5, -136.5, 0.0),
        (BARRELS, -10.0, -136.0, 0.0),
    ] {
        out.push((placed, 0.0));
    }
    out
}

/// A bastion standing on another is this much higher.
const BASTION_HEIGHT: f32 = 2.3;
/// Where the screen behind the north gate stands (z): near enough to the
/// gate, and wide enough, that every line in through it from a ridge or
/// from the hill ends on the screen.
const SCREEN: f32 = -119.5;
/// Where each team comes in, in the north base: two rows across the yard,
/// behind the screen (x of each, z of each row).
const BASE_SPAWNS: ([f32; 8], [f32; 2]) = ([-21.0, -15.0, -9.0, -3.0, 3.0, 9.0, 15.0, 21.0], [-127.5, -131.5]);

/// On top of the hill: a bunker in two opposite corners, the mast in a
/// third, and something to crouch behind by the flag.
const SUMMIT: &[Placed] = &[
    (BUNKER, -9.0, -9.0, W),
    (BUNKER, 9.0, 9.0, E),
    (RADIO_MAST, 8.5, -9.0, 0.0),
    (CRATES, -9.0, 8.5, 0.0),
    (BARRELS, -6.5, 11.0, 0.0),
    (SANDBAGS, 0.0, -5.5, 0.0),
    (SANDBAGS, 0.0, 5.5, 0.0),
    (SANDBAGS, -5.5, 0.0, E),
    (SANDBAGS, 5.5, 0.0, E),
];
/// On the hill's north side, and the same on its other three: cover at the
/// head of the lower ramp and along the rims of both terraces.
const HILLSIDE: &[Placed] = &[
    (BARRIER, -11.0, -38.0, 0.0),
    (BARRIER, 11.0, -38.0, 0.0),
    (SANDBAGS, -20.0, -43.3, 0.0),
    (SANDBAGS, 26.0, -42.2, 0.0),
    (SANDBAGS, -11.5, -27.4, 0.0),
    (SANDBAGS, 11.5, -27.4, 0.0),
];
/// Rocks and trees there, sunk a little.
const HILLSIDE_ROCKS: &[Placed] = &[
    (ROCK_LARGE, 16.0, -42.0, 0.0),
    (ROCK_MEDIUM, -15.0, -35.0, 0.0),
    (ROCK_MEDIUM, 11.0, -20.0, 0.0),
    (PINE, 24.0, -41.0, 0.0),
    (PINE_SMALL, -27.0, -39.0, 0.0),
    (BUSH, -18.0, -39.0, 0.0),
    (BUSH, 26.0, -32.0, 0.0),
    // Round the foot, where the ring road passes the ramp.
    (ROCK_LARGE, -13.0, -65.0, 0.0),
    (ROCK_MEDIUM, 28.0, -51.0, 0.0),
    (ROCK_LARGE, 40.0, -47.0, 0.0),
];

/// Cover on the way from the north base to the hill and to its two flags,
/// the same for the south base: a tank across the road, one by each lane
/// from the flags to the hill, and barriers where the road meets the ring.
const LANES: &[Placed] = &[
    (TANK_WRECK, 3.0, -70.0, 0.0),
    (TANK_WRECK, -63.0, -63.0, E),
    (TANK_WRECK, 64.0, -63.5, 0.0),
    (BARRIER, -9.0, -63.5, 0.0),
    (BARRIER, 9.5, -63.5, 0.0),
    (SANDBAGS, -22.0, -67.0, 0.0),
    (SANDBAGS, 23.0, -68.0, 0.0),
    (CRATES, 14.0, -73.0, 0.0),
    (CAR, -36.0, -101.0, E),
    (CAR, 40.0, -99.0, 0.0),
    (BARRIER, -52.0, -89.0, E),
    (BARRIER, 54.0, -90.0, E),
    (SANDBAGS, -6.5, -98.0, 0.0),
    (SANDBAGS, 6.5, -104.0, 0.0),
    (HAYBALE, -44.0, -70.0, 0.0),
    (HAYBALE, -45.3, -70.5, E),
    (CRATES, 47.0, -69.0, E),
    // Along the edge lanes, by the ridges' ramps.
    (CAR, -99.0, -24.0, 0.0),
    (BARRIER, -104.0, -40.0, 0.0),
    (SANDBAGS, 103.0, -22.0, 0.0),
    (BARRIER, 100.0, -40.0, 0.0),
];

/// The west ridge (the east one is the same, half a turn round): sandbags
/// along its edge and a tent, and the rocks and pines on and under it.
const RIDGE: &[Placed] = &[
    (SANDBAGS, -118.5, -11.0, E),
    (SANDBAGS, -118.5, -5.5, E),
    (SANDBAGS, -118.5, 5.5, E),
    (SANDBAGS, -118.5, 11.0, E),
    (TENT, -137.0, 1.0, E),
    (CRATES, -131.0, -8.0, 0.0),
];
const RIDGE_ROCKS: &[Placed] = &[
    (PINE, -129.0, 10.0, 0.0),
    (PINE, -140.0, -9.0, 0.0),
    (PINE_SMALL, -123.0, -15.0, 0.0),
    (PINE_SMALL, -143.0, 12.0, 0.0),
    (ROCK_LARGE, -134.0, 14.0, 0.0),
    (ROCK_MEDIUM, -121.0, 15.5, 0.0),
    (BUSH, -126.0, 5.0, 0.0),
    (BUSH, -133.0, -13.0, 0.0),
    // Against its face.
    (CLIFF, -119.0, -12.5, E),
    (CLIFF, -119.0, 12.5, E),
    (ROCK_LARGE, -112.0, -24.0, 0.0),
    (ROCK_MEDIUM, -111.0, 22.0, 0.0),
    (PINE, -118.0, -27.0, 0.0),
    (PINE, -119.0, 30.0, 0.0),
    (PINE_SMALL, -137.0, -27.0, 0.0),
    (PINE_SMALL, -138.0, 30.0, 0.0),
    (BUSH, -112.0, 8.0, 0.0),
];

// ---------------------------------------------------------------- launch pads

/// A launch pad: where it lies, where it lands you (both x, z), how far
/// above the ground there (a roof), and how far over the higher of the two
/// the throw peaks.
type Launch = ((f32, f32), (f32, f32), f32, f32);

/// The top of a warehouse's roof above its floor.
const WAREHOUSE_ROOF: f32 = 6.85;

const LAUNCHES: [Launch; 10] = [
    // From the hill's foot by each base's ramp to the upper terrace.
    ((-14.0, -51.0), (-8.0, -24.0), 0.0, 2.0),
    ((14.0, 51.0), (8.0, 24.0), 0.0, 2.0),
    // From its corners, where the flags' lanes arrive, to the lower terrace.
    ((-50.0, -36.0), (-38.0, -22.0), 0.0, 2.0),
    ((50.0, -36.0), (38.0, -22.0), 0.0, 2.0),
    ((-50.0, 36.0), (-38.0, 22.0), 0.0, 2.0),
    ((50.0, 36.0), (38.0, 22.0), 0.0, 2.0),
    // Up each ridge.
    ((-108.0, 0.0), (-125.0, 0.0), 0.0, 2.0),
    ((108.0, 0.0), (125.0, 0.0), 0.0, 2.0),
    // From the depot's yard onto each warehouse.
    ((100.0, -80.5), (103.0, -90.5), WAREHOUSE_ROOF, 4.0),
    ((100.0, -69.5), (103.0, -59.5), WAREHOUSE_ROOF, 4.0),
];
/// Plain pads on the pit's floor, to hop out of it where there is no ramp.
const HOPS: [(f32, f32); 2] = [(115.0, 73.0), (112.0, 87.0)];
const HOP: f32 = 13.5;
const PAD_HALF: f32 = 1.5;

/// The velocity that throws somebody standing at `from` to `to`, peaking
/// `over` metres above the higher of the two.
fn throw(from: Vec3, to: Vec3, over: f32) -> Vec3 {
    let up = (2.0 * GRAVITY * (from.y.max(to.y) + over - from.y)).sqrt();
    let time = (up + (up * up - 2.0 * GRAVITY * (to.y - from.y)).sqrt()) / GRAVITY;
    ((to - from) / time).with_y(up)
}

// ---------------------------------------------------------------- the map

pub fn summit() -> Map {
    let mut map = Map::empty(6);
    let roads = roads();
    let pads = pads();

    // The country: rolling ground with the roads eased into it and every
    // site levelled, as in Valley.
    let shaped = |x: f32, z: f32| {
        let mut h = rolling(x, z);
        for road in &roads {
            let (distance, height) = road.line.nearest(Vec2::new(x, z), Some(&road.profile));
            let weight = 1.0 - smoothstep(road.width / 2.0 + 0.5, road.width / 2.0 + 5.0, distance);
            h += (height - h) * weight;
        }
        h
    };
    let mut pad_heights: Vec<f32> = Vec::new();
    for (index, pad) in pads.iter().enumerate() {
        let mut h = shaped(pad.center.x, pad.center.y);
        for (before, target) in pads[..index].iter().zip(&pad_heights) {
            h += (target - h) * before.weight(pad.center, 5.0);
        }
        pad_heights.push(h);
    }
    let levelled = |x: f32, z: f32| {
        let mut h = shaped(x, z);
        for (pad, target) in pads.iter().zip(&pad_heights) {
            h += (target - h) * pad.weight(Vec2::new(x, z), 5.0);
        }
        h
    };

    // What is cut into it and built up on it: the hill's terraces, the
    // ridges, the pit, every ramp, and the trenches. Their sides are sheer
    // (one cell of the grid), so only the ramps are walked up.
    let hill_foot = levelled(0.0, 0.0);
    let ridge_foot = [levelled(-RIDGE_FACE + 4.0, 0.0), levelled(RIDGE_FACE - 4.0, 0.0)];
    let rim = levelled(PIT.0.x, PIT.0.y);
    let mut slopes: Vec<Slope> = Vec::new();
    for quarters in 0..4 {
        for (foot, head, half, from, to) in HILL_RAMPS {
            let level = |terrace: usize| hill_foot + if terrace == 0 { 0.0 } else { TERRACE_HEIGHT[terrace - 1] };
            slopes.push(Slope {
                foot: quarter(foot, quarters),
                head: quarter(head, quarters),
                half,
                from: level(from),
                to: level(to),
            });
        }
    }
    for (side, foot_height) in ridge_foot.iter().enumerate() {
        let x = if side == 0 { -RIDGE_RAMP_X } else { RIDGE_RAMP_X };
        for end in [-1.0, 1.0] {
            let foot = Vec2::new(x, end * RIDGE_RAMP_FOOT);
            slopes.push(Slope {
                foot,
                head: Vec2::new(x, end * RIDGE_HALF),
                half: 4.0,
                from: levelled(foot.x, foot.y),
                to: foot_height + RIDGE_HEIGHT,
            });
        }
    }
    for (foot, head, half) in PIT_RAMPS {
        slopes.push(Slope { foot, head, half, from: rim - PIT_DEPTH, to: rim });
    }
    let mut terrain = Terrain::generate(GRID, CELL, |x, z| {
        let mut h = levelled(x, z);
        let reach = squircle(x, z);
        h += (hill_foot - h) * (1.0 - smoothstep(FOOT, FOOT_END, reach));
        if let Some(up) = terrace(reach) {
            h = hill_foot + up;
        }
        for (side, foot) in ridge_foot.iter().enumerate() {
            if on_ridge(side, x, z) {
                h = h.max(foot + RIDGE_HEIGHT);
            }
        }
        if in_pit(x, z) {
            h = rim - PIT_DEPTH;
        }
        if let Some(on) = slopes.iter().find_map(|slope| slope.height(Vec2::new(x, z))) {
            h = on;
        }
        if in_trench(x, z) {
            h -= TRENCH_DEPTH;
        }
        h
    });
    terrain.colors = ground_colors(&terrain, &roads, &pads, &slopes);

    map.roads = roads
        .iter()
        .map(|road| Road {
            points: road.line.points.clone(),
            width: road.width,
            paved: road.paved,
        })
        .collect();
    let ground = |x: f32, z: f32| terrain.height(x, z);

    // Everything built: it stands on level ground, at the ground's height.
    let mut stand = |(model, x, z, yaw): Placed, lift: f32| {
        map.add_prop(model, Vec3::new(x, ground(x, z) + lift, z), yaw, 1.0);
    };
    for &placed in FARM.iter().chain(DEPOT).chain(VILLAGE).chain(QUARRY).chain(SUMMIT) {
        stand(placed, 0.0);
    }
    for &placed in DEPOT_STACKED {
        stand(placed, 2.6);
    }
    for (placed, lift) in base() {
        stand(placed, lift);
        stand(other_side(placed), lift);
    }
    for &placed in LANES.iter().chain(RIDGE) {
        stand(placed, 0.0);
        stand(other_side(placed), 0.0);
    }
    for quarters in 0..4 {
        for &(model, x, z, yaw) in HILLSIDE {
            let at = quarter(Vec2::new(x, z), quarters);
            stand((model, at.x, at.y, yaw + quarters as f32 * FRAC_PI_2), 0.0);
        }
    }
    for (_, x, z) in FLAGS {
        stand((FLAGPOLE, x, z, 0.0), 0.0);
    }
    // Rocks and trees placed by hand: sunk a little into the lowest ground
    // under them, so no side floats.
    let mut sink = |(model, x, z, yaw): Placed| {
        let size = if model == CLIFF { 4.0 } else if model >= ROCK_LARGE { 1.5 } else { 0.0 };
        let y = [(0.0, 0.0), (size, 0.0), (-size, 0.0), (0.0, size), (0.0, -size)]
            .iter()
            .map(|(dx, dz)| ground(x + dx, z + dz))
            .fold(f32::INFINITY, f32::min);
        map.add_prop(model, Vec3::new(x, y - 0.12, z), yaw, 1.0);
    };
    for &placed in QUARRY_ROCKS {
        sink(placed);
    }
    for &placed in RIDGE_ROCKS {
        sink(placed);
        sink(other_side(placed));
    }
    for quarters in 0..4 {
        for &(model, x, z, yaw) in HILLSIDE_ROCKS {
            let at = quarter(Vec2::new(x, z), quarters);
            sink((model, at.x, at.y, yaw + quarters as f32 * FRAC_PI_2));
        }
    }

    // The launch pads.
    for ((fx, fz), (tx, tz), roof, over) in LAUNCHES {
        let from = Vec3::new(fx, ground(fx, fz), fz);
        let to = Vec3::new(tx, ground(tx, tz) + roof, tz);
        map.pads.push(JumpPad {
            center: from,
            half_size: PAD_HALF,
            launch: throw(from, to, over),
        });
    }
    for (x, z) in HOPS {
        map.pads.push(JumpPad {
            center: Vec3::new(x, ground(x, z), z),
            half_size: PAD_HALF,
            launch: Vec3::Y * HOP,
        });
    }

    scatter(&mut map, &terrain, &roads, &pads);

    // Invisible walls round the edge.
    for (min, max) in [
        ([-WALL - 5.0, -100.0, -WALL - 5.0], [-WALL, 400.0, WALL + 5.0]),
        ([WALL, -100.0, -WALL - 5.0], [WALL + 5.0, 400.0, WALL + 5.0]),
        ([-WALL, -100.0, -WALL - 5.0], [WALL, 400.0, -WALL]),
        ([-WALL, -100.0, WALL], [WALL, 400.0, WALL + 5.0]),
    ] {
        map.blocks.push(Block {
            min: Vec3::from(min),
            max: Vec3::from(max),
            color: [0.0; 3],
            visible: false,
        });
    }

    map.terrain = Some(terrain);
    map.bounds = [Vec2::splat(-PLAY + 10.0), Vec2::splat(PLAY - 10.0)];
    // Afternoon: the sun out of the west, and haze in the distance, so the
    // far corners stand apart from the near ones.
    map.look = Look {
        sky: [0.74, 0.76, 0.80],
        fog: Some((100.0, 480.0)),
        sun_from: Vec3::new(-150.0, 165.0, 60.0),
        sun: 10000.0,
        sun_color: [1.0, 0.93, 0.82],
        ambient: 460.0,
        orbit: (Vec3::new(0.0, 6.0, 0.0), 128.0, 62.0),
    };
    let mut map = map.finish();

    // Spawns: round each flag (the hill's on its upper terrace, the
    // quarry's down in the pit), and in each base behind its screen.
    let mut flags = Vec::new();
    for (name, x, z) in FLAGS {
        let pos = Vec3::new(x, map.ground(x, z).unwrap_or(0.0), z);
        let (inner, outer) = match name {
            'C' => (20.0, 26.0),
            'E' => (5.0, 13.0),
            _ => (7.0, 16.0),
        };
        let spawns = spawn_ring(&map, Vec2::new(x, z), inner, outer, 8);
        flags.push(FlagPoint { name, pos, radius: 11.0, spawns });
    }
    let (columns, rows) = BASE_SPAWNS;
    for (team, turn) in [(0, 1.0), (1, -1.0)] {
        for z in rows {
            for x in columns {
                let (x, z) = (x * turn, z * turn);
                let feet = Vec3::new(x, map.ground(x, z).unwrap_or(0.0), z);
                if stands(&map, feet) {
                    // Facing the way out round the nearer end of the screen.
                    let out = Vec2::new(x.signum() * 17.0, (SCREEN + 2.0) * turn) - Vec2::new(x, z);
                    map.bases[team].push(Spawn { pos: feet + Vec3::Y * (PLAYER_HALF.y + 0.05), yaw: (-out.x).atan2(-out.y) });
                }
            }
        }
    }
    map.spawns = flags
        .iter()
        .flat_map(|flag| &flag.spawns)
        .chain(map.bases.iter().flatten())
        .map(|spawn| Spawn { pos: spawn.pos, yaw: spawn.yaw })
        .collect();
    map.hill = flags[2].pos;
    // Armor: by every flag, in the chapel's belfry, up each lookout by a
    // flag, and on both warehouses' roofs.
    map.armor_spots = flags
        .iter()
        .filter_map(|flag| {
            (0..8).map(|i| i as f32 * PI / 4.0).find_map(|angle| {
                let at = Vec2::new(flag.pos.x, flag.pos.z) + Vec2::from_angle(angle) * 3.5;
                let spot = Vec3::new(at.x, map.ground(at.x, at.y).unwrap_or(0.0), at.y);
                stands(&map, spot).then_some(spot)
            })
        })
        .collect();
    let mut marked = vec![(VILLAGE[0], "belfry")];
    for site in [FARM, DEPOT, QUARRY] {
        let tower = site.iter().find(|placed| placed.0 == WATCHTOWER).expect("a lookout by the flag");
        marked.push((*tower, "deck"));
    }
    for ((model, x, z, yaw), point) in marked {
        let stood = Vec3::new(x, map.ground(x, z).unwrap_or(0.0), z);
        map.armor_spots.push(Map::prop_point(model, point, stood, yaw));
    }
    for &(_, (x, z), roof, _) in LAUNCHES.iter().filter(|launch| launch.2 > 0.0) {
        // On top of whatever is there: a skylight, or the roof.
        let from = Vec3::new(x + 4.0, map.ground(x, z).unwrap_or(0.0) + roof + 3.0, z);
        let drop = map.raycast(from, Vec3::NEG_Y, 6.0).unwrap_or(3.0);
        map.armor_spots.push(from - Vec3::Y * drop);
    }
    map.flags = flags;
    map
}

/// True if a player fits standing with their feet at `feet`.
fn stands(map: &Map, feet: Vec3) -> bool {
    let body = feet + Vec3::Y * (PLAYER_HALF.y + 0.05);
    map.is_free(body, PLAYER_HALF) && map.is_free(body + Vec3::Y * 0.5, PLAYER_HALF)
}

/// Up to `count` places to come in between `inner` and `outer` metres from
/// `center`: on level ground (not a ramp, nor the foot of a bank), with
/// room to stand and a few metres clear ahead. Each faces the middle of the
/// map if it sees far enough that way, and the way it sees furthest if not.
fn spawn_ring(map: &Map, center: Vec2, inner: f32, outer: f32, count: usize) -> Vec<Spawn> {
    let ground = |at: Vec2| map.ground(at.x, at.y).unwrap_or(0.0);
    let mut spawns: Vec<Spawn> = Vec::new();
    let rings = 4;
    for ring in 0..rings {
        let radius = inner + (outer - inner) * ring as f32 / (rings - 1) as f32;
        for i in 0..12 {
            if spawns.len() >= count {
                return spawns;
            }
            let at = center + Vec2::from_angle((i as f32 + ring as f32 * 0.5) * PI / 6.0) * radius;
            let feet = Vec3::new(at.x, ground(at), at.y);
            let level = [Vec2::X, Vec2::NEG_X, Vec2::Y, Vec2::NEG_Y].iter().all(|side| (ground(at + *side * 1.5) - feet.y).abs() < 0.15);
            let pos = feet + Vec3::Y * (PLAYER_HALF.y + 0.05);
            let crowded = spawns.iter().any(|other| other.pos.distance(pos) < 3.0);
            if crowded || !level || !stands(map, feet) {
                continue;
            }
            let sees = |yaw: f32| map.raycast(feet + Vec3::Y * 1.6, look_dir(yaw, 0.0), 40.0).unwrap_or(40.0);
            let inward = feet.x.atan2(feet.z);
            let yaw = if sees(inward) >= 12.0 {
                inward
            } else {
                (0..16).map(|k| k as f32 * PI / 8.0).max_by(|a, b| sees(*a).total_cmp(&sees(*b))).unwrap_or(inward)
            };
            if sees(yaw) >= 5.0 {
                spawns.push(Spawn { pos, yaw });
            }
        }
    }
    spawns
}

// ---------------------------------------------------------------- the ground

/// Low rises between the lanes (x, z, height, radius), each with its twin
/// half a turn round: enough to break the long lines across the map.
const KNOLLS: [(f32, f32, f32, f32); 4] = [
    (-50.0, -108.0, 3.5, 14.0),
    (48.0, -106.0, 3.0, 13.0),
    (-66.0, -18.0, 4.0, 15.0),
    (-78.0, 24.0, 3.0, 13.0),
];

/// The rolling ground before anything is levelled into it or cut out of it.
/// The same turned half a turn about the middle, mountains and all.
fn rolling(x: f32, z: f32) -> f32 {
    let half = |x: f32, z: f32| {
        let mut h = 1.5 * fractal(x / 85.0, z / 85.0, 3, 19) + 0.4 * fractal(x / 22.0, z / 22.0, 2, 31);
        for (cx, cz, height, radius) in KNOLLS {
            h += height * (-((x - cx).powi(2) + (z - cz).powi(2)) / (radius * radius)).exp();
        }
        h
    };
    // Mountains all round, starting just inside the walls.
    let edge = x.abs().max(z.abs());
    let rise = ((edge - 138.0) / 60.0).clamp(0.0, 1.5);
    let peaks = 0.8 + 0.2 * (fractal(x / 45.0, z / 45.0, 3, 5) + fractal(-x / 45.0, -z / 45.0, 3, 5));
    half(x, z) + half(-x, -z) + rise * rise * 50.0 * peaks
}

/// Level ground: the four sites and both bases first (what stands within
/// them stays level with them), then each flag, launch pad and wreck.
fn pads() -> Vec<Pad> {
    let site = |x: f32, z: f32, hx: f32, hz: f32| Pad { center: Vec2::new(x, z), half: Vec2::new(hx, hz), round: false };
    let mut pads = vec![
        site(-96.0, -80.0, 28.0, 25.0),
        site(100.0, -75.0, 31.0, 31.0),
        site(-95.0, 79.0, 24.0, 37.0),
        site(99.0, 77.0, 34.0, 30.0),
    ];
    for (x, z) in BASES {
        pads.push(site(x, z, 35.0, 17.0));
    }
    for (name, x, z) in FLAGS {
        if name != 'C' {
            pads.push(Pad { center: Vec2::new(x, z), half: Vec2::splat(16.0), round: true });
        }
    }
    for ((x, z), ..) in LAUNCHES {
        pads.push(Pad { center: Vec2::new(x, z), half: Vec2::splat(3.0), round: true });
    }
    for &placed in LANES.iter().chain(RIDGE) {
        for (model, x, z, yaw) in [placed, other_side(placed)] {
            if model == TANK_WRECK {
                pads.push(Pad { center: Vec2::new(x, z), half: footprint(model, yaw) + Vec2::splat(1.0), round: false });
            }
        }
    }
    pads
}

/// True where the woods, lone trees and rocks are scattered: off the hill
/// and its ring road, off the ridges and out of the trenches, all of which
/// are dressed by hand or left bare.
fn wild(at: Vec2) -> bool {
    squircle(at.x, at.y) > FOOT_END - 4.0
        && !(at.x.abs() > RIDGE_FACE - 10.0 && at.y.abs() < RIDGE_RAMP_FOOT + 6.0)
        && !(at.x.abs() < 52.0 && (72.0..94.0).contains(&at.y.abs()))
}

/// True if a tree or rock can stand at `at`: in the wild, off the roads and
/// clear of every site, `margin` metres to spare.
fn clear(at: Vec2, roads: &[RoadShape], pads: &[Pad], margin: f32, near_roads: bool) -> bool {
    let road_room = if near_roads { 1.5 } else { 3.0 };
    wild(at)
        && roads.iter().all(|road| road.line.nearest(at, None).0 > road.width / 2.0 + road_room + margin)
        && pads.iter().all(|pad| pad.weight(at, margin + 3.0) == 0.0)
}

/// Woods, lone trees, bushes and rocks, wherever there is room: pines on
/// the high ground and in the thick of the woods, oaks and birches below.
fn scatter(map: &mut Map, terrain: &Terrain, roads: &[RoadShape], pads: &[Pad]) {
    let mut rng = Rng(0x5a17_0b5e_55ed_1e57);
    let mut taken = std::collections::HashSet::new();
    let reach = 228.0;
    // Clear of the cover placed by hand along the lanes, too.
    let built: Vec<(Vec2, f32)> = map
        .props
        .iter()
        .filter(|prop| prop.model < PINE || prop.model >= WATCHTOWER)
        .map(|prop| (Vec2::new(prop.pos.x, prop.pos.z), footprint(prop.model, prop.yaw).length() + 1.5))
        .collect();
    let clear = |at: Vec2, margin: f32, near_roads: bool| {
        clear(at, roads, pads, margin, near_roads) && built.iter().all(|(center, room)| center.distance(at) > *room)
    };
    let cell_free = |at: Vec2, size: f32, taken: &mut std::collections::HashSet<(i32, i32)>| {
        let key = ((at.x / size).floor() as i32, (at.y / size).floor() as i32);
        taken.insert(key)
    };

    for _ in 0..9000 {
        let at = Vec2::new(rng.range(-reach, reach), rng.range(-reach, reach));
        let edge = at.x.abs().max(at.y.abs());
        // Woods where the noise says so, a lone tree here and there elsewhere.
        let wood = fractal(at.x / 50.0, at.y / 50.0, 3, 57);
        let chance = if edge > PLAY { 0.42 } else if wood > -0.02 { 0.55 } else { 0.05 };
        if rng.unit() > chance || !clear(at, 0.0, false) || !cell_free(at, 4.5, &mut taken) {
            continue;
        }
        let high = terrain.height(at.x, at.y) > 5.0 || edge > PLAY;
        let pick = rng.unit();
        let model = if high || wood > 0.3 {
            if pick < 0.6 { PINE } else if pick < 0.85 { PINE_SMALL } else { BIRCH }
        } else if pick < 0.35 {
            OAK
        } else if pick < 0.6 {
            BIRCH
        } else if pick < 0.85 {
            PINE
        } else {
            PINE_SMALL
        };
        let y = terrain.height(at.x, at.y) - 0.15;
        map.add_prop(model, Vec3::new(at.x, y, at.y), rng.range(0.0, 2.0 * PI), rng.range(0.8, 1.25));
        // Undergrowth beside some of them.
        if rng.unit() < 0.35 {
            let bush = at + Vec2::from_angle(rng.range(0.0, 2.0 * PI)) * rng.range(2.0, 4.0);
            if clear(bush, 0.0, true) {
                let y = terrain.height(bush.x, bush.y) - 0.1;
                map.add_prop(BUSH, Vec3::new(bush.x, y, bush.y), rng.range(0.0, 2.0 * PI), rng.range(0.7, 1.3));
            }
        }
    }

    // Rocks: more on slopes, cliffs in the mountains.
    let mut placed = 0;
    for _ in 0..4000 {
        if placed > 240 {
            break;
        }
        let at = Vec2::new(rng.range(-reach, reach), rng.range(-reach, reach));
        let edge = at.x.abs().max(at.y.abs());
        let steep = 1.0 - terrain.normal(at.x, at.y).y;
        let chance = 0.05 + steep * 3.0 + if edge > PLAY - 5.0 { 0.3 } else { 0.0 };
        if rng.unit() > chance || !clear(at, 1.0, false) || !cell_free(at, 6.0, &mut taken) {
            continue;
        }
        let pick = rng.unit();
        let model = if edge > PLAY + 8.0 && pick < 0.5 {
            CLIFF
        } else if pick < 0.35 {
            ROCK_LARGE
        } else if pick < 0.65 {
            ROCK_MEDIUM
        } else if pick < 0.8 {
            ROCK_FLAT
        } else {
            ROCK_SMALL
        };
        // Sit it on the lowest ground under it, so no side floats.
        let size = if model == CLIFF { 4.0 } else { 1.5 };
        let y = [(0.0, 0.0), (size, 0.0), (-size, 0.0), (0.0, size), (0.0, -size)]
            .iter()
            .map(|(dx, dz)| terrain.height(at.x + dx, at.y + dz))
            .fold(f32::INFINITY, f32::min);
        let quarter = (rng.unit() * 4.0).floor() * FRAC_PI_2;
        map.add_prop(model, Vec3::new(at.x, y, at.y), quarter, rng.range(0.8, 1.3));
        placed += 1;
    }

    // Bushes along the edges of things.
    for _ in 0..700 {
        let at = Vec2::new(rng.range(-PLAY, PLAY), rng.range(-PLAY, PLAY));
        if !clear(at, -1.0, true) || rng.unit() < 0.5 {
            continue;
        }
        let y = terrain.height(at.x, at.y) - 0.1;
        map.add_prop(BUSH, Vec3::new(at.x, y, at.y), rng.range(0.0, 2.0 * PI), rng.range(0.6, 1.2));
    }
}

/// Colours of the ground (sRGB) at each vertex: grass in patches, rock on
/// every bank and up the mountains, trodden earth on the sites, the ramps
/// and the roads, mud in the trenches, pale stone in the quarry and the
/// depot's yard.
fn ground_colors(terrain: &Terrain, roads: &[RoadShape], pads: &[Pad], slopes: &[Slope]) -> Vec<[f32; 3]> {
    const GRASS: Vec3 = Vec3::new(0.33, 0.42, 0.17);
    const GRASS_DARK: Vec3 = Vec3::new(0.20, 0.30, 0.11);
    const DRY: Vec3 = Vec3::new(0.48, 0.45, 0.24);
    const ROCK: Vec3 = Vec3::new(0.45, 0.43, 0.39);
    const DIRT: Vec3 = Vec3::new(0.47, 0.38, 0.26);
    const GRAVEL: Vec3 = Vec3::new(0.42, 0.41, 0.38);
    const MUD: Vec3 = Vec3::new(0.31, 0.26, 0.19);
    const STONE: Vec3 = Vec3::new(0.56, 0.53, 0.46);
    let n = terrain.size;
    let mut colors = Vec::with_capacity(n * n);
    for j in 0..n {
        for i in 0..n {
            let v = terrain.vertex(i, j);
            let at = Vec2::new(v.x, v.z);
            let patch = fractal(at.x / 28.0, at.y / 28.0, 3, 77) * 0.35 + fractal(at.x / 7.0, at.y / 7.0, 2, 78) * 0.25 + 0.5;
            let mut c = GRASS_DARK.lerp(GRASS, patch.clamp(0.0, 1.0));
            c = c.lerp(DRY, smoothstep(0.2, 0.6, fractal(at.x / 70.0, at.y / 70.0, 2, 91)) * 0.7);
            // The hill is drier the higher it goes.
            let reach = squircle(at.x, at.y);
            if let Some(up) = terrace(reach) {
                c = c.lerp(DRY, 0.25 + 0.03 * up);
            }
            for (index, pad) in pads.iter().enumerate() {
                let (to, strength) = match index {
                    1 => (GRAVEL, 0.8),
                    3 => (STONE, 0.85),
                    _ => (DIRT, 0.45),
                };
                c = c.lerp(to, pad.weight(at, 3.0) * strength);
            }
            if slopes.iter().any(|slope| slope.height(at).is_some()) {
                c = c.lerp(DIRT, 0.75);
            }
            for road in roads {
                let distance = road.line.nearest(at, None).0;
                let weight = 1.0 - smoothstep(road.width / 2.0 - 0.5, road.width / 2.0 + 1.5, distance);
                c = c.lerp(if road.paved { GRAVEL } else { DIRT }, weight);
            }
            // A bank is whatever drops or climbs steeply to the next corner
            // of the grid: rock, as are the mountains.
            let mut steep: f32 = 0.0;
            for (di, dj) in [(-1_i32, 0_i32), (1, 0), (0, -1), (0, 1)] {
                let (a, b) = (i as i32 + di, j as i32 + dj);
                if a >= 0 && b >= 0 && (a as usize) < n && (b as usize) < n {
                    steep = steep.max((terrain.at(a as usize, b as usize) - v.y).abs() / terrain.cell);
                }
            }
            let edge = at.x.abs().max(at.y.abs());
            c = c.lerp(ROCK, smoothstep(0.85, 1.3, steep).max(smoothstep(PLAY + 10.0, PLAY + 60.0, edge) * 0.8));
            if in_pit(at.x, at.y) {
                c = c.lerp(STONE, 0.6);
            }
            if in_trench(at.x, at.y) {
                c = MUD;
            }
            colors.push(c.to_array());
        }
    }
    colors
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        map::plays,
        nav::NavGrid,
        protocol::{MODE_CONQUEST, MODE_FFA, MODE_HILL, MODE_TEAMS, TEAM_SIZE},
    };

    #[test]
    fn summit_is_played_in_every_fighting_mode() {
        assert!([MODE_FFA, MODE_TEAMS, MODE_HILL, MODE_CONQUEST].iter().all(|mode| plays(6, *mode)));
    }

    #[test]
    fn summit_is_sound() {
        let map = summit();
        assert_eq!(map.flags.len(), 5);
        for flag in &map.flags {
            assert!(flag.spawns.len() >= TEAM_SIZE, "flag {} has {} spawns", flag.name, flag.spawns.len());
        }
        for (team, base) in map.bases.iter().enumerate() {
            assert_eq!(base.len(), 16, "base {team}");
        }
        assert_eq!(map.armor_spots.len(), 11);
        // The banks of the hill, the ridges and the pit are too steep to
        // walk: the ways up and down are the ramps (and the pads).
        for (x, z) in [(10.0, -45.0), (-45.0, 20.0), (20.0, 29.0), (9.0, 15.0), (-115.0, 6.0), (115.0, -10.0), (110.0, 61.0), (119.0, 77.0)] {
            assert!(!map.walkable_ground(x, z), "the bank at ({x}, {z}) can be walked up");
        }
        for (x, z) in [(0.0, -48.0), (-25.0, -25.0), (0.0, 18.0), (-128.0, 30.0), (128.0, -30.0), (81.0, 77.0), (100.0, 63.0), (96.0, 91.0)] {
            assert!(map.walkable_ground(x, z), "the ramp at ({x}, {z}) is too steep");
        }
        // The trenches are deep enough to hide in crouched, and run into
        // and out of anywhere along them.
        let ground = |x: f32, z: f32| map.ground(x, z).unwrap();
        for (x, z, out) in [(18.0, -86.0, -92.0), (-18.0, 86.0, 92.0), (38.0, -80.0, -72.0), (-38.0, 80.0, 72.0)] {
            let depth = ground(x, out) - ground(x, z);
            assert!((1.2..2.0).contains(&depth), "the trench at ({x}, {z}) is {depth:.2} m deep");
            for side in [z - 3.0, z + 3.0] {
                assert!(map.walkable_ground(x, side), "the side of the trench at ({x}, {side}) is too steep");
            }
        }
        // Nothing pokes up through a building's floor.
        for prop in map.props.iter().filter(|prop| prop.model <= TENT || prop.model >= WATCHTOWER) {
            let half = footprint(prop.model, prop.yaw) - Vec2::splat(0.5);
            for (dx, dz) in [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (0.0, 0.0)] {
                let (x, z) = (prop.pos.x + dx * half.x, prop.pos.z + dz * half.y);
                let poke = ground(x, z) - prop.pos.y;
                assert!(poke < 0.15, "{} at {}: ground {poke:.2} m above its floor", PROPS[prop.model].name, prop.pos);
            }
        }
    }

    /// The same for both teams: the ground, and how far each base is from
    /// every flag, half a turn round.
    #[test]
    fn neither_team_has_the_better_ground() {
        let map = summit();
        let ground = |x: f32, z: f32| map.ground(x, z).unwrap();
        // Down the middle from base to base, and across it from ridge to
        // ridge: everywhere but the corners, whose four sites differ.
        for zi in -70..=70 {
            for xi in -23..=23 {
                let (x, z) = (xi as f32 * 2.0, zi as f32 * 2.0);
                assert!((ground(x, z) - ground(-x, -z)).abs() < 0.1, "the ground differs at ({x}, {z})");
            }
        }
        for xi in -70..=70 {
            let x = xi as f32 * 2.0;
            for z in [-12.0, 0.0, 12.0] {
                assert!((ground(x, z) - ground(-x, -z)).abs() < 0.1, "the ground differs at ({x}, {z})");
            }
        }
        let from = |team: usize, flag: usize| {
            let (x, z) = BASES[team];
            Vec2::new(x, z).distance(Vec2::new(map.flags[flag].pos.x, map.flags[flag].pos.z))
        };
        for (north, south) in [(0, 4), (1, 3), (2, 2), (3, 1), (4, 0)] {
            assert!((from(0, north) - from(1, south)).abs() < 0.01);
        }
    }

    /// No two things placed by hand stand in each other.
    #[test]
    fn nothing_stands_in_anything_else() {
        let map = summit();
        let mut boxes: Vec<(usize, Vec3, Vec3)> = Vec::new();
        let built = |prop: &&crate::map::Prop| prop.model < PINE || prop.model >= WATCHTOWER;
        for (owner, prop) in map.props.iter().filter(built).enumerate() {
            let turn = bevy::math::Quat::from_rotation_y(prop.yaw);
            for [x0, y0, z0, x1, y1, z1] in PROPS[prop.model].colliders {
                // Floors and foundations reach under the ground: leave them out.
                if *y1 <= 0.3 {
                    continue;
                }
                let a = turn * (Vec3::new(*x0, y0.max(0.0), *z0) * prop.scale) + prop.pos;
                let b = turn * (Vec3::new(*x1, *y1, *z1) * prop.scale) + prop.pos;
                boxes.push((owner, a.min(b), a.max(b)));
            }
        }
        let name = |owner: usize| {
            let prop = map.props.iter().filter(built).nth(owner).unwrap();
            format!("{} at ({:.1}, {:.1})", PROPS[prop.model].name, prop.pos.x, prop.pos.z)
        };
        let mut clashes = Vec::new();
        for (index, a) in boxes.iter().enumerate() {
            for b in &boxes[index + 1..] {
                if a.0 != b.0 && (a.2.min(b.2) - a.1.max(b.1)).min_element() > 0.05 {
                    let clash = format!("{} stands in {}", name(a.0), name(b.0));
                    if !clashes.contains(&clash) {
                        clashes.push(clash);
                    }
                }
            }
        }
        assert!(clashes.is_empty(), "{clashes:#?}");
        // Nor in a tree or a rock scattered there.
        for prop in map.props.iter().filter(|prop| (PINE..=CLIFF).contains(&prop.model) && prop.model != BUSH) {
            let trunk = prop.pos + Vec3::Y * 1.0;
            let inside = boxes.iter().find(|(_, min, max)| trunk.cmpgt(*min).all() && trunk.cmplt(*max).all());
            assert!(inside.is_none(), "{} at {} is in {}", PROPS[prop.model].name, prop.pos, name(inside.unwrap().0));
        }
    }

    /// Follows somebody thrown by each launch pad, as a bot is (from a
    /// standstill), and checks where they come down.
    #[test]
    fn launch_pads_land_where_they_are_meant_to() {
        let map = summit();
        let ground = |x: f32, z: f32| map.ground(x, z).unwrap();
        for ((_, (tx, tz), roof, _), pad) in LAUNCHES.iter().zip(&map.pads) {
            let mut pos = pad.center + Vec3::Y * PLAYER_HALF.y;
            let mut vel = pad.launch_velocity(Vec3::ZERO);
            let mut landed = false;
            for _ in 0..1200 {
                vel.y -= GRAVITY / 120.0;
                if map.move_and_slide(&mut pos, &mut vel, PLAYER_HALF, 1.0 / 120.0) {
                    landed = true;
                    break;
                }
            }
            let feet = pos - Vec3::Y * PLAYER_HALF.y;
            let meant = Vec3::new(*tx, ground(*tx, *tz) + roof, *tz);
            assert!(landed, "thrown from {} and never landed", pad.center);
            assert!((feet - meant).with_y(0.0).length() < 1.5, "thrown from {}: landed at {feet}, meant {meant}", pad.center);
            assert!((feet.y - meant.y).abs() < 0.4, "thrown from {}: landed at {feet}, meant {meant}", pad.center);
            // Run onto at full speed, it still lands up there, further on.
            let run = pad.launch.with_y(0.0).normalize() * 9.5;
            let (mut pos, mut vel) = (pad.center + Vec3::Y * PLAYER_HALF.y, pad.launch_velocity(run));
            for _ in 0..1200 {
                vel.y -= GRAVITY / 120.0;
                if map.move_and_slide(&mut pos, &mut vel, PLAYER_HALF, 1.0 / 120.0) {
                    break;
                }
            }
            let feet = pos - Vec3::Y * PLAYER_HALF.y;
            assert!((feet.y - meant.y).abs() < 0.4, "run onto the pad at {}: landed at {feet}, meant {meant}", pad.center);
        }
        // The hops out of the pit clear its rim.
        let rim = ground(PIT.0.x - PIT.1.x - 6.0, PIT.0.y);
        for pad in map.pads.iter().filter(|pad| pad.direction().is_none()) {
            let peak = pad.center.y + pad.launch.y.powi(2) / (2.0 * GRAVITY);
            assert!(peak > rim + 0.4, "the hop at {} peaks at {peak}, the rim is at {rim}", pad.center);
        }
    }

    /// With no spawn protection, a base has to be out of sight: nobody
    /// standing anywhere on the hill or on a ridge sees a player where they
    /// come in.
    #[test]
    fn nobody_sees_into_a_base_from_the_high_ground() {
        let map = summit();
        let mut perches = Vec::new();
        for zi in -23..=23 {
            for xi in -23..=23 {
                let (x, z) = (xi as f32 * 2.0, zi as f32 * 2.0);
                if terrace(squircle(x, z)).is_some() {
                    perches.push(Vec2::new(x, z));
                }
            }
        }
        for side in [-1.0, 1.0] {
            for zi in -9..=9 {
                for x in [RIDGE_FACE + 1.0, RIDGE_FACE + 8.0, RIDGE_FACE + 20.0] {
                    perches.push(Vec2::new(side * x, zi as f32 * 2.0));
                }
            }
        }
        for perch in perches {
            let eye = Vec3::new(perch.x, map.ground(perch.x, perch.y).unwrap() + 1.6, perch.y);
            for spawn in map.bases.iter().flatten() {
                for part in [0.7, 0.0, -0.8] {
                    let seen = spawn.pos + Vec3::Y * part;
                    assert!(!map.line_of_sight(eye, seen), "{eye} sees {seen} in a base");
                }
            }
        }
    }

    /// Bots go for flags: from every flag and from both bases there is a
    /// way onto every flag, the hill's and the pit's too, and a bot running
    /// it gets there without dawdling.
    #[test]
    fn bots_find_their_way_to_every_flag() {
        let map = summit();
        let nav = NavGrid::new(&map);
        let feet = |spawn: &Spawn| spawn.pos - Vec3::Y * (PLAYER_HALF.y + 0.05);
        let mut starts: Vec<Vec3> = map.flags.iter().map(|flag| feet(&flag.spawns[0])).collect();
        starts.extend(map.bases.iter().flat_map(|base| [feet(&base[0]), feet(&base[15])]));
        for from in &starts {
            for flag in &map.flags {
                let to = flag.pos + Vec3::new(2.5, 0.0, 2.5);
                if from.distance(to) < 30.0 {
                    continue;
                }
                assert!(nav.path(&map, *from, to).is_some(), "no way from {from} to flag {}", flag.name);
                let (end, seconds) = crate::hamlet::tests::run_like_a_bot(&map, &nav, *from, to);
                // (A bot may arrive in the middle of a hop.)
                assert!(seconds.is_finite() && (end.y - to.y).abs() < 2.0, "running from {from} to flag {} at {to} ended at {end}", flag.name);
                // Twice as long as running straight there would, plus a bit.
                let straight = from.distance(to) / 7.0;
                assert!(seconds < straight * 2.0 + 6.0, "{from} to flag {} took {seconds:.1} s, {straight:.1} s straight", flag.name);
            }
        }
    }

    #[test]
    fn summit_builds_quickly_and_the_same_every_time() {
        let started = std::time::Instant::now();
        let a = summit();
        let elapsed = started.elapsed();
        let b = summit();
        assert_eq!(a.blocks.len(), b.blocks.len());
        assert_eq!(a.props.len(), b.props.len());
        assert!(a.props.iter().zip(&b.props).all(|(p, q)| p.pos == q.pos && p.model == q.model));
        assert!(a.spawns.iter().zip(&b.spawns).all(|(p, q)| p.pos == q.pos && p.yaw == q.yaw));
        assert_eq!(a.terrain.as_ref().unwrap().heights, b.terrain.as_ref().unwrap().heights);
        println!("summit: {} blocks, {} ramps, {} props, built in {elapsed:?}", a.blocks.len(), a.ramps.len(), a.props.len());
    }

    /// Draws the map from above into a PPM file (set SUMMIT_PREVIEW to its
    /// path), 3 pixels to the metre: the ground by its colour, shaded by
    /// height with a contour every 2 m; whatever stands taller than a
    /// player dark, chest-high cover orange, waist-high cover yellow, roofed
    /// floor grey; spawns red, flags white rings, armor blue, pads cyan
    /// with a line to where they land.
    #[test]
    #[ignore]
    fn preview() {
        let Ok(path) = std::env::var("SUMMIT_PREVIEW") else {
            return;
        };
        let map = summit();
        const PX: f32 = 3.0;
        let half = PLAY + 6.0;
        let size = (half * 2.0 * PX) as usize;
        let mut pixels = vec![[0u8; 3]; size * size];
        let probe = Vec3::splat(0.04);
        let terrain = map.terrain.as_ref().unwrap();
        for j in 0..size {
            for i in 0..size {
                let x = -half + (i as f32 + 0.5) / PX;
                let z = -half + (j as f32 + 0.5) / PX;
                let g = map.ground(x, z).unwrap();
                let blocked = |h: f32| !map.is_free(Vec3::new(x, g + h, z), probe);
                let color: [f32; 3] = if blocked(1.9) && blocked(0.9) {
                    [0.16, 0.16, 0.18]
                } else if blocked(0.9) && blocked(1.4) {
                    [0.85, 0.45, 0.15]
                } else if blocked(0.9) || blocked(0.6) {
                    [0.95, 0.8, 0.25]
                } else if blocked(1.9) || blocked(3.0) || blocked(5.0) {
                    [0.5, 0.52, 0.56]
                } else {
                    let [r, gr, b] = terrain.color(x, z).unwrap();
                    let lift = 0.75 + 0.03 * g.clamp(-4.0, 14.0);
                    let k = if (g / 2.0).fract().abs() < 0.04 { 0.75 } else { 1.0 } * lift;
                    let steep = if terrain.normal(x, z).y < crate::ramp::WALKABLE { 0.6 } else { 1.0 };
                    [r * k * steep, gr * k * steep, b * k * steep]
                };
                let grid = (x.rem_euclid(50.0) < 0.34 || z.rem_euclid(50.0) < 0.34) as u8 as f32 * 0.12;
                pixels[j * size + i] = color.map(|c| ((c - grid).clamp(0.0, 1.0) * 255.0) as u8);
            }
        }
        let mut dot = |at: Vec3, r: f32, color: [u8; 3], hollow: bool| {
            let (ci, cj) = ((at.x + half) * PX, (at.z + half) * PX);
            for j in (cj - r * PX).max(0.0) as usize..=(cj + r * PX) as usize {
                for i in (ci - r * PX).max(0.0) as usize..=(ci + r * PX) as usize {
                    let d = ((i as f32 - ci).powi(2) + (j as f32 - cj).powi(2)).sqrt();
                    if j < size && i < size && d <= r * PX && (!hollow || d >= r * PX - 1.5) {
                        pixels[j * size + i] = color;
                    }
                }
            }
        };
        for prop in &map.props {
            match prop.model {
                PINE | PINE_SMALL | OAK | BIRCH => dot(prop.pos, 1.4 * prop.scale, [24, 70, 30], false),
                BUSH => dot(prop.pos, 0.7, [60, 110, 40], false),
                _ => {}
            }
        }
        for pad in &map.pads {
            dot(pad.center, 1.5, [40, 230, 230], false);
            let (mut pos, mut vel) = (pad.center + Vec3::Y * PLAYER_HALF.y, pad.launch);
            for _ in 0..600 {
                vel.y -= GRAVITY / 120.0;
                if map.move_and_slide(&mut pos, &mut vel, PLAYER_HALF, 1.0 / 120.0) {
                    break;
                }
                dot(pos, 0.2, [40, 230, 230], false);
            }
        }
        for flag in &map.flags {
            dot(flag.pos, flag.radius, [255, 255, 255], true);
        }
        for spawn in &map.spawns {
            dot(spawn.pos, 0.6, [220, 30, 30], false);
            for k in 1..8 {
                dot(spawn.pos + look_dir(spawn.yaw, 0.0) * k as f32 * 0.3, 0.2, [220, 30, 30], false);
            }
        }
        for spot in &map.armor_spots {
            dot(*spot, 0.8, [40, 90, 255], false);
        }
        let mut out = format!("P6 {size} {size} 255\n").into_bytes();
        out.extend(pixels.iter().flatten());
        std::fs::write(&path, out).unwrap();
        println!("wrote {path}");
    }
}
