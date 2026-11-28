//! Gun run: everybody for themselves, each with one gun and nothing else. Every
//! kill takes the gun away and hands over the next on the ladder: every gun
//! once, in an order shuffled for each match (the same for everybody in it),
//! and last of all the throwing knife. A kill with that wins.
//!
//! Nobody goes back down the ladder, so how far up it somebody is, is just
//! their kills.

#[cfg(feature = "client")]
pub mod client;
pub mod rules;

use crate::weapons::GUN_COUNT;

/// How many steps the ladder has, and so the kills it takes to win: every gun
/// that goes in a slot, the throwing knife among them.
pub const LADDER_LEN: u32 = GUN_COUNT as u32;
