#!/usr/bin/env python3
"""Levitation in the dungeon (Z80 handle_move_key / process_cell_features): key E on a shaft square (feature $40) works only while the levitation spell lasts, key D (feature $20)
without it hurts every hero (daypart + 1 points); the direction follows the level's stairs flag; a trap springs only 1 time in 4 while levitating (and stays armed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs   # (the C64 asks about stairs on arrival and after every step / turn: answered N unless the script says Y / N)
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

def shaft(feat, carpet, key, stairflag=None, daypart=0):
    """in the Cellars (level 2, arrival (0, 0)): put `feat` on the party's square, set the levitation timer, press `key`"""
    def prep(t):
        m = t.cpu.m; cell = 0x6000 + 484 + t.peek('dy') * 22 + t.peek('dx'); m[cell] |= feat
        t.poke('eff20', carpet); t.poke('c_copy', daypart)
        if stairflag is not None: m[0x6000 + 1608 + 3] = stairflag
        return key
    keys, _ = dt.tavern_wine_keys([prep])
    t = sim_bt.BT(); v = sim_bt.run_program(t, keys)
    return t, v

def loaded(v, n): return any('*LOAD DUN%02d 6000' % n in c for c in v.oscli)
H = lambda t: [t.cpu.m[t.L['HEROES'] + s * 0x65 + 0x32] << 8 | t.cpu.m[t.L['HEROES'] + s * 0x65 + 0x33] for s in range(1, 7)]

# E: needs levitation and a $40 square
t, v = shaft(0x40, 0, 'E'); check(not loaded(v, 3) and t.peek('dunder') == 1, 'E without levitation does nothing')
t, v = shaft(0, 5, 'E');    check(not loaded(v, 3) and t.peek('dunder') == 1, 'E on an ordinary square does nothing')
t, v = shaft(0x40, 5, 'E', stairflag=0); check(t.peek('dunder') == 0, 'E with levitation, stairs flag 0: back out (level 2 is the first floor)')
t, v = shaft(0x40, 5, 'E', stairflag=1); check(loaded(v, 3), 'E with levitation, stairs flag 1: on to the next floor')
# D: needs a $20 square; without levitation every hero is hurt by daypart + 1
base = H(sim_bt.BT()) if False else None
t0, _ = shaft(0, 0, 'x'); h0 = H(t0)
t, v = shaft(0x20, 0, 'D', stairflag=0, daypart=0); h = H(t)
check(loaded(v, 3), 'D (stairs flag 0): on to the next floor')
check([a - b for a, b in zip(h0, h)] == [1] * 6, 'D without levitation hurts every hero by daypart + 1 = 1: %r -> %r' % (h0, h))
t, v = shaft(0x20, 0, 'D', stairflag=0, daypart=4); h = H(t)
check([a - b for a, b in zip(h0, h)] == [5] * 6, 'daypart 4: 5 points each: %r' % [a - b for a, b in zip(h0, h)])
t, v = shaft(0x20, 7, 'D', stairflag=0); h = H(t)
check(loaded(v, 3) and h == h0, 'D with levitation: no damage')
t, v = shaft(0x20, 0, 'D', stairflag=1); check(t.peek('dunder') == 0, 'D with stairs flag 1: the other way (back out)')
t, v = shaft(0, 0, 'D'); check(not loaded(v, 3) and H(t) == h0, 'D on an ordinary square: nothing, no damage')
# traps: always spring on foot, 1 in 4 while levitating (bit kept when it does not)
sp = {0: 0, 5: 0}; kept = {0: 0, 5: 0}
for carpet in (0, 5):
    for seed in range(1, 201):
        t = dt.dun_machine(2); m = t.cpu.m
        t.poke('dx', 3); t.poke('dy', 4); t.poke('dface', 0); t.poke('dunder', 1); t.poke('c_copy', 0); t.poke('dleave', 0); t.poke('encon', 0)
        t.poke('eff20', carpet); t.poke('rnd0', seed & 255); t.poke('rnd1', (seed >> 8) | 1)
        cell = 0x6000 + 484 + 4 * 22 + 3; m[cell] = 0x10
        v = sim_bt.run_program(t, ['R'] * 8, start=t.L['DFEATURES'])
        if m[cell] & 0x10: kept[carpet] += 1
        else: sp[carpet] += 1
check(sp[0] == 200 and kept[0] == 0, 'on foot a trap always springs (%d / 200)' % sp[0])
check(20 <= sp[5] <= 85 and kept[5] == 200 - sp[5], 'levitating: about 1 in 4 spring (%d / 200), the others stay armed (%d)' % (sp[5], kept[5]))
print('levitation: %d checks' % n); print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
