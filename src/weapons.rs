//! The weapons. One table shared by the client (which fires them) and the
//! server (which checks fire rates and applies the damage).

pub type WeaponId = u8;

pub struct Weapon {
    pub name: &'static str,
    /// The kind of gun it is: the loadout groups guns by it.
    pub class: Class,
    /// What it is good and bad at, in a line, for the loadout.
    pub blurb: &'static str,
    /// Damage per bullet (per pellet for a shotgun, per stab for the knife).
    pub damage: i32,
    /// Seconds between shots (between the rounds of a burst, for a burst gun).
    pub interval: f32,
    /// Fires for as long as the trigger is held.
    pub auto: bool,
    /// Each pull of the trigger fires this many rounds `interval` apart,
    /// and the next can only start `rest` seconds after the last of them.
    pub burst: Option<Burst>,
    /// Bullets per shot.
    pub pellets: usize,
    pub magazine: u32,
    /// Seconds to reload: the whole magazine, or one round for a gun that
    /// loads `reload_per_round`.
    pub reload: f32,
    /// Loads one round at a time until it is full, or, worked by a pump,
    /// until it is fired.
    pub reload_per_round: bool,
    /// Worked by hand after every shot, which is what the wait between
    /// shots is spent on.
    pub cycle: Option<Cycle>,
    /// Bullet speed in m/s.
    pub speed: f32,
    /// How fast the bullet drops (m/s²).
    pub gravity: f32,
    /// Half angle (radians) of the cone shots land in, from the hip and aimed.
    pub hip_spread: f32,
    pub aim_spread: f32,
    /// Running speed factor while it is in your hands.
    pub mobility: f32,
    /// How quickly it comes up to the eye: each second, the aim closes about
    /// this many times the way still to go (so 14 is most of the way in a
    /// sixth of a second, 8 in a quarter).
    pub aim_rate: f32,
    /// Seconds to bring it up after switching to it.
    pub draw: f32,
    /// The distances (metres) it does best at: bots pick and switch guns by
    /// it, and the loadout says it.
    pub range: (f32, f32),
    /// Size of the gun in first person: width, height, length (metres).
    pub size: [f32; 3],
    /// How far in front of the eye a sight's dot is held when aiming: close
    /// for a gun held to the shoulder, further out for a pistol held in front.
    pub sight_relief: f32,
    /// How far each shot throws the view up, and at most sideways (radians).
    pub kick_up: f32,
    pub kick_side: f32,
    /// Damage is multiplied by this when a bullet hits the head.
    pub headshot: f32,
    /// The 3D model drawn for it. Without one it is drawn as a few boxes of `size`.
    pub model: Option<Model>,
    /// Aimed, its shots close up tighter the longer it is held there.
    pub choke: Option<Choke>,
}

/// The kinds of gun, in the order the loadout shows them. Each has three guns
/// (the throwing knife is a kind of its own), next to each other in `WEAPONS`.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Hash)]
pub enum Class {
    Rifle,
    Smg,
    Shotgun,
    Marksman,
    Sniper,
    Lmg,
    Pistol,
    /// Thrown by hand, one after another for as long as you like: never
    /// reloaded, and never runs out.
    Thrown,
    /// The knife: always carried, not picked.
    Melee,
}

impl Class {
    /// The kinds a gun slot can hold.
    pub const GUNS: [Class; 8] = [
        Class::Rifle,
        Class::Smg,
        Class::Shotgun,
        Class::Marksman,
        Class::Sniper,
        Class::Lmg,
        Class::Pistol,
        Class::Thrown,
    ];

    /// What one of them is called.
    pub fn name(self) -> &'static str {
        match self {
            Class::Rifle => "Assault rifle",
            Class::Smg => "SMG",
            Class::Shotgun => "Shotgun",
            Class::Marksman => "Marksman rifle",
            Class::Sniper => "Sniper rifle",
            Class::Lmg => "LMG",
            Class::Pistol => "Pistol",
            Class::Thrown => "Throwing",
            Class::Melee => "Melee",
        }
    }

    /// What its tab on the loadout says.
    pub fn tab(self) -> &'static str {
        match self {
            Class::Rifle => "Rifles",
            Class::Smg => "SMGs",
            Class::Shotgun => "Shotguns",
            Class::Marksman => "Marksman",
            Class::Sniper => "Snipers",
            Class::Lmg => "LMGs",
            Class::Pistol => "Pistols",
            Class::Thrown => "Throwing",
            Class::Melee => "Melee",
        }
    }

    /// Its guns, in the table's order.
    pub fn guns(self) -> impl Iterator<Item = WeaponId> {
        (0..GUN_COUNT).filter(move |gun| weapon(*gun).class == self)
    }

    /// The first of its guns, which the others are variations on: sounds
    /// and the like that are made for a kind are made for it.
    pub fn first(self) -> WeaponId {
        self.guns().next().unwrap_or(KNIFE)
    }
}

/// See `Weapon::burst`.
pub struct Burst {
    pub rounds: u32,
    pub rest: f32,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Cycle {
    /// A pump racked back and forth.
    Pump,
    /// A bolt lifted, drawn back, pushed home and locked down: the lock is
    /// heard just as the next shot is ready.
    Bolt,
}

/// Holding a gun aimed narrows its spread from `aim_spread` down to `spread`
/// over `time` seconds. Letting go of aim or firing opens it up again.
pub struct Choke {
    pub spread: f32,
    pub time: f32,
}

/// A weapon's glTF model, drawn where the box gun would be. Built for the
/// game (see `art/pistol.py`): in metres, the weapon's `size` long, the barrel
/// along -Z and up +Y, centred on its origin. It is placed as it is.
pub struct Model {
    /// Under `assets/`.
    pub path: &'static str,
    /// The sights it can carry besides its iron sights, on the file's
    /// `SightMount` node (see `gun_model.rs`). Empty without a mount.
    pub sights: &'static [SightId],
}

pub type SightId = u8;
/// No sight: the gun's own iron sights.
pub const IRON_SIGHTS: SightId = 0;
pub const SCOPE: SightId = 1;
pub const REFLEX: SightId = 2;
pub const TWO_X: SightId = 3;
pub const THREE_X: SightId = 4;

pub struct Sight {
    pub name: &'static str,
    /// A glTF model (under `assets/`) in metres, its front along -Z as the
    /// guns' are, with an empty named `AimPoint` at its dot. It goes on the
    /// gun's `SightMount` node as it is, the gun's nodes named
    /// `IronSight...` are hidden under it, and aiming lines up the dot with the
    /// crosshair. `None` for the iron sights.
    pub path: Option<&'static str>,
    /// Field of view factor when aimed through it; smaller zooms in more. It
    /// is the same on every gun: zoom comes from the sight, not the gun.
    pub zoom: f32,
    /// Fully aimed, the view through it is a scope's: the gun is hidden and a
    /// lens with a reticle fills the screen.
    pub overlay: bool,
}

pub const SIGHTS: [Sight; 5] = [
    Sight {
        name: "Iron sights",
        path: None,
        zoom: 0.85,
        overlay: false,
    },
    Sight {
        name: "Scope",
        path: Some("models/sights/scope.glb"),
        zoom: 0.25,
        overlay: true,
    },
    // A short, thin-walled housing round a big window, a dot in a ring. Made by
    // art/sights.py with the 2x, in the same style; small enough for the pistol.
    Sight {
        name: "Reflex",
        path: Some("models/sights/reflex.glb"),
        zoom: 0.75,
        overlay: false,
    },
    // The reflex's housing, a little longer, with a chevron in a ring; it
    // magnifies twice. Made by art/sights.py; small enough for the pistol.
    Sight {
        name: "2x sight",
        path: Some("models/sights/2x.glb"),
        zoom: 0.5,
        overlay: false,
    },
    // The 2x made bulkier, magnifying three times: for the long guns. Made by
    // art/sights.py with the reflex and 2x.
    Sight {
        name: "3x sight",
        path: Some("models/sights/3x.glb"),
        zoom: 0.34,
        overlay: false,
    },
];

/// Through a sight with an `overlay` (the scope), the dash key toggles a
/// closer zoom: the sight's zoom times this.
pub const SCOPE_CLOSE_ZOOM: f32 = 0.5;

/// Unknown ids are the iron sights.
pub fn sight(id: SightId) -> &'static Sight {
    SIGHTS.get(id as usize).unwrap_or(&SIGHTS[IRON_SIGHTS as usize])
}

/// The sights a weapon can carry besides its iron sights.
pub fn sights_for(id: WeaponId) -> &'static [SightId] {
    weapon(id).model.as_ref().map_or(&[], |model| model.sights)
}

/// Whether a weapon can carry a sight other than its iron sights.
pub fn takes_sights(id: WeaponId) -> bool {
    !sights_for(id).is_empty()
}

/// The sight a weapon really carries when `wanted` is asked for: a sight it
/// cannot take (or an unknown one) leaves it with its iron sights.
pub fn sight_on(weapon_id: WeaponId, wanted: SightId) -> SightId {
    if sights_for(weapon_id).contains(&wanted) {
        wanted
    } else {
        IRON_SIGHTS
    }
}

/// The sight after `on` for a gun, as the loadout lists them: the iron
/// sights, then each it takes, and round again. A gun without a mount keeps
/// its iron sights.
pub fn next_sight(gun: WeaponId, on: SightId) -> SightId {
    let sights = sights_for(gun);
    match sights.iter().position(|&sight| sight == on) {
        Some(at) if at + 1 < sights.len() => sights[at + 1],
        Some(_) => IRON_SIGHTS,
        None => sights.first().copied().unwrap_or(IRON_SIGHTS),
    }
}

/// How far a knife reaches, in metres.
pub const KNIFE_RANGE: f32 = 2.6;

// The guns, three of each `Class` in the order of `Class::GUNS` (one
// throwing knife), then the knife. The first of each class is the gun the class started with; the
// two after it are variations on it, each better at something and worse at
// something else. Saved loadouts name guns, so a gun can move in the table
// (see `settings::OLD_NAMES` for the names they had before). Some are only
// named here for the tests, hence the `allow`s.

// Assault rifles.
pub const KESTREL: WeaponId = 0;
pub const HARRIER: WeaponId = 1;
pub const TALON: WeaponId = 2;
// SMGs.
pub const WASP: WeaponId = 3;
#[allow(dead_code)]
pub const HORNET: WeaponId = 4;
#[allow(dead_code)]
pub const BADGER: WeaponId = 5;
// Shotguns.
pub const THRESHER: WeaponId = 6;
#[allow(dead_code)]
pub const MAULER: WeaponId = 7;
#[allow(dead_code)]
pub const SQUALL: WeaponId = 8;
// Marksman rifles.
pub const WARDEN: WeaponId = 9;
pub const RANGER: WeaponId = 10;
pub const ARBITER: WeaponId = 11;
// Sniper rifles.
pub const LONGBOW: WeaponId = 12;
pub const MANTIS: WeaponId = 13;
pub const GOLIATH: WeaponId = 14;
// LMGs.
pub const ANVIL: WeaponId = 15;
#[allow(dead_code)]
pub const TORRENT: WeaponId = 16;
pub const MAMMOTH: WeaponId = 17;
// Pistols.
pub const MAUL: WeaponId = 18;
#[allow(dead_code)]
pub const JACKAL: WeaponId = 19;
#[allow(dead_code)]
pub const FERRET: WeaponId = 20;

// Thrown.
pub const THROWING_KNIFE: WeaponId = 21;

pub const KNIFE: WeaponId = 22;
/// Not in the table: used only to label grenade kills.
pub const GRENADE: WeaponId = 23;
/// The weapons that can go in a gun slot are `0..GUN_COUNT`.
pub const GUN_COUNT: WeaponId = 22;

/// How far the furthest-reaching guns are good to: as far as anybody fights.
pub const FAR: f32 = 70.0;

// Every life starts with 100 health and 25 armor (125 to get through), and
// armor picked up takes it to 150: how many hits kill is reckoned from those.
pub const WEAPONS: [Weapon; 23] = [
    // ---------------------------------------------------------------- assault rifles
    Weapon {
        name: "Kestrel",
        class: Class::Rifle,
        blurb: "The all-rounder: steady full auto, quick to aim, good out to the middle distance.",
        damage: 20,
        interval: 0.11,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 30,
        reload: 1.6,
        reload_per_round: false,
        cycle: None,
        speed: 200.0,
        gravity: 4.0,
        hip_spread: 0.014,
        aim_spread: 0.0,
        mobility: 1.0,
        aim_rate: 14.0,
        draw: 0.35,
        range: (5.0, 40.0),
        size: [0.04, 0.055, 0.3],
        sight_relief: 0.08,
        kick_up: 0.014,
        kick_side: 0.006,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/rifle.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // Three rounds a pull, close together: two bursts that all hit kill
    // (six body shots), faster than the Kestrel can, and further off, as
    // it hardly kicks inside a burst. A missed burst costs a long wait.
    Weapon {
        name: "Harrier",
        class: Class::Rifle,
        blurb: "Three-round bursts that land together: two kill, out to long range. Every miss costs a wait.",
        damage: 24,
        interval: 0.065,
        auto: false,
        burst: Some(Burst { rounds: 3, rest: 0.28 }),
        pellets: 1,
        magazine: 30,
        reload: 1.8,
        reload_per_round: false,
        cycle: None,
        speed: 260.0,
        gravity: 3.5,
        hip_spread: 0.018,
        aim_spread: 0.0,
        mobility: 0.98,
        aim_rate: 13.0,
        draw: 0.38,
        range: (12.0, 55.0),
        size: [0.04, 0.055, 0.26],
        sight_relief: 0.08,
        kick_up: 0.011,
        kick_side: 0.003,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/harrier.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // A battle rifle: a bigger cartridge, slow and heavy, four body shots
    // kill. It climbs hard and its twenty rounds go in a few seconds.
    Weapon {
        name: "Talon",
        class: Class::Rifle,
        blurb: "A battle rifle: four body shots kill, but it climbs hard and twenty rounds go fast.",
        damage: 32,
        interval: 0.17,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 20,
        reload: 2.2,
        reload_per_round: false,
        cycle: None,
        speed: 280.0,
        gravity: 3.5,
        hip_spread: 0.026,
        aim_spread: 0.003,
        mobility: 0.95,
        aim_rate: 11.0,
        draw: 0.42,
        range: (10.0, 50.0),
        size: [0.04, 0.055, 0.34],
        sight_relief: 0.08,
        kick_up: 0.032,
        kick_side: 0.012,
        headshot: 1.75,
        model: Some(Model {
            path: "models/weapons/talon.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- SMGs
    Weapon {
        name: "Wasp",
        class: Class::Smg,
        blurb: "Fast-firing and quick in the hands: shreds up close, sprays past the middle distance.",
        damage: 13,
        interval: 0.065,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 36,
        reload: 1.3,
        reload_per_round: false,
        cycle: None,
        speed: 150.0,
        gravity: 5.0,
        hip_spread: 0.024,
        aim_spread: 0.008,
        mobility: 1.05,
        aim_rate: 16.0,
        draw: 0.3,
        range: (0.0, 15.0),
        size: [0.04, 0.06, 0.2],
        sight_relief: 0.08,
        kick_up: 0.018,
        kick_side: 0.007,
        headshot: 1.6,
        model: Some(Model {
            path: "models/weapons/smg.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // A bullet hose: the weakest bullets at the highest rate, the tightest
    // from the hip and the lightest to run with, but loose aimed and slow
    // bullets: no use past a few metres. Its 45 rounds go in two seconds.
    Weapon {
        name: "Hornet",
        class: Class::Smg,
        blurb: "A bullet hose: the steadiest from the hip and the fastest on its feet, no use past a few metres.",
        damage: 10,
        interval: 0.05,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 45,
        reload: 1.6,
        reload_per_round: false,
        cycle: None,
        speed: 140.0,
        gravity: 5.5,
        hip_spread: 0.019,
        aim_spread: 0.012,
        mobility: 1.08,
        aim_rate: 17.0,
        draw: 0.28,
        range: (0.0, 10.0),
        size: [0.04, 0.06, 0.22],
        sight_relief: 0.08,
        kick_up: 0.012,
        kick_side: 0.009,
        headshot: 1.5,
        model: Some(Model {
            path: "models/weapons/hornet.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // A heavy SMG: a slower, bigger bullet that reaches further than the
    // other two and holds steadier aimed, from a magazine of 25.
    Weapon {
        name: "Badger",
        class: Class::Smg,
        blurb: "Slower and harder-hitting: reaches further than the other SMGs, but 25 rounds don't last.",
        damage: 18,
        interval: 0.095,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 25,
        reload: 1.5,
        reload_per_round: false,
        cycle: None,
        speed: 175.0,
        gravity: 4.5,
        hip_spread: 0.027,
        aim_spread: 0.004,
        mobility: 1.03,
        aim_rate: 15.0,
        draw: 0.32,
        range: (0.0, 25.0),
        size: [0.045, 0.06, 0.25],
        sight_relief: 0.08,
        kick_up: 0.022,
        kick_side: 0.006,
        headshot: 1.7,
        model: Some(Model {
            path: "models/weapons/badger.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- shotguns
    Weapon {
        name: "Thresher",
        class: Class::Shotgun,
        blurb: "A pump-action: two shots kill up close, and held aimed its spread chokes tight enough to reach.",
        damage: 12,
        interval: 0.8,
        auto: false,
        burst: None,
        pellets: 9,
        magazine: 6,
        reload: 0.4,
        reload_per_round: true,
        cycle: Some(Cycle::Pump),
        speed: 130.0,
        gravity: 6.0,
        hip_spread: 0.06,
        aim_spread: 0.045,
        mobility: 1.0,
        aim_rate: 14.0,
        draw: 0.35,
        range: (0.0, 7.0),
        size: [0.05, 0.06, 0.29],
        sight_relief: 0.08,
        kick_up: 0.075,
        kick_side: 0.018,
        headshot: 1.5,
        model: Some(Model {
            path: "models/weapons/Shotgun.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: Some(Choke {
            spread: 0.015,
            time: 0.5,
        }),
    },
    // A double barrel: twelve pellets a barrel, 156 if they all hit, which
    // kills anybody fresh from a spawn in one shot at arm's length; and the
    // second barrel right after. Then it is broken open and loaded again,
    // a shell at a time. Wide, and no choke: nothing past a few metres.
    Weapon {
        name: "Mauler",
        class: Class::Shotgun,
        blurb: "Two barrels: one shot kills at arm's length, the second follows at once, then it must be loaded again.",
        damage: 13,
        interval: 0.22,
        auto: false,
        burst: None,
        pellets: 12,
        magazine: 2,
        reload: 0.6,
        reload_per_round: true,
        cycle: None,
        speed: 120.0,
        gravity: 6.0,
        hip_spread: 0.08,
        aim_spread: 0.064,
        mobility: 1.02,
        aim_rate: 14.0,
        draw: 0.32,
        range: (0.0, 5.0),
        size: [0.045, 0.06, 0.28],
        sight_relief: 0.08,
        kick_up: 0.1,
        kick_side: 0.02,
        headshot: 1.3,
        model: Some(Model {
            path: "models/weapons/mauler.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // Fully automatic from a drum: seven pellets a shot, three shots that
    // all hit to kill, as fast as it fires; weaker each shot than the
    // pump, heavier, and slow to load again.
    Weapon {
        name: "Squall",
        class: Class::Shotgun,
        blurb: "Fully automatic from a twelve-shell drum: keeps firing while held, but each shot is weaker and it is slow to load.",
        damage: 8,
        interval: 0.2,
        auto: true,
        burst: None,
        pellets: 7,
        magazine: 12,
        reload: 2.6,
        reload_per_round: false,
        cycle: None,
        speed: 125.0,
        gravity: 6.0,
        hip_spread: 0.065,
        aim_spread: 0.05,
        mobility: 0.96,
        aim_rate: 13.0,
        draw: 0.4,
        range: (0.0, 6.0),
        size: [0.05, 0.06, 0.29],
        sight_relief: 0.08,
        kick_up: 0.05,
        kick_side: 0.02,
        headshot: 1.4,
        model: Some(Model {
            path: "models/weapons/squall.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- marksman rifles
    // Semi-automatic, between the rifles and the snipers: a shot to the
    // head and one to the body kill through the armor every life starts
    // with. Steady aimed, loose from the hip.
    Weapon {
        name: "Warden",
        class: Class::Marksman,
        blurb: "Semi-automatic and steady aimed: a head and a body shot kill. Loose from the hip.",
        damage: 45,
        interval: 0.28,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 20,
        reload: 2.0,
        reload_per_round: false,
        cycle: None,
        speed: 320.0,
        gravity: 3.5,
        hip_spread: 0.035,
        aim_spread: 0.0,
        mobility: 0.95,
        aim_rate: 12.0,
        draw: 0.4,
        range: (15.0, 60.0),
        size: [0.035, 0.05, 0.38],
        sight_relief: 0.08,
        kick_up: 0.045,
        kick_side: 0.01,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/dmr.glb",
            sights: &[REFLEX, TWO_X, THREE_X, SCOPE],
        }),
        choke: None,
    },
    // Light and quick to fire: four body shots kill even through all the
    // armor there is, two to the head through what a life starts with.
    // Handles nearly like a rifle; doesn't take the scope.
    Weapon {
        name: "Ranger",
        class: Class::Marksman,
        blurb: "Light and quick-firing: four body shots or two to the head kill, and it handles almost like a rifle.",
        damage: 38,
        interval: 0.2,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 25,
        reload: 1.8,
        reload_per_round: false,
        cycle: None,
        speed: 290.0,
        gravity: 3.8,
        hip_spread: 0.026,
        aim_spread: 0.0,
        mobility: 0.99,
        aim_rate: 14.0,
        draw: 0.35,
        range: (8.0, 45.0),
        size: [0.035, 0.05, 0.36],
        sight_relief: 0.08,
        kick_up: 0.03,
        kick_side: 0.008,
        headshot: 1.8,
        model: Some(Model {
            path: "models/weapons/ranger.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // A heavy marksman's rifle: one shot to the head kills anybody fresh
    // from a spawn, but ten rounds, a slow trigger, a hard kick, and slow
    // to aim and to carry.
    Weapon {
        name: "Arbiter",
        class: Class::Marksman,
        blurb: "Heavy and semi-automatic: one head shot kills a fresh spawn, but it is slow to fire, aim and carry.",
        damage: 58,
        interval: 0.45,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 10,
        reload: 2.4,
        reload_per_round: false,
        cycle: None,
        speed: 380.0,
        gravity: 3.0,
        hip_spread: 0.045,
        aim_spread: 0.0,
        mobility: 0.92,
        aim_rate: 10.0,
        draw: 0.42,
        range: (25.0, FAR),
        size: [0.04, 0.05, 0.4],
        sight_relief: 0.08,
        kick_up: 0.07,
        kick_side: 0.012,
        headshot: 2.2,
        model: Some(Model {
            path: "models/weapons/arbiter.glb",
            sights: &[REFLEX, TWO_X, THREE_X, SCOPE],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- sniper rifles
    // A bolt action: a head shot kills through all the armor there is, two
    // body shots kill.
    Weapon {
        name: "Longbow",
        class: Class::Sniper,
        blurb: "A bolt-action: a head shot kills through any armor, and two to the body do.",
        damage: 90,
        interval: 1.2,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 5,
        reload: 2.4,
        reload_per_round: false,
        cycle: Some(Cycle::Bolt),
        speed: 400.0,
        gravity: 3.0,
        hip_spread: 0.05,
        aim_spread: 0.0,
        mobility: 0.9,
        aim_rate: 11.0,
        draw: 0.45,
        range: (25.0, FAR),
        size: [0.035, 0.05, 0.44],
        sight_relief: 0.08,
        kick_up: 0.1,
        kick_side: 0.012,
        headshot: 2.5,
        model: Some(Model {
            path: "models/weapons/sniper.glb",
            sights: &[REFLEX, TWO_X, THREE_X, SCOPE],
        }),
        choke: None,
    },
    // A light bolt action to move with: quick to work, to aim and to carry,
    // two body shots still kill, but a head shot only kills through the
    // armor a life starts with, and the bullet drops more.
    Weapon {
        name: "Mantis",
        class: Class::Sniper,
        blurb: "A light bolt-action: quick to work, aim and carry. Two body shots kill; a head shot can't beat extra armor.",
        damage: 75,
        interval: 0.85,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 6,
        reload: 2.0,
        reload_per_round: false,
        cycle: Some(Cycle::Bolt),
        speed: 350.0,
        gravity: 3.6,
        hip_spread: 0.035,
        aim_spread: 0.0,
        mobility: 0.98,
        aim_rate: 16.0,
        draw: 0.35,
        range: (15.0, FAR),
        size: [0.035, 0.05, 0.4],
        sight_relief: 0.08,
        kick_up: 0.08,
        kick_side: 0.012,
        headshot: 1.9,
        model: Some(Model {
            path: "models/weapons/mantis.glb",
            sights: &[REFLEX, TWO_X, THREE_X, SCOPE],
        }),
        choke: None,
    },
    // An anti-materiel rifle: one body shot kills anybody fresh from a
    // spawn (not through picked-up armor), and the bullet is the fastest
    // and flattest there is. Paid for in time: over two seconds a shot, four
    // rounds and four seconds to load, the slowest of all to carry, draw
    // and aim, and it kicks like nothing else.
    Weapon {
        name: "Goliath",
        class: Class::Sniper,
        blurb: "Anti-materiel: a body shot kills a fresh spawn and the bullet barely drops, but it is slow at everything.",
        damage: 130,
        interval: 2.2,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 4,
        reload: 4.0,
        reload_per_round: false,
        cycle: Some(Cycle::Bolt),
        speed: 520.0,
        gravity: 2.0,
        hip_spread: 0.07,
        aim_spread: 0.0,
        mobility: 0.78,
        aim_rate: 6.0,
        draw: 0.75,
        range: (35.0, FAR),
        size: [0.06, 0.075, 0.52],
        sight_relief: 0.08,
        kick_up: 0.16,
        kick_side: 0.02,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/goliath.glb",
            sights: &[REFLEX, TWO_X, THREE_X, SCOPE],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- LMGs
    // Belt-fed: a hundred rounds a box, slower firing than the Kestrel but
    // harder hitting (five body shots kill, where the Kestrel takes seven).
    // Heavy to run with, loose from the hip, kicks harder and slow to load.
    Weapon {
        name: "Anvil",
        class: Class::Lmg,
        blurb: "Belt-fed: a hundred rounds that hit harder than a rifle's. Heavy to run with and slow to load.",
        damage: 25,
        interval: 0.14,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 100,
        reload: 3.8,
        reload_per_round: false,
        cycle: None,
        speed: 220.0,
        gravity: 4.0,
        hip_spread: 0.035,
        aim_spread: 0.006,
        mobility: 0.86,
        aim_rate: 10.0,
        draw: 0.5,
        range: (8.0, 45.0),
        size: [0.045, 0.06, 0.39],
        sight_relief: 0.08,
        kick_up: 0.02,
        kick_side: 0.01,
        headshot: 1.8,
        model: Some(Model {
            path: "models/weapons/lmg.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // A light machine gun with a drum: the rifle's bullet, fast, from 75
    // rounds. Lighter than the Anvil and quicker to load, looser aimed.
    Weapon {
        name: "Torrent",
        class: Class::Lmg,
        blurb: "A light machine gun with a 75-round drum: fast-firing and lighter than the Anvil, looser at range.",
        damage: 18,
        interval: 0.085,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 75,
        reload: 3.0,
        reload_per_round: false,
        cycle: None,
        speed: 200.0,
        gravity: 4.5,
        hip_spread: 0.03,
        aim_spread: 0.009,
        mobility: 0.92,
        aim_rate: 12.0,
        draw: 0.42,
        range: (3.0, 30.0),
        size: [0.045, 0.06, 0.37],
        sight_relief: 0.08,
        kick_up: 0.016,
        kick_side: 0.011,
        headshot: 1.6,
        model: Some(Model {
            path: "models/weapons/torrent.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // A heavy machine gun: a big, fast bullet slowly, four body shots to
    // kill, tight aimed out to long range. The slowest thing there is to
    // move with or bring up to aim, and the longest to load.
    Weapon {
        name: "Mammoth",
        class: Class::Lmg,
        blurb: "A heavy machine gun: four body shots kill, accurate far out, but the slowest to move with or aim.",
        damage: 34,
        interval: 0.2,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 60,
        reload: 4.4,
        reload_per_round: false,
        cycle: None,
        speed: 300.0,
        gravity: 3.0,
        hip_spread: 0.045,
        aim_spread: 0.003,
        mobility: 0.8,
        aim_rate: 8.0,
        draw: 0.55,
        range: (15.0, FAR),
        size: [0.05, 0.065, 0.44],
        sight_relief: 0.08,
        kick_up: 0.024,
        kick_side: 0.008,
        headshot: 1.7,
        model: Some(Model {
            path: "models/weapons/mammoth.glb",
            sights: &[REFLEX, TWO_X, THREE_X],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- pistols
    // A hand cannon: a body shot takes more than half a life, but each shot
    // is slow, kicks hard and the magazine holds seven.
    Weapon {
        name: "Maul",
        class: Class::Pistol,
        blurb: "A hand cannon: a body shot takes more than half a life, but it is slow, kicks hard and holds seven.",
        damage: 55,
        interval: 0.4,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 7,
        reload: 1.7,
        reload_per_round: false,
        cycle: None,
        speed: 260.0,
        gravity: 4.0,
        hip_spread: 0.02,
        aim_spread: 0.0,
        mobility: 0.97,
        aim_rate: 15.0,
        draw: 0.3,
        range: (0.0, 20.0),
        size: [0.035, 0.05, 0.19],
        sight_relief: 0.18,
        kick_up: 0.07,
        kick_side: 0.012,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/pistol.glb",
            // The 3x is too big for its slide.
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // A light service pistol: fifteen rounds as fast as you click, hardly
    // any kick, the quickest thing to draw and aim, and light to run with.
    Weapon {
        name: "Jackal",
        class: Class::Pistol,
        blurb: "A light service pistol: fifteen rounds as fast as you click, the quickest to draw and aim.",
        damage: 22,
        interval: 0.12,
        auto: false,
        burst: None,
        pellets: 1,
        magazine: 15,
        reload: 1.2,
        reload_per_round: false,
        cycle: None,
        speed: 230.0,
        gravity: 4.5,
        hip_spread: 0.016,
        aim_spread: 0.0,
        mobility: 1.03,
        aim_rate: 18.0,
        draw: 0.22,
        range: (0.0, 25.0),
        size: [0.03, 0.045, 0.16],
        sight_relief: 0.18,
        kick_up: 0.025,
        kick_side: 0.008,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/jackal.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // A machine pistol: full auto from a pistol's frame, enough in its 22
    // rounds for one fight up close if they hit. Climbs and wanders.
    Weapon {
        name: "Ferret",
        class: Class::Pistol,
        blurb: "A machine pistol: full auto in a pistol's frame. Twenty-two rounds win one fight up close, if they hit.",
        damage: 12,
        interval: 0.058,
        auto: true,
        burst: None,
        pellets: 1,
        magazine: 22,
        reload: 1.4,
        reload_per_round: false,
        cycle: None,
        speed: 150.0,
        gravity: 5.0,
        hip_spread: 0.03,
        aim_spread: 0.016,
        mobility: 1.04,
        aim_rate: 17.0,
        draw: 0.24,
        range: (0.0, 8.0),
        size: [0.035, 0.05, 0.18],
        sight_relief: 0.18,
        kick_up: 0.02,
        kick_side: 0.014,
        headshot: 1.5,
        model: Some(Model {
            path: "models/weapons/ferret.glb",
            sights: &[REFLEX, TWO_X],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- thrown
    // Thrown one after another, never reloaded and never running out, but
    // slowly. A head hit kills through all the armor there is, two to the
    // body do. Each flies slowly and drops (it is drawn as a knife turning
    // over), so a far throw is a lob; it goes where it is aimed, and aiming
    // costs nothing but a moment.
    Weapon {
        name: "Throwing knife",
        class: Class::Thrown,
        blurb: "Endless, never reloaded, but slow: a head hit kills through any armor, two to the body do. Slow to fly, and it drops.",
        damage: 99,
        interval: 1.0,
        auto: false,
        burst: None,
        pellets: 1,
        // The one in hand: firing never takes it away (see `endless`).
        magazine: 1,
        reload: 0.0,
        reload_per_round: false,
        cycle: None,
        speed: 48.0,
        gravity: 7.0,
        hip_spread: 0.012,
        aim_spread: 0.0,
        mobility: 1.1,
        aim_rate: 16.0,
        draw: 0.3,
        range: (0.0, 25.0),
        size: [0.0078, 0.029, 0.25],
        sight_relief: 0.08,
        kick_up: 0.0,
        kick_side: 0.0,
        headshot: 2.0,
        model: Some(Model {
            path: "models/weapons/throwing_knife.glb",
            sights: &[],
        }),
        choke: None,
    },
    // ---------------------------------------------------------------- the knife
    Weapon {
        name: "Knife",
        class: Class::Melee,
        blurb: "Kills in one stab, and you run fastest with it in hand.",
        damage: 150,
        interval: 0.2,
        auto: true,
        burst: None,
        pellets: 0,
        magazine: 0,
        reload: 0.0,
        reload_per_round: false,
        cycle: None,
        speed: 0.0,
        gravity: 0.0,
        hip_spread: 0.0,
        aim_spread: 0.0,
        mobility: 1.32,
        aim_rate: 14.0,
        draw: 0.35,
        range: (0.0, KNIFE_RANGE),
        // Blade and handle together.
        size: [0.012, 0.04, 0.3],
        sight_relief: 0.08,
        kick_up: 0.0,
        kick_side: 0.0,
        headshot: 1.0,
        model: Some(Model {
            path: "models/weapons/Knife.glb",
            sights: &[],
        }),
        choke: None,
    },
];

/// Unknown ids are treated as the Kestrel.
pub fn weapon(id: WeaponId) -> &'static Weapon {
    WEAPONS.get(id as usize).unwrap_or(&WEAPONS[KESTREL as usize])
}

/// What it takes to get through somebody fresh from a spawn: their health
/// and the armor every life starts with.
pub const FRESH: i32 = crate::protocol::MAX_HEALTH + crate::protocol::START_ARMOR;

impl Weapon {
    /// Never runs out, so never reloads: firing leaves what is in it.
    pub fn endless(&self) -> bool {
        self.class == Class::Thrown
    }

    /// Damage of a whole shot, every pellet hitting the body.
    pub fn per_shot(&self) -> i32 {
        self.damage * self.pellets.max(1) as i32
    }

    /// Shots that all hit the body (or all the head) to kill somebody fresh from a spawn.
    pub fn shots_to_kill(&self, head: bool) -> u32 {
        let per_shot = if head {
            (self.damage as f32 * self.headshot).round() as i32 * self.pellets.max(1) as i32
        } else {
            self.per_shot()
        };
        ((FRESH + per_shot - 1) / per_shot.max(1)) as u32
    }

    /// Seconds from the shot before `shot` (counting from 0) to it: a burst's
    /// rest after its last round.
    fn gap_before(&self, shot: u32) -> f32 {
        match &self.burst {
            Some(burst) if shot % burst.rounds == 0 => burst.rest,
            _ => self.interval,
        }
    }

    /// Seconds from the first shot to the one that kills somebody fresh from a
    /// spawn, every shot hitting the body, the trigger worked as fast as it goes.
    pub fn time_to_kill(&self) -> f32 {
        (1..self.shots_to_kill(false)).map(|shot| self.gap_before(shot)).sum()
    }

    /// Rounds a minute, held or clicked as fast as it goes (bursts' rests counted).
    pub fn rounds_per_minute(&self) -> f32 {
        let rounds = self.burst.as_ref().map_or(1, |burst| burst.rounds);
        let cycle: f32 = (1..=rounds).map(|shot| self.gap_before(shot)).sum();
        60.0 * rounds as f32 / cycle
    }

    /// Seconds to come nine tenths of the way up to the eye (see `aim_rate`).
    pub fn aim_time(&self) -> f32 {
        std::f32::consts::LN_10 / self.aim_rate
    }
}

/// Damage one bullet (or stab) of this weapon deals.
pub fn hit_damage(id: WeaponId, headshot: bool) -> i32 {
    let stats = weapon(id);
    if headshot {
        (stats.damage as f32 * stats.headshot).round() as i32
    } else {
        stats.damage
    }
}

/// The gun after `current` in the list, skipping the one in the other slot.
pub fn next_gun(current: WeaponId, other_slot: WeaponId) -> WeaponId {
    step_gun(current, other_slot, 1)
}

/// The gun `step` places after `current` in the list (before it, for a
/// negative step), going round, and skipping the one in the other slot.
pub fn step_gun(current: WeaponId, other_slot: WeaponId, step: i32) -> WeaponId {
    let count = GUN_COUNT as i32;
    let mut gun = current as i32;
    for _ in 0..step.unsigned_abs() {
        gun = (gun + step.signum()).rem_euclid(count);
        if gun == other_slot as i32 {
            gun = (gun + step.signum()).rem_euclid(count);
        }
    }
    gun as WeaponId
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn next_sight_goes_round_every_sight_a_gun_takes() {
        for gun in 0..=KNIFE {
            let mut seen = vec![IRON_SIGHTS];
            let mut on = next_sight(gun, IRON_SIGHTS);
            while on != IRON_SIGHTS {
                assert!(sights_for(gun).contains(&on), "{} got a sight it can't take", weapon(gun).name);
                seen.push(on);
                on = next_sight(gun, on);
            }
            let mut takes = vec![IRON_SIGHTS];
            takes.extend_from_slice(sights_for(gun));
            assert_eq!(seen, takes, "{}", weapon(gun).name);
        }
        assert_eq!(next_sight(KNIFE, IRON_SIGHTS), IRON_SIGHTS);
    }

    #[test]
    fn the_table_is_consistent() {
        assert_eq!(WEAPONS[KNIFE as usize].name, "Knife");
        assert_eq!(WEAPONS[KNIFE as usize].class, Class::Melee);
        assert_eq!(KNIFE, GUN_COUNT);
        for gun in &WEAPONS[..GUN_COUNT as usize] {
            assert!(gun.pellets >= 1 && gun.magazine >= 1 && gun.speed > 30.0, "{}", gun.name);
            assert!(gun.aim_spread <= gun.hip_spread, "{}", gun.name);
            assert!(gun.class != Class::Melee, "{}", gun.name);
            assert!(gun.aim_rate > 0.0 && gun.draw > 0.0 && gun.range.0 < gun.range.1, "{}", gun.name);
            if let Some(choke) = &gun.choke {
                assert!(choke.spread < gun.aim_spread && choke.time > 0.0, "{}", gun.name);
            }
            if let Some(burst) = &gun.burst {
                assert!(burst.rounds >= 2 && burst.rest > gun.interval && !gun.auto, "{}", gun.name);
                assert_eq!(gun.magazine % burst.rounds, 0, "{}: bursts that don't fit the magazine", gun.name);
            }
        }
        // Names are what settings are saved by.
        for (a, first) in WEAPONS.iter().enumerate() {
            for second in &WEAPONS[a + 1..] {
                assert!(!first.name.eq_ignore_ascii_case(second.name), "{} twice", first.name);
            }
        }
    }

    #[test]
    fn each_class_has_three_guns_next_to_each_other_in_order() {
        let mut next = 0;
        for class in Class::GUNS {
            let guns: Vec<WeaponId> = class.guns().collect();
            let count = if class == Class::Thrown { 1 } else { 3 };
            assert_eq!(guns, (next..next + count).collect::<Vec<_>>(), "{class:?}");
            assert_eq!(class.first(), next);
            next += count;
        }
        assert_eq!(next, GUN_COUNT);
    }

    #[test]
    fn the_guns_kill_in_the_hits_they_are_meant_to() {
        let hits = [
            (KESTREL, 7),
            (HARRIER, 6),
            (TALON, 4),
            (WASP, 10),
            (HORNET, 13),
            (BADGER, 7),
            (THRESHER, 2),
            (MAULER, 1),
            (SQUALL, 3),
            (WARDEN, 3),
            (RANGER, 4),
            (ARBITER, 3),
            (LONGBOW, 2),
            (MANTIS, 2),
            (GOLIATH, 1),
            (ANVIL, 5),
            (TORRENT, 7),
            (MAMMOTH, 4),
            (MAUL, 3),
            (JACKAL, 6),
            (FERRET, 11),
            (THROWING_KNIFE, 2),
        ];
        for (gun, shots) in hits {
            assert_eq!(weapon(gun).shots_to_kill(false), shots, "{}", weapon(gun).name);
        }
        // What the head shots are for.
        assert!(hit_damage(ARBITER, true) >= 125, "a head shot kills a fresh spawn");
        assert!(hit_damage(LONGBOW, true) >= 150, "through all the armor there is");
        assert!((125..150).contains(&hit_damage(MANTIS, true)), "not through picked-up armor");
        assert!(hit_damage(WARDEN, true) + hit_damage(WARDEN, false) >= 125);
        assert!(2 * hit_damage(RANGER, true) >= 125);
        assert!(hit_damage(GOLIATH, false) < 150, "picked-up armor saves you from a body shot");
        assert_eq!(hit_damage(THROWING_KNIFE, true), 198, "through all the armor there is");
    }

    #[test]
    fn the_numbers_the_loadout_shows() {
        let kestrel = weapon(KESTREL);
        assert!((kestrel.time_to_kill() - 0.66).abs() < 1e-4);
        assert!((kestrel.rounds_per_minute() - 545.45).abs() < 0.1);
        // Two bursts: three rounds, the rest, three more.
        let harrier = weapon(HARRIER);
        assert!((harrier.time_to_kill() - (4.0 * 0.065 + 0.28)).abs() < 1e-4);
        assert!((harrier.rounds_per_minute() - 60.0 * 3.0 / (2.0 * 0.065 + 0.28)).abs() < 0.1);
        assert_eq!(weapon(MAULER).time_to_kill(), 0.0);
        assert_eq!(weapon(LONGBOW).shots_to_kill(true), 1);
        assert!((weapon(KESTREL).aim_time() - 0.1645).abs() < 1e-3);
    }

    #[test]
    fn every_gun_takes_the_2x_sight_and_each_sight_zooms_in() {
        for (id, gun) in WEAPONS.iter().enumerate().take(GUN_COUNT as usize) {
            assert_eq!(sights_for(id as WeaponId).contains(&TWO_X), gun.class != Class::Thrown, "{}", gun.name);
        }
        assert!(sights_for(KNIFE).is_empty());
        for sight in &SIGHTS {
            assert!(sight.zoom > 0.0 && sight.zoom < 1.0, "{}", sight.name);
        }
    }

    #[test]
    fn stepping_back_undoes_stepping_forward() {
        for other in 0..GUN_COUNT {
            for gun in (0..GUN_COUNT).filter(|&gun| gun != other) {
                assert_eq!(step_gun(step_gun(gun, other, 1), other, -1), gun);
                assert_ne!(step_gun(gun, other, -1), other);
            }
        }
    }

    #[test]
    fn cycling_guns_never_duplicates_a_slot() {
        for other in 0..GUN_COUNT {
            let mut gun = (other + 1) % GUN_COUNT;
            for _ in 0..10 {
                gun = next_gun(gun, other);
                assert!(gun != other && gun < GUN_COUNT);
            }
        }
    }
}
