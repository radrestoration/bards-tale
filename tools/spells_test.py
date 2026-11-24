#!/usr/bin/env python3
"""Spells (first slice): code lookup, class / level / spell point checks, healing and curing, damage to one foe and to a whole group."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def mk(seed=1):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    t.poke('rnd0', seed & 255); t.poke('rnd1', 1); return t
def hp(t, s, off=0x33): b = t.L['HEROES'] + s * CH; return t.cpu.m[b + off - 1] << 8 | t.cpu.m[b + off]
def setb(t, s, off, v): t.cpu.m[t.L['HEROES'] + s * CH + off] = v
def caster(t, s=1, conj=5, lvl=5, sp=30):
    setb(t, s, 0x41, conj); setb(t, s, 0x23, lvl); setb(t, s, 0x36, 0); setb(t, s, 0x37, sp)
def cast(t, code, extra=(), combat=0, hero=1):
    if combat: return sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r'] + list(extra), hero)     # in a fight: chosen at command time, cast on the hero's turn
    t.poke('fh', hero); t.poke('incombat', combat)
    keys = list(code) + ['\r'] + list(extra) + [' ', ' ']
    return sim_bt.run_program(t, keys, start=t.L['SPCAST'])
def sp(t, s=1): return hp(t, s, 0x37)

# bad codes and checks
t = mk(); caster(t); v = cast(t, 'XXXX'); check('Try again' in v.transcript(), 'unknown code')
t = mk(); caster(t); v = cast(t, 'WO'); check('Try again' in v.transcript(), 'short code')
t = mk(); caster(t, conj=1); v = cast(t, 'WOHL'); check('knowest not' in v.transcript() and sp(t) == 30, 'level 1 cannot cast a level 2 spell')
t = mk(); caster(t, sp=3); v = cast(t, 'WOHL'); check('Not enough spell points' in v.transcript() and sp(t) == 3, 'not enough spell points')
t = mk(); caster(t); v = cast(t, 'ARFI'); check('Not a field spell' in v.transcript() and sp(t) == 30, 'a combat spell outside a fight')
t = mk(); caster(t); v = cast(t, 'TRZP', combat=1); check('Not a combat spell' in v.transcript(), 'a field-only spell in a fight')
t = mk(); caster(t); setb(t, 1, 0x42, 5); v = cast(t, 'SCSI'); check('not in this version' not in v.transcript() and 'You face' in v.transcript() and sp(t) == 28, 'SCSI (all 79 spells are ported now): cast, 2 points')
# word of healing: 2 d4 on one hero, capped at the maximum; costs 4
for seed in range(1, 9):
    t = mk(seed); caster(t); setb(t, 2, 0x32, 0); setb(t, 2, 0x33, 10); setb(t, 2, 0x30, 0); setb(t, 2, 0x31, 40)
    v = cast(t, 'WOHL', extra=['2'])
    check(12 <= hp(t, 2) <= 18 and sp(t) == 26, 'WOHL seed %d: hp %d sp %d' % (seed, hp(t, 2), sp(t)))
t = mk(); caster(t); setb(t, 2, 0x32, 0); setb(t, 2, 0x33, 39); setb(t, 2, 0x30, 0); setb(t, 2, 0x31, 40); cast(t, 'WOHL', extra=['2']); check(hp(t, 2) == 40, 'heal caps at the maximum')
# a dead hero gets no hit points from a plain heal; flesh restore (cures) does not raise either
t = mk(); caster(t); setb(t, 2, 0x3E, 3); setb(t, 2, 0x32, 0); setb(t, 2, 0x33, 0); cast(t, 'WOHL', extra=['2']); check(hp(t, 2) == 0 and t.cpu.m[t.L['HEROES'] + 2 * CH + 0x3E] == 3, 'WOHL does not heal the dead')
# flesh anew (the whole party, 6 dice + cures) / beyond death (raises the dead)
t = mk(); caster(t, conj=7, lvl=7, sp=40)
for s in range(2, 5): setb(t, s, 0x32, 0); setb(t, s, 0x33, 5); setb(t, s, 0x30, 1); setb(t, s, 0x31, 0)
setb(t, 3, 0x3E, 1)
cast(t, 'FLAN'); check(all(hp(t, s) > 5 for s in range(2, 5)) and t.cpu.m[t.L['HEROES'] + 3 * CH + 0x3E] == 0 and sp(t) == 28, 'FLAN heals the party and cures poison')
# damage in a fight
def fight_t(seed):
    t = mk(seed); t.poke('dunder', 0); t.poke('c_copy', 0); t.call(t.L['GENENC']); return t
def foes(t):
    L = t.L; g = list(t.cpu.m[L['GCNT']:L['GCNT'] + 4]); out = []
    for i in range(4):
        out.append(list(t.cpu.m[L['GHP'] + 100 * i:L['GHP'] + 100 * i + g[i]]))
    return g, out
hit1 = hitg = 0
for seed in range(1, 25):
    t = fight_t(seed); caster(t); g0, h0 = foes(t); s0 = sp(t)
    v = cast(t, 'ARFI', combat=1, extra=['A', 'A'])
    g1, h1 = foes(t)
    check(sp(t) == s0 - 3, 'ARFI costs 3 (seed %d: %d)' % (seed, sp(t)))
    if sum(g1) < sum(g0) or sum(map(sum, h1)) < sum(map(sum, h0)): hit1 += 1
    check(sum(map(sum, h1)) <= sum(map(sum, h0)), 'ARFI never heals foes')
check(hit1 >= 20, 'ARFI hurt the foes in %d of 24 fights' % hit1)
for seed in range(1, 25):
    t = fight_t(seed); caster(t); g0, h0 = foes(t)
    v = cast(t, 'WAST', combat=1, extra=['A', 'A'])
    g1, h1 = foes(t)
    check(sp(t) == 25 and 'casts a spell at ' in v.transcript() and ('One is ' in v.transcript() or 'One repelled' in v.transcript()), 'WAST seed %d sp %d' % (seed, sp(t)))   # (C64 EA4 L66D5 / L6770: a line per member)
    check(all(len(h1[i]) == g1[i] for i in range(4)), 'hit point lists match the counts (seed %d: %s %s)' % (seed, g1, [len(x) for x in h1]))
    check(sum(g1) <= sum(g0), 'WAST never adds foes')
    if sum(g1) < sum(g0) or sum(map(sum, h1)) < sum(map(sum, h0)): hitg += 1
check(hitg >= 20, 'WAST hurt the foes in %d of 24 fights' % hitg)

# light (family 5): visible distance, timed duration, the secret-door sight
for code, rng, dur, spc in (('MAFL', 3, 40, 2), ('LERE', 4, 60, 5), ('GRRE', 5, 80, 7)):
    for seed in range(1, 6):
        t = mk(seed); caster(t, lvl=7, sp=30); t.poke('dlight', 1)
        v = cast(t, code, extra=[]); check(t.peek('dlight') == rng and dur <= t.peek('eff1f') <= dur + 15 and sp(t) == 30 - spc, '%s seed %d: dist %d light %d sp %d' % (code, seed, t.peek('dlight'), t.peek('eff1f'), sp(t)))
t = mk(); caster(t, lvl=7, sp=30); cast(t, 'LERE'); check(60 <= t.peek('eff28') <= 76, 'LERE also shows secret doors (%d)' % t.peek('eff28'))
t = mk(); caster(t, lvl=7, sp=30); setb(t, 1, 0x40, 4); t.poke('dlight', 1); cast(t, 'CAEY'); check(t.peek('eff1f') == 255 and t.peek('dlight') == 5, 'CAEY: permanent light')
t = mk(); caster(t, conj=1, lvl=1, sp=30); cast(t, 'MAFL', combat=1); check(t.peek('dlight') == 3, 'light also works in a fight (type bit 3)')

# (U)se an item: the torch (id 1, effect $B0) lights and is used up; a lamp (id 2) lasts; unusable items are refused
def give(t, s, slot, item, state=0):
    for k in range(8): setb(t, s, 0x50 + 2 * k, 0); setb(t, s, 0x51 + 2 * k, 0)
    setb(t, s, 0x50 + 2 * slot, state); setb(t, s, 0x51 + 2 * slot, item)
def inv(t, s, slot): b = t.L['HEROES'] + s * CH + 0x50 + 2 * slot; return t.cpu.m[b], t.cpu.m[b + 1]
def use(t, key, combat=0, hero=1):
    t.poke('fh', hero); t.poke('incombat', combat)
    return sim_bt.run_program(t, [key, ' ', ' '], start=t.L['USEITEM'])
t = mk(); give(t, 1, 0, 1); t.poke('dlight', 1); v = use(t, '1')
check(t.peek('dlight') == 2 and 28 <= t.peek('eff1f') <= 43 and inv(t, 1, 0) == (0, 0) and 'makes a light' in v.transcript(), 'torch: light %d dist %d inv %s' % (t.peek('eff1f'), t.peek('dlight'), inv(t, 1, 0)))
t = mk(); give(t, 1, 3, 2, 1); t.poke('dlight', 1); use(t, '4'); check(t.peek('dlight') == 2 and 36 <= t.peek('eff1f') <= 51 and inv(t, 1, 3) == (0, 0), 'the lamp lights and is used up too (effect $31 >= $30)')
# an item with a spell below $30 (id 75, effect $91 = WOHL): heals the chosen hero, survives 63 times in 64
kept = 0
for seed in range(1, 40):
    t = mk(seed); give(t, 1, 0, 75, 1); setb(t, 2, 0x32, 0); setb(t, 2, 0x33, 10); setb(t, 2, 0x30, 0); setb(t, 2, 0x31, 40)
    t.poke('fh', 1); t.poke('incombat', 0); sim_bt.run_program(t, ['1', '2', ' ', ' '], start=t.L['USEITEM'])
    check(12 <= hp(t, 2) <= 18, 'healing item seed %d: hp %d' % (seed, hp(t, 2)))
    kept += inv(t, 1, 0) == (1, 75)
check(kept >= 36, 'the item survives almost always (%d of 39)' % kept)
t = mk(); give(t, 1, 0, 3); v = use(t, '1'); check("can't use" in v.transcript() and inv(t, 1, 0) == (0, 3), 'a sword cannot be used')
t = mk(); v = use(t, '5'); check(t.peek('eff1f') == 0, 'an empty slot does nothing')
# the combat menu offers (U)se an item and spends the turn
t = mk(); give(t, 1, 0, 75, 1); setb(t, 2, 0x32, 0); setb(t, 2, 0x33, 10); setb(t, 2, 0x30, 0); setb(t, 2, 0x31, 40)
t.poke('fh', 1); t.poke('incombat', 1)
v = sim_bt.run_program(t, ['U', '1', '2'], start=t.L['CMDASK'])
check('(U)se an item' in v.transcript() and hp(t, 2) == 10 and t.cpu.m[t.L['cmd'] + 1] == 3 and t.cpu.m[t.L['cgrp'] + 1] == 0x82, 'combat menu: the harp and its target ($80 + the slot) are only recorded (use_item at command time)')
t.poke('fh', 1); v = sim_bt.run_program(t, [' '], start=t.L['HACT'])
check(12 <= hp(t, 2) <= 18 and 'casts a spell' in v.transcript(), "... and used on the hero's turn (hp %d)" % hp(t, 2))
# timed states: compass, levitation, shield, eye
for code, var, lo, hi, who in (('MACO', 'eff21', 41, 56, 0x41), ('LEVI', 'eff20', 21, 36, 0x41)):
    t = mk(); caster(t, lvl=7, sp=30); cast(t, code); check(lo <= t.peek(var) <= hi, '%s: %s = %d' % (code, var, t.peek(var)))
t = mk(); caster(t, lvl=7, sp=30); setb(t, 1, 0x42, 5); cast(t, 'MYSH'); check(41 <= t.peek('eff23') <= 56, 'MYSH: shield %d' % t.peek('eff23'))
t = mk(); caster(t, lvl=7, sp=30); setb(t, 1, 0x42, 7); cast(t, 'YMCA'); check(t.peek('eff23') == 255, 'YMCA: permanent shield')
for code, eye, lo in (('LOTR', 0, 21), ('SESI', 2, 61)):
    t = mk(); caster(t, lvl=7, sp=30); setb(t, 1, 0x40, 7); cast(t, code); check(lo <= t.peek('eff22') <= lo + 15 and t.peek('eyetype') == eye, '%s: eye %d type %d' % (code, t.peek('eff22'), t.peek('eyetype')))
t = mk(); caster(t, lvl=7, sp=30); setb(t, 1, 0x42, 7); cast(t, 'AREN'); check(t.peek('eyetype') == 1, 'AREN type 1')
print('spells: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
