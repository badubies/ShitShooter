# Plan

## Round 13: ziplines

Asked for on 2026-11-30: ziplines that work like Apex Legends' ones. A
cable between two poles; you take hold of it and it carries you along,
either way, as fast up as down, with your gun still in your hands.

- [x] The riding (`src/zipline.rs`, and `ride_zipline` in `player.rs`).
  - A new key, **Use** (E), takes hold of a cable within 3.5 m of the
    eyes, if it is in sight and there is room to hang under it. "E -
    zipline" shows under the crosshair while one is in reach.
  - You go the way you look along it; looking across it, the way you are
    moving, or else the longer way. You set off at 6 m/s or the speed you
    brought, and come to 16 m/s at 30 m/s².
  - You hang with your hands on the cable (the middle of you 1.25 m under
    it), and swing in under it from where you took hold rather than
    jumping there.
  - Jump leaps off: the cable's speed with a jump on top. Crouch, or Use
    again, drops you. 1.5 m short of the far pole you are let go by
    yourself, with your speed. Something in the way takes you off too.
  - Off a cable as off the ground: the air jump is back, and the dash
    works as ever. 0.3 s before a cable can be taken hold of again.
  - Shooting, aiming, reloading and grenades all work on it.
  - Movement is each player's own, so the server only passes it on: a new
    flag (`FLAG_ZIP`) says somebody is riding, for the sounds. The
    protocol id went up (`shitshooter-proto-28`).
- [x] Seen and heard: a glowing yellow cable, dark poles on foot plates;
  a clap as a handle goes on, and a wheel whirring for as long as anybody
  rides (`synth_zip_on`, `synth_zip`), from where they are. Riders make
  no footsteps, for players or for bots' ears.
- [x] In a map file (`ziplines`: where each of the two poles stands, and
  how tall each is; 0 for a cable fixed to a wall), and in Blender: two
  arrow empties, `zipline 1` and `zipline 1 to`, each with a `height`.
  The Zipline button adds a pair; **Check map** refuses one too short
  (under 6 m) or too steep (over 60°). The format number did not change.
- [x] Checked: `zipline::problems`, which every shipped map and the
  conquest example go through in `custom::tests::sound`: nothing in a
  rider's way from end to end, and something to land on past each end.
- [x] To try: the conquest example has two, one from each side flag up
  onto the knoll (`ZIPLINE` in `blender/example_conquest_map.py`). The
  self-test rides the first cable of any map that has one
  (`zipline.png`, `zipline_ride.png`).

Not done:

- No built-in map has one, and neither do Sniper Street, Slogan or
  Cascade: where they go on a map is the user's to say. A built-in map
  gets one with `map.ziplines.push(Zipline { ends, poles })`.
- Bots do not ride them. They walk as before (`nav.rs` knows nothing of
  cables), so a zipline must never be the only way to somewhere a mode
  sends them: the map checks still want a way on foot.
- The poles stop nothing: no player, no bullet. (Bots get stuck on thin
  poles: see the flagpole in round 12.)
- A rider looks as anybody does, a capsule sliding under the cable: no
  arm up to it, and nothing shown on the gun in first person.
- Not on the minimap.

For the user to tune by playing (all at the top of `src/zipline.rs`): the
speed (`SPEED`) and how quickly it comes (`ACCEL`), how far the cable can
be reached from (`REACH`), how far short of a pole you are let go (`END`),
whether leaving at the end should keep all its speed, how much a leap adds,
and the sounds' levels (`Sound::ZipOn`, `Sound::Zip` in `audio.rs`).

## Round 12: one way to make maps

Asked for on 2026-11-30, after Sniper Street had shipped with the picture
the game takes by itself and the user asked what the best way is for an
agent to make a map. Today there are two:

- The built-in maps are Rust code (`valley.rs`, `summit.rs`, ...). They
  have terrain, roads, props, flags and bases, a hill, jump pads and armor,
  but only an agent can change them, by editing numbers, and each one adds
  to the game's code.
- Maps made in Blender are files the game reads (`custom.rs`), built by a
  script (`blender/sniper_street_map.py`) and exported to `assets/maps/`.
  The user can open the `.blend` and move a car, players make theirs the
  same way, and the host sends the file to whoever joins. But a file holds
  only solids, lights, mist, spawns and a course, so only arenas, courses
  and sniper maps can be made like this (`custom::lacks`: "a map file
  cannot have flags", "cannot mark a hill").

Sniper Street went the Blender way because the sniper mode reads its
sniper spawn and finish from map files only (`Map::posts`, `Map::zones`),
and the yard it replaced was one.

Decided: every new map is made the Blender way, a script in `blender/`
that builds the `.blend` and exports the file. The built-in maps stay as
they are; no new one is made in code. First what a file can hold, since
without it a conquest map cannot be made this way; then the tour and the
checks, which are an agent's eyes; then the rest.

- [x] 1. A map file holds everything a built-in map has. For each, the
  exporter reads it from the scene, `custom.rs` builds it, **Check map**
  says what is wrong with it, and `blender/README.md` says how to make it.
  Bump `format` once; older files still read.
  - **Props**, from the library the built-in maps are dressed with
    (`art/map_props.py` builds `art/map_props.blend`, the models'
    `assets/models/map/*.glb` and their collision in `src/props.rs`). The
    game already draws them, collides with them and sees and paths round
    them (`Map::props`); a file only has to list them.
    - In Blender: the add-on's Props list links a model from
      `art/map_props.blend` into the scene as a collection instance, at
      the 3D cursor, so the real model is seen and follows the library
      when a model changes. A script does the same with a helper,
      `prop("car", x, y, turn=90)`.
    - In the file, by name: `{"prop": "house_warm", "at": [...], "turn":
      90, "scale": 1}`. Looked up by name, never by number, so the library
      can be reordered without breaking a map (the built-in maps go by
      number, which is why new models go at the end of the list).
    - A model with collision boxes turns only by quarter turns: its boxes
      stay square to the map (`Prop::boxes`), so a car at 37° would block
      as if it stood square. **Check map** says so and the exporter
      refuses it. One with only solids (roofs, rocks, stairs) turns any
      way. Only about the vertical, and scaled the same every way.
    - Only the library's models: a file cannot bring a model of its own,
      as those who join have only what ships with the game. A map that
      needs a new one adds it to `map_props.py` first, as Summit did the
      watchtower and the tank wreck.
    - Props are for upright things there are many of (buildings, trees,
      crates, fences). Sniper Street's wrecks lie at all angles and stay
      solids; its file is 830 KB, mostly cars written out piece by piece,
      and goes to everyone who joins: where props fit, they shrink it.
  - **Terrain**: the game's ground is a square grid of heights with a
    colour at each corner (`Terrain`), stood on exactly as drawn.
    - In Blender: a mesh named `terrain`, of any shape: a grid sculpted
      by hand, a Displace modifier with noise, the landscape add-on, a
      heightmap. The exporter does not copy it but samples it: a ray
      straight down at every corner of a grid 2 m apart (as Summit's; the
      sidebar can change it), the height where it hits. So the game always
      gets a clean grid, whatever the mesh is. A script makes it from a
      height function, with `terrain.rs`'s noise (`noise`, `fractal`)
      written again in the add-on's helpers, and the user can sculpt it
      after.
    - Colours: the mesh's vertex colours where it has them (Vertex Paint),
      sampled at the same corners; otherwise the game's grass.
    - The ground between corners is a straight slope, so an edge between
      corners comes out a slope. A bank too steep to walk has its top and
      bottom on grid lines, as Summit's terraces are (even metres); Check
      map marks banks that can be walked up. A real cliff is the `cliff`
      prop or a solid.
    - In the file, the heights packed: 16-bit centimetres in one base64
      string. A 300 m map at 2 m is 23,000 heights: 46 KB, some 60 KB in
      base64; written as numbers it would be several times that.
  - **Roads**: a curve named `road`, with a `width` and `paved` (custom
    properties), sampled into points; the game draws the strip over the
    ground as on Valley. The ground under it is as the author made it: the
    game does not level it. The add-on can have a **Flatten under road**
    button.
  - Flags and team bases (`flag A`... with their spawns, `spawn blue`,
    `spawn red`), the hill, jump pads (where they throw you), armor spots.
  - Not this round: water (Valley's creek is a thing of its own).
  - Then `lacks` says what a file still needs for each mode, and a test
    plays a small conquest map from a file that
    `blender/example_conquest_map.py` builds: terrain, a road, props,
    flags and bases.
  - Done as written, but for these:
    - A model is linked as its mesh, not as a collection instance:
      `art/map_props.blend` has one object a model and no collections, and
      making it again would have written all 42 `.glb` files anew. A mesh
      object whose mesh is linked from the library is a prop
      (`prop_name`); it is seen as it is and follows the library the same.
    - Trees, bushes, rocks, the cliff and the two poles turn any way, not
      only models with solids alone: their boxes are thin columns about
      their own axis (`map::turns_any_way`), which the game leaves square
      (`Map::add_prop_turned`). The add-on's list of models, and which turn
      how (`PROPS`), is checked against the game's by a test.
    - Heights are signed 16-bit centimetres (327 m either way); colours,
      which the plan did not say, three bytes a corner, also base64.
    - Added: `play`, a box round the part that is played in. The game
      walls it in and keeps the bots inside; with ground and no `play`,
      the walls stand at the ground's edge. Without it a map with ground
      has no edge at all, as the ground goes on at its last height.
    - On a map with ground, spawns, flags, pads, armor and the hill are
      put on what is under them (`SETTLE`), so an empty need not sit on
      the ground to the centimetre.
    - A file with none of the new things is still written as format 1, so
      a game from before reads it: Sniper Street's file did not change.
    - A dirt road is coloured into the ground by the game (`color_roads`),
      gravel under a paved one.
- [x] 2. The script is the map, and a hand edit survives it. Today running
  a map's script again puts everything back where the script has it,
  wiping whatever the user moved in the `.blend`. Read back what was
  moved (by object name, against where the script put it) so it can go
  into the script's numbers: e.g. `blender/placements.py <map>.blend`
  printing each thing that moved and where to. Until then, ask the user
  before running a script over a `.blend` they may have touched.
  - A script calls `shitshooter_maps.remember_placements()` before it
    saves, which notes on every object where it stands; `blender
    --background <map>.blend --python blender/placements.py` then lists
    what was moved, turned, scaled, added or deleted since. Sniper
    Street's script and the conquest example's do. Before Sniper Street's
    was run again to note them, its `.blend` was compared with a fresh
    build of the script: nothing had been moved.
  - It does not write the script's numbers for you, and does not see a
    mesh edited in place. Run it before running any map's script again.
- [x] 3. `--map-tour <dir> --map <name>`: the same views of any map, with
  no code written for it. The whole map from above, each spawn and base,
  over each flag, the hill and the finish, and along the way between
  them, with the frame rate at each stop. Built on the picture camera in
  `map_pictures.rs` (`Shot`: draws off screen and waits until the picture
  settles), so it needs no match and never takes the focus. It takes over
  from the self-test's views made for one map (the sniper's street stops,
  conquest's flight over a map) where those only look.
  - `take_tour` in `map_pictures.rs`. Pictures are 1280 x 720 JPEGs,
    numbered, with `tour.txt` listing each with its frame rate and where
    the camera stood (Blender's coordinates, to copy into
    `--map-picture`). The main camera draws nothing meanwhile, so the rate
    is the tour's view's. A stop much slower than the map's others (under
    0.6 of the middle one) is marked `SLOW`; where bots have no way to a
    place it says `NO WAY ON FOOT`.
    21 pictures of the conquest example in 26 s.
  - Gone from the self-test: the sniper's eight street stops and two
    overviews, and conquest's flight (`overview.png`, `over_*.png`,
    `from_base.png`). It keeps what it does rather than looks at: the
    platform, the scope, a spot lamp, taking a flag, the deploy screen.
- [x] 4. Checks every shipped map passes, in
  `custom::tests::the_shipped_maps_can_be_played`: no spawn in a solid or
  in the air; bots (`nav.rs`) get from every spawn to every flag, the hill
  and the finish; nowhere to fall off but on a course; within a budget of
  solids, and of frame rate at the tour's stops. Each mode adds its own,
  as the sniper's (nobody comes in where the sniper sees) and Summit's
  (nobody sees into a base from the high ground) do now.
  - `custom::tests::sound`, which every map in `assets/maps` and the
    conquest example go through. Falling off is looked for by going
    everywhere somebody can get to from a spawn by walking, dropping and
    jumping (3 m: a jump and the one in the air), half a metre at a time.
    The budget is 5,000 solids, its own and its models' boxes (Sniper
    Street has some 2,300). `what_is_wrong_with_a_map_is_found` checks
    the checks.
  - Not in the tests: the frame rate, which needs the game drawing. The
    tour says it at each stop, but holds no map to a budget of it (see
    "Worth knowing").
- [x] 5. Bots play it: the self-test, on any map with a mode that has
  bots, says where they got stuck and which parts of the map nobody went
  to (a coarse grid of where they have been).
  - Not in the self-test, whose match is eleven seconds, but by itself:
    `--bots-play <seconds> --map <name> --mode <mode>`
    (`server/botrun.rs`) plays that long between eight bots with no
    window, some 300 times faster than the clock, then says where bots
    gave up on their way (`Bot::gave_up`) and prints the map from above in
    6 m squares: walked through, passed, never reached, nowhere to walk.

How an agent makes a map:

1. A brief for the user before anything is built: the layout as a sketch,
   how players move through it and where they see each other from, what
   the mode needs, how big and for how many. Build once they agree. Summit
   came from a friend's sketch, and was better for it.
2. The script, as `sniper_street_map.py` is made: one object a thing, each
   part drawing from dice of its own (`own_dice`), and what is to be tuned
   by playing in numbers near the top.
3. `cargo test` (with the map in `assets/maps`), then the tour and
   `--bots-play`. Look at every picture, fix, and again.
4. Its picture with `--map-picture`, the command at the top of the script
   (see "Before you start").
5. To the user to play, with a list of what to tune by playing, as each
   round here ends.

Worth knowing:

- `--map-tour`, `--map-picture` and the self-test find the game's models
  and textures only through `cargo run`. Started as `target/debug/shitshooter`
  the map comes up bare, with "Path not found" in what it prints.
- The example's script would not put a spawn where something stands
  (`clear`): its first build had a rock, a container and a bunker in
  three of them, which the game's tests said. A map's script should check
  the same before the game does.
- The tour's frame rate is its own camera's (1280 x 720, four samples a
  pixel, in a debug build), not a player's, and moves with what else the
  machine is doing (63 to 104 for the same views of the example on two
  runs here). Sniper Street, which plays well, draws at 23 to 30 down the
  street by it and 43 to 56 from the air: a first try at a fixed budget
  (45) marked nearly all of it slow. So a stop is marked against the
  map's other stops, and a new map is held against Sniper Street's
  numbers from the same machine. A budget in frames a player gets is
  still to do: it wants the game's own camera at each stop.
- Bots get stuck on the flagpole of a flag they walk straight at (once in
  five minutes on the example): theirs to fix in `bots.rs`, not the map's.
- For the user to tune by playing, on the conquest example: how far the
  flags reach (`REACH`), how high the knoll is, whether the bastions hide
  the bases well enough, and where the pads throw you.
- `--map-picture` and `--from`/`--at` take Blender's coordinates; the game's
  are (x, z, -y) of them. The self-test prints the game's.
- A second checkout built with the same `target` folder (`CARGO_TARGET_DIR`)
  leaves its own binary in `target/debug`, and `cargo run` here may not
  build over it: three self-tests in round 11's follow-up ran the old code
  without a word. `touch src/main.rs` before building again.

## Round 11: Summit, a second big map

A conquest map the size of Valley (300 m across, 8 against 8), after a
friend's sketch for a 16 against 16 map twice as wide. What was kept of the
sketch: a terraced hill in the middle with the fifth flag on top, a farm,
a depot, a village and a quarry in the corners, walled bases north and
south, a sniper ridge west and east, launch pads, trenches, wrecks and
lookouts. What was not: 32 players, spawn protection (asked not to), a
ticket rule of its own (conquest is played as on every map), and its
single gate into each base.

- [x] `src/summit.rs`: the whole map, laid out in code like Valley, whose
  road, levelling and scatter helpers it shares (`pub(crate)` in
  `valley.rs`). Map 6, after Gauntlet, so no other map's number moved;
  played in every fighting mode. Protocol bumped to 27.
- [x] Four new models in `art/map_props.py` (at the end of its list, so the
  others keep their numbers): `watchtower` (stairs up to a roofed deck),
  `tank_wreck`, `bastion` (the bases' walls, stood two high) and `gate`.
- [x] Its tests hold it to the brief: nobody on the hill or a ridge sees a
  player where they come in at a base; every launch pad lands where it is
  meant to, from a standstill and run onto; bots get from both bases and
  every flag onto every flag; banks are too steep to walk and ramps are
  not; nothing placed by hand stands in anything else; the ground between
  the bases is the same for both teams.

Worth knowing:

- The ground is the same turned half a turn about the middle (the noise,
  the knolls, the hill, the ridges, the trenches, the bases); only the four
  corner sites differ. Everything cut into it has its edges on even metres,
  where the 2 m grid's corners are: a terrace, the pit or a ridge is a jump
  in height from one corner to the next, so its bank is always too steep
  to walk, and a ramp (`Slope`) is the only way up on foot.
- With no spawn protection the bases have to be out of sight: the front and
  side walls are two bastions high, and a screen as tall stands right
  behind the gate (`SCREEN`). Move either and
  `nobody_sees_into_a_base_from_the_high_ground` says what now sees in.
  Each base has three ways out: the gate and a gap at each back corner.
- Launch pads are given as where they lie and where they land (`LAUNCHES`);
  `throw` works out the velocity. A pad up to a roof has to peak well over
  it (4 m), or somebody running onto it meets the wall on the way up.
- `SUMMIT_PREVIEW=out.ppm cargo test --no-default-features
  summit::tests::preview -- --ignored` draws it from above, 3 pixels to the
  metre: cover by height, banks, spawns, flags, armor, trees, and where
  each pad throws you.
- (Round 12: these views went to `--map-tour`, and out of the selftest.)
  The selftest in conquest on an outdoor map now flies over it first:
  `overview.png` (from where the menu's camera circles: Summit's picture in
  the lobby is this one, scaled to 640 x 360), `over_a.png` to
  `over_e.png` above each flag, `over_base_0.png` and `over_base_1.png`,
  and `from_base.png` from the ground. `--map summit --mode conquest`.
- The selftest's clicks on the lobby's mode and map chips do not land (they
  did not before this round either: it played team deathmatch on Arena
  whatever was asked). It now says so and asks the server directly, so the
  match is the one asked for. Why the clicks miss is still to find.
- Not done, from the sketch: an APC wreck, razor wire, team banners, a
  footbridge off each ridge, sounds for flags changing hands.

## Round 10: weapon classes, three guns of each

Asked for on 2026-11-28: weapon categories, each current gun given a proper
name, and variations on each with names, stats and models of their own,
each with strengths and weaknesses.

- [x] `weapons::Class`: assault rifle, SMG, shotgun, marksman rifle, sniper
  rifle, LMG, pistol (and melee, the knife). Three guns of each, next to
  each other in `WEAPONS` in that order; the first of each is the gun the
  class started with, renamed, its stats as they were:

  | Class | First | Variations |
  | --- | --- | --- |
  | Assault rifle | Kestrel (the rifle) | Harrier: tan bullpup, 3-round bursts, two kill, reaches far. Talon: walnut battle rifle, 32 a hit, four kill, climbs, 20 rounds |
  | SMG | Wasp (the SMG) | Hornet: 1200 rpm hose, best from the hip and on its feet, 45 rounds through the grip. Badger: heavy, 18 a hit, reaches further, 25 rounds |
  | Shotgun | Thresher (the shotgun) | Mauler: double barrel, one shot kills at arm's length, breaks open to load. Squall: automatic from a 12-shell drum, weaker shots |
  | Marksman | Warden (the DMR) | Ranger: light, 38 a hit, quick to fire and handle, no scope. Arbiter: heavy, a head shot kills a fresh spawn, 10 rounds, suppressed |
  | Sniper | Longbow (the sniper) | Mantis: light sporter, quick to work, aim and carry, head shot can't beat extra armor. Goliath: anti-materiel, a body shot kills a fresh spawn; 2.2 s a shot, 4 s to load, the slowest to carry, draw and aim. Built big (0.52 m in hand, a deep slab receiver, a fat shroud, a huge brake); behind the receiver its stock stays under the bolt's path |
  | LMG | Anvil (the LMG) | Torrent: light, 75-round twin drum, fast and loose. Mammoth: heavy, four body shots kill, accurate far out, the slowest to move with |
  | Pistol | Maul (the pistol) | Jackal: light service pistol, 15 rounds, quickest to draw and aim. Ferret: machine pistol, full auto, 22 rounds |

  `weapons::tests` holds each gun to the hits it is meant to kill in.
- [x] New in a `Weapon`: `class`, `blurb` (a line on what it is good and bad
  at), `burst` (rounds a pull, and the rest after), `aim_rate` (how fast it
  comes up to the eye, was 14 for all), `draw` (was `DRAW_TIME`, 0.35 for
  all), and `range` (where it does best: the bots' gun bands, and the
  loadout's range).
- [x] The loadout: a tab per class over the cards of its three guns (the tab
  picked stays while the slot holds the gun it was picked with), and under
  the preview the gun's class, its line, and nine bars (damage, kills in,
  fire rate, range, accuracy, control, handling, mobility, magazine), each
  where the gun falls among all of them, with a tick where the gun in the
  slot is. Done moved up beside Back to leave the panels room at 720p.
- [x] Sounds by class (`audio::class_report`, `class_handling`), made deeper
  and longer for a harder-hitting gun than its class's first (`heft`).
- [x] Settings name guns: a file from before keeps its loadout and sights
  under the old names (`settings::OLD_NAMES`). Protocol 26.
- [x] Models: `art/gunkit.py` holds what the variations' scripts share (the
  first of each class keeps its own script). Each variation is built on its
  class's heights (rail, bore, sight line) and irons, so it aims as its
  class does: `harrier.py`, `talon.py`, `hornet.py`, `badger.py`,
  `mauler.py`, `squall.py`, `ranger.py`, `arbiter.py`, `mantis.py`,
  `goliath.py`, `torrent.py`, `mammoth.py`, `jackal.py`, `ferret.py`.
  The Mauler's barrels are a `Break` node (`gun_model::PartKind::Break`):
  they swing down about the hinge while it is loaded, sights and all; a
  gun loaded a shell at a time works its pump after loading it empty only
  if it has one.

To tune by playing: everything in the `WEAPONS` table. The knife has no
variations; a melee slot to pick from would be the next step if wanted.

## Round 9: a night street for the sniper mode

Asked for on 2026-11-27: a better map for the sniper mode, a street at
night with buildings either side, long after the end of the world, with
destroyed cars, debris and whatever else for cover.

- [x] A map file can say how it is lit (`light`: the sun's brightness,
  colour and direction, the ambient light, the fog), where its lamps and
  fires are (`lamps`, drawn as point lights without shadows; fires waver)
  and which solids glow (`glow`). `Look::sun_color`, `Map::lamps`,
  `Map::glows`. The exporter (1.5.0, now 1.6.0) reads a Sun light, point lights
  (named `fire...` to waver), materials' emission, and the ambient light
  and fog from its sidebar. A file that says none of it is lit as before.
- [x] A map's ramps are drawn as one mesh a colour, in 48 m pieces
  (`textures::ramps_mesh`): a map made in Blender can have thousands.
- [x] `blender/sniper_street_map.py` builds Sniper Street
  (`blender/sniper_street.blend`, `assets/maps/Sniper Street.json`, about
  2100 solids): 180 m from a roadblock to an overpass 12 m up, the finish
  under it. Sniper Yard is gone from `assets/maps`; the grey-box yard is
  still `blender/example sniper.json`.
- [x] `custom::tests::the_shipped_maps_can_be_played` holds every shipped
  sniper map to what the mode needs: runners come in on the ground and out
  of sight of everywhere the sniper can walk to, and there is a way on
  foot from each of them to the finish. It found two spawns sunk in the
  pavement and a line of sight through a gap in the roadblock.
- [x] `--selftest <dir> --host --mode sniper --map "Sniper Street"` takes
  the sniper's views (`sniper_post`, `sniper_down`, `sniper_scope`), the
  street from eight places down it and the whole of it from above.

- [x] Mist and steam (asked for the same day: a light layer of fog, and
  grates that thicker fog comes out of). `src/fog.rs`: Bevy's volumetric
  fog, in boxes (`FogVolume`) with 3D textures made in code that say how
  thick it is where, and drift. A map's `mist` is boxes of it, thick at
  the ground and gone at their top; its `steam` is vents, each a plume of
  four boxes one over the other. In Blender: a Cube empty named `mist`
  (with a `density`), an empty named `steam`. Only to look at: it stops no
  bullet, and is thin enough to see a runner through.
  - The user does not want it to look like the smoke grenade (spheres:
    "too cartoonish", and they "hide players too much").
  - Fog only shows where a light with shadows shines on it. The moon does.
    Making all 13 lamps cast shadows took the frame rate from 430 to 75
    (six shadow maps a point light), so a map's lamps can now be spot
    lamps (`Lamp::cone`, Blender's Spot lights): those cast shadows and
    light the fog, one shadow map each. The street lamps and the traffic
    light are; the fires are not. With that it is 220 to 300.
  - Settings has "Fog" (on by default); it also goes with the shadows off,
    and beyond the reach of the shadows (70 m on Low) it is not lit.
  - The self-test prints the frame rate at each stop down the street, and
    takes `sniper_lamp.png`, a spot lamp from a little way off.
  - To tune: `MIST`, `MIST_GLOW`, `STEAM_GLOW`, `PLUME`, `WIND` in
    `fog.rs`; where the mist lies and the grates are, `weather()` in the
    map's script.

- [x] Nowhere off the street to run on unseen (asked for on 2026-11-29).
  Both ruins could be walked through behind the building next to them (17 m
  on the left, 27 m on the right), and so could the cross street's arms.
  The ruins' ground floor fronts now stand, windows shut, and a row of
  blast walls closes each arm at the corner, with an invisible wall on up
  from all four. The alleys are as they were: 5 m deep, nowhere to go.
  - What was added draws from dice of its own (`own_dice`, and `own` in
    `ruin`), so the rubble, the litter and everything else the script
    rolls for came out as before. Do the same when adding to the map.

To tune by playing: the moon (`moon.data.energy`), `shitshooter_ambient`
and the fog at the bottom of the script, each lamp's and fire's watts where
it is made, and what stands where in `far_stretch` to `near_stretch`. How
high cover has to be at each distance is `high_enough`.

## Round 8: a home for game modes, and the sniper mode

Asked for on 2026-11-27: the game is no longer only a movement shooter, so
give modes a structure that takes very different ones (a sniper against
runners, prop hunt), and build the first.

Before, a mode was a number checked in about 120 places, most of them in
one 4,271-line `server.rs`. Now everything about a mode is in `src/modes/`:

- [x] `modes/mod.rs`: one row per mode in `MODES` (`ModeInfo`): its name,
  its `--mode` key, how players stand to each other (`Sides`: solo, two
  teams, roles), what it needs of a map (`Needs`), whether it has guns,
  bots, respawns and a clock, its `Rules` and its `ModeHud`. The lobby,
  the browser, `--mode` and the map list read that table.
- [x] `Rules`: plain functions the server calls (`start`, `tick`, `killed`,
  `run`, `joined`, `time_up`, `spawns`, `kit`, `snap`, `stats`,
  `bot_brief`, `fight_spots`). A mode fills in the ones it has something
  to say to. What it keeps during a match is in `Server::state`. Rules
  say who won; the server ends the match (`Server::conclude`).
- [x] `ModeHud` (`modes/hud.rs`): the bar at the top, the scoreboard's
  columns and ranking, how it is won, the word over the countdown.
- [x] `server.rs` is `server/`: `mod.rs` (lobby, messages), `game.rs` (the
  match and its rounds), `combat.rs`, `grenades.rs`, `spawn.rs`, `bots.rs`.
  `ui.rs` is `ui/`: `mod.rs` (the look), `lobby.rs`, `hud.rs`,
  `scoreboard.rs`.
- [x] Per player, from the server (protocol 24): a `Kit` with every spawn
  (their own guns, only certain guns or none; knife; grenades; health;
  armor; which movement preset), which the server holds them to; a
  `role`; and each mode's own part of the snapshot and the roster as an
  enum (`ModeSnap`, `ModeStats`).
- [x] `movement.rs`: the movement numbers as a `MoveTuning`. `STANDARD` is
  the game as it was; a mode names another preset in its kit.
- [x] Rounds within a match (`Server::start_round`, `ServerMsg::RoundStarted`),
  being out of play without dying (`Server::take_out`, `ServerMsg::Out`),
  modes where the dead stay out (`ModeInfo::respawns`), and watching the
  living on your own side whatever a side is (`Session::allies`).
- [x] A map file can name the modes it is for (`modes`), set a spawn aside
  for a role (`role`), and have a finish that is somewhere to get to.
  The exporter has a "Made for" choice. `blender/example_sniper_map.py`
  builds a grey-box yard, `blender/example sniper.json` (it shipped as
  Sniper Yard until Sniper Street took its place, see round 9).
- [x] Sniper (`modes/sniper/`): one player on a platform with the rifle,
  everybody else unarmed and on foot, from cover to cover to the finish
  under it. Shot, you are out until the next turn. Everybody is the
  sniper twice; the most runners shot wins, getting across breaks a tie.
  Runners see a red beam from the rifle to where it points
  (`aim_laser` in `modes/sniper/client.rs`), and their health does not
  come back (`ModeInfo::heals`).
  To tune by playing: `TURN_TIME`, `INTERMISSION`, `RUNNER_HEALTH`, `LAPS`
  in `modes/sniper/mod.rs`, and `RUNNER` and `SNIPER` in `movement.rs`.

To add a mode: a folder in `src/modes/` (`mod.rs` for its constants,
`rules.rs`, `client.rs`), a `MODE_` id and a row in `MODES`, its plugin in
`ClientPlugin`; a `Needs` if it wants something new of a map (and what a
map file must have for it, in `custom.rs`), and a movement preset if its
players move differently.

Still to build for prop hunt: a body per player (model, collision box, eye
height) in place of the one `PLAYER_HALF` everybody shares, a third-person
and a free camera, props placed from Blender as things with a name, a
hiding phase.

## Round 7: maps made in Blender

Asked for on 2026-11-27: a way for anyone to build surf maps in Blender
and play them. Three generated courses (Cascade, Riptide, Maelstrom),
tuned with an autopilot that rode every face dead straight and said
nothing about fun, were dropped with it.

- [x] `blender/shitshooter_maps.py`, a Blender add-on: File > Export >
  ShitShooter map (.json), and a sidebar tab to export again in one click,
  check the map, and add ramps and course markers. Each loose part of a
  visible mesh is one convex solid (its hull, computed in Blender); empties
  named `spawn`, `start`, `checkpoint N`, `respawn N`, `finish`, `finish
  spawn` and `kill` make the course. See `blender/README.md`.
- [x] `src/custom.rs`: reads every `*.json` in `maps/` (beside the exe, and
  where it was started), lists them after the built-in maps (ids from
  `map::BUILT_IN`), builds them. A map with a start and a finish is a
  course (race, trial); else free for all and teams. Kill zones are new on
  `Course`. Materials name textures (`textures::named`).
- [x] The host sends its list with `Welcome` and the map being played as
  `MapFile` (on joining, and when it is picked), so only the host needs
  the file; it reads it again at every match start, so export, start a
  match, and you ride the new version. Protocol 23.
- [x] `blender/example_surf_map.py` builds `blender/example_surf.blend` and
  exports `blender/example surf.json`.
- [x] Shipped maps: `assets/maps/*.json` go out with every release like any
  asset (the launcher installs them), and the lobby server's updater
  (`deploy/install.sh`) fetches them by hash from the `assets` release into
  `/opt/shitshooter/assets/maps`. The game reads your own `maps` folders
  first, then `assets/maps`, so your copy of a map wins. `/maps/` is
  git-ignored: it is the working folder.

## Round 5: a surf course, and racing on it

Asked for on 2026-11-26: a better surf map, an obstacle course of chained
ramps, curved and straight, and two modes on it with no weapons and no
bots: a race, and a time trial with a start and a finish.

- [x] Gauntlet (`src/gauntlet.rs`, map 5), high over a pit: a start deck,
  three chutes (a V of two 60° walls, ridden like a bobsled run: a wide
  bend, an S, a hairpin), a ridge with a kicker over the widest gap, a long
  ridge and two short ones to hop between, and a finish deck. Four
  checkpoints, in the gaps. Pillars hold it up. Played in the racing modes
  only, and they only there (`map::plays`).
- [x] Race (`MODE_RACE`): everybody leaves the start deck at "GO", first
  through the finish wins. After the first finish the rest have 30 s
  (`RACE_FINISH_GRACE`); once everybody is through it ends 4 s later.
- [x] Time trial (`MODE_TRIAL`): your clock starts as you leave the start
  deck, and stops at the finish; going back into the start ends the run.
  As many runs as the match lasts, best time wins. Three seconds after a
  finish you are put back at the start.
- [x] No weapons and no bots in either: nothing in hand, no aiming, the
  server ignores shots and grenades, refuses bots and sends away the ones
  there when the mode is picked. The guns, health, loadout and bot controls
  are hidden.
- [x] Falling below the part of the course you are on puts you back at
  your last checkpoint, moving down the ramp after it (at the start, with
  none). The reload key does it by hand; in a time trial it goes back to the
  start.
- [x] HUD: the run's clock and checkpoints low in the middle, splits
  against your best run at each checkpoint, place or best times beside the
  match clock, times and checkpoints on the scoreboard. Protocol bumped to
  21.

Worth knowing:

- Each client times its own run, step by step of its movement
  (`course::Run`, called from `player::advance`), so times are as exact as
  movement, whatever the ping. It tells the server (`ClientMsg::Run`); the
  server takes checkpoints only in order, a finish only after the last,
  and no time longer than the match has run (`Server::handle_run`), and
  passes what it takes on (`ServerMsg::Run`). Movement is the client's
  anyway, so this trusts it no further.
- How the ramps are built so they ride smoothly: every piece is a prism
  with the same section as the one before, so faces meet without a step.
  Bends are level (a sloped bend's faces would not be flat); hills and
  hollows are straight from above. Where a face folds towards the rider (a
  hollow, the outside wall of a bend) each piece reaches back 0.5 m into the
  one before (`OVERLAP`): otherwise a box riding the face can touch the end
  of the next piece first, and the push out of that end takes away all its
  speed along the ramp.
- Big drops onto a 60° face cannot be ridden out: a fall of 25 m sends you
  down and off it however hard you strafe. So the gaps are measured from
  where the ramp would have gone on (`Builder::gap`), and the one place the
  course goes from a chute to a ridge, the ridge carries on the chute's
  outside wall as its own face, 3.5 m lower.
- `player::tests::the_gauntlet_can_be_ridden_from_start_to_finish` rides it
  with a simple autopilot (look along the ramp, strafe into the face, ease
  off near the top) at every air acceleration, from the start and from each
  checkpoint. It takes about 30 s from the start. Change the course and run
  it. `cargo test gauntlet::tests::print_layout -- --ignored --nocapture`
  prints the line, checkpoints and floors.
- `--selftest <dir> --host --mode race` (or `trial`) plays a short script on
  the course: the start, a checkpoint the server takes, the view from every
  checkpoint, the finish, and the whole course without the HUD
  (`course_overview.png`, which `assets/ui/maps/gauntlet.jpg` was cut from).
- Every number in the course is a first guess that the autopilot gets
  through; how it feels is for the user to say.

## Round 4: original weapons

Round 4 is done. The pistol, the SMG, the rifle and the sniper are built
here, and every model (the shotgun and knife too) is now built for the game
and placed as it is. Step 7 was dropped by the user. Keep this section as
the guide to the guns.

Replace the downloaded guns (rifle, SMG, sniper) with originals built by
scripts in `art/`, one gun at a time. The shotgun, the knife and all four
sights were made here already. Each new gun gets:

- reload and cocking parts the code can move;
- iron sights that line up and do not hide much of the view;
- a mount for the sights we made;
- a build at the right scale and facing, so that the code places it as it
  is, with no turning or scaling (the user asked for this specifically).

### Done so far

- `art/pistol.py` builds the pistol (`assets/models/weapons/pistol.glb`).
  It was a compact striker-fired design, too weak to use; on 2026-11-25 the
  user asked for a Desert Eagle instead. Now a hand cannon 270 mm long at
  true size (held at 190 mm, `SCALE` 0.704): a big black slide with a slotted
  rib along its top and a big ejection port on the right, over a wedge-shaped
  barrel shroud with an accessory rail, a dark grey frame with a square
  trigger guard, and a fat grip with ridged rubber panels. Three-dot irons
  stand on the rib. It takes the reflex and the 2x. Stats to match: 55 damage (a head shot kills outright),
  0.4 s between shots, seven rounds, hard kick, a deeper report in
  `audio.rs`. The downloaded M1911 is gone.
- `art/smg.py` builds the SMG (`assets/models/weapons/smg.glb`), a compact
  PDW 410 mm long at true size: a black upper with a full-length rail on a
  dark grey lower, the magazine (curved, 36 rounds) ahead of the trigger
  guard, the stock folded along the right side, below the ejection port. Its
  `Bolt` shows through the port and carries the charging handle, which
  sticks out of a slot on the left, the side seen from the hip, so cocking
  shows. Irons: a ghost ring (`APERTURE_RADIUS`, `RING_RADIUS`) and a post
  with an orange dot between guard ears. It takes the reflex and 2x. The
  downloaded MP7 is gone.
- `art/rifle.py` builds the rifle (`assets/models/weapons/rifle.glb`), a
  carbine 840 mm long at true size, built like the SMG: one top rail over
  the upper and an octagonal slotted handguard, a curved 30-round magazine
  ahead of the trigger, a slotted flash hider, the same bolt and charging
  handle, and a solid stock with a rubber cheek pad (it was a skeleton at
  first; the user wanted more body). It takes the reflex (its default), 2x
  and 3x. The downloaded M4A1 is gone.
- `art/dmr.py` builds the DMR (`assets/models/weapons/dmr.glb`), a new gun
  (id 3, between the shotgun and the sniper): semi-automatic, 45 damage
  (a head and a body shot kill through the starting armor), 20 rounds,
  steady aimed and loose from the hip. 1000 mm long at true size, built like
  the rifle: a round slotted handguard under one full-length rail, a
  straight magazine, a ported muzzle brake, a solid stock with an
  adjustable cheek piece and a storage door. Its sights sit forward on the
  rail as on the sniper, so the stock stays out of the aimed view. It takes
  the reflex, 2x, 3x and scope (the 2x by default). Its own
  gunshot and reload handling in `audio.rs`.
- `art/lmg.py` builds the LMG (`assets/models/weapons/lmg.glb`), a new gun
  added on 2026-11-28 at the user's request (id 5, after the sniper; the
  pistol, knife and grenade ids moved up, protocol 25): belt-fed, automatic,
  100 rounds, a 3.8 s reload, heavy to run with (mobility 0.86) and loose
  from the hip. The user wanted it slower firing and harder hitting than
  the rifle: 25 damage every 0.14 s, five body shots to kill through the
  starting armor (the rifle's 20 every 0.11 s takes seven). 1060 mm long at true size (held
  at 390 mm, `SCALE` 0.368), built like the DMR: a tall riveted receiver
  under a hinged `FeedCover`, one rail along the cover and a square vented
  handguard, a heavy barrel with a gas block, a folded `CarryHandle` and
  `Bipod`, a four-prong flash hider, the DMR's grip and a solid stock. Its
  `Magazine` is the ammo box under the receiver with the end of the belt
  running up into the feed port on the left, so box and belt drop together.
  The sights and their heights are the DMR's. It takes the reflex, 2x and
  3x. Its own gunshot and reload handling in `audio.rs`; bots reckon it
  does best at 8 to 45 m.
- A 3x sight (`assets/models/sights/3x.glb`, by `art/sights.py` with the
  reflex and 2x): the 2x made bulkier, with thicker walls, a bigger window
  under a deeper hood, a rim round the eyepiece, elevation and windage
  turrets, a two-bolt clamp, and holdover dots under its chevron. Zoom
  0.34. The rifle, DMR and sniper take it.
- `art/shotgun.py` builds the shotgun (`assets/models/weapons/Shotgun.glb`),
  redone on 2026-11-25 at the user's request as a tactical pump (it was a
  hand-made wood-stocked one): a black receiver with a full-length top rail
  running out over a vented heat shield to the front sight, a heavy barrel
  with a slotted muzzle device, a magazine tube clamped to it, a ribbed
  polymer pump forend on twin action bars (`Pump`), a pistol grip with a
  cross-bolt safety, and a solid stock like the rifle's. Spare shells on the
  receiver's sides filled the sight picture, and on the stock the user did
  not want them, so there are none. 800 mm at true size, held at 290 mm
  (first 940 and 340; the user asked for it shorter). Ghost-ring rear
  and orange post on the rail, laid out on the rifle's heights. It takes
  the reflex and the 2x, not the 3x (a settings test says so). `Shell` lies in the
  receiver and is shown only while loading.
- `art/sniper.py` builds the sniper (`assets/models/weapons/sniper.glb`), a
  bolt-action rifle 1200 mm long at true size: a black round receiver and
  heavy barrel in a dark aluminium chassis, a slotted handguard under one
  full-length rail, a folded bipod, a ported muzzle brake, a five-round box
  magazine, and a solid stock with an adjustable cheek riser on posts. Its
  bolt is worked by hand (see the node names below). It takes the reflex,
  2x, 3x and scope. The downloaded SCAR is gone.
- The red dot was removed on 2026-11-25 (the user's call): the reflex
  took its place on every gun, and the rifle starts with it. The sights
  left are the reflex, 2x, 3x and scope.
- Every magazine reload ends by cocking the gun (slide or bolt drawn back,
  slowly, then let go); see the node names below.
- Every weapon model is placed as it is (`Model` in `src/weapons.rs`):
  metres, `size[2]` long, barrel along -Z, centred. `fit_models`
  (`src/gun_model.rs`) warns when a model's length or centre is off. The
  knife (`art/knife.blend`, made by hand) and the old
  shotgun had the fit the game used to do for them (turned half round, scaled,
  centred) baked into their files, and `Fit` is gone.
- The sights face forward (+Y in Blender) as the guns do, so a gun's
  `SightMount` puts them on as they are, with no turn. `art/sights.py`
  builds the reflex, 2x and 3x that way; the scope (`art/scope.blend`,
  made by hand) was turned half round in its file. In the game everything looks as it did.
- Iron sights with an `AimPoint`. A gun's own `AimPoint` node (outside any
  sight) becomes `Fitted::iron_aim`. Aiming down the irons holds it
  `sight_relief` in front of the eye, as for a sight's dot, and hides the
  crosshair.
- `art/preview.py` renders a gun in Blender: its sides, down its sights, its
  reload pose, and each sight mounted and looked through. It also prints
  where its nodes are. See "Checking a gun" below.
- The self-test photographs every gun aimed down its irons too. It draws off
  screen, so covering its window does not spoil the pictures. Its window
  opens without taking focus.
- A lobby setting, "Bots: Shoot / Hold fire", in the match picker
  (`ClientMsg::SetBotsHoldFire`, and `--bots-hold-fire` on the command line).
  Bots holding fire still move and turn to their enemies. Protocol bumped
  to 15.
- A lobby setting, "Bot skill: Easy / Normal / Hard", beside it
  (`ClientMsg::SetBotDifficulty`, `--bot-difficulty` on the command line).
  Each level is a `BotSkill` in `server.rs`: reaction, turn rate, aim
  wobble and how it grows with range and with a target's sweep across the
  view, and how well they lead. Easy is what the user tuned by hand.
  Protocol bumped to 20.

### What the user wants (learned on the pistol)

- No tan or brown. Dark finishes: a black slide or receiver, dark grey
  polymer.
- Get the details right. The pistol's trigger first curled the wrong way:
  its tip must curl forward, towards the muzzle.
- Iron sights must not hide much of the view. The pistol's rear blade is
  narrow and low, with its top corners cut away. Its notch is wide (7.2 mm),
  with the edges close to the white dots, so little metal stands between the
  dots and the front post. The front post is 4.4 mm wide with a big orange
  dot. Show the user the sight picture before calling a gun done.
- They keep using the computer while tests run. Use the self-test (it draws
  off screen) and Blender in the background; never take focus.
- Run the self-test with `--bots-hold-fire`, or with `--bots 0`, unless the
  check needs bots that shoot (only the hurt and dead pictures do).

### Decided: how big to build the long guns

The user chose this; do not ask again. Every gun is designed at true size and
shrunk, as a whole, to the length the game holds it (`size[2]` in
`src/weapons.rs`). Its `SightMount` is shrunk by the same factor, so a sight
(built in true metres) keeps its true size next to the gun. The scale lives
in the model file, never in code. `art/pistol.py` shows how.

In the gun's script:

```python
LENGTH = 200.0            # size[2] in src/weapons.rs, in mm: how long the game holds it
TRUE_LENGTH = 410.0       # how long the design is at true size
SCALE = LENGTH / TRUE_LENGTH
MM = 0.001 * SCALE        # every vertex and position goes through MM
...
empty("SightMount", at, parent, scale=SCALE)
```

Lay everything out in true millimetres; the script's closing check (the
middle on the origin, length `LENGTH`) stays as it is in `pistol.py`. Use
these true lengths. Each matches how big the sights look on the gun it
replaces today, so the sights' look does not change:

| Gun | `size[2]` | `TRUE_LENGTH` | `SCALE` | What to design |
|---|---|---|---|---|
| SMG | 200 mm | 410 mm | 0.488 | a compact PDW, stock folded |
| Rifle | 300 mm | 840 mm | 0.357 | a carbine with a top rail |
| DMR | 380 mm | 1000 mm | 0.380 | a semi-automatic marksman's rifle |
| Sniper | 440 mm | 1200 mm | 0.367 | a bolt-action rifle |
| LMG | 390 mm | 1060 mm | 0.368 | a belt-fed light machine gun |

Size the iron sights by how they look from the eye, not by real sizes. The
pistol's look good:

- **Notch:** about 2.3 degrees wide.
- **Post:** about 0.8 degrees wide.
- **Light gap:** clear either side of the post.

Work them out in game metres (true mm times `SCALE`). Aiming holds the
`AimPoint` (the rear aperture or notch) `sight_relief` from the eye: 0.08 m
for the long guns. The front post is that plus the sight radius away. Angle
in degrees is about 57.3 times width over distance. On the rifle that
comes to:

- a rear aperture about 3.2 mm across in game metres, 9 mm true;
- a post about 4.6 mm in game metres, 13 mm true, some 0.33 m from the eye.

Check with `art/preview.py`'s `irons_zoom.png` and show the user. Keep the
rear sight's frame thin, as on the pistol. The camera's near plane is
0.01 m, so nothing within 1 cm of the eye is drawn.

### A long gun's stock

Aimed, a gun's aim point is held `sight_relief` (0.08 m) from the eye, which
for a long gun is further forward of the eye than a real one is held. So
the front half of its stock is ahead of the eye, right under the sights,
and shows as a wedge up the bottom of the view. A solid stock on a buffer
tube in line with the bore filled the bottom of the screen on the rifle.
What fixed it:

- the comb dropping away from the receiver towards the butt, and narrow
  along the top (about 14 mm, widening only 15 mm or more below it), so
  from the eye the stock is a strip no wider than the receiver. A skeleton
  of two narrow bars did this too, but the user found it too skeletal, so
  the rifle's stock is now solid, full below the comb, with pockets, a
  ribbed panel, a cheek pad, a sling slot and sockets;
- the rear sight well forward of the back of the rail (30 mm), which brings
  the whole gun back towards the eye, so more of the stock is behind it;
- the sight line high enough over the rail (80 mm above the bottom of the
  upper on the rifle) that the front sight's base stays under the ring.

The sniper goes further: its sights sit well forward on the rail (the rear
iron 150 mm and the mount 180 mm ahead of the back of the receiver), so the
eye is over the back of the receiver and the stock is all behind it. Aimed,
none of it shows. The scope still sits over the action, clear of the bolt
handle. If a stock still showed too much, a shorter `sight_relief` for the
irons alone (a new field) would put it behind the eye.

### How a gun is built (follow `art/pistol.py`)

- Lay it out in true millimetres with whatever zero is handy (the pistol
  uses the slide's rear bottom edge). `MM` (`0.001 * SCALE`) turns every
  vertex and position into game metres, so the gun comes out shrunk to
  `LENGTH` (see above).
- In Blender, X is right, Y forward along the barrel and Z up. The Y-up
  export makes that the game's barrel along -Z, up +Y.
- At the end, move everything so the middle of the bounds is the origin, and
  assert the length equals `size[2]` (the pistol script does both).
- Shapes are prisms of 2D outlines (`Part.prism`), bars along a line
  (`Part.band`), lofts through rings (`Part.loft`, the grip), and tubes
  (`Part.tube`, the barrel). Exact booleans (`boolean()`, baked at once) do
  the cut-outs: serrations, the ejection port, the muzzle.
- Materials are plain, not metallic, colours linear (`material()`).
  Emission on the sight dots.
- Parts that move are their own objects, origins at their pivots. Anything
  that rides on a part is its child: the pistol's sights, `AimPoint` and
  `SightMount` are children of `Slide`, the SMG's charging handle of
  `Bolt`; the SMG's sights, on a fixed rail, have no parent. `Part.to_object(name, origin=...,
  parent=...)` takes the origin as (x, y, z) in layout millimetres. Getting
  the order wrong once put the trigger's pivot 72 mm out to the side.
- Node names the code looks for (`PART_NAMES` in `gun_model.rs`):
  - `Magazine`, origin at its top, axes along its own slant.
  - `Slide` or `Bolt`: kicked back `SHOT_KICK * length` by each shot, held
    back by its catch (`BOLT_CAUGHT` of its travel) when empty. Its travel
    is `SLIDE_TRAVEL` or `BOLT_TRAVEL` times the length (`src/player.rs`).
    Every magazine reload cocks it: the magazine is changed quickly, then
    it is drawn all the way back, slowly (`BOLT_PULL` to `BOLT_PULLED`),
    while the gun is pushed forward against the pull, and let go at
    `BOLT_HOME`. The user asked for a slow pull and a long travel. Each step has its sound
    (`Sound::BoltPull`, `Sound::Bolt`).
  - `Pump`, and `Shell` for guns that load round by round.
  - `IronSight...`: everything hidden while a sight is on.
  - `AimPoint`: the iron sights' aim point.
  - `MuzzlePoint`: the middle of the muzzle, where the tracers of the gun's
    shots start, ours and other players' (`Fitted::muzzle`; not on a part
    that moves).
  - `SightMount`: where a sight's base sits, scaled by `SCALE`. Not turned:
    the sights face +Y like the gun.
  Name other parts too (`Trigger`, `SlideStop`, `MagRelease`, a charging
  handle...), with sensible pivots, for animations to come.
- `src/weapons.rs`: point the gun's `Model` at the new file and list its
  `sights`. The long guns take the reflex and 2x; the rifle, DMR
  and sniper the 3x too, and the DMR and sniper the scope. Every gun must take `TWO_X`
  (a test checks it). Then delete the downloaded model and its `.blend`
  (`git rm`): git keeps them.
- Build: `/Applications/Blender.app/Contents/MacOS/Blender --background
  --factory-startup --python art/<gun>.py -- .` (from the repo root). It
  saves `art/<gun>.blend` and exports `assets/models/weapons/<gun>.glb`.

### What moves today, and what the new guns need

`follow_camera` in `src/player.rs` drives the first-person parts; other
players' guns only drop their magazine (`remote.rs`).

- SMG and rifle: `Magazine` and a `Bolt` (the bolt carrier showing through
  the ejection port, or the charging handle) work as they are. On the SMG
  the handle is a child of the bolt; its slot is cut long enough for
  `BOLT_TRAVEL`.
- Sniper: a bolt action (`Cycle::Bolt`). Its `Bolt` has its origin on the
  bore and the handle (on the right) as a child. After each shot it is
  turned up about the bore by `BOLT_LIFT` and drawn back
  `BOLT_ACTION_TRAVEL` from `BOLT_BACK`, stays open, and is pushed home and
  turned down by `interval - BOLT_LOCK` (`bolt_cycle` in `player.rs`). A
  magazine reload cocks it the same way, slowly (`bolt_cocking`), and ends
  with `Sound::BoltHome`, not the slam of a bolt let go. It is not kicked by
  a shot or held back when empty. `BOLT_LIFT_TIME`, `BOLT_DRAW_TIME` and
  `BOLT_PUSH_TIME` are the beats `Sound::BoltBack` and `Sound::BoltHome`
  keep to.
- Not animated yet on any gun: the trigger, slide stop and magazine release.
  A trigger pull per shot would be cheap.

### Checking a gun

1. Run the build script. It prints the size and asserts the length.
2. Render it:
   `Blender --background --factory-startup --python art/preview.py --
   <gun.glb> <out dir> <sight_relief> assets/models/sights/reflex.glb
   assets/models/sights/2x.glb`
   Paths are absolute or from the repo root; the out dir goes in the
   scratchpad. Look at `irons_zoom.png` (the sight picture), `reload.png`,
   the sides, and `sight_*.png` for each sight on its mount. It prints
   where `Slide`, `Magazine`, `AimPoint` and `SightMount` are in the game's
   axes: -Z is forward.
3. In the game: `cargo run -- --selftest <dir> --host --bots-hold-fire`.
   The gallery is `gun_<name>_<hip|aimed|irons|reload>.png`, taken during
   the countdown. It fits 4 frames for each of 28 views (7 guns) into
   2.6 s, so do not add views or guns without making room.
4. `cargo build` without new warnings, then `cargo test --no-default-features`.
   Commit straight to `main` (do not push), one gun a commit.

### Pitfalls met so far

- Do not run `cargo fmt`: the repo is not formatted with it, so it would
  touch every file. Indent by hand.
- A `Screenshot` of an image must name the camera's target exactly, scale
  factor and all (`Screenshot(RenderTarget::Image(...))`). With
  `Screenshot::image(handle)` (scale 1) it reads a texture nothing drew
  into, and the picture is black.
- Changing `ClientMsg` or `ServerMsg`, or moving a weapon's id, means
  bumping the protocol id in `protocol_id` (now `shitshooter-proto-25`; 16
  when the DMR moved the sniper's, pistol's, knife's and grenade's ids, 17
  when `MatchEnded` began carrying the final team scores, 18 when
  `PlayerInfo` got assists, 25 when the LMG moved the pistol's, knife's and
  grenade's ids).
- `dropped magazines: []` at the end of the self-test is how `main` already
  was; it is not a regression.
- The scope was built here, in Blender by hand (`art/scope.blend`), with
  no scripts. The reflex, 2x
  and 3x come from `art/sights.py`.

### Steps

1. [x] Pistol (`art/pistol.py`).
2. [x] The long guns' scale: decided, see above.
3. [x] SMG (`art/smg.py`).
4. [x] Rifle (`art/rifle.py`).
5. [x] Sniper (`art/sniper.py`), with its bolt action.
6. [x] The shotgun and knife re-exported as built for the game, the sights
   turned to face +Y, the mounts' turn dropped, and `Fit` removed.
7. [-] Dropped (the user's call): a trigger pull per shot; other players'
   slides and bolts moving.

## Round 3: Hamlet, a close-quarters map

A village about the size of Depot (68 m inside its town wall), for free for
all and team deathmatch only (`map::plays`; the lobby's mode and map
buttons skip what does not go together, `--map` refuses it). Built from the
Valley's models: a warehouse, a barn, two tall houses, a dozen houses and
two ruins to run through, with walled yards, stalls, containers and
woodpiles between them, on a low rise with the square on top.

- [x] `src/hamlet.rs`: the layout, levelled plots, the outskirts (decor
  only), spawns spread over the open ground facing their longest view,
  armor up on the mezzanine, loft, both upper floors, the square's house
  and the terrace.
- [x] Its tests hold it to the brief: every spot outdoors within 5 m of
  cover, no wide eye-to-eye sightline of 42 m or more (Depot: 90 spots in
  the open, lines of 64 m), nothing standing in anything else, bots
  getting from every spawn to every other.
- [x] Bots no longer cut corners into door frames and walls (it got them
  stuck for good in Hamlet's narrow lanes): `nav::pass_waypoints` only
  drops a waypoint early when a player can run straight at the next one,
  straightened paths are checked with a whole player, and waypoints are
  moved off door frames.
- Protocol bumped to 13: older clients would load a map they do not know
  as Arena.

Worth knowing: `HAMLET_PREVIEW=out.ppm cargo test --no-default-features
hamlet::tests::preview -- --ignored` draws it from above (cover heights,
spawns, armor, open spots and the longest sightlines);
`hamlet::tests::print_survey` prints the sightlines next to Depot's.

## Round 2: a big map with capture points

A Battlefield-style map, much bigger than Arena and Depot (320 m across,
playable), with hills, roads, a creek, buildings you can enter, rocks and
trees, and a new mode, Conquest, played on capture points.

1. [x] Map engine: a heightfield `Terrain` in `Map` (walking, bullets,
   grenades, line of sight), step-up onto low ledges and stairs, snapping
   down slopes and stairs, a grid so thousands of blocks stay fast.
2. [x] Assets: `art/map_props.py` builds every building, rock, tree and prop
   in Blender, exports `assets/models/map/*.glb`, and writes their collision
   boxes to `src/props.rs` (generated: the server has no renderer).
3. [x] The map, "Valley": terrain, roads, creek, five flag sites, two team
   bases, scattered trees and rocks; drawn with a vertex-coloured terrain
   mesh, a daylight sky and fog.
4. [x] Conquest mode: five flags, tickets (a death costs one, holding more
   flags bleeds the enemy), spawning at your base or flags you hold; bots
   path-find to flags (`src/nav.rs`); HUD flag row, capture bar and flag
   markers. Small maps get three flags too.
5. [x] Minimap, and picking where to spawn on the death screen.

Done so far, worth knowing:

- Colliding models only turn by quarter turns, so their boxes stay upright.
  Roofs, rocks and flights of stairs collide as hidden ramps: convex
  solids (`Prop::solid` in `art/map_props.py` takes the hull of points).
  Pitched roofs (34-37°) lie on the roof's top, solid down to the ceiling
  under it, so you walk up them and over the ridge. A flight is one slope
  over the front edges of its steps, starting a step out in front of the
  first; keep stairs under 45° (`WALKABLE`) or they are slid down. A rock
  is the hull of its furthest points in 42 directions. Walking into the
  steep side of a ramp no higher than `STEP_UP` steps onto it, as onto a
  ledge, if the face you land on is walkable.
- Terrain steeper than `WALKABLE` is no floor: it is surfed like a steep
  ramp, and bots' nav grid leaves it out. Holding into any steep face
  (ramp or ground) creeps you up it at about 1.4 m/s: air acceleration
  tops your speed along the key back up to 1 m/s each tick, and the face
  turns that up the slope.
- `src/valley.rs` tests walk a player up the stairs of the tall house, the
  barn loft, the warehouse mezzanine and the chapel tower to the belfry.
- Re-run `art/map_props.py` after changing a model; it rewrites
  `src/props.rs`. The selftest plays on Depot unless given `--map`
  (`--map valley` to see the props); add `--port` if 7777 is busy.
- Textures (`src/textures.rs`): every map surface, the props and the guns
  are textured in code when the game starts, nothing downloaded. A model's
  material gets a pattern by its name in the model file (`look`, with how
  many model units one tile covers); a new material name stays plain until
  it is listed there. A map block gets one by its colour (`block_look`,
  matched against the colour constants in `map.rs` and `hamlet.rs`; a new
  colour gets concrete), and each block has its own box mesh textured in
  world metres (`block_mesh`). The ground, roads, road paint and water use
  their x and z as texture coordinates (`flat_uvs`); the ground's vertex
  colours still decide grass or earth. Anisotropic filtering is 4: at 16
  Valley's frame rate halved. The
  meshes get box-projected texture coordinates and tangents, and the
  material's colour is divided by the texture's average, so a model keeps
  the colour it was built with. The guns' steel, receivers, slides and
  sight bodies are made metallic (colour 2.5 times their paint, glossier,
  no normal map: on rounded parts the projection's seams show as lumps),
  and a 2 m reflection probe (`GunReflections`) follows the first-person
  camera with a mostly dark surround, a bright sky overhead and a thin
  bright horizon, at 2.5 times the map's ambient. Only the gun in hand
  reflects it; the loadout previews have no probe. To look at the patterns:
  `TEXTURE_SHEET=<dir> cargo test write_sheet -- --include-ignored`
  writes each one's colour and normal map as a BMP.

- Conquest: `src/conquest.rs` (client), `update_conquest` and
  `conquest_spawn_group` in `src/server.rs`. Bots path-find with `src/nav.rs`
  (0.5 m cells over `map.bounds`, built when the server picks the map, about
  12 ms for Valley). The selftest in conquest ends standing on a flag
  (`flag.png`) and on the death screen (`deploy.png`, faked on the client).
- `src/minimap.rs` paints the map from above when it loads (256 px). In
  conquest the death screen shows it bigger, and a click on the base or a
  held flag sends `ClientMsg::SpawnAt`; the server keeps it until changed,
  and spawns at the base while that flag is not held.

Decided (first guesses, tuned in play): flags capture in 10 s for one
player, faster with more (up to 3); 250 tickets a team; holding more flags
bleeds the other team 0.25 tickets a second per flag of difference.
All five flags start neutral; you spawn at your base or a flag your team
holds, mostly the one nearest a flag still to take, never one with an
enemy on it.

---

## Round 1 (done)

Ideas from the GitHub discussions and PR #4, in the order to build them.
Each step is its own commit to `main`. Tick a step off when it is done.

Already done: #1 paste the lobby address (4f389e0). Air strafing (#5) is in,
see `src/player.rs` `AIR_WISH_SPEED` / `AIR_ACCEL`; only tuning is left (step 9).

Picked from PR #4: **loadout layout 1 (Arrows)**, **weapon panel 1 (Compact)**,
**reload style 2 (Ring)**.

## Before you start

- **Bevy 0.20.1.** Many APIs differ from older Bevy versions. Check names
  against the sources in `~/.cargo/registry/src/*/bevy_*-0.20.1/`, not from
  memory.
- **Build and test:** `cargo build`, then `cargo test` (the tests are in
  `src/server.rs` and other modules). Fix every warning the change adds.
- **Check it in the game.** `cargo run -- --host --bots 3` starts a lobby with
  bots, skipping the menu. `cargo run -- --selftest <dir>` plays a short match
  against bots by itself and saves screenshots to `<dir>` (`src/devtools.rs`;
  add `--host` for the match, without it only the menus; it plays against 3
  bots, or `--bots <N>`, and `--bots-hold-fire` keeps them from shooting, for
  pictures that dying would spoil; the pictures of being hurt and dead need
  bots that shoot). Its window opens
  without taking focus, to watch or to leave behind other windows: it draws
  off screen, so covering it does not spoil the pictures;
  extend its script when a step adds something to look at. F12 saves a
  screenshot to `screenshots/`. Feel and tuning (steps 3, 7, 9) need the user
  to play: ask them.
- **A new map ships with its picture**, composed in the game, as the lobby
  shows it: a built-in map's in `assets/ui/maps/<name>.jpg` (from a view the
  self-test flies to), one made in Blender beside its file,
  `assets/maps/<name>.jpg`, taken with `--map-picture` (see "The map's
  picture" in `blender/README.md`). Never ship a map on the picture the game
  takes by itself: the user did not like Sniper Street's. Try a few views,
  look at them at 112×63 (the match button's size), and pick the one that
  shows what the map is about.
- **Git:** commit straight to `main`, never on a branch. One step, one
  commit, or a few if a step is big. Do not push unless the user asks: every
  push to `main` builds a release that the launcher installs for every player.
- **Commit messages:** look at `git log`. The subject is one plain sentence
  about what changes for the player; the body says why. End with the
  `Co-Authored-By` line the session gives you.
- **Blender 5.3:** `C:/Program Files/Blender Foundation/Blender 5.3/blender.exe`
  (on the Mac, 5.2: `/Applications/Blender.app/Contents/MacOS/Blender`).
  Run scripts with `--background --factory-startup --python <script> -- <args>`;
  `art/grenades.py` is an example. Export with the settings it uses:
  `export_format="GLB", export_yup=True, export_apply=True`. Colours in
  scripts are sRGB and must be made linear for Blender (see `material()`).
- **glTF guns** (`M4A1`, `MP7`, `SCAR`) are JSON with the
  mesh data embedded as base64, so a node can be renamed with a text edit.
- **Prototype branch:** steps 4 and 5 read REDXICAN's prototype. `pull/4/head`
  still works after the PR is closed.

## Order

1. [x] Damage direction (#2)
2. [x] Bodies stay after death (#3)
3. [x] Shotgun choke when aiming (#7, part 1)
4. [x] Loadout menu, layout 1 (PR #4)
5. [x] Weapon panel, type 1 with the ring reload (PR #4)
6. [x] Blender pass: magazines, shotgun sight mount, 2x sight (#7 part 2, reload prep)
7. [x] Reload animations on the guns
8. [x] 2x sight on every gun, and zoom set by the sight (#7, part 2)
9. [x] Air strafe tuning (#5)

Surf ramps (#6) came later, see the last section.

Why this order: 1–3 are small and need no network or model changes. 4 comes
before 5 because it builds the gun preview camera, and the panel needs gun
images from it. All Blender work is done in one pass (6) before the code that
needs it (7, 8).

---

## Decided

- Shotgun reload: only firing or switching stops a shell reload. Aiming does
  not stop it, and you cannot aim until it is done (as for every reload today).
- Bodies tip over onto the floor (a short animation, no ragdoll physics). They
  do not block players or bullets. Bots' bodies stay too.
- Reloading a magazine gun drops the old magazine. It falls to the floor and
  disappears after a few seconds, and it does not collide with players. The
  shotgun drops nothing.
- Model edits: where a magazine is already its own node, rename it in the
  glTF file directly. Use Blender (import, edit, export) only where it is
  merged into another mesh, so the other guns are not changed by a re-export.
- Every number in this plan (choke spread and time, how long bodies stay,
  zooms, time per shell) is a first guess, tuned in play.

## 1. Damage direction (#2)

"Subtle, like Apex."

- On `ServerMsg::Hit` with `victim == me` and `attacker != me`, take the
  attacker's position (their `RemotePlayer` transform; bots are remote
  players too) relative to our yaw.
- Show a thin arc on a ring around the crosshair, pointing at them, and fade it
  over about 1 s. Several hits from different sides each get their own arc.
  The arc keeps pointing at where the hit came from as we turn.
- Grenade hits: `ServerMsg::Hit` says nothing about grenades, but a frag's
  `ServerMsg::Explosion { pos, .. }` arrives with it. If we got an explosion
  within `GRENADE_RADIUS` of us in the last ~0.2 s, point at its `pos`, not at
  the thrower.
- Files: `src/player.rs` (next to `damage_flash`, line ~386), new overlay in
  `src/ui.rs` (next to `Overlay::DamageFlash`). No protocol change.
- Check: with `--bots`, get shot from the side and from behind, and by a
  frag.

## 2. Bodies stay after death (#3)

Today a dead player is just hidden (`src/remote.rs`, ~line 168), so there is
nothing to teabag.

- When a remote player goes from alive to dead, spawn a copy of their body
  where they died: lying flat on the floor, in their paint job, no gun.
- Keep it about 8 s, then sink it into the floor and despawn it. Despawn
  bodies when the match ends (`DespawnOnExit`).
- Crouching is already sent and shown, so the teabag works once bodies exist.
- Client only. No protocol change. A player who respawns at once (a click)
  must not take their body with them: the body is its own entity, not the
  `RemotePlayer`.
- Check: kill a bot; the body lies where it fell, stays, then sinks, while
  the bot respawns elsewhere.

## 3. Shotgun choke (#7, part 1)

Tighter pellets the longer you aim, like a choke.

- New `Weapon` field, e.g. `choke: Option<Choke { spread, time }>`. Only the
  shotgun has one.
- While aimed, the cone goes from `aim_spread` down to the choke spread over
  `time` (about 0.5 s). Unaiming or firing resets it.
- Spread is picked on the shooter's side (`src/combat.rs`, ~line 338), so the
  server does not change.
- Feedback: the crosshair today is only a dot (`src/ui.rs`, ~line 1440). For
  the shotgun while aiming, add a thin ring around it that shrinks with the
  spread, and a soft click (a new `synth_*` sound in `src/audio.rs`) once
  fully choked.
- Start from: choke spread 0.015 (aim spread is 0.045), 0.5 s.
- In the game it is just "Shotgun". No Apex names.

## 4. Loadout menu, layout 1 (PR #4)

Read the prototype first. Get the branch with
`git fetch origin pull/4/head:loadout-ui-prototype`, then read files with
`git show loadout-ui-prototype:prototypes/loadout-ui/<file>`. Start with
`README.md`, then `types.js` (type `arrows`), `loadout.js` and `viewer.js`.
Do not add the `prototypes/` folder to `main`.

- Replaces `loadout_button`, `sight_button` and `grenade_button` in
  `src/ui.rs`, in the pause menu, the lobby and the death screen.
- Death screen: today it is one line of text (`Hud::DeadLoadout`), the
  weapon and grenade keys step forward through the choices (`while_dead` in
  `src/player.rs`), and the mouse stays locked so a left click respawns. With
  the card:
  - Show the same card under the respawn countdown, 3D view included.
  - Free the mouse while dead, so the arrows can be clicked. Lock it again on
    respawn (`grab_cursor` in `src/player.rs`).
  - Respawn now with a "Respawn" button under the card, or a left click
    anywhere off the card. Say which in the countdown line.
  - Keep the weapon and grenade keys as shortcuts.
  - An automatic respawn at the end of the countdown closes the card. A pick
    is saved at once, so nothing is lost.
- A 3D view of the gun at the top, with its chosen sight on it.
- Each slot has ‹ › arrows for the gun and small arrows for the sight; the
  grenade has ‹ ›. Pointing at an arrow previews the gun or sight it would
  give, before the click.
- Rules stay as in `src/settings.rs`: never the same gun twice (taking the
  other slot's gun swaps them), and each gun keeps its own sight. A gun with no
  mount shows "No sight mount".
- 3D view: a second `Camera3d` that renders to an `Image`, shown with an
  `ImageNode`. The gun goes on its own render layer. Reuse the fitting steps
  from `src/gun_model.rs`.
- Also render a small side image of each gun (with its sight) for step 5.
- Pause menu card stays the size it is now. In the lobby it may be about
  100 px taller.
- Esc while dead opens the pause menu as today; the card in it and the one on
  the death screen must not both take clicks.
- Check at 1280×720 and 1920×1080: pause menu, lobby and death screen.
  Picks must still be saved (`Settings::save` in `src/settings.rs`; the
  old buttons go through `cycle_gun` and friends), and the grenade must still
  reach the server (`ClientMsg::Loadout`, sent from `src/net.rs`; guns and
  sights are the client's own).

## 5. Weapon panel, type 1 with the ring reload (PR #4)

Prototype: `hud.js`, `hud.css` (type `compact`, reload `ring`).

- Replaces the bottom right weapon panel in `src/ui.rs` (`slot_chip`,
  `grenade_chip`, `Hud::Ammo`, `Bar::Ammo`).
- One row: grenade icons, the image of the gun in hand (from step 4), ammo.
- Only the gun in hand shows. On a switch, a strip with all three slots shows
  for about 1.5 s, then fades out. The gun image slides in on a switch.
- Grenades: the word GRENADE and one icon per grenade. A thrown one goes grey,
  fills from the bottom while it recharges and pulses when ready.
- Ammo: a little dim when full, orange at a quarter or less (the same rule as
  today), a short kick on each shot.
- Ring reload: a ring fills around the seconds left. Needs a round progress
  shape: a UI material, or a ring texture with a fill.
- The panel fades after 3 s without an action, but never during a reload or
  with low ammo.
- Once 4 and 5 are in: close draft PR #4 with a thank-you comment that links
  the commits (agreed, no need to ask).

## 6. Blender pass

What the models have today:

| Gun | Model | Magazine | Notes |
|---|---|---|---|
| Rifle | `M4A1.gltf` | own node `Mag` | ready, just rename to `Magazine` |
| SMG | `MP7.gltf` | unknown (nodes are `Cube.0xx_low`) | find it |
| Shotgun | `Shotgun.glb` | tube (`MagTube`, `MagCap`), loads by shell | `Pump` is its own node; needs a shell mesh; no `SightMount` |
| Sniper | `SCAR.gltf` | unknown (`Cube.0xx`); `Cube.002` hangs below the receiver, likely the mag | find it |
| Pistol | `M1911Tactical.gltf` | unknown (`Cube.0xx`); `Cube.006` sits inside the grip, likely the mag | find it; the slide could lock back too |

Only the shotgun, knife and sights have `.blend` sources in `art/`. For the
glTF guns, import into Blender and save a `.blend` in `art/` so later edits have
a source.

For each gun:

- Find the magazine. If it is its own node, rename it `Magazine` in the glTF
  file, without Blender. If it is merged into another mesh, separate it in
  Blender (Edit Mode → P → Selection), name it `Magazine` and re-export.
- Set the magazine's origin to the top of the magazine, where it meets the gun,
  so it can slide out cleanly.
- Optional parts the code can animate, if they are their own objects: `Bolt`
  (rifle, SMG, sniper), `Slide` (pistol).
- Shotgun: add a `SightMount` empty on top of the receiver, rename the bead to
  `IronSight...`, and model a small `Shell` (its own file, or a hidden node).
- New 2x sight: `art/2x.blend` → `assets/models/sights/2x.glb`, with an
  `AimPoint` empty at the dot, like the other sights. It goes on every gun,
  so keep it small enough to suit the pistol too.
- Re-export, then check every gun still sits right in first person, aimed and
  at the hip (the fitting measures the model, so a moved part can shift it).
- Leave the `.blend1` backups alone; `.gitignore` already skips them. Commit
  the new `.blend` files with the exported models.

Done. What the models have now:

- Every magazine was already its own node (rifle `Mag`, SMG `Cube.015_low`,
  sniper `Cube.004`, pistol `Cube.013`; `Cube.002` and `Cube.006` were the
  grip and the backstrap). Each now hangs under a new empty `Magazine` at the
  top of the magazine, as `MagazineBody`, so no vertex moved.
- Pistol: `Cube.001` is the slide, now `Slide`. No gun has a separate bolt.
- Shotgun: the `PumpRib*` are children of `Pump`, so moving `Pump` moves them;
  `Bead` is `IronSightBead`; `SightMount` sits on the receiver (the file is in
  metres, so scale 1); `Shell` (a 12 gauge shell along the barrel, brass to
  the back) hides inside the receiver, so the code must hide it.
- `art/m4a1.blend`, `mp7.blend`, `scar.blend`, `m1911.blend` are imports of
  the glTF files, as sources. The reflex and 2x sights are built by `art/sights.py`.
- The self-test now looks at every gun from the hip and aimed during the
  countdown (`gun_<name>_<hip|aimed>.png`).

## 7. Reload animations on the guns

- `src/gun_model.rs`: when fitting a model, also find nodes named `Magazine`,
  `Bolt`, `Slide`, `Pump` and keep their entities and rest transforms.
- `src/player.rs` view model: drive them from reload progress (`reload`, line
  ~717). Mag guns: tip the gun (exists), the magazine drops out and away, a new
  one comes up and goes in (reuse the `magazine_out` curve that the box guns
  use), then the bolt or slide snaps forward.
- The old magazine could drop as a short-lived prop that falls to the floor.
- Shotgun (decided): a real shell-by-shell reload.
  - Each shell takes about 0.4 s and adds one round. It keeps going until the
    tube is full; firing (or switching) stops it after the shell in progress.
  - An empty tube ends with the pump racked; a partial one does not.
  - `Weapon` gets a way to say "per shell" (e.g. `reload_per_round: bool`,
    with `reload` meaning the time per shell). `src/player.rs` reload logic
    adds one round per step instead of filling the magazine at the end.
  - Server: it does not track players' ammo, only bots' (`src/server.rs`,
    bot reload ~line 1515). So only the bots' reload changes there: they load
    shell by shell too.
  - The HUD ring from step 5 fills per shell, or shows shells left to load.
  - The shell mesh from step 6 is pushed into the loading port each step.
- Remote players (`src/remote.rs`): at least move the magazine on their gun
  too, so a reload reads from across the map.
- Reload sounds per step (mag out, mag in, bolt, shell in, pump). There are
  no sound files: every sound is made in code in `src/audio.rs`, so these are
  new `synth_*` functions.

## 8. 2x sight on every gun, and zoom set by the sight (#7, part 2)

2x sight:

- `src/weapons.rs`: add `TWO_X` to `SIGHTS` (no overlay) and to the `sights`
  list of every gun (not the knife).
- The loadout from step 4 then shows it with no extra work.
- Called "2x sight" in game, not "HCOG".
- Step 6 must check the 2x model fits every gun's `SightMount` (size, height,
  and that the dot lines up when aimed on each one).

Zoom comes only from the sight, never from the gun:

- Today each gun has its own `Weapon::zoom` (0.55–0.8) and only the scope
  overrides it (`LocalPlayer::zoom` in `src/player.rs`).
- Remove `Weapon::zoom`. Make `Sight::zoom` a plain `f32` that every sight
  sets, and have `LocalPlayer::zoom` read only the sight.
- Values to start from: iron sights 0.85, red dot 0.75, reflex 0.75, 2x 0.5,
  scope 0.25. So the same sight zooms the same on every gun.
- The sniper on iron sights gets the plain iron sight zoom (0.85) like every
  other gun (decided). Its default sight stays as it is.
- Aim sensitivity already follows `zoom()`, so it needs no change. Check
  everything else that reads `zoom` (bots, third person, the loadout
  preview), and the help text in `src/ui.rs` if it mentions zoom.

## 9. Air strafe tuning (#5)

- This step is done with the user: it is about feel, which only playing
  shows. Offer them two or three settings to try against the videos in
  discussion #5 (`gh api graphql` can read it), by tuning `AIR_WISH_SPEED` and
  `AIR_ACCEL` in `src/player.rs`.
- Optional: a host setting for air acceleration in the lobby, sent to every
  player (like `sv_airaccelerate`). Movement runs on each client, so the value
  must reach all of them.

Done. The lobby has an "Air accel" row (10, 20, 30, 100; `--airaccel` for a
dedicated server), sent with the roster (`AIR_ACCEL_CHOICES` in
`src/protocol.rs`). Played and picked: 20 is the default "for now".
`AIR_WISH_SPEED` stays 1.0. Worth knowing for later tuning: movement runs
once per rendered frame, so at a high frame rate the air acceleration bites
less per frame than at 60 fps (Source avoids that with a fixed tick).

## One weapon switch on the wheel

Next and previous weapon became one "Switch weapon" (wheel up and wheel
down, by default): it goes between the two guns only, and from the knife
back to the gun held last (`LocalPlayer::last_gun`). Old settings files
drop their next and previous lines and get the new defaults.

## Surf ramps (#6)

The notes from before it was picked up: the map is only upright boxes (`Block` in `src/map.rs`), and `move_and_slide`
stops each axis that hits one, so a slope needs a new shape everywhere the map
is used:

- A ramp primitive (a wedge, or a box turned about one axis).
- Player movement: slide along the surface (clip velocity to the plane). On a
  slope steeper than about 45° there is no friction and you do not count as
  standing, so air strafing keeps you on it.
- Grenades (`step_grenade`), bullets (`raycast`), the server's checks and
  bots' line of sight.
- Drawing it, and a surf area in the map, maybe as its own test map first.

Done:

- `Ramp` (`src/ramp.rs`): a ridge with a slope down either side to a level
  base (a side can be upright, against a wall). Boxes collide with it by the
  separating axis test, which also gives the way out; rays clip against its
  faces.
- `move_and_slide`: off a face pointing up at least `WALKABLE` (0.7, about
  45°) the box is lifted and stands, as on the hills; off a steeper one it is
  pushed square out and only the velocity into the face is taken away. No
  friction there and not standing, so air acceleration applies: strafing
  into the ramp holds you on it, and gravity down its face is speed.
  `snap_to_ground` and `is_free` know ramps, so bots path around them.
- Grenades bounce off ramps, settle on walkable ones and slide down steep
  ones. Bullets, line of sight and the minimap see them.
- A new map, Surf (`src/surf.rs`, free for all and teams): a deck at each
  end, and three 60° ramps between that dip to the middle and rise again,
  so a run down one side carries you up the other and onto the far deck.
  Arrow pads in the pit throw you back up onto a deck, plain ones in the
  middle onto a slope. Every number in it is a first guess, to tune in play.
