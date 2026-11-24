#!/usr/bin/env python3
"""The dungeon's key loop as the C64's (nm02 LAE39): the square is processed again after every action, the stairs are asked on arrival and after a
step / turn but not after a bump ($F9), "OUCH!" on the first bump since a step / turn ($D2, LB744) and its pixels, the stuck square's step that goes
nowhere, the beep of a secret door, the per-step wandering creature (1 in 128 after the 1 in 64 fight roll, LAEE2), Y / N only at the stairs."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt, btdungeon
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
def stub(t, name, log, carry=0):
    def f(c): log.append((name, c.x)); c.c = carry
    t.cpu.traps[t.L[name]] = f; t.cpu.m[t.L[name]] = 0x60
def enter(keys, filt=sim_bt.no_stairs):
    t = sim_bt.BT(); t.keyfilter = filt; log = []
    stub(t, 'BEEP', log); stub(t, 'OUCH', log)
    v = sim_bt.run_program(t, dt.tavern_wine_keys(keys)[0])
    return t, v, log
def asks(v): return v.transcript().replace('\r', ' ').count('Do you wish to take them')
waiting = lambda t: sim_bt.in_routine(t, t.L['DSTAIRS'], t.L['DTAKE'])

D = btdungeon.Dungeon(2); nw, sw, ew, ww = D.walls(0, 0); codes = (nw, ew, sw, ww)
wallf = [f for f, w in enumerate(codes) if w == 1][0]; openf = [f for f, w in enumerate(codes) if w == 0][0]
turn = lambda f: ['L'] * f
# arrival on the Cellars' stairs (0, 0): asked at once
t, v, log = enter([], None)
check(asks(v) == 1 and waiting(t), 'asked on arrival: %d' % asks(v))
# Y / N only: other keys are ignored
t, v, log = enter(['L', 'I', 'J'], None)
check(waiting(t) and t.peek('dface') == 0, 'only Y / N answer the stairs (still asking, still facing north)')
# a turn asks again; a bump does not
t, v, log = enter(['N', 'L', 'N'], None)
check(asks(v) == 2 and not waiting(t), 'a turn asks again: %d' % asks(v))
ks = ['N'] + sum([['L', 'N'] for _ in range(wallf)], []) + ['I', 'I']
t, v, log = enter(ks, None)
nask = asks(v)
check(nask == 1 + wallf and not waiting(t), 'a bump does not ask again (%d asks for %d turns)' % (nask, wallf))
# OUCH: once until a step / turn; the wall beep every time
ouch = [e for e in log if e[0] == 'OUCH']; wb = [e for e in log if e == ('BEEP', 2)]
check(len(ouch) == 1 and len(wb) == 2, 'two bumps: OUCH %d, wall beeps %d' % (len(ouch), len(wb)))
t, v, log = enter(ks + ['L', 'J', 'I'])
check(len([e for e in log if e[0] == 'OUCH']) == 2, 'after a turn the next bump says OUCH again')
# the stuck square: the step goes nowhere, no beep, no OUCH, the encounter roll happens
def stuck(t): t.poke('dstuck', 1); t.poke('encon', 1); return 'I'
t = sim_bt.BT(); t.keyfilter = sim_bt.no_stairs; log = []
stub(t, 'BEEP', log); stub(t, 'OUCH', log); stub(t, 'ENCROLL', log); stub(t, 'DWANDER', log)
v = sim_bt.run_program(t, dt.tavern_wine_keys(turn(openf) + [stuck])[0])
check((t.peek('dx'), t.peek('dy')) == (0, 0), 'stuck: no move')
check(not [e for e in log if e[0] == 'OUCH' or e in (('BEEP', 2), ('BEEP', 3))] and ('ENCROLL', log[-1][1]) in log, 'stuck: no beep / OUCH, the encounter roll: %r' % log)
# a secret door (wall code 3) passed with K beeps like a door (nm02 $AEAD: cmp #3 -> $AEA7)
# (level 2 has none: the open side of (0, 0) is made one in RAM after the level is loaded; the step only reads the wall code of the party's square)
SHIFT = {0: 0, 1: 4, 2: 2, 3: 6}                      # facing -> bit position (north, south, east, west planes as btdungeon.walls)
def put(t):
    a = 0x6000 + 0 * 22 + 0; t.cpu.m[a] = (t.cpu.m[a] & ~(3 << SHIFT[openf]) & 255) | (3 << SHIFT[openf])
    t.poke('dface', (openf - 1) & 3); return 'L'       # (the turn redraws: the wall codes ahead are read by the view scan)
t, v, log = enter([put, 'K'])
check(('BEEP', 3) in log and (t.peek('dx'), t.peek('dy')) != (0, 0), 'secret door: the door beep and the step %r' % log)
# OUCH's pixels: over the view, non-zero pixel pairs replace, 2 x 2 per C64 line / 4 Mode 1 pixels per C64 pixel
inc = open(os.path.join(sim_bt.B, 'data', 'ouch.inc')).read()
import re
pics = {}
for k in range(3):
    data = [int(b, 16) for b in re.search(r'OUCH%d: \.byte ([^\n]+)' % k, inc).group(1).replace('$', '').split(',')]
    g = {nm: int(re.search(r'OUCH%d_%s = (\d+)' % (k, nm), inc).group(1)) for nm in 'WHXY'}
    pics[k] = (data, g)
t = dt.dun_machine(2)
for nm, val in (('dx', 0), ('dy', 0), ('dface', wallf), ('dlight', 5)): t.poke(nm, val)
t.call(t.L['DVIEW']); before = t.decode()[16:16 + 176, 8:8 + 176].copy()
vs = []
def osb(c): vs.append(c.a); c.x = 0xCA; c.y = 0x55              # (OSBYTE 19: the waits; junk in X and Y as the real OS)
t.cpu.traps[0xFFF4] = osb; t.cpu.m[0xFFF4] = 0x60
t.call(t.L['OUCH']); got = t.decode()[16:16 + 176, 8:8 + 176]
want = before.copy()
for k in (2, 1, 0):
    data, g = pics[k]
    for c in range(g['W']):
        for r in range(g['H']):
            b = data[c * g['H'] + r]
            for i in range(4):
                p = (b >> (6 - 2 * i)) & 3
                if p:
                    y0 = (g['Y'] + r) * 2; x0 = ((g['X'] + c) * 4 + i) * 4
                    want[y0:y0 + 2, x0:x0 + 4] = p
check(np.array_equal(want, got), 'OUCH pixels: %d differ' % int((want != got).sum()))
check(t.peek('drawmode') == 0, 'drawmode back to OR')
check(vs == [19] * 20, 'the waits: 4 + 16 vsyncs (%d)' % len(vs))
# the per-step rolls: 1 in 64 a fight, else 1 in 128 a wandering creature
t = dt.dun_machine(2); log = []
stub(t, 'DFIGHT', log); stub(t, 'DWANDER', log); t.poke('encon', 1)
for i in range(25600): t.call(t.L['DENC'])
nf = sum(1 for e in log if e[0] == 'DFIGHT'); nw_ = sum(1 for e in log if e[0] == 'DWANDER')
check(300 <= nf <= 500 and 120 <= nw_ <= 280, 'per step: %d fights (400 expected), %d wandering creatures (197 expected) in 25600' % (nf, nw_))
print('per step: %d fights, %d wandering creatures in 25600 steps' % (nf, nw_))
print('dungeon loop: %d checks' % n)
print('FAILURES:', bad)
sys.exit(1 if bad else 0)
