//! Gun run on the client: how far up the ladder we are against the best,
//! the step each player is on, and the gun that comes next.

use bevy::prelude::*;

use super::{LADDER_LEN, rules::gun_at};
use crate::{
    AppState,
    combat::Notices,
    modes::{
        Guns, MODE_GUN_RUN, ModeSnap,
        hud::{Column, DAMAGE, DEATHS, ModeHud, TopBar, by_kills},
    },
    net::{NetMsg, Session},
    protocol::{PlayerInfo, ServerMsg},
    ui::{ACCENT, TEXT},
    weapons::{THROWING_KNIFE, WeaponId, weapon},
};

pub struct GunRunPlugin;

impl Plugin for GunRunPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(Update, announce.run_if(in_state(AppState::Playing)));
    }
}

/// The match's ladder, as the last snapshot had it.
fn ladder(session: &Session) -> &[WeaponId] {
    match &session.snap {
        ModeSnap::GunRun(ladder) => ladder,
        _ => &[],
    }
}

/// The step `kills` kills is on, from 1.
fn step(kills: u32) -> u32 {
    (kills + 1).min(LADDER_LEN)
}

/// Each new gun we are handed is named as it comes up: the last one so it stands out.
fn announce(mut messages: MessageReader<NetMsg>, session: Res<Session>, mut notices: ResMut<Notices>) {
    if session.mode != MODE_GUN_RUN {
        messages.clear();
        return;
    }
    for NetMsg(msg) in messages.read() {
        let ServerMsg::Rearm { kit } = msg else { continue };
        let Guns::Only(guns) = &kit.guns else { continue };
        let Some(&gun) = guns.first() else { continue };
        let name = weapon(gun).name.to_uppercase();
        let line = if gun == THROWING_KNIFE { format!("LAST GUN: {name}") } else { format!("NEXT: {name}") };
        // On a line of its own: a streak's banner comes with the same kill.
        notices.mode = Some((line, 2.5));
    }
}

// ---------------------------------------------------------------- what the interface shows

pub const HUD: ModeHud = ModeHud {
    top_bar,
    columns: &[GUN, DEATHS, DAMAGE],
    rank: by_kills,
    wins: |_| format!("FIRST THROUGH {LADDER_LEN} GUNS"),
    countdown: "MATCH STARTS IN",
};

const GUN: Column = Column::new("GUN", |player: &PlayerInfo| format!("{}/{LADDER_LEN}", step(player.kills))).bright();

/// Our step against the best there is, and the gun we have and the one after it.
fn top_bar(session: &Session) -> TopBar {
    let my_kills = session.roster.iter().find(|p| p.id == session.my_id).map_or(0, |p| p.kills);
    let leader = session.roster.iter().max_by_key(|p| p.kills);
    let best = leader.map_or(0, |p| p.kills);
    let lead = match leader {
        Some(p) if p.kills > 0 => format!("{} leads", p.name),
        _ => "no kills yet".to_string(),
    };
    let ladder = ladder(session);
    let guns = if ladder.is_empty() {
        format!("first through {LADDER_LEN} guns")
    } else if my_kills + 1 >= LADDER_LEN {
        format!("{}: last gun", weapon(gun_at(ladder, my_kills)).name)
    } else {
        format!("{}, then {}", weapon(gun_at(ladder, my_kills)).name, weapon(gun_at(ladder, my_kills + 1)).name)
    };
    TopBar {
        labels: ["YOU".to_string(), "BEST".to_string()],
        scores: [format!("{}/{LADDER_LEN}", step(my_kills)), format!("{}/{LADDER_LEN}", step(best))],
        colors: [ACCENT, TEXT],
        info: format!("{guns}   |   {lead}"),
    }
}
