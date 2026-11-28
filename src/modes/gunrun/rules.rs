//! Gun run on the server: the match's ladder, who has which gun of it, and
//! the kill that wins.

use super::LADDER_LEN;
use crate::{
    modes::{Guns, Kill, Kit, ModeSnap, Rules},
    protocol::{PlayerId, Winner},
    server::Server,
    weapons::{THROWING_KNIFE, WeaponId},
};

pub const RULES: Rules = Rules {
    start,
    killed,
    time_up: Server::most_kills,
    kit,
    snap,
    ..Rules::NONE
};

/// The match's guns, in the order they are fought through.
struct Ladder(Vec<WeaponId>);

fn ladder(server: &Server) -> &[WeaponId] {
    server.state.downcast_ref::<Ladder>().map_or(&[], |ladder| &ladder.0)
}

/// Every gun but the throwing knife in a new order, and the throwing knife last.
fn start(server: &mut Server) {
    let mut guns: Vec<WeaponId> = (0..THROWING_KNIFE).collect();
    for i in (1..guns.len()).rev() {
        let j = server.random() as usize % (i + 1);
        guns.swap(i, j);
    }
    guns.push(THROWING_KNIFE);
    server.state = Box::new(Ladder(guns));
}

/// The gun of whoever has `kills` kills: the last one once they are past the end.
pub fn gun_at(ladder: &[WeaponId], kills: u32) -> WeaponId {
    ladder.get(kills as usize).or(ladder.last()).copied().unwrap_or(THROWING_KNIFE)
}

/// Their step's gun and nothing else: no knife, no grenades.
fn kit(server: &Server, id: PlayerId) -> Kit {
    let kills = server.players.get(&id).map_or(0, |player| player.kills);
    Kit {
        guns: Guns::Only(vec![gun_at(ladder(server), kills)]),
        knife: false,
        grenades: false,
        ..Kit::standard()
    }
}

/// A kill with the last gun wins; any other is the next gun, there and then.
fn killed(server: &mut Server, kill: &Kill) -> Option<Winner> {
    let (kills, _) = kill.scorer?;
    if kills >= LADDER_LEN {
        return Some(Winner::Player(kill.killer));
    }
    server.rearm(kill.killer);
    None
}

fn snap(server: &Server) -> ModeSnap {
    ModeSnap::GunRun(ladder(server).to_vec())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        protocol::*,
        server::{Phase, ServerSettings},
        weapons::{GUN_COUNT, KNIFE, weapon},
    };

    /// A match of gun run with `people` in it and `bots` bots, the countdown over.
    fn gun_run(people: usize, bots: usize) -> (Server, Vec<PlayerId>) {
        let mut server = Server::bind(ServerSettings {
            port: 0,
            mode: MODE_GUN_RUN,
            bots,
            ..ServerSettings::default()
        })
        .unwrap();
        let ids: Vec<PlayerId> = (0..people as PlayerId)
            .map(|i| {
                server.join_counter += 1;
                let person = server.new_player(format!("P{i}"), None);
                server.players.insert(1000 + i, person);
                1000 + i
            })
            .collect();
        server.start_match();
        server.countdown = 0.0;
        (server, ids)
    }

    fn gun_of(server: &Server, id: PlayerId) -> WeaponId {
        match &server.players[&id].kit.guns {
            Guns::Only(guns) if guns.len() == 1 => guns[0],
            other => panic!("{id} has {other:?}, not one gun"),
        }
    }

    /// `shooter` hits `victim` with the gun they hold, hard enough to kill.
    fn shoot(server: &mut Server, shooter: PlayerId, victim: PlayerId, weapon_id: WeaponId) {
        let origin = server.players[&shooter].pos.to_array();
        let dirs = vec![[0.0, 0.0, 1.0]; weapon(weapon_id).pellets];
        server.players.get_mut(&victim).unwrap().health = 1;
        server.players.get_mut(&victim).unwrap().armor = 0;
        // As if it had been a while since the last shot.
        server.players.get_mut(&shooter).unwrap().fire_credit = 10.0;
        server.handle_message(shooter, ClientMsg::Fire { weapon: weapon_id, origin, dirs });
        server.handle_message(shooter, ClientMsg::Hit { victim, weapon: weapon_id, headshot: true });
    }

    #[test]
    fn the_ladder_is_every_gun_once_with_the_throwing_knife_last() {
        let (server, _) = gun_run(2, 0);
        let ladder = ladder(&server).to_vec();
        assert_eq!(ladder.len(), LADDER_LEN as usize);
        assert_eq!(ladder.last(), Some(&THROWING_KNIFE));
        let mut sorted = ladder.clone();
        sorted.sort();
        assert_eq!(sorted, (0..GUN_COUNT).collect::<Vec<_>>());
        // A match is shuffled anew: of a few, not all in the same order.
        let orders: Vec<Vec<WeaponId>> = (0..4)
            .map(|_| {
                let (mut server, _) = gun_run(2, 0);
                for _ in 0..7 {
                    server.random();
                }
                server.start_match();
                ladder_of(&server)
            })
            .collect();
        assert!(orders.iter().any(|order| *order != ladder), "the same order every match");
    }

    fn ladder_of(server: &Server) -> Vec<WeaponId> {
        ladder(server).to_vec()
    }

    #[test]
    fn everybody_starts_with_the_first_gun_and_nothing_else() {
        let (server, ids) = gun_run(2, 2);
        let first = ladder(&server)[0];
        for id in server.players.keys() {
            assert_eq!(gun_of(&server, *id), first);
            let kit = &server.players[id].kit;
            assert!(!kit.knife && !kit.grenades && !kit.allows(KNIFE));
        }
        // The bots too, in their hands.
        for player in server.players.values().filter(|player| player.bot.is_some()) {
            let bot = player.bot.as_ref().unwrap();
            assert_eq!((bot.gun, bot.spare, player.weapon), (first, first, first));
        }
        assert!(ids.iter().all(|id| server.players[id].alive));
    }

    #[test]
    fn a_kill_trades_the_gun_for_the_next_and_the_old_one_no_longer_hits() {
        let (mut server, ids) = gun_run(3, 0);
        let [a, b, c] = ids[..] else { panic!("three") };
        let ladder = ladder_of(&server);
        shoot(&mut server, a, b, ladder[0]);
        assert!(!server.players[&b].alive);
        assert_eq!(server.players[&a].kills, 1);
        assert_eq!(gun_of(&server, a), ladder[1]);
        // The first gun is gone: it hurts nobody now.
        server.players.get_mut(&c).unwrap().armor = 0;
        let health = server.players[&c].health;
        let origin = server.players[&a].pos.to_array();
        let dirs = vec![[0.0, 0.0, 1.0]; weapon(ladder[0]).pellets];
        server.handle_message(a, ClientMsg::Fire { weapon: ladder[0], origin, dirs });
        server.handle_message(a, ClientMsg::Hit { victim: c, weapon: ladder[0], headshot: true });
        assert_eq!(server.players[&c].health, health);
        // Dying does not set you back, and you come back with your step's gun.
        shoot(&mut server, c, a, ladder[0]);
        assert!(!server.players[&a].alive);
        server.spawn_player(a);
        assert_eq!(gun_of(&server, a), ladder[1]);
        assert_eq!(server.players[&a].kills, 1);
    }

    #[test]
    fn killing_yourself_moves_nobody_up() {
        let (mut server, ids) = gun_run(2, 0);
        let first = ladder(&server)[0];
        server.damage(ids[0], ids[0], 1000, first);
        assert_eq!(server.players[&ids[0]].kills, 0);
        server.spawn_player(ids[0]);
        assert_eq!(gun_of(&server, ids[0]), first);
    }

    #[test]
    fn a_bot_takes_up_the_next_gun_at_once() {
        let (mut server, ids) = gun_run(1, 1);
        let bot = *server.players.iter().find(|(_, player)| player.bot.is_some()).unwrap().0;
        let ladder = ladder_of(&server);
        server.damage(ids[0], bot, 1000, ladder[0]);
        let player = &server.players[&bot];
        let held = player.bot.as_ref().unwrap();
        assert_eq!((held.gun, held.spare, player.weapon), (ladder[1], ladder[1], ladder[1]));
        assert_eq!(held.ammo, weapon(ladder[1]).magazine);
    }

    #[test]
    fn a_kill_with_the_throwing_knife_wins() {
        let (mut server, ids) = gun_run(2, 0);
        let [a, b] = ids[..] else { panic!("two") };
        for step in 0..LADDER_LEN {
            assert!(server.phase == Phase::Playing, "over after {step} kills");
            let gun = gun_of(&server, a);
            assert_eq!(gun, ladder(&server)[step as usize]);
            if !server.players[&b].alive {
                server.spawn_player(b);
            }
            shoot(&mut server, a, b, gun);
            assert_eq!(server.players[&a].kills, step + 1, "step {step}: the {} did not kill", weapon(gun).name);
        }
        assert!(server.phase != Phase::Playing);
        assert_eq!(gun_at(&ladder_of(&server), LADDER_LEN), THROWING_KNIFE);
    }
}
