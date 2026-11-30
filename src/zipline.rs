//! Ziplines: a cable strung between two poles, ridden hanging under it,
//! either way, at the same speed up as down. Pure data and math, like
//! `map.rs`; the riding itself is done by each player's own game
//! (`player.rs`), as all movement is.
//!
//! How one is ridden: within `REACH` of the cable, the use key takes hold of
//! it, and you go the way you are looking along it. Jump leaps off with the
//! speed you have, crouch (or the use key again) drops you, and a little
//! short of the pole at the far end you are let go by yourself. Guns work
//! all the while.
//!
//! Every number here is a first guess, to be tuned by playing.

use bevy::math::Vec3;

use crate::map::{Map, PLAYER_HALF};

/// How fast a cable carries you (m/s), up or down.
pub const SPEED: f32 = 16.0;
/// How quickly you come up to that speed, or down to it (m/s²).
pub const ACCEL: f32 = 30.0;
/// You set off at least this fast, however slowly you took hold.
pub const START_SPEED: f32 = 6.0;
/// The cable can be taken hold of from this far (from about the eyes).
pub const REACH: f32 = 3.5;
/// A rider's middle hangs this far under the cable: the hands on it, the
/// head just below.
pub const HANG: f32 = 1.25;
/// You are let go this far short of a pole, and take hold no nearer to one.
pub const END: f32 = 1.5;
/// Seconds after letting go before a cable can be taken hold of again.
pub const REGRAB: f32 = 0.3;
/// How fast the swing from where you took hold to under the cable dies
/// away (per second).
const SETTLE: f32 = 10.0;
/// How tall a pole is unless the map says.
pub const POLE: f32 = 4.0;
/// A cable is at least this long, and climbs no steeper than this (the
/// rise over the whole length: 60 degrees).
pub const SHORTEST: f32 = 6.0;
pub const STEEPEST: f32 = 0.866;
/// Looking less than this much along the cable (the cosine of the angle)
/// does not say which way to go: the way we are moving does, or else the
/// longer way.
const LOOK_ALONG: f32 = 0.2;

/// A cable between two poles.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Zipline {
    /// The two ends of the cable, at the tops of its poles.
    pub ends: [Vec3; 2],
    /// How tall the pole under each end is. 0: none, the cable is fixed to
    /// whatever is there (a wall, a roof's edge).
    pub poles: [f32; 2],
}

impl Zipline {
    /// A cable between poles `height` tall standing at `a` and `b`.
    #[cfg(test)]
    pub fn between(a: Vec3, b: Vec3, height: f32) -> Zipline {
        Zipline { ends: [a + Vec3::Y * height, b + Vec3::Y * height], poles: [height; 2] }
    }

    pub fn length(&self) -> f32 {
        self.ends[0].distance(self.ends[1])
    }

    /// Along the cable, from its first end to its second.
    pub fn dir(&self) -> Vec3 {
        (self.ends[1] - self.ends[0]).normalize_or_zero()
    }

    /// The point `along` metres down the cable from its first end.
    pub fn point(&self, along: f32) -> Vec3 {
        self.ends[0] + self.dir() * along
    }

    /// The middle of somebody hanging from that point.
    pub fn hang(&self, along: f32) -> Vec3 {
        self.point(along) - Vec3::Y * HANG
    }

    /// The part of it that is ridden: from and to, in metres along it.
    pub fn ridden(&self) -> (f32, f32) {
        let length = self.length();
        let end = END.min(length / 2.0);
        (end, length - end)
    }

    /// The point of the ridden part nearest `at`: how far along, and how far away.
    pub fn nearest(&self, at: Vec3) -> (f32, f32) {
        let (from, to) = self.ridden();
        let along = (at - self.ends[0]).dot(self.dir()).clamp(from, to);
        (along, self.point(along).distance(at))
    }

    /// True if it is a cable somebody could ride: long enough, not too
    /// steep, its poles of a sensible height.
    pub fn sound(&self) -> bool {
        let finite = self.ends.iter().all(|end| end.is_finite()) && self.poles.iter().all(|pole| pole.is_finite());
        finite
            && self.length() >= SHORTEST
            && self.dir().y.abs() <= STEEPEST
            && self.poles.iter().all(|pole| (0.0..=40.0).contains(pole))
    }
}

/// Somebody riding a cable.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ride {
    /// Which of `Map::ziplines`.
    pub line: usize,
    /// Metres along it from its first end.
    pub along: f32,
    /// 1 going towards its second end, -1 towards its first.
    pub way: f32,
    pub speed: f32,
    /// How far from hanging right under the cable we still are: where we
    /// took hold from, dying away.
    pub offset: Vec3,
    /// Crouch lets go, once it has been up since we took hold (it may have
    /// been down for a slide as we did).
    pub crouch_ready: bool,
}

/// What a rider's keys say this step.
#[derive(Clone, Copy, Default)]
pub struct Keys {
    /// Jump was pressed: leap off.
    pub jump: bool,
    /// The use key was pressed: drop.
    pub drop: bool,
    /// Crouch is held.
    pub crouch: bool,
}

/// How a step of a ride ended.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Step {
    /// Still on the cable.
    On,
    /// Let go: dropped, at the end of the cable, or with something in the way.
    Off,
    /// Leapt off: a jump goes on top of the speed.
    Leapt,
}

impl Map {
    /// The cable somebody with their eyes at `eye` can take hold of, if any:
    /// which one, and how far along it. The nearest in reach that is not
    /// behind something, and has room to hang under it there.
    pub fn zipline_near(&self, eye: Vec3) -> Option<(usize, f32)> {
        self.ziplines
            .iter()
            .enumerate()
            .map(|(index, line)| (index, line.nearest(eye)))
            .filter(|(_, (_, distance))| *distance <= REACH)
            .filter(|(index, (along, _))| {
                let line = &self.ziplines[*index];
                self.is_free(line.hang(*along), PLAYER_HALF) && self.line_of_sight(eye, line.point(*along))
            })
            .min_by(|a, b| a.1.1.total_cmp(&b.1.1))
            .map(|(index, (along, _))| (index, along))
    }
}

impl Ride {
    /// Takes hold of `line` (cable `index`) at `along`, from `pos` (the
    /// middle of the collision box), moving at `vel` and looking along `look`.
    pub fn start(index: usize, line: &Zipline, along: f32, pos: Vec3, vel: Vec3, look: Vec3, crouch: bool) -> Ride {
        let dir = line.dir();
        let (from, to) = line.ridden();
        let looking = look.dot(dir);
        let moving = vel.dot(dir);
        let way = if looking.abs() >= LOOK_ALONG {
            looking.signum()
        } else if moving.abs() > 2.0 {
            moving.signum()
        } else if to - along >= along - from {
            1.0
        } else {
            -1.0
        };
        Ride {
            line: index,
            along,
            way,
            speed: (moving * way).max(START_SPEED),
            offset: pos - line.hang(along),
            crouch_ready: !crouch,
        }
    }

    /// The way it is going.
    pub fn dir(&self, line: &Zipline) -> Vec3 {
        line.dir() * self.way
    }

    /// One step of `dt` seconds along `line`: where the rider's middle is
    /// after it and how fast they are going, and whether they are still on.
    /// Off the cable, the velocity is what they leave with.
    pub fn step(&mut self, line: &Zipline, map: &Map, keys: Keys, dt: f32) -> (Vec3, Vec3, Step) {
        let dir = self.dir(line);
        let here = line.hang(self.along) + self.offset;
        if !keys.crouch {
            self.crouch_ready = true;
        }
        if keys.jump {
            return (here, dir * self.speed, Step::Leapt);
        }
        if keys.drop || (keys.crouch && self.crouch_ready) {
            return (here, dir * self.speed, Step::Off);
        }
        self.speed += (SPEED - self.speed).clamp(-ACCEL * dt, ACCEL * dt);
        self.along += self.way * self.speed * dt;
        self.offset *= 1.0 - (SETTLE * dt).min(1.0);
        let (from, to) = line.ridden();
        let vel = dir * self.speed;
        if self.along <= from || self.along >= to {
            self.along = self.along.clamp(from, to);
            let end = line.hang(self.along) + self.offset;
            return (if map.is_free(end, PLAYER_HALF) { end } else { here }, vel, Step::Off);
        }
        // Swinging in from where we took hold, or right under the cable if
        // something is in the way of that.
        let under = line.hang(self.along);
        for pos in [under + self.offset, under] {
            if map.is_free(pos, PLAYER_HALF) {
                if pos == under {
                    self.offset = Vec3::ZERO;
                }
                return (pos, vel, Step::On);
            }
        }
        // The cable runs into something: off we come.
        (here, vel, Step::Off)
    }
}

/// What is wrong with cable `index` of `map`, for whoever made the map:
/// something in the way of a rider, either way, or nothing to come down on
/// past an end. Nothing, if it can be ridden from end to end. The tests of
/// the maps hold every map's cables to it.
#[cfg(test)]
pub fn problems(map: &Map, index: usize) -> Vec<String> {
    let line = &map.ziplines[index];
    let mut problems = Vec::new();
    if !line.sound() {
        problems.push(format!("the zipline from {} to {} is too short, too steep, or nowhere", line.ends[0], line.ends[1]));
        return problems;
    }
    let (from, to) = line.ridden();
    let steps = ((to - from) / 0.25).ceil() as usize;
    for step in 0..=steps {
        let along = from + (to - from) * step as f32 / steps as f32;
        if !map.is_free(line.hang(along), PLAYER_HALF) {
            problems.push(format!(
                "the zipline from {} to {} has something in a rider's way {along:.1} m along it, at {}",
                line.ends[0],
                line.ends[1],
                line.hang(along)
            ));
            break;
        }
    }
    // Let go at either end, there is something to come down on.
    for (along, way) in [(to, 1.0), (from, -1.0)] {
        let (mut pos, mut vel) = (line.hang(along), line.dir() * way * SPEED);
        let mut landed = false;
        for _ in 0..(8.0 * 120.0) as usize {
            vel.y -= crate::movement::STANDARD.gravity / 120.0;
            if map.move_and_slide(&mut pos, &mut vel, PLAYER_HALF, 1.0 / 120.0) {
                landed = true;
                break;
            }
            if pos.y < map.abyss {
                break;
            }
        }
        if !landed {
            problems.push(format!("the zipline from {} to {} drops its riders into nothing at {}", line.ends[0], line.ends[1], line.point(along)));
        }
    }
    problems
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::map::Block;

    /// A floor 80 m square, with a cable over it climbing from 4 m to 10 m.
    fn yard() -> Map {
        let mut map = Map::empty(0);
        map.blocks.push(Block {
            min: Vec3::new(-40.0, -1.0, -40.0),
            max: Vec3::new(40.0, 0.0, 40.0),
            color: [0.5; 3],
            visible: true,
        });
        map.ziplines.push(Zipline { ends: [Vec3::new(-20.0, 4.0, 0.0), Vec3::new(20.0, 10.0, 0.0)], poles: [4.0, 10.0] });
        map.finish()
    }

    fn ride(map: &Map, mut ride: Ride, keys: impl Fn(f32) -> Keys) -> (Vec3, Vec3, Step, f32) {
        let line = &map.ziplines[ride.line];
        let dt = 1.0 / 128.0;
        let mut time = 0.0;
        loop {
            let (pos, vel, step) = ride.step(line, map, keys(time), dt);
            time += dt;
            if step != Step::On || time > 30.0 {
                return (pos, vel, step, time);
            }
        }
    }

    #[test]
    fn a_cable_is_taken_hold_of_from_nearby_only() {
        let map = yard();
        // Standing by the low pole: the cable is a little over two metres up.
        let (index, along) = map.zipline_near(Vec3::new(-18.0, 1.6, 0.5)).expect("in reach of the cable");
        assert_eq!(index, 0);
        assert!((map.ziplines[0].point(along).x - -18.0).abs() < 0.5, "took hold at {along}");
        // Under its middle it is out of reach, and so it is from well aside.
        assert_eq!(map.zipline_near(Vec3::new(0.0, 1.6, 0.0)), None);
        assert_eq!(map.zipline_near(Vec3::new(-18.0, 1.6, 5.0)), None);
        // Nobody takes hold nearer a pole than where riders are let go.
        let (_, along) = map.zipline_near(Vec3::new(-20.5, 3.0, 0.0)).unwrap();
        assert_eq!(along, END);
    }

    #[test]
    fn you_ride_the_way_you_look_up_as_fast_as_down() {
        let map = yard();
        let line = map.ziplines[0];
        let middle = line.length() / 2.0;
        let (up, down) = (line.dir(), -line.dir());
        for (look, way) in [(up, 1.0), (down, -1.0)] {
            let start = Ride::start(0, &line, middle, line.hang(middle), Vec3::ZERO, look, false);
            assert_eq!(start.way, way);
            let (pos, vel, step, time) = ride(&map, start, |_| Keys::default());
            // Let go by itself short of the pole, at full speed that way.
            assert_eq!(step, Step::Off);
            let end = if way > 0.0 { line.ridden().1 } else { line.ridden().0 };
            assert!(pos.distance(line.hang(end)) < 0.01, "let go at {pos}");
            assert!((vel - look * SPEED).length() < 0.01, "left at {vel}");
            let expected = (middle - END) / SPEED;
            assert!((time - expected).abs() < 0.4, "{time} s to the end, {expected} at full speed");
        }
        // Looking across it says nothing: the longer way, or the way we are moving.
        let across = Vec3::Z;
        assert_eq!(Ride::start(0, &line, 5.0, line.hang(5.0), Vec3::ZERO, across, false).way, 1.0);
        assert_eq!(Ride::start(0, &line, line.length() - 5.0, line.hang(5.0), Vec3::ZERO, across, false).way, -1.0);
        assert_eq!(Ride::start(0, &line, 5.0, line.hang(5.0), down * 8.0, across, false).way, -1.0);
    }

    #[test]
    fn jump_leaps_off_and_crouch_drops() {
        let map = yard();
        let line = map.ziplines[0];
        let start = Ride::start(0, &line, 10.0, line.hang(10.0), Vec3::ZERO, line.dir(), false);
        let (_, vel, step, time) = ride(&map, start, |time| Keys { jump: time > 0.5, ..Keys::default() });
        assert_eq!(step, Step::Leapt);
        assert!((time - 0.5).abs() < 0.02 && (vel.length() - SPEED).abs() < 0.01, "leapt after {time} s at {vel}");
        let (_, _, step, time) = ride(&map, start, |time| Keys { crouch: time > 0.5, ..Keys::default() });
        assert_eq!((step, (time - 0.5).abs() < 0.02), (Step::Off, true));
        // Crouch held from before (a slide into the cable) does not drop us
        // until it has been let up and pressed again.
        let slid = Ride::start(0, &line, 10.0, line.hang(10.0), Vec3::ZERO, line.dir(), true);
        let (_, _, step, time) = ride(&map, slid, |time| Keys { crouch: !(0.3..0.6).contains(&time), ..Keys::default() });
        assert_eq!((step, (time - 0.6).abs() < 0.02), (Step::Off, true));
    }

    #[test]
    fn taking_hold_swings_you_under_the_cable() {
        let map = yard();
        let line = map.ziplines[0];
        let from = line.hang(10.0) + Vec3::new(0.0, -1.0, 2.0);
        let mut ride = Ride::start(0, &line, 10.0, from, Vec3::ZERO, line.dir(), false);
        let (pos, _, step) = ride.step(&line, &map, Keys::default(), 1.0 / 128.0);
        // No jump to the cable: the first step is a small one.
        assert_eq!(step, Step::On);
        assert!(pos.distance(from) < 0.4, "jumped from {from} to {pos}");
        for _ in 0..128 {
            ride.step(&line, &map, Keys::default(), 1.0 / 128.0);
        }
        assert!(ride.offset.length() < 0.01);
    }

    #[test]
    fn a_cable_through_a_wall_is_found() {
        let mut map = Map::empty(0);
        map.blocks.push(Block { min: Vec3::new(-40.0, -1.0, -40.0), max: Vec3::new(40.0, 0.0, 40.0), color: [0.5; 3], visible: true });
        map.blocks.push(Block { min: Vec3::new(-1.0, 0.0, -5.0), max: Vec3::new(1.0, 12.0, 5.0), color: [0.5; 3], visible: true });
        map.ziplines.push(Zipline::between(Vec3::new(-20.0, 0.0, 0.0), Vec3::new(20.0, 0.0, 0.0), POLE));
        map.ziplines.push(Zipline::between(Vec3::new(-20.0, 0.0, 20.0), Vec3::new(20.0, 0.0, 20.0), POLE));
        map.ziplines.push(Zipline::between(Vec3::new(0.0, 0.0, 30.0), Vec3::new(3.0, 0.0, 30.0), POLE));
        let map = map.finish();
        assert!(problems(&map, 0).iter().any(|problem| problem.contains("in a rider's way")), "{:?}", problems(&map, 0));
        assert_eq!(problems(&map, 1), Vec::<String>::new());
        assert!(problems(&map, 2)[0].contains("too short"));
        // And a rider who meets the wall comes off the cable there.
        let line = map.ziplines[0];
        let start = Ride::start(0, &line, 5.0, line.hang(5.0), Vec3::ZERO, line.dir(), false);
        let (pos, _, step, _) = ride(&map, start, |_| Keys::default());
        assert_eq!(step, Step::Off);
        assert!(pos.x < -1.0 && pos.x > -2.0, "came off at {pos}");
    }
}
