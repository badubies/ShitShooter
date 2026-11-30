//! Bots playing a map by themselves (`--bots-play <seconds>`), faster than
//! the clock and with no window: for whoever makes a map to see where the
//! bots got stuck and which parts of it nobody went to.

use std::collections::HashMap;

use super::*;

/// The map is looked at in squares this big.
const SQUARE: f32 = 6.0;
/// A square counts as somewhere to walk when this much of it is.
const WALKABLE_SHARE: f32 = 0.3;

/// Plays `seconds` of the mode and map of `settings` between its bots (eight
/// if it has none), and says how it went: how often and where bots got
/// stuck, and the map from above in squares, each walked through, never
/// reached, or nowhere to walk. Places are in Blender's x and y, as the map
/// was made.
pub fn bots_play(mut settings: ServerSettings, seconds: f32) -> Result<String, String> {
    let info = modes::info(settings.mode);
    let name = map::name(settings.map);
    if !info.bots {
        return Err(format!("bots do not play {}", info.name.to_lowercase()));
    }
    settings.port = 0;
    if settings.bots == 0 {
        settings.bots = 8;
    }
    let bots = settings.bots;
    let mut server = Server::bind(settings).map_err(|err| err.to_string())?;
    let started = std::time::Instant::now();
    server.start_match();
    server.countdown = 0.0;

    let [lo, hi] = server.map.bounds;
    let across = (((hi.x - lo.x) / SQUARE).ceil() as usize).max(1);
    let down = (((hi.y - lo.y) / SQUARE).ceil() as usize).max(1);
    let square = |pos: Vec3| {
        let (i, k) = (((pos.x - lo.x) / SQUARE).floor(), ((pos.z - lo.y) / SQUARE).floor());
        (i >= 0.0 && k >= 0.0 && (i as usize) < across && (k as usize) < down).then(|| k as usize * across + i as usize)
    };
    let mut visits = vec![0u32; across * down];
    let mut gave_up: HashMap<PlayerId, u32> = HashMap::new();
    let mut stuck: Vec<(Vec3, u32)> = Vec::new();
    let (mut kills, mut matches) = (0, 1);
    let dt = 1.0 / 60.0;
    for _ in 0..(seconds / dt) as usize {
        server.update_match(dt);
        if server.phase != Phase::Playing {
            kills += server.players.values().map(|player| player.kills).sum::<u32>();
            server.start_match();
            server.countdown = 0.0;
            matches += 1;
        }
        for (id, player) in &server.players {
            let Some(bot) = &player.bot else { continue };
            if !player.alive {
                continue;
            }
            if let Some(index) = square(player.pos) {
                visits[index] += 1;
            }
            // It got nowhere for a while and gave up on its way: where?
            let before = gave_up.insert(*id, bot.gave_up).unwrap_or(0);
            if bot.gave_up > before {
                match stuck.iter_mut().find(|(at, _)| at.distance(player.pos) < 3.0) {
                    Some((_, times)) => *times += 1,
                    None => stuck.push((player.pos, 1)),
                }
            }
        }
    }
    kills += server.players.values().map(|player| player.kills).sum::<u32>();

    // Which squares there is somewhere to walk in, by the bots' own grid.
    let walkable: Vec<bool> = (0..across * down)
        .map(|index| {
            let corner = lo + Vec2::new((index % across) as f32, (index / across) as f32) * SQUARE;
            let samples = 8;
            let open = (0..samples * samples)
                .filter(|sample| {
                    let at = corner + (Vec2::new((sample % samples) as f32, (sample / samples) as f32) + 0.5) * SQUARE / samples as f32;
                    server.nav.open_at(Vec3::new(at.x, 0.0, at.y))
                })
                .count();
            open as f32 >= WALKABLE_SHARE * (samples * samples) as f32
        })
        .collect();
    let blender = |pos: Vec3| format!("({:.0}, {:.0})", pos.x, -pos.z);
    let mut out = format!(
        "{name}, {}, {bots} bots, {seconds:.0} s of play ({matches} match(es), {kills} kills) in {:.1} s\n",
        info.name.to_lowercase(),
        started.elapsed().as_secs_f32()
    );
    stuck.sort_by_key(|(_, times)| std::cmp::Reverse(*times));
    let times: u32 = stuck.iter().map(|(_, times)| times).sum();
    if stuck.is_empty() {
        out += "No bot got stuck.\n";
    } else {
        out += &format!("Bots got stuck {times} time(s), at (Blender's x, y):\n");
        for (at, times) in stuck.iter().take(20) {
            out += &format!("  {times} x near {}\n", blender(*at));
        }
    }
    let can = walkable.iter().filter(|walkable| **walkable).count();
    let never: Vec<usize> = (0..across * down).filter(|index| walkable[*index] && visits[*index] == 0).collect();
    out += &format!("Nobody went to {} of the {can} squares ({SQUARE:.0} m) there is somewhere to walk in.\n", never.len());
    out += &format!(
        "The map from above, north (+Y in Blender) up, from x {:.0} to {:.0} and y {:.0} to {:.0}:\n",
        lo.x, hi.x, -hi.y, -lo.y
    );
    out += "  # walked through   + passed through   . never   X a bot got stuck   (blank: nowhere to walk)\n";
    // A few ticks in a square is somebody thrown over it, or passing its corner.
    let stuck_in: Vec<usize> = stuck.iter().filter_map(|(at, _)| square(*at)).collect();
    for k in 0..down {
        let row: String = (0..across)
            .map(|i| {
                let index = k * across + i;
                match (stuck_in.contains(&index), walkable[index], visits[index]) {
                    (true, _, _) => 'X',
                    (_, _, visits) if visits > 120 => '#',
                    (_, _, visits) if visits > 0 => '+',
                    (_, true, _) => '.',
                    _ => ' ',
                }
            })
            .collect();
        out += &format!("  |{row}|\n");
    }
    Ok(out)
}
