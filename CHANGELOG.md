# Changelog

The Bard's Tale, BBC Master 128 port, newest first.  `make publish TAG=vX.Y.Z[-xxx]` uses the `## vX.Y.Z[-xxx]` section below as the GitHub release notes.
Keep unreleased work under `## Unreleased`.

## v1.0.0 - 2026-12-18

First release: the whole game on a BBC Master 128, from one `.ssd` disc.

- The city of Skara Brae with the Guild, the shops, the Temple, the tavern and the other buildings, the streets, the Guild's save and load, and the credits easter egg.
- All sixteen dungeon levels with their scripted events, traps, chests, stairs, teleports and the wandering creature; levitation, the compass and the eyes.
- Combat with the C64's command rules and sentences: attack, defend, cast, use, bard songs, initiative order, saving throws, monster spells and breath, illusions, allies, hostile party members and the (P)arty attack.
- Every spell of the C64 version, and all twelve tunes (the C64's SID music converted for the SN76489).
- The C64's animated intro (bard, lyrics, logo, jingle), played before the last loads and repeated until a key is pressed.
- The game's own text engine and font, the framed Mode 1 screen with a header, key line, roster and spell icon strip, and the C64's artwork in four colours.
- Fixes to bugs in the original, not copies of them (for example the teleport spell reading past its list of floors).
- What is left out: (H)ide (the original has no consistent rule for it).

What ships: the port's sources and tools, and the converted data in `build/data/` (see `README.md`).  The playable disc is not included: `make ssd` builds it.
