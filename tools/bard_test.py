#!/usr/bin/env python3
"""Bard songs in combat (fight.s BARDOK / BARDSONG): who may sing, the song charge, each tune's effect (the manual's meanings with the Z80's strength DAYPART_DMG_SCALE) and stacking."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

def machine():
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; return t
import re
B4 = {m.group(1): int(m.group(2), 16) for m in re.finditer(r'^(\w+)\s*=\s*\$([0-9A-Fa-f]+)', open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read(), re.M)}
def table_find(t, tab, pred):
    base = B4[tab]; return [i for i in range(1, 128) if pred(t.cpu.m[base + i])]
def hero(t, slot): return t.L['HEROES'] + slot * 0x65
def setph(t, slot):
    a = hero(t, slot); t.cpu.m[0x50] = a & 255; t.cpu.m[0x51] = a >> 8
def give(t, slot, item, state=1, at=0):
    t.cpu.m[hero(t, slot) + 0x50 + 2 * at] = state; t.cpu.m[hero(t, slot) + 0x51 + 2 * at] = item
def clear_inv(t, slot):
    for k in range(16): t.cpu.m[hero(t, slot) + 0x50 + k] = 0
t0 = machine()
INSTR = table_find(t0, 'B4_SPEC', lambda v: v & 15 == 6); MAGIC = table_find(t0, 'B4_EFFECT', lambda v: v == 5)
check(bool(INSTR), 'the item table has instruments (type 6): %r' % INSTR)
print('instruments', INSTR, 'magical (effect 5)', MAGIC)
BARD = 2; check(t0.cpu.m[hero(t0, BARD) + 0x38] == 6, 'hero 2 (EL CID) is a Bard')

def sing(tune, songs=2, daypart=0, instrument=True, magic=False, prep=None):
    t = machine(); clear_inv(t, BARD)
    if instrument: give(t, BARD, INSTR[0], 1, 0)
    if magic: give(t, BARD, MAGIC[0], 1, 1)
    t.cpu.m[hero(t, BARD) + 0x49] = songs; t.poke('c_copy', daypart)
    for nm in ('songdmg', 'songhit', 'defbon', 'songac'): t.poke(nm, 0)
    setph(t, BARD)
    if prep: prep(t)
    t.poke('ftune', int(tune) - 1)                   # (chosen at command time by BARDASK; played on the Bard's turn)
    v = sim_bt.run_program(t, [], start=t.L['BARDSONG'], maxsteps=5_000_000)
    return t, v
song = lambda t: (t.peek('songdmg'), t.peek('songhit'), t.peek('defbon'), t.peek('songac'))   # (C64: $41, $40, $83, $6D)
left = lambda t: t.cpu.m[hero(t, BARD) + 0x49]

# who may sing: BARDOK
t = machine(); clear_inv(t, BARD); setph(t, BARD); t.call(t.L['BARDOK']); check(t.cpu.c == 1, 'a Bard without an instrument may not sing')
give(t, BARD, INSTR[0], 1); t.call(t.L['BARDOK']); check(t.cpu.c == 0, 'a Bard with an instrument may sing')
clear_inv(t, BARD); give(t, BARD, INSTR[0], 0); t.call(t.L['BARDOK']); check(t.cpu.c == 1, 'an instrument that is not equipped does not count')
setph(t, 1); clear_inv(t, 1); give(t, 1, INSTR[0], 1); t.call(t.L['BARDOK']); check(t.cpu.c == 1, 'a Paladin with an instrument may not sing')
# each tune
for tune, want, name in (('1', (1, 0, 0, 0), 'Falkentyne\'s Fury: damage'), ('2', (0, 1, 0, 0), 'Seeker\'s Ballad: to-hit'), ('3', (0, 0, 0, 0), 'Wayland\'s Watch: nothing (C64: L8328 is never read)'),
                         ('5', (0, 0, 0, 1), "Traveller's Tune: armour class"), ('6', (0, 0, 2, 0), 'Lucklaran: defence bonus + 2')):
    t, v = sing(tune); check(song(t) == want and left(t) == 1, '%s: effects %r, songs left %d' % (name, song(t), left(t)))
    check(t.cpu.c == 0, '%s: carry clear (the turn is used)' % name)
# the strength follows the daypart table 1,1,2,2,2,3,3,4
for dp, sc in ((0, 1), (1, 1), (2, 2), (5, 3), (7, 4)):
    t, v = sing('1', daypart=dp); check(song(t)[0] == sc, 'daypart %d: strength %d, got %d' % (dp, sc, song(t)[0]))
# stacking (the bonuses last the fight, C64)
t = machine(); clear_inv(t, BARD); give(t, BARD, INSTR[0], 1); t.cpu.m[hero(t, BARD) + 0x49] = 3; setph(t, BARD)
for nm in ('songdmg', 'songhit', 'defbon', 'songac'): t.poke(nm, 0)
t.poke('c_copy', 2); t.poke('ftune', 0); sim_bt.run_program(t, [], start=t.L['BARDSONG'], maxsteps=5_000_000); sim_bt.run_program(t, [], start=t.L['BARDSONG'], maxsteps=5_000_000)
check(t.peek('songdmg') == 4 and left(t) == 1, 'two Fury songs stack (2 + 2) and cost two songs: %d, left %d' % (t.peek('songdmg'), left(t)))
# the charge: none left, no magical instrument -> "lost his voice", nothing happens; a magical instrument sings free; a bad key plays nothing and costs nothing
t, v = sing('1', songs=0); check(song(t) == (0, 0, 0, 0) and left(t) == 0 and 'lost his voice!' in v.transcript(), 'no songs left: on his turn "lost his voice!", nothing played (%r) %r' % (song(t), v.transcript()))
t, v = sing('1', songs=0, magic=True); check(song(t)[0] == 1 and left(t) == 0, 'a magical instrument sings free with no songs left')
t, v = sing('1', songs=2, magic=True); check(left(t) == 2, 'a magical instrument costs no song')
# command time (BARDASK, battle_play_tune): only the tune is taken, a bad key = the menu again; nothing is played or spent
for key, ok in (('1', 0), ('6', 5), ('9', None), ('0', None)):
    t = machine(); setph(t, BARD); t.cpu.m[hero(t, BARD) + 0x49] = 2; sim_bt.run_program(t, [key], start=t.L['BARDASK'])
    check((t.cpu.c == 1) if ok is None else (t.cpu.c == 0 and t.cpu.a == ok), 'BARDASK key %s: carry %d a %d' % (key, t.cpu.c, t.cpu.a))
    check(left(t) == 2, 'BARDASK key %s spends no song' % key)
# Badh'r Kilnfest heals: hero 1 wounded
def wound(t):
    b = hero(t, 1); t.cpu.m[b + 0x30], t.cpu.m[b + 0x31] = 0, 30; t.cpu.m[b + 0x32], t.cpu.m[b + 0x33] = 0, 10
t, v = sing('4', daypart=0, prep=wound); h = t.cpu.m[hero(t, 1) + 0x33]
check(h == 11, 'Badh\'r Kilnfest heals a wounded hero by the strength (1): 10 -> %d' % h)
t, v = sing('4', daypart=5, prep=wound); h = t.cpu.m[hero(t, 1) + 0x33]
check(h == 13, 'strength 3: 10 -> %d' % h)
print('bard songs: %d checks' % n); print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
