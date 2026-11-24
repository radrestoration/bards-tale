#!/usr/bin/env python3
"""A dungeon view captured from the real C64 game (VICE, 2026-11-16: Harkyn's Castle, level 9, square (0, 0) facing north, torch lit; tools/fixtures/c64_castle1_view.npy = the
88 x 44 two-bit pixels of the view window) against this port's renderer.  Facts it pins down: the Castle uses the wall-piece set NM06 (not the first set), the window uses pixel values
2 (blue) and 3 (white) with a black background (no ceiling / floor fill) and the game's normal colours.  Known gap (NOT a pass criterion to widen): the C64 also draws a wall strip at
the right edge (columns 34..43, rows 20..67) that this port's piece selection leaves out."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btdungeon, btc64, dungeon_test as dt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
W = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'c64_castle1_view.npy'))
disc = btc64.Disc(); D = btdungeon.Dungeon(9)
canvas, pieces = btdungeon.draw_view(D, 0, 0, 0)
res = {}
for k in range(4):
    o = btc64.compose([btc64.walls(disc, k)[(btc64.EMAP[e], pos)] for pos, e in pieces])[0::2, 0::4]
    res[k] = (float((o == W).mean()), np.nonzero(o != W))
print('piece sets against the real capture:', {k: round(100 * v[0], 1) for k, v in res.items()})
check(res[1][0] >= 0.88, 'the Castle set (NM06 = set 1) matches the real view: %.1f%%' % (100 * res[1][0]))
check(all(res[k][0] < 0.80 for k in (0, 2, 3)), 'the other sets do not: %r' % {k: round(100 * res[k][0], 1) for k in (0, 2, 3)})
ys, xs = res[1][1]
check(len(xs) == 0 or (xs.min() >= 34 and ys.min() >= 20 and ys.max() <= 67), 'all differences lie in the known right-edge strip: columns %d..%d rows %d..%d' % (xs.min(), xs.max(), ys.min(), ys.max()))
check(btc64.C64_POOL_OF_GROUP[0] == 1, 'the exporter maps the Cellars / Castle / Kylearan group to set 1')
# the 6502 renderer (DVIEW with the exported level 9) gives the same pixels as the model
t = dt.dun_machine(9)
for nm, v in (('dx', 0), ('dy', 0), ('dface', 0), ('dlight', 5)): t.poke(nm, v)
t.call(t.L['DVIEW']); got = t.decode()[16:16 + 176, 8:8 + 176]
want = btc64.compose([btc64.walls(disc, 1)[(btc64.EMAP[e], pos)] for pos, e in pieces])
check(np.array_equal(got, want), 'the 6502 view equals the model for the Castle view (%d pixels differ)' % int((got != want).sum()))
check(int((got[0::2, 0::4] == W).sum()) / W.size >= 0.88, 'and so matches the real capture too')
print('c64 view: %d checks' % n); print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
