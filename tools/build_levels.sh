#!/bin/bash -e
# Assemble the upstream main image and the 16 dungeon overlays with SjASMPlus (path in tools.cfg: SJASMPLUS=...), writing upstream/recompile/ (git-ignored there).
# Also checks that the rebuilt main image equals the original memory dump, the repo's own claim.
cd "$(dirname "$0")/.."
[ -f tools.cfg ] && . ./tools.cfg
SJ=${SJASMPLUS:-sjasmplus}
cd upstream; mkdir -p recompile
$SJ --syntax=abF --msg=err BT_main.asm >/dev/null
cmp recompile/bt.bin original/game_5B00-FFFF.mem && echo "main image: identical to the original dump"
for n in 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17; do
  $SJ --syntax=abF --msg=err --sym=recompile/level_$n.sym levels/level_$n/build_level_$n.asm >/dev/null
done
echo "levels: $(ls recompile/level_*.bin | wc -l) images, $(ls recompile/level_*.sym | wc -l) symbol files"
