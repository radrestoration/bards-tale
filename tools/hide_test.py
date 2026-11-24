#!/usr/bin/env python3
"""(H)ide in shadows (C64 EA4 $5376) and the monsters' choice of a party member (L5BFC / L5C5E): the option only for Rogues (class 5), hidden at once by an item
of effect 6 (carried, any state) or a random byte below the hiding skill (+$46); the front pick takes the ally and heroes 1-3 only, the any pick all seven;
hidden, dead, stoned heroes and a hostile ally are never picked; the flags are cleared when the round's commands start."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def machine(rolls=None):
    t = sim_bt.BT(fov=True)
    if rolls is not None:
        q = list(rolls)
        def rnd(c): c.a = q.pop(0) if q else 0
        t.cpu.traps[t.L['RND']] = rnd
    return t
def H(t, s): return t.L['HEROES'] + s * CH
def setclass(t, s, c): t.cpu.m[H(t, s) + 0x38] = c
# the menu: a Rogue sees (H)ide in shadows, others do not
t = machine(); setclass(t, 2, 5); t.poke('fh', 2)
tx = sim_bt.run_program(t, ['D'], start=t.L['CMDASK']).transcript()
check('(H)ide in shadows' in tx, 'a Rogue is offered (H)ide')
t = machine(); setclass(t, 2, 0); t.poke('fh', 2)
tx = sim_bt.run_program(t, ['H', 'D'], start=t.L['CMDASK']).transcript()
check('(H)ide' not in tx and t.cpu.m[t.L['fhide'] + 2] == 0, 'no (H)ide for a Warrior, and H does nothing')
# the roll: below the skill = hidden, not below = not; nothing recorded for the hero's turn
for roll, skill, want in ((10, 11, 1), (11, 11, 0), (0, 0, 0), (254, 255, 1)):
    t = machine([roll]); setclass(t, 2, 5); t.cpu.m[H(t, 2) + 0x46] = skill; t.poke('fh', 2)
    for k in range(8): t.cpu.m[H(t, 2) + 0x50 + 2 * k] = 0; t.cpu.m[H(t, 2) + 0x51 + 2 * k] = 0
    sim_bt.run_program(t, ['H'], start=t.L['CMDASK'])
    check(t.cpu.m[t.L['fhide'] + 2] == want and t.cpu.m[t.L['cmd'] + 2] == 0, 'roll %d skill %d: hidden %d' % (roll, skill, want))
# an item of effect 6 (item 60), carried unequipped: hidden whatever the roll
t = machine([255]); setclass(t, 2, 5); t.cpu.m[H(t, 2) + 0x46] = 0; t.poke('fh', 2)
for k in range(8): t.cpu.m[H(t, 2) + 0x50 + 2 * k] = 0; t.cpu.m[H(t, 2) + 0x51 + 2 * k] = 0
t.cpu.m[H(t, 2) + 0x50 + 6] = 0; t.cpu.m[H(t, 2) + 0x51 + 6] = 60
sim_bt.run_program(t, ['H'], start=t.L['CMDASK'])
check(t.cpu.m[t.L['fhide'] + 2] == 1, 'an item of effect 6 hides the Rogue')
# the picks
def picks(t, entry, k=400):
    out = []
    for _ in range(k):
        t.call(t.L[entry]); out.append(None if t.cpu.c else t.peek('hb'))
    return out
t = machine(); t.cpu.m[H(t, 0)] = 0
p = picks(t, 'PICKHERO')
check(set(p) <= {1, 2, 3} and len(set(p)) == 3, 'the front pick: heroes 1-3 only (%s)' % sorted(set(p), key=str))
p = picks(t, 'PICKANY')
check({4, 5, 6} & set(p) and set(p) <= {1, 2, 3, 4, 5, 6}, 'the any pick reaches heroes 4-6 (%s)' % sorted(set(p), key=str))
t = machine(); t.cpu.m[H(t, 0)] = 0; t.cpu.m[t.L['fhide'] + 2] = 1; t.cpu.m[H(t, 3) + 0x3E] = 3
p = picks(t, 'PICKHERO')
check(set(p) == {1}, 'hidden hero 2 and dead hero 3 are never picked (%s)' % sorted(set(p), key=str))
t = machine(); t.cpu.m[H(t, 0)] = ord('A'); t.cpu.m[H(t, 0) + 0x3E] = 0; t.cpu.m[H(t, 0) + 0x10] = 0
check(0 in picks(t, 'PICKHERO'), 'the ally is in the front')
t.cpu.m[H(t, 0) + 0x10] = 1
check(0 not in picks(t, 'PICKHERO'), 'a hostile ally is not picked')
t = machine(); t.cpu.m[H(t, 0)] = 0
for s in range(1, 7): t.cpu.m[H(t, s) + 0x3E] = 4
t.call(t.L['PICKHERO']); check(t.cpu.c == 1, 'nobody to pick: carry set')
print('hide: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
