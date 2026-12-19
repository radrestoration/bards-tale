# The Bard's Tale — BBC Master 128

<p align="center">
  <img src="screenshots/city-street.png" alt="Skara Brae: a street in the city" width="32%">
  <img src="screenshots/fight-round.png" alt="A fight: the results of a round" width="32%">
  <img src="screenshots/hero-sheet.png" alt="A hero's sheet" width="32%">
</p>

A port of *The Bard's Tale* (1985, designed and programmed by Michael Cranford for Interplay Productions, published by Electronic Arts) to the **BBC Master 128**:
Skara Brae, the Guild, the shops, the Temple, the tavern, the sixteen dungeon levels, combat, spells, songs and the music.

This is an AI port using Claude by Rad Restoration - contact@radrestoration.com.

- **Made from**: the game rules, text, tables and level data of the ZX Spectrum version (EA, 1988) as read in the reverse-engineered Z80 source
  <https://github.com/Bedazzle/Bards-tale> (commit `50e9123`), and the pictures, street and wall pieces, title screen, intro and music of the Commodore 64 version (EA, 1986),
  read from the player's own C64 disk image.
- **Written for this port**: the 6502 engine (ca65), the text engine and font, the Mode 1 screen layout, the loader and the disc builder, the SID to SN76489 music conversion, and the tools.
  The game logic is hand-written 6502 that follows the original code rule for rule.  Known bugs of the original are fixed, not reproduced.

## Copyright and ownership

The Bard's Tale, its code, text, data and artwork belong to their original rights holders; this repository does not say who they are today (what is on record is in `NOTES.md`).
**This repository and its release zip contain the port's own code and tools, and `build/data/`: the game's text, tables, pictures, level and music data converted from the
original into the form the port's build reads.**  They do not contain the original's own files (the Spectrum source and memory dump, the C64 disk image or its files) or a
playable disc; `build/bardstale.ssd` is built on your machine.

## Requirements

- To play: a **BBC Master 128** (shadow RAM and sideways RAM banks 4-7 are needed; a Model B or B+ will not run it) with a DFS disc drive, or an emulator that models a Master 128 (b-em, model 10).
- To build the disc from this repository: Linux, `make`, Python 3 with numpy and Pillow, and [cc65](https://cc65.github.io/) (`ca65`, `ld65`).  Nothing else: the converted data is in `build/data/`.
- To regenerate `build/data/` (only if you change the converters in `tools/`): also [SjASMPlus](https://github.com/z00m128/sjasmplus), the Spectrum source in `upstream/` and a copy of the C64 version's `.d81` disk image.

## Building

```
cp tools.cfg.tmpl tools.cfg                 # set CC65_HOME, and RAD_TOOLS if rad-tools is not found
make ssd                                    # build/bardstale.ssd, from the committed build/data
make test                                   # the headless simulator checks (see below)
```

To regenerate `build/data/` from the originals:

```
git clone https://github.com/Bedazzle/Bards-tale upstream && git -C upstream checkout 50e9123676a64460da84cab6aac611c80c571a84
export BT_C64_D81=/path/to/your/Bards_Tale_C64.d81
tools/build_levels.sh                       # the Spectrum level images (SjASMPlus; set SJASMPLUS in tools.cfg), checked against the original memory dump
make extract                                # the files the port reads from your .d81, once, into c64-files/ (git-ignored)
make data                                   # rewrites build/data (done on its own by make ssd when upstream/ and c64-files/ are there)
```

`make test` runs 23 tests from the committed data alone, 17 more when `upstream/` is present, and 5 more when the C64 files are present too; the others are skipped with a message.

`make help` lists everything.  `run.sh` builds the disc and starts it in b-em (a Master 128, autoboot).  On real hardware put `bardstale.ssd` on a DFS disc image or write it to a disc, and boot it with **SHIFT+BREAK**.
The disc is 796 of 800 sectors full, so it is a single 80-track side.  Loading takes a while (about 8-10 s of that is the intro's data); the intro plays before the last loads and runs until a key is pressed.
`make music` builds `build/bardstale-music.ssd`, the C64 version's twelve tunes on their own.

## Controls

The keys are the C64 version's, with I, J and L for forward, left and right, as the Spectrum version has them.  The game lists the movement keys under the picture.

| Key | Where | What |
|---|---|---|
| **I** / **J** / **L** | city, dungeon | step forward / turn left / turn right |
| **K** | city, dungeon | kick a door |
| **1**-**6** | city, dungeon, Guild | a hero's sheet |
| **N** | city, dungeon, Guild | new order of the party |
| **C** | city, dungeon | cast a spell (healing, outside a fight) |
| **U** | city, dungeon | use an item |
| **B** | city, dungeon | play a bard song |
| **P** | city, dungeon | (P)arty attack: the party fights itself |
| **V** | city, dungeon | sound on / off |
| **D** / **E** | dungeon | on the squares that call for them: **E** needs the levitation spell, **D** without it hurts the party |
| **?** | city | where you are, and the time of day |
| **ESCAPE** | city, dungeon | pause ("[Pausing]"), any key goes on |
| **C** / **R** / **S** / **L** / **Q** / **E** | Guild | create a hero / remove / save the party / load / quit / exit (the party must not be empty) |
| **Y** / **N** | prompts | yes / no |
| **F** / **R** | start of a fight | fight / run |
| **A** / **D** / **C** / **U** / **B** | a hero's turn in a fight | attack (front rank) / defend / cast / use / bard song |

There is no joystick support.  Sound is the BBC's SN76489 (the C64's SID music converted).

## Tested on

- The headless 6502 simulator test suites in `tools/` (`make test`): every rule listed in `NOTES.md` has one.
- b-em (Master 128): play-throughs of earlier builds on 2026-11-17 and 2026-11-21.  A real BBC Master 128 (PAL): one report on 2026-11-29, which led to a fix.
  The v1.0.0 build has not had a full play-through on either: see `NOTES.md`, "Release 1.0.0".
- Not tested: NTSC machines, or any emulator other than b-em.
- The screenshots are b-em captures taken while testing an earlier build; the screen layout has changed a little since (the icon strip, combat text).

## Known limits

- One disc side, so the saved party goes onto the game disc itself.  Only the party is saved (not the position, the clock or the dungeon state), as in the original.
- The frame colours follow the monster picture (Mode 1 has four colours at a time); the C64's per-cell colour variation in the pictures is approximated.
- (H)ide is not in: the original's rule for it has no consistent behaviour to port (details in `NOTES.md`).

See [`CHANGELOG.md`](CHANGELOG.md) for the release notes and [`NOTES.md`](NOTES.md) for the engineering log.
