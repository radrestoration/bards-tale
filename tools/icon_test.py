#!/usr/bin/env python3
"""The active-spell icons (C64 EA4 $70C1..$71BE; clock.s ICONTICK): the strip in the message panel's rows 21-23 holds the torch (light, eff1f), levitation (eff20), the
compass (eff21, by facing), the eye (eff22), the shield (eff23), 3 cells each from column 24.  Checked pixel for pixel against the C64's pictures on the disc (each
multicolour pixel two Mode 1 pixels, its value the logical colour), the frames' order (torch 3, levitation 5, eye 6 with its own times), clearing when a spell ends,
nothing while the shop's wide window is up, and all again after the frame is redrawn."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btc64
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
ea4 = btc64.Disc().ea4
r4 = lambda a: ea4[a - 0x4000 + 2]
def c64icon(addr, lines):
    img = np.zeros((lines, 24), np.uint8)
    for l in range(lines):
        for b in range(3):
            v = r4(addr + 3 * l + b)
            for p in range(4): img[l, b * 8 + p * 2: b * 8 + p * 2 + 2] = (v >> (6 - 2 * p)) & 3
    return img
COL = [24, 27, 30, 33, 36]; TOP = [1, 5, 4, 6, 4]; LINES = [21, 14, 16, 11, 16]
def frame_addr(icon, f):
    return [0x99A6 + 64 * f, 0x9A66 + 48 * f, 0x9B56 + 48 * f, 0x9C46 + 32 * f, 0x9C16][icon]
def strip(t, icon):
    img = t.decode()
    return img[168:192, COL[icon] * 8: COL[icon] * 8 + 24]
def want(icon, f):
    w = np.zeros((24, 24), np.uint8); w[TOP[icon]:TOP[icon] + LINES[icon]] = c64icon(frame_addr(icon, f), LINES[icon]); return w
def machine():
    t = sim_bt.BT(real=True); t.poke('widemode', 0); return t
def eff(t, icon, v): t.cpu.m[t.L['eff1f'] + icon] = v
# every icon, its first frames
t = machine()
for i in range(5): eff(t, i, 5)
t.poke('face', 2)
t.call(t.L['ICONTICK'])
check((strip(t, 0) == want(0, 1)).all(), 'the torch (frame 1 after one tick: EA4 $70DB steps first)')
check((strip(t, 1) == want(1, 1)).all(), 'levitation (frame 1)')
check((strip(t, 2) == want(2, 2)).all(), 'the compass facing south: its third picture (L999E[2])')
check((strip(t, 3) == want(3, 1)).all(), 'the eye (frame 1)')
check((strip(t, 4) == want(4, 0)).all(), 'the shield')
for k in range(2): t.call(t.L['ICONTICK'])
check((strip(t, 0) == want(0, 0)).all() and (strip(t, 1) == want(1, 3)).all(), 'three ticks on: torch frame 0 (of 3), levitation frame 3 (of 5)')
# the eye: frame 1 lasts 18 ticks (L9998)
t = machine(); eff(t, 3, 5)
seen = []
for k in range(25):
    t.call(t.L['ICONTICK']); seen.append(next(f for f in range(6) if (strip(t, 3) == want(3, f)).all()))
check(seen[:20] == [1] * 18 + [2, 3], 'the eye\'s frame times (1, 18, 1, 1, 2, 1): %r' % seen)
# a spell ends: its box is cleared; the others stay
t = machine()
for i in range(5): eff(t, i, 5)
t.call(t.L['ICONTICK']); eff(t, 4, 0); t.call(t.L['ICONTICK'])
check(not strip(t, 4).any() and strip(t, 2).any(), 'the shield gone: its box cleared, the compass stays')
# the wide window (shop lists): nothing drawn; back on the panel (DRAWCHROME sets idirty) all of it again
t = machine(); eff(t, 4, 5); t.poke('widemode', 1); t.call(t.L['ICONTICK'])
check(not strip(t, 4).any(), 'nothing while the wide window is up')
t.poke('widemode', 0); t.call(t.L['ICONTICK'])
check((strip(t, 4) == want(4, 0)).all(), 'drawn when the panel is back')
# the panel's text window ends at row 20 now: in the street, a cast prompt and its answer leave the strip alone (the simulator's key wait never times out:
# no clock ticks - the icons are drawn once by hand)
t = sim_bt.BT(real=True)
sim_bt.run_program(t, [' ', 'E'])
for i in range(5): eff(t, i, 200)
t.call(t.L['ICONTICK'])
before = t.decode()[168:192].copy()
sim_bt.run_program(t, ['1', 'M', 'A', 'F', 'L', '\r', ' ', ' '], start=t.L['FIELDCAST'])
img = t.decode()
check(img[24:160, 192:310].any() and (img[168:192] == before).all() and before[:, 192:310].any(), 'in the street: the prompt and its answer stay above the strip')
print('icons: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
