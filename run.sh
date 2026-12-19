#!/bin/bash -e
# Runs the BBC Master disc in b-em (model 10 = Master 128, autoboots).  Rebuilds the disc first if the sources changed.
# Tool paths: tools.cfg (copy of tools.cfg.tmpl).
cd "$(dirname "$0")"
[ -f tools.cfg ] && . ./tools.cfg
BEM=${BEM:-b-em}
make -s ssd
DISC="$PWD/build/bardstale.ssd"
[ -n "$BEM_DIR" ] && cd "$(eval echo $BEM_DIR)"
exec $BEM -m10 -disc "$DISC" -autoboot
