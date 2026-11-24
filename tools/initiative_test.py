#!/usr/bin/env python3
"""Combat order: HINIT (calc_combat_initiative) per class, and ROUND asks every hero first, then strikes in initiative order (heroes and foe groups mixed)."""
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
def setb(t, s, off, v): t.cpu.m[t.L['HEROES'] + s * CH + off] = v
def hinit(t, cls, dex, won=0, lvl=1):
    setb(t, 1, 0x38, cls); setb(t, 1, 0x11, dex); setb(t, 1, 0x3C, won); setb(t, 1, 0x22, 0); setb(t, 1, 0x23, lvl)
    t.poke('fh', 1); t.call(t.L['HINIT']); return t.cpu.a
# ranges: base (Dx - 14) * 8 + won / 2 + 0..31 + class share of 64
for cls, name, e in ((0, 'warrior', 64), (1, 'sorcerer', 16), (5, 'rogue', 32), (6, 'bard', 32), (7, 'paladin', 64), (8, 'hunter', 64), (9, 'monk', 128)):
    vals = [hinit(mk(s), cls, 18, won=10) for s in range(1, 40)]
    lo = 32 + 5 + e; hi = lo + 31
    check(min(vals) >= lo and max(vals) <= hi and max(vals) - min(vals) >= 15, '%s: %d..%d expected within %d..%d' % (name, min(vals), max(vals), lo, hi))
vals = [hinit(mk(s), 0, 10) for s in range(1, 30)]
check(min(vals) >= 64 and max(vals) <= 95, 'clumsy hero: only the roll and the level count (%d..%d)' % (min(vals), max(vals)))
check(hinit(mk(), 9, 30, won=255) == 255, 'saturates at 255')

import re as _re
# the C64's blow lines (EA4 L4B88 / L4DEF): a hero's "<NAME> swings at a <foe>" / "chops at a", a foe's "A <Monster> <verb> <NAME>"
def hblow(tr): return min([i for i in (tr.find(' swings at a '), tr.find(' chops at a ')) if i >= 0] or [-1]) if (' swings at a ' in tr or ' chops at a ' in tr) else -1
def gblow(tr):
    m = _re.search(r'A [A-Z][a-z][A-Za-z ]*?( (swings at|slashes at|kicks at|punches at|claws at|tears at|bites at|gnaws on|stabs at|slices at|slams|strikes at|gropes at|reaches toward|peers at|stares at) [A-Z]| casts a spell| breathes)', tr)   # (any action of a foe: a blow, a spell, a breath)
    return m.start() if m else -1
# a fight: all commands come before any blow, and both orders (hero first, group first) occur over many seeds
heroFirst = foeFirst = 0
for seed in range(1, 40):
    t = mk(seed); t.poke('dunder', 0); t.poke('c_copy', 0); t.poke('encon', 1)
    t.call(t.L['GENENC'])
    for s in (1, 2, 3): setb(t, s, 0x23, 3)
    t.poke('incombat', 1)
    v = sim_bt.run_program(t, ['A', 'A', 'A', 'A', 'A', 'A', 'D', 'D', 'D', 'Y', ' ', ' ', ' ', ' ', ' '], start=t.L['ROUND'])
    tr = v.transcript()
    last_opt = tr.rfind('has these options'); first_blow = min([i for i in (hblow(tr), gblow(tr)) if i >= 0] or [10**9])
    check(last_opt < first_blow, 'seed %d: every hero is asked before the first blow' % seed)
    ih = hblow(tr)
    ig = gblow(tr)
    if ih >= 0 and ig >= 0:
        if ih < ig: heroFirst += 1
        else: foeFirst += 1
check(heroFirst >= 10, 'ordinary foes are slower than the heroes: hero first %d, group first %d' % (heroFirst, foeFirst))
# a fast monster against slow casters: the group strikes first
import re
inc = dict(re.findall(r'(\w+)\s*=\s*\$([0-9A-F]+)', open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read()))
ms = int(inc['B4_MSPEC'], 16)
t0 = mk(); fast = max(range(1, 128), key=lambda m: t0.banks[4][ms - 0x8000 + m] & 31)
first = 0
for seed in range(1, 20):
    t = mk(seed); t.poke('encon', 1); t.call(t.L['GENENC'])
    for s in range(1, 7): setb(t, s, 0x38, 1); setb(t, s, 0x11, 5)
    t.cpu.m[t.L['GMON']] = fast; t.poke('incombat', 1)
    v = sim_bt.run_program(t, ['A', 'A', 'A', 'A', 'A', 'A', 'D', 'D', 'D', 'Y', ' ', ' ', ' ', ' ', ' '], start=t.L['ROUND'])
    tr = v.transcript(); ig = gblow(tr); ih = hblow(tr) if hblow(tr) >= 0 else 10**9
    first += ig >= 0 and ig < ih
check(first >= 15, 'a fast group strikes before slow casters in %d of 19 rounds' % first)
print('initiative: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
