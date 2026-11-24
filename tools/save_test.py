#!/usr/bin/env python3
"""The saving throw (spells.s SAVE = Z80 check_flee_result / calc_defense_rating / calc_flee_speed) against an independent model, for every pair of the two 0..7 rolls, and its use by the
damage spells (full / half / no effect; a group spell saves per member)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
inc = open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read()
def tab(name): return int(re.search(name + r' = \$([0-9A-F]+)', inc).group(1), 16)

def machine(rolls):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    return t
def model(t, lvl, cls, speed, mon, defbon, gear2, r1, r2):
    r = min(lvl // 2, 18) + defbon
    r += t.cpu.m[tab('B4_PALAC') + min(lvl // 2, 15)] if cls == 7 else t.cpu.m[tab('B4_CLASSAC') + cls]
    r += (speed & 7) + (2 if gear2 else 0)
    L = r + r1 + 1
    A = ((mon if mon else 0x20) >> 3) + r2
    if A < L: return 'full'
    return 'resisted' if max(A - 4, 0) >= L else 'half'
seen = set(); total = 0
for lvl, cls, speed, mon in ((1, 0, 3, 5), (8, 6, 12, 40), (30, 7, 7, 100), (40, 3, 0, 0), (13, 7, 1, 17), (200, 2, 5, 90), (3, 10, 9, 64)):
    for r1 in range(8):
        for r2 in range(8):
            t = machine([r1, r2]); b = t.L['HEROES'] + 1 * CH
            t.cpu.m[b] = ord('A'); t.cpu.m[b + 0x23] = lvl & 255; t.cpu.m[b + 0x22] = lvl >> 8; t.cpu.m[b + 0x38] = cls; t.cpu.m[b + 0x12] = speed
            for k in range(8): t.cpu.m[b + 0x4F + 2 * k] = 0                  # no items
            t.poke('ftg', 0); t.cpu.m[t.L['GMON']] = mon
            t.cpu.m[t.L['pH']] = b & 255; t.cpu.m[t.L['pH'] + 1] = b >> 8
            t.call(t.L['SAVE']); c = t.cpu
            got = 'full' if c.c else ('half' if c.a == 1 else 'resisted')
            want = model(t, lvl, cls, speed, mon, 0, True, r1, r2)
            total += 1; seen.add(got)
            if got != want: bad += 1; print('FAIL', lvl, cls, speed, mon, r1, r2, got, want)
n += total
check(seen == {'full', 'half', 'resisted'}, 'all three outcomes occur: %r' % seen)
# the damage spells: a resisted single-foe spell does nothing, a full one hurts, a half one does half (SPDMG1: one d4-roll per level, then the saving throw's two rolls)
def one(rolls, lvl=3, hp=60):
    t = machine(rolls); b = t.L['HEROES'] + CH; m = t.cpu.m
    for off, val in ((0x41, 5), (0x23, lvl), (0x22, 0), (0x38, 3), (0x12, 0)): m[b + off] = val
    m[b] = ord('A'); m[b + 0x4F] = 0
    m[t.L['GCNT']] = 1; m[t.L['GMON']] = 90; m[t.L['GHP']] = hp
    for g in range(1, 4): m[t.L['GCNT'] + g] = 0
    t.poke('fh', 1); t.poke('spparam', 1); t.poke('encon', 1)
    v = sim_bt.run_program(t, [' ', ' '], start=t.L['SPDMG1'])
    return m[t.L['GHP']], v.transcript()
# 3 levels, each 1 d4 (D4 = rnd & 3 + 1: roll 3 -> 4): 12 points.  Hero level 3, class 3, speed 0, no gear item, monster 90: pick the roll pairs from the model
t0 = machine([]); outs = {}
for r1 in range(8):
    for r2 in range(8): outs.setdefault(model(t0, 3, 3, 0, 90, 0, True, r1, r2), (r1, r2))
check(set(outs) == {'full', 'half', 'resisted'}, 'this hero / monster pair has all three outcomes: %r' % sorted(outs))
hpf, tx = one([3, 3, 3, *outs['full']]); check(hpf == 60 - 12 and ' it for 12 points of damage' in tx, 'full effect: 12 points (%d)' % hpf)
hph, tx = one([3, 3, 3, *outs['half']]); check(hph == 60 - 6 and ' it for 6 points of damage' in tx, 'a partial save: half the damage, 6 points (%d)' % hph)
hpn, tx = one([3, 3, 3, *outs['resisted']]); check(hpn == 60 and 'no effect' in tx, 'resisted: nothing happens: %r' % tx[-50:])

# a group spell saves per member: SPDMGG, 4 members, spparam 1 d4 each (roll 3 -> 4 points of damage), then the two saving rolls per member
def grp(members):
    rolls = []
    for o in members: rolls += [3, *outs[o]]
    t = machine(rolls); b = t.L['HEROES'] + CH; m = t.cpu.m
    for off, val in ((0x41, 5), (0x23, 3), (0x22, 0), (0x38, 3), (0x12, 0)): m[b + off] = val
    m[b] = ord('A'); m[b + 0x4F] = 0
    m[t.L['GCNT']] = len(members); m[t.L['GMON']] = 90
    for g in range(1, 4): m[t.L['GCNT'] + g] = 0
    for i in range(len(members)): m[t.L['GHP'] + i] = 60
    t.poke('fh', 1); t.poke('spparam', 1); t.poke('encon', 1)
    v = sim_bt.run_program(t, [' ', ' '], start=t.L['SPDMGG'])
    return list(m[t.L['GHP']:t.L['GHP'] + len(members)]), v.transcript()
hps, tx = grp(['full', 'half', 'resisted', 'full'])
check(hps == [56, 58, 60, 56], 'each member of a group saves for itself: %r' % hps)
check(tx.count('One repelled the spell!') == 1 and tx.count('One is ') == 3, 'a line for each member (EA4 L6770): one repelled, three hit: %r' % tx[-60:])
print('save test: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
