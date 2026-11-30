# Making maps in Blender

Build a map in Blender, export it into the game's `maps` folder, and pick it in the lobby. It's listed after the built-in maps. When you host it, everyone who joins is sent the map, so only the host needs the file.

## Setup (once)

1. Blender 4.2 or newer: **Edit → Preferences → Add-ons**, the menu at the top right → **Install from Disk…**, and pick [`shitshooter_maps.py`](shitshooter_maps.py). Tick **ShitShooter map tools**.
2. Make a `maps` folder next to the game (`shitshooter.exe`). This is where your own maps go. If you installed with the launcher, that's `%LOCALAPPDATA%\ShitShooter\maps` on Windows, `~/Library/Application Support/ShitShooter/maps` on a Mac and `~/.local/share/ShitShooter/maps` on Linux. When running from the source with `cargo run`, use the `maps` folder at the top of the repository. Git ignores it, so work in progress never gets committed by accident.

3. For the game's own models (houses, trees, crates, cars…), the add-on needs [`art/map_props.blend`](../art/map_props.blend) from the repository. Working in the repository it finds the file by itself. Otherwise the sidebar asks where it is the first time you add a model.

To start from an example, open [`example_surf.blend`](example_surf.blend). It has a start deck, three surf ramps, a checkpoint, a finish deck and a kill zone. Its export, [`example surf.json`](example%20surf.json), plays once you copy it into your `maps` folder. [`example_surf_map.py`](example_surf_map.py) is the script that builds both.

## Shipping a map with the game

When a map is ready for everyone, put its `.json` in [`assets/maps/`](../assets/maps) in the repository and push. Every release carries it: the launcher installs it for every player like any other asset, and a lobby server installed with `deploy/install.sh` fetches it when it updates. Every player can then host it, and it's offered in the lobby server's lobbies. Delete it from `assets/maps/` and it goes away again with the next release.

A map in your own `maps` folder wins over a shipped one with the same name. So to rework a shipped map, export it under the same name into your own folder, try it, and copy it to `assets/maps/` when it's done.

## The loop

1. Build in Blender. The **ShitShooter** tab in the 3D view's sidebar (press **N**) has buttons that add ramps and markers at the 3D cursor.
2. **Check map** says what the game would make of the scene: what's missing, which pieces aren't convex, and so on.
3. **Export…** the first time: save `<map name>.json` into the `maps` folder. The file's name is the map's name in the game. After that, **Export again** writes to the same file in one click.
4. In the game, host a lobby, pick the map (and **Race** or **Time trial** for a course), and start.
5. To change it, edit in Blender, click **Export again**, then end the match in the game and start a new one. The host reads the file again at the start of every match and sends the new version to everyone. A new map file only shows up in the picker the next time you host.

A lobby server (`--hub`) or a dedicated one (`--server`) offers the maps in the `maps` and `assets/maps` folders next to it, and sends them to the players the same way.

If a map file can't be played (it's broken, or made by an older version of the exporter), it's left out of the picker, and the reason is in the game's log.

## Checking a map

**Check map** in Blender tells you what the exporter makes of the scene. The game has three more checks, all run from the repository, none of which takes the focus or needs you to play:

```
cargo run -- --map-tour <folder> --map "<map name>"
```

takes pictures of the map from every place that matters and saves them into the folder, with a list of them in `tour.txt`: the whole map from straight above and at a slant, each place players come in and what they see from there, each base and each flag from the air, the hill and the finish, and a stop every 30 m along the way on foot from the first spawn to each of them. Each line says how many frames a second the tour drew from there and where the camera stood, in Blender's coordinates. The rate is the tour's own camera's, which draws more finely than the game and is slower for it, so it isn't what a player gets: it tells one stop from another, and one map from another on the same machine (Sniper Street, which plays well, is the one to compare with). A stop marked `SLOW` is much slower than the map's other stops and has too much in view. `NO WAY ON FOOT` means bots cannot get there. It takes about a second a picture. Add `--mode <mode>` to see the map as another mode has it (flagpoles only stand in conquest).

```
cargo run -- --bots-play 300 --map "<map name>" --mode conquest
```

has eight bots (or `--bots <n>`) play that many seconds of the mode with no window, in a second or two, and says where bots got stuck, and prints the map from above in 6 m squares: walked through, never reached, or nowhere to walk. A square nobody went to is somewhere the map gives no reason to go.

```
cargo test
```

checks every map in `assets/maps/`: no spawn is inside something or in the air; bots have a way on foot from every spawn to every flag, the hill and the finish; nobody can walk, drop or jump their way off the map (courses aside); every zipline can be ridden from end to end with nothing in the rider's way, and lets go over something to land on; and it has no more than 5,000 solids. A sniper map is also checked for the sniper seeing where the runners come in. To have a map of your own checked before it ships, copy it into `assets/maps/` and run the tests.

## The map's picture

The lobby's map cards and match button show a picture of each map. The game takes one of your map itself, the first time it's the map behind the lobby: from above, at a slant, with the whole map in it (a map by night is brightened a little so it can be made out). It takes it again after each **Export again**, and a player who joins your game takes one of the map you send them. The pictures it takes are kept beside the game's `settings.txt`, in `map pictures`, not with the map.

To choose the picture yourself, put it beside the map's file under the same name: `<map name>.jpg` (or `.png`) next to `<map name>.json`, 16:9 (640×360 is plenty). That one is always used, so replace it or delete it once the map no longer looks like it. A shipped map's picture goes in `assets/maps/` with it, and every player gets it with the map.

The game takes that picture for you, as it looks in the game, from where you say:

```
cargo run -- --map-picture "assets/maps/<map name>.jpg" --map "<map name>" --from X,Y,Z --at X,Y,Z
```

`--from` is where the camera stands and `--at` what it looks at, in Blender's coordinates (Z up), as you built the map. `--fov <degrees>` is how much it takes in, up and down (the game's own is 70, a narrower one like 40 flattens a long view), and `--exposure <stops>` makes it brighter (or, below 0, darker). The game opens the map without taking the focus, waits until the picture stops changing, saves it at 640×360 and quits, in about ten seconds.

**A map that ships needs a picture made like this**, not the one the game takes by itself. If you're an agent making a map, take a few from different places, look at each at the size of the lobby's match button (112×63) as well as full size, and ship the one that best shows what the map is about. Put the command you used in the map's script, so the picture can be taken again when the map changes.

In the list of lobbies, a map made in Blender has no picture: the list doesn't say which one it is.

## How the game reads the scene

Blender's metres are the game's metres, and Z is up. Players are about 1.8 m tall and run at 9.5 m/s. On a surf ramp they top out at 45 m/s.

### Solids

- Every **visible mesh** is solid, and so is every **curve with a bevel or an extrusion** (a Bezier path with a bevel object, filled caps or not). You don't need to convert curves to meshes. Hidden objects aren't exported.
- Each loose part collides just as it looks:
  - A **curve with a bevel** (or a curve converted to a mesh and not edited since) is cut into its sections along the path, one solid each, as long as its bevel profile is **convex** (a triangle, a trapezoid). The curve's resolution sets how many sections there are: more is smoother, fewer is lighter.
  - A **convex** part (a box, a wedge, a straight prism) is one solid.
  - Anything else (a U-shaped profile, a sculpted or hand-modelled curved shape, an open surface, a plane) is built from its faces: each face becomes a thin solid slab just under it. That works for any shape but makes many more pieces. **Check map** says how each object was built.
- Built from faces, a part's faces should point outward (Mesh → Normals → Recalculate Outside); the exporter does this itself for closed parts.
- Modifiers are applied when exporting.
- A face steeper than about **45°** is surfed: you slide on it and strafe against it. A flatter one is ground you stand on. Surf ramps usually have faces of 50° to 65°.
- An object whose name starts with **`clip`** is solid but invisible. Use it for invisible walls.

### The ground

A mesh named **`terrain`** is the ground, for a map out of doors. It can be made any way you like: a grid you sculpt, a plane with a Displace modifier, the landscape add-on, a heightmap.

- The game's ground is a square grid of heights, so the exporter doesn't copy your mesh: it looks straight down at it every 2 m (**Ground grid** in the sidebar; 2 m is what the built-in maps use) and takes the height where it meets the mesh. Whatever the mesh is made of, the game gets a clean grid, and you stand on exactly what the game draws.
- The grid is square, as wide as the mesh's longer side. Where a corner of it is off the mesh, it takes the height of the mesh's edge.
- **Vertex colours** (Vertex Paint) are the ground's colours, taken at the same corners. Without any, it's the game's grass.
- Between two corners the ground is a straight slope. So a bank that isn't on the grid's lines comes out as a slope, and one meant to be too steep to climb can end up walkable. Put the top and the bottom of a bank on the grid's lines (they start at the mesh's corner: every 2 m from there), or make it a solid. **Check map** says where a bank steep in Blender comes out walkable in the game, and where the game's ground is far off the mesh. Ground steeper than about 45° can't be walked up.
- For a real cliff, an overhang or a cave, use solids (or the library's `cliff`): the ground can't fold over itself.
- An empty Cube named **`play`** marks the part of the map that's played in. The game puts walls nobody sees round it (only its size seen from above counts), and bots stay inside it. Without one, the whole ground is played in and the walls stand at its edge. Let the ground run on past the play area, with trees on it, so the map doesn't end at a wall.
- On a map with ground, a marker within a few metres above the ground (or a metre under it) is put on what's under it: the ground, a floor, a roof. So spawns, flags, pads, armor and the poles of ziplines don't need to be placed to the centimetre.

### Roads

A curve named **`road`** (no bevel) is a road over the ground, along the curve as seen from above. Its custom properties say how wide it is (**width**, 6 m unless you say) and whether it's **paved**: asphalt with a dashed line, or, unticked, a dirt track that is only coloured into the ground. (The Road button adds one.)

The game draws a road over the ground as it is. It doesn't level it, so on a slope the ground pokes through. **Flatten under road** levels the ground's mesh under the selected roads (or all of them) and eases it in either side. Where two roads cross, flatten the one that should stay level last. Roads need a `terrain`.

### The game's models

**Model from the library** in the sidebar stands one of the game's own models at the 3D cursor: the houses, barn, warehouse, chapel, ruin, bunker, tents, towers, crates, barrels, sandbags, fences, cars, containers, trees, bushes and rocks the built-in maps are dressed with. The mesh is linked from `art/map_props.blend`, so you see the real model, and it follows the library when a model changes.

- In the map file a model is only its name, place, turn and size, so a map full of them stays small. The game draws it, collides with it, and bots path round it, as on the built-in maps.
- Turn it about Z only, and scale it the same every way. A model can't be tilted or stretched.
- Most models block as boxes that stay square to the map, so they **turn by quarter turns only** (0°, 90°, 180°, 270°): a car at 37° would block as if it stood square. Trees, bushes, rocks, the cliff, the power pole and the lamp post turn any way. **Check map** says which is wrong, and the exporter refuses to export until it's fixed.
- Only the library's models can be used. A map file can't bring a model of its own, because the players who join only have what ships with the game. Anything else is a mesh of your own (and so solids). A new model for everybody goes into `art/map_props.py` first.
- Don't add `flagpole`: the game stands one at every flag.
- A model is for upright things there are many of. Something lying at an odd angle (a wreck on its side) is a mesh of your own.

### Looks

- A mesh's **material** gives it its colour (the Principled BSDF's Base Color).
- If the material's name contains one of these words, the solid gets that texture: `panels`, `slab`, `concrete`, `paint`, `plaster`, `brick`, `cinder`, `stone`, `rock`, `wood`, `boards`, `metal`, `corrugated`, `rust`, `asphalt`, `ground`. For example, "Ramp panels" or "Deck slab". Without one, it's concrete.
- The **World**'s viewport colour (World properties → Viewport Display) is the sky and fog colour.
- A material with **emission** (the Principled BSDF's Emission Strength above 0) glows in the dark, in its emission colour: a lit window, a fire, a lamp. The strength is how many times its colour it glows; 1 to 2 is a window, 5 and up is a flame.

### Light

A map with none of this is lit as by day.

- A **Sun** light is the game's sun, or its moon: where it shines from, its colour, and its strength. A strength of **4** is daylight; 0.5 to 1 with a blue colour is a moonlit night.
- **Point** lights are lamps. A thousand watts light the ground 3 m away about as the sun does by day. Tick **Custom Distance** to say how far one reaches (25 m otherwise). One whose name starts with **`fire`** wavers. They cast no shadows.
- **Spot** lights are lamps that shine one way, in their cone (160° across at most): a street lamp, a searchlight. They cast shadows, and they are the lamps that show in mist and steam, so they cost more: use a few. The game lights at most 64 lamps in all.
- A **Cube** empty named **`mist`** is a box of mist: thick at its bottom, thinning to nothing at its top, drifting on the wind, with the sun and the lamps shining through it. Its **density** custom property says how thick: 1 is light (something 30 m into it is a third fainter). Its sides are sharp, so keep them inside walls; several boxes side by side join up. (The Mist button adds one.)
- An empty named **`steam`** is a grate a plume of thicker steam comes up out of, some 2 m across at the ground and 9 m high at a scale of 1. Put it on a mesh that looks like a grate. (The Steam vent button adds one.)
- Mist and steam are only to look at and to be seen through: they stop no bullet. A map has at most 16 of each. They show where the sun (or the moon) or a Spot light shines on them, not by Point lights; in the dark they only dim what is behind them. Players can turn them off (Settings → Graphics → Fog).
- The sidebar's **Ambient light** is the light that is everywhere, in the shadows too (480 by day; 100 to 200 for a night), and **Fog from** and **Fog to** are how far away the fog starts and where nothing shows through it. Left at 0, the game sets the fog by the map's size.

### Markers (empties, by name)

Names are matched without regard to case, and Blender's `.001` endings are ignored. An empty **faces along its Y axis** (the green arrow); only its turn about Z counts. For boxes, use a **Cube** empty: its size is its display size times its scale.

| Name | What it is |
| --- | --- |
| `spawn` | Where players start, standing at the empty, facing its Y axis. Use one per player you expect (up to 16). Beyond that, players share them. |
| `start` | A box. In a time trial, leaving it starts your clock and coming back into it ends the run. The spawns go inside it. |
| `checkpoint 1`, `checkpoint 2`, … | Boxes to pass through, in order. Make them big enough that nobody can miss them. |
| `respawn 1`, `respawn 2`, … | Where a fall after that checkpoint puts you, facing its Y axis and moving at its **speed** custom property (m/s; the Checkpoint button adds one). Each checkpoint needs one. |
| `finish` | A box. Pass through it and your run is over. |
| `finish spawn` | Optional: where you wait after finishing a race. Otherwise it's the first spawn. |
| `kill` | Optional boxes that count as falling off: you go back to your last checkpoint (or the start). Otherwise you've fallen off 10 m below the lowest solid. Unlike the other boxes, a kill box can be tilted any way, so a thin slab can lie under a slope. (The others only turn about Z.) |

A map with a `start` and a `finish` is a **course**, played in **Race** and **Time trial**. A map without them is played in **Free for all**, **Team deathmatch** and **Gun run**, and it only needs spawns.

These make it a map for more:

| Name | What it is |
| --- | --- |
| `flag A`, `flag B`, … (up to `flag H`) | A flag to take in **Conquest**: where the foot of its pole is. Shown as a **Circle** or **Sphere** empty, its size is how far from the pole still counts as on the flag (11 m otherwise). |
| `spawn A`, `spawn B`, … | Where the team holding that flag comes in: several round each flag, out of sight of the next one. |
| `spawn blue`, `spawn red` | The two teams' bases, where they come in holding no flag. At least 8 each, and out of sight of the other team. |
| `hill` | The middle of the zone to hold in **King of the hill**. |
| `pad` | A jump pad that throws you straight up, **up** metres (custom property; 4 unless you say), keeping the speed you ran onto it with. |
| `pad 1` and `pad 1 to` | A jump pad that throws you to where `pad 1 to` is, peaking **over** metres (3 unless you say) above the higher of the two. Number each pair. A Cube empty's size is the pad's (1 m either way from its middle otherwise). |
| `zipline 1` and `zipline 1 to` | A zipline: a cable to ride between two poles, one standing at each of the two. Each pole is **height** metres tall (custom property; 4 unless you say), and the cable runs from the top of one to the top of the other. A height of 0 is no pole: the cable is fixed right where the empty is, to a wall or a roof's edge. Number each pair. Players take hold of it with the use key (E) from within 3.5 m, ride it either way at 16 m/s hanging 2 m under it, and are let go 1.5 m short of each pole. The cable is 6 m long at least and climbs no steeper than 60°; nothing may stand in the way of somebody hanging under it, and a pole wants something past it to come down on. At most 32. |
| `armor` | Where armor lies to pick up. At most 32. |
| `play` | The part that's played in (see The ground). |

A map with at least two flags, spawns round each, and both bases is played in **Conquest** too; one with a `hill`, in **King of the hill**. With flags and bases a map needs no plain `spawn`: in the other modes players come in round the flags and in the bases. (The Flag button adds a flag with four spawns round it.)

### A map made for one mode

**Made for** in the sidebar says which mode a map is for. **Automatic** is the rule above. A map made for a mode (**Sniper**, **Conquest** or **King of the hill**) is offered in that mode only, and **Check map** says what it still needs.

[`example_conquest_map.py`](example_conquest_map.py) builds a small conquest map that has all of the above, [`example_conquest.blend`](example_conquest.blend), exported as [`example conquest.json`](example%20conquest.json): rolling ground with a knoll in the middle, a road and a track, a farm, a ruin and a depot made of the library's models, three flags, two bases, a hill, pads, two ziplines and armor. Copy the `.json` into your `maps` folder to play it.

**Sniper**: one player is the sniper on a platform, and everybody else runs for it on foot, unarmed, from cover to cover. A map for it needs:

| Name | What it is |
| --- | --- |
| `spawn` | Where the runners start: far from the platform, and out of the sniper's sight, behind a wall. |
| `spawn sniper` | Where the sniper stands, up on the platform, facing its Y axis down the map. |
| `finish` | A box under the platform. A runner inside it has made it. Make it big enough to run into. |

It has no `start`. The sniper walks and cannot jump, so a wall round the platform higher than a step (0.5 m) keeps them on it; about 0.9 m can still be shot over. A runner is 1.8 m tall standing and 1.2 m crouched. Far from the platform, cover about 1.4 m high hides a crouched runner and 2.3 m a standing one. The sniper looks down on the map, so the closer a piece of cover is to the platform, the less ground it hides behind it: within 30 m or so it wants to be 3 to 4 m high, and closer together.

`blender/example_sniper_map.py` builds a plain yard to start from:

```
blender --background --factory-startup --python blender/example_sniper_map.py -- <repo root>
```

The map the mode ships with, **Sniper Street**, is built the same way, by [`sniper_street_map.py`](sniper_street_map.py): a street at night between two rows of buildings, the runners behind a roadblock at one end and the sniper on an overpass at the other, with wrecked cars, a bus on its side, containers, blast walls and the rubble of two buildings between them. It saves [`sniper_street.blend`](sniper_street.blend) and exports `assets/maps/Sniper Street.json`. Everything in it is one object a thing (a car, a row of blast walls, a heap of rubble), so to change the map, open the `.blend`, move things about and **Export again**; to change what a car or a building is made of, change the script and run it again (which puts everything back where the script has it: see below). Its picture, `assets/maps/Sniper Street.jpg`, looks down the street from over the runners' roadblock to the overpass; the command that takes it is at the top of the script.

## A map made by a script

A map can be built by a script instead of by hand, as the examples and Sniper Street are: the script makes the scene, saves the `.blend` and exports the map, so the whole map can be made again from its numbers. The add-on has helpers for one (`import shitshooter_maps as maps`):

| Helper | What it does |
| --- | --- |
| `maps.terrain_mesh(side, height, color)` | Makes the `terrain`: `side` metres square, each corner at `height(x, y)` and coloured `color(x, y, z)`. |
| `maps.noise(x, y, seed)`, `maps.fractal(x, y, octaves, seed)` | The game's own noise, for rolling ground like the built-in maps'. |
| `maps.prop("car", x, y, turn=90)` | Stands one of the game's models on the ground. |
| `maps.road(points, width, paved)` and `maps.flatten_under(terrain, points, width)` | A road, and the ground levelled under it. |
| `maps.ground_at(x, y)` | How high the ground is there, to put a marker on it. |
| `maps.remember_placements()` | Notes where the script put everything (see below). Call it before saving. |

Running a script again puts everything back where the script has it, so anything moved by hand in the `.blend` since would be lost. Before running one again:

```
blender --background <map>.blend --python blender/placements.py
```

lists everything that was moved, turned, scaled, added or deleted by hand since the script built the file, with where from and where to, so the script's numbers can be changed to match first.

## Surf tips

- Riders arrive at a ramp falling, and they can't climb a face by strafing; they can only hold their height. Put each ramp you jump to lower than the one before, so riders fall onto it rather than slam into its end. Big drops onto a steep face can't be ridden out, so keep falls to about 10 to 15 m.
- Over a gap, the face you land on should face toward where riders come from, so they fly into it rather than over its top.
- Ramp ends are blunt. Riders who come in low hit them, so start the next ramp a little before where they land.
- A sharp kink in a ramp's top line (from steep down to flat) knocks speed out of a rider. Use a few short pieces to ease a bend or a change of slope.
- Put a checkpoint before each hard part, with its respawn on a deck or on the ramp after it, moving.
