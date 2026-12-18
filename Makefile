# Bard's Tale BBC Master port (early demo).   make help
-include tools.cfg
tilde = $(patsubst ~%,$(HOME)%,$(1))
RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))
CC65_HOME ?= $(HOME)/retro/emulators/cc65
CA65 = $(CC65_HOME)/bin/ca65
LD65 = $(CC65_HOME)/bin/ld65
PYTHON = python3 -I

.PHONY: help extract data all ssd test clean music zip
help:
	@echo "make extract  take the files the port reads from the C64 .d81 (BT_C64_D81) once, into c64-files/ (not committed)"
	@echo "make data   convert the city data from upstream/ (build/data)"
	@echo "make all    assemble + link (build/bt-low.bin, build/bt-mid.bin)"
	@echo "make ssd    build/bt.ssd (boots on a Master: shift-break)"
	@echo "make test   headless-simulator checks of the view and picture code"
	@echo "make music  build/music.ssd: the C64 version's 12 tunes on the BBC, stand-alone (boots: shift-break)"
	@echo "make zip    build/zip/Bards-Tale-BBC-source.zip: the committed sources and tools (no game data, no disc image: see README.md)"
	@printf '%b\n' "$(RELEASE_HELP)"
	@echo "make clean"

extract:
	$(PYTHON) tools/extract_c64.py

data: build/data/tables.inc build/data/dunlist.inc
build/data/title.bin build/data/c64text.inc build/data/mvg.inc build/data/icona.inc build/data/tables.inc build/data/bank4.inc build/data/bank4.bin build/data/bank5.bin build/data/spell.inc  build/data/mon.inc build/data/streets.inc build/data/ouch.inc build/data/guard.inc build/data/heroes.z: tools/make_data.py tools/btmap.py tools/btpic.py tools/btview.py tools/btc64.py tools/btintro.py tools/make_events.py tools/btfont.py tools/btchrome.py
	$(PYTHON) tools/make_data.py

build/data/dunlist.inc build/data/dun02.bin: tools/make_dungeon.py tools/btlevel.py tools/btdungeon.py tools/bttext.py
	@mkdir -p build/data
	$(PYTHON) tools/make_dungeon.py

all: build/bt-mid.bin build/bank6full.bin
build/bank6full.bin: build/bt-mid.bin build/data/bank6.bin tools/join_bank6.py
	$(PYTHON) tools/join_bank6.py build
build/bt-mid.bin: source/main.s source/defs.s source/low.s source/mid.s source/party.s source/party2.s source/shop.s source/city.s source/sheet.s source/walk.s source/dungeon.s source/clock.s source/combat.s source/fight.s source/spells.s source/events.s source/chest.s source/wander.s source/ally.s source/foespell.s source/song.s source/impostor.s source/snd.s source/music.s source/musconv.s source/ovl.s source/unpack.s source/text.s source/bt.cfg build/data/c64text.inc build/data/mvg.inc build/data/icona.inc build/data/icona.inc build/data/tables.inc build/data/dunlist.inc build/data/music_data.inc build/data/music_convg.inc build/data/streets.inc build/data/ouch.inc build/data/guard.inc
	@mkdir -p build
	$(CA65) -g -t none -I build/data -I source --bin-include-dir build/data -o build/bt.o source/main.s
	$(LD65) -C source/bt.cfg -o build/bt build/bt.o -m build/bt.map --dbgfile build/bt.dbg
	@ls -l build/bt-low.bin build/bt-mid.bin build/bt-city.bin
# the test build: the same sources with -D LEGACY keeps the old OS-style text path (column wrap, old header and roster) that the simulator tests with the VDU text model use;
# the shipped build (above) has none of it
legacy: build/legacy/bt-mid.bin build/legacy/bank6full.bin
build/legacy/bank6full.bin: build/legacy/bt-mid.bin build/data/bank6.bin tools/join_bank6.py
	$(PYTHON) tools/join_bank6.py build/legacy
build/legacy/bt-mid.bin: source/main.s source/defs.s source/low.s source/mid.s source/party.s source/party2.s source/shop.s source/city.s source/sheet.s source/walk.s source/dungeon.s source/clock.s source/combat.s source/fight.s source/spells.s source/events.s source/chest.s source/wander.s source/ally.s source/foespell.s source/song.s source/impostor.s source/snd.s source/music.s source/musconv.s source/ovl.s source/unpack.s source/text.s source/bt.cfg build/data/c64text.inc build/data/mvg.inc build/data/icona.inc build/data/icona.inc build/data/tables.inc build/data/dunlist.inc build/data/music_data.inc build/data/music_convg.inc build/data/streets.inc build/data/ouch.inc build/data/guard.inc
	@mkdir -p build/legacy
	$(CA65) -g -D LEGACY -t none -I build/data -I source --bin-include-dir build/data -o build/legacy/bt.o source/main.s
	$(LD65) -C source/bt.cfg -o build/legacy/bt build/legacy/bt.o -m build/legacy/bt.map --dbgfile build/legacy/bt.dbg
build/z/low.z: build/bt-low.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
build/z/mid.z: build/bt-mid.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
build/z/andy.z: build/bt-mid.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py build/bt-andy.bin $@
build/z/andy2.z: build/bt-mid.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py build/bt-andy2.bin $@
build/z/bank6.z: build/bank6full.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
build/z/bank%.z: build/data/bank%.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
PACKED = build/z/low.z build/z/mid.z build/z/bank4.z build/z/bank5.z build/z/bank6.z
# the C64 intro (D3): data + model (tools/btanim.py), the 6502 player (source/intro.s: code at $0E00, data at $3000), packed parts that ride on the BANK4 / BANK6 files (tools/introlayout.py)
build/data/intro/ops.bin build/data/intro/tiles.bin build/data/intro/intro.inc: tools/btanim.py tools/music_conv.py tools/btintro.py tools/btc64.py
	$(PYTHON) tools/btanim.py -o
build/intro-code.bin build/intro-data.bin: source/intro.s source/intro.cfg build/data/intro/ops.bin
	$(CA65) -g -t none -I build/data/intro -I source --bin-include-dir build/data -o build/intro.o source/intro.s
	$(LD65) -C source/intro.cfg build/intro.o --dbgfile build/intro.dbg
build/z/tiles.z: build/data/intro/tiles.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
build/z/intro-code.z: build/intro-code.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
build/z/intro-data.z: build/intro-data.bin tools/btlz.py
	@mkdir -p build/z; $(PYTHON) tools/btlz.py $< $@
INTROZ = build/z/tiles.z build/z/intro-code.z build/z/intro-data.z
build/introlayout.inc: tools/introlayout.py build/z/bank4.z build/z/bank6.z $(INTROZ) build/data/intro/tiles.bin
	$(PYTHON) tools/introlayout.py
build/loadsteps.inc: tools/make_loadsteps.py tools/introlayout.py $(PACKED) $(INTROZ) build/bt-city.bin build/introlayout.inc
	$(PYTHON) tools/make_loadsteps.py
build/loader.bin: source/loader.s source/unpack.s source/loader.cfg build/data/title.bin build/loadsteps.inc build/introlayout.inc build/bt-mid.bin build/bt-p9.bin build/data/heroes.z build/z/andy.z build/z/andy2.z
	@mkdir -p build
	$(CA65) -g -t none -I build --bin-include-dir build/data --bin-include-dir build -o build/loader.o source/loader.s
	$(LD65) -C source/loader.cfg -o $@ build/loader.o --dbgfile build/loader.dbg

ssd: all build/loader.bin $(PACKED) $(INTROZ)
	$(PYTHON) tools/make_disc.py build/bt.ssd

test: all legacy build/musplay.bin
	$(PYTHON) tools/music_test.py
	$(PYTHON) tools/overlay_check.py
	$(PYTHON) tools/text_test.py
	$(PYTHON) tools/ui_test.py
	$(PYTHON) tools/ovl_test.py
	$(PYTHON) tools/wander_test.py
	$(PYTHON) tools/ally_test.py
	$(PYTHON) tools/foespell_test.py
	$(PYTHON) tools/save_test.py
	$(PYTHON) tools/groupspell_test.py
	$(PYTHON) tools/phase_test.py
	$(PYTHON) tools/queue_test.py
	$(PYTHON) tools/song_test.py
	$(PYTHON) tools/impostor_test.py
	$(PYTHON) tools/palette_test.py
	$(PYTHON) tools/chest_test.py
	$(PYTHON) tools/lz_test.py
	$(PYTHON) tools/view_test.py
	$(PYTHON) tools/intro_test.py -q
	$(PYTHON) tools/loc_test.py
	$(PYTHON) tools/cityq_test.py
	$(PYTHON) tools/dungeon_loop_test.py
	$(PYTHON) tools/sheet_test.py
	$(PYTHON) tools/defeat_test.py
	$(PYTHON) tools/hide_test.py
	$(PYTHON) tools/spelltarget_test.py
	$(PYTHON) tools/combattext_test.py
	$(PYTHON) tools/icon_test.py
	$(PYTHON) tools/credits_test.py
	$(PYTHON) tools/party_test.py
	$(PYTHON) tools/shop_test.py
	$(PYTHON) tools/city_test.py
	$(PYTHON) tools/dungeon_test.py
	$(PYTHON) tools/dungeon_event_test.py
	$(PYTHON) tools/levitation_test.py
	$(PYTHON) tools/c64_view_test.py
	$(PYTHON) tools/encounter_rate_test.py
	$(PYTHON) tools/bard_test.py
	$(PYTHON) tools/guild_test.py
	$(PYTHON) tools/spells_test.py
	$(PYTHON) tools/clock_test.py
	$(PYTHON) tools/encounter_test.py
	$(PYTHON) tools/events_test.py
	$(PYTHON) tools/initiative_test.py
	$(PYTHON) tools/fight_test.py

# the C64 music, stand-alone: the translated player (source/music.s) + the SID -> SN76489 converter (source/musconv.s)
music: build/music.ssd
build/data/music_data.inc: tools/make_music.py tools/btc64.py
	$(PYTHON) tools/make_music.py
build/data/music_conv.inc build/data/music_convg.inc: tools/music_conv.py tools/make_music.py
	$(PYTHON) tools/music_conv.py
build/musplay.bin: source/musplay.s source/music.s source/musconv.s source/musplay.cfg build/data/music_data.inc build/data/music_conv.inc
	@mkdir -p build
	$(CA65) -g -t none -I build/data -I source -o build/musplay.o source/musplay.s
	$(LD65) -C source/musplay.cfg -o $@ build/musplay.o -m build/musplay.map -Ln build/musplay.lbl
build/music.ssd: build/musplay.bin tools/make_bbc_ssd.py
	$(PYTHON) -c "import sys; sys.path.insert(0, 'tools'); from make_bbc_ssd import build_ssd; d = open('build/musplay.bin', 'rb').read(); open('$@', 'wb').write(build_ssd([('!BOOT', 0x1100, 0x1100, d)], title='BTMUSIC', boot_option=2)); print('wrote $@')"

clean:
	rm -rf build/bt* build/loader* build/data build/musplay* build/music.ssd

# --- Release zip: the port's own sources and tools as committed (git archive of HEAD), never a disc image or any of the original's data.
# The player builds the disc from their own C64 .d81 (README.md, "Building"). ---
ZIP := build/zip/Bards-Tale-BBC-source.zip
zip: $(ZIP)
$(ZIP):
	@mkdir -p build/zip && git archive --format=zip --prefix=bards-tale/ -o $@ HEAD
	@unzip -l $@ | tail -1

# --- The shared rad-tools rules (mk/port.mk: make check-release, make release, make publish TAG=vX.Y.Z) ---
RELEASE_NAME := Bards-Tale-BBC
RELEASE_ZIPS  = $(ZIP)
RELEASE_BUILD_CMD = $(MAKE) -B zip
-include $(RAD_TOOLS)/mk/port.mk
ifndef RAD_PORT_MK
release publish check-release:
	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
endif
