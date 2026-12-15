# Architecture

`PLAN.md` holds the plan of the game. This file holds what has no other place.

## Map "Unidad Deportiva Nogales"

Real place: Unidad Deportiva "Estrellas Nogalenses", Nogales, Sonora (OpenStreetMap way 477968352).
Modes: conquest (flags A to E), king of the hill, free for all, team deathmatch, gun run.

| File | What it is |
| --- | --- |
| `blender/nogales_geo.py` | Downloads OpenStreetMap features and elevation into `nogales_data.json`. Needs Pillow. |
| `blender/nogales_data.json` | The downloaded data, in real metres from the park centre. |
| `blender/nogales_map.py` | The layout: ground, street, entrance arch, courts, track, fences, spawns. Builds and exports. |
| `blender/nogales_entrance.py` | The entrance: pergola sign, gabion wall, runner statue, white gatehouse, street corner. |
| `blender/nogales_freeway.py` | The elevated freeway (Blvr. Luis Donaldo Colosio), car park, mural walkway, outside street. |
| `blender/nogales_fields.py` | Baseball and softball fields: poles, bleachers, pipe gates, windscreen, eucalyptus. |
| `blender/nogales_places.py` | Real landmarks: murals, grandstand lettering, kiosk, office, unfinished frame, courts, fast-football pitch. |
| `blender/nogales_war.py` | War damage and cover: helicopter wreck, craters, barricades, burnt cars, sandbags, walls, fires. |
| `blender/nogales_sites.py` | Buildings by the pool, playground, basketball plaza, round arena, round pond, tree groves. |
| `blender/nogales_extra.py` | Restroom block, red-roof house, coffee kiosk, field grandstands, boundary buildings, playground terraces, hill plants, tree lines. |
| `blender/nogales_rooms.py` | Interiors: gym "Sangre Molina", sports centre, pool. |
| `blender/nogales_kit.py` | Walls with openings, stairs, block letters. |
| `assets/maps/Unidad Deportiva Nogales.json` / `.jpg` | The map and its lobby picture. |

Rebuild:

    python blender/nogales_geo.py
    blender --background --factory-startup --python blender/nogales_map.py -- <repo root>

The build fails if any model, solid or road lies outside the 460 m ground square.

Check with no window: `--bots-play 300 --map "Unidad Deportiva Nogales" --mode conquest`.
`--map-tour` and `--map-picture` open a game window: ask first.

Play it: copy the `.json` into `%LOCALAPPDATA%\ShitShooter\maps`, then
`shitshooter.exe --host --bots 8 --map "Unidad Deportiva Nogales" --mode conquest`.

Data: map data (c) OpenStreetMap contributors (ODbL). Elevation: AWS Terrain Tiles, from SRTM (about 30 m detail).
Gym name: Heroica Nogales city notice and El Imparcial.

War zone:

- The engine has no breakable or movable pieces. All cover is fixed. It has ziplines, fire light and smoke.
- The build prints the share of open ground farther than 9 m from cover (5 % now).
- About 7,400 solids and 980 models. The frame rate on screen is not measured.
- Buildings, playground and courts are placed from aerial imagery. The room plans and the sign words are assumed.
- Pool hours and the municipal sports institute that runs the unit: infonogales.com.

From photos and from imagination:

- From photos: entrance, freeway, murals, track grandstand, kiosk "El Cubano", courts, pool, baseball grandstand, unfinished frame.
- Position and footprint from satellite pictures, look imagined: sports institute, Bugambilias, ERA Coffee, red-roof house, restroom block, field grandstands, Dulceria Cananea, OOMAPAS, ravine, round arena.
- Invented: war damage and cover, all room plans.

Simplifications:

- Scale is 1:1. The play area is 332 m by 368 m around the main street.
- Fields, courts, track, streets and building footprints are from OpenStreetMap.
- The street is the drive seen in aerial imagery (Esri World Imagery, looked at, not copied): in from the north by the pool, down to the parking lot.
- The entrance is from two Google Street View pictures supplied for the map (looked at, not copied). It is placed at the north end of the drive, on the road beside the highway. That place comes from the layout match; the gabion wall itself is not clear from above.
- Team 1 starts at the entrance, team 2 at the main baseball field. Flags A to E lie along the main street.
- The dome is the Gimnasio Municipal (map labels supplied for the map).
- The mural panels, rings and figures are simple shapes, not copies.
- From aerial imagery: the white domed hall, the curved baseball grandstand, the tennis courts, the parking lot, the American football field.
- Invented for play: all interiors, stands, goals, hoops, cover, trees.
- The far fields have backstops, outfield fences, foul poles, dugouts and goals, but no detail.

Landmarks:

- Entrance: the "Estrellas Nogalenses" pergola sign, gabion wall, runner statue and white arched gatehouse.
- The elevated freeway (Blvr. Luis Donaldo Colosio) with its car park, Olympic rings and mural walkway.
- Gimnasio Sangre Molina, the sports centre, the domed Gimnasio Municipal and the pool, all enterable.
- Athletics track and grandstand, American football field, baseball and softball fields, tennis, volleyball and basketball courts.
- Kiosk "Cafeteria El Cubano", ERA Coffee, the restroom block, the playground and the unfinished concrete frame.

War damage: a downed helicopter burns on the main football field. Craters, barricades, burnt cars,
sandbags and broken walls give cover.

Spawns and flags:

- Blue spawns just inside the entrance. Red spawns on the main baseball field.
- Conquest flags A and B are on the entrance drive, C at the gym, D at the parking lot, E at the south end.

Open points:

- The frame rate on screen is not measured.
- Size: 7,296 solids, 914 models, 31 roads, 8,241 objects, 460 m ground square.
- Bots got stuck 7 times in a 600 s windowless match (110 kills, 2 matches). The places are scattered.
- The houses across Av. Tecnológico are not built.
