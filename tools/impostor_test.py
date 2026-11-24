#!/usr/bin/env python3
"""The party turned against itself (source/impostor.s; C64 EA4 as the spec): who gets the menu / the forced action ($5115, L53C5), (P)arty attack (the prompt, the blow,
striking the ally turns it hostile), the forced action (insane: a coin; hostile: a party member; else the foes), the Doppelganger / Mimic joining ($5F77), the fight going on
while a hostile party member stands (L5FD1), impostors not counting as the living party (L60BD), the cure of possession ($6C38)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def machine(rolls=None, groups=((22, 2),)):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    if rolls is not None:
        q = list(rolls)
        def rnd(c): c.a = q.pop(0) if q else 0
        t.cpu.traps[t.L['RND']] = rnd
    m = t.cpu.m; L = t.L
    for s in range(0, 7):
        b = L['HEROES'] + s * CH
        for k in range(CH): m[b + k] = 0
    for s in range(1, 5):
        b = L['HEROES'] + s * CH
        m[b] = ord('A') + s; m[b + 1] = ord('a'); m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, 50, 0, 50; m[b + 0x3F] = 4; m[b + 0x23] = 4
    for g in range(4):
        m[L['GCNT'] + g] = groups[g][1] if g < len(groups) else 0; m[L['GMON'] + g] = groups[g][0] if g < len(groups) else 0
    for i in range(8): m[L['GHP'] + i] = 60
    for g in range(4): m[L['gorig'] + g] = g
    t.poke('incombat', 1)
    return t
H = lambda t, s: t.L['HEROES'] + s * CH
hp = lambda t, s: t.cpu.m[H(t, s) + 0x32] << 8 | t.cpu.m[H(t, s) + 0x33]
def call_x(t, name, x):
    t.cpu.m[0xFC00:0xFC06] = bytes([0xA2, x, 0x20, t.L[name] & 255, t.L[name] >> 8, 0x60]); t.call(0xFC00); return t.cpu

# who acts how ($5115): 0-2 the menu, 3-5 nothing, 6-7 the forced action
for st, want in ((0, (0, 0)), (1, (0, 0)), (2, (0, 0)), (3, (1, None)), (4, (1, None)), (5, (1, None)), (6, (0, 1)), (7, (0, 1))):
    t = machine(); t.cpu.m[H(t, 1) + 0x3E] = st; c = call_x(t, 'ACTOK', 1)
    check((c.c, None if c.c else c.a) == want, 'ACTOK status %d: %r' % (st, (c.c, c.a)))
# (P)arty attack prompt: "Attack member #(1-4)", S only with an ally
t = machine(); tx = sim_bt.run_program(t, ['3'], start=t.L['PASK']).transcript(); check(t.cpu.c == 0 and t.cpu.a == 0x83 and 'Attack member #(1-4)' in tx, 'PASK 3 ($80 + the slot): %r' % tx[-30:])
t = machine(); sim_bt.run_program(t, ['5'], start=t.L['PASK']); check(t.cpu.c == 1, 'PASK: 5 is past the last member')
t = machine(); sim_bt.run_program(t, ['S'], start=t.L['PASK']); check(t.cpu.c == 1, 'PASK: S without an ally')
t = machine(); t.cpu.m[H(t, 0)] = ord('W'); tx = sim_bt.run_program(t, ['s'], start=t.L['PASK']).transcript(); check(t.cpu.c == 0 and t.cpu.a == 0x80 and ',S)' in tx, 'PASK: S = the ally ($80)')
# CMDASK: P records command 5 with the slot; the menu lists it
t = machine(); t.poke('fh', 1); tx = sim_bt.run_program(t, ['P', '2'], start=t.L['CMDASK']).transcript()
check((t.cpu.m[t.L['cmd'] + 1], t.cpu.m[t.L['cgrp'] + 1]) == (5, 0x82) and '(P)arty attack' in tx, '(P) recorded: cmd 5 at member 2 ($80 + 2)')
# the blow at a party member: a sure hit (rolls 7 7) on member 2, his armour class the target number
t = machine(rolls=[7, 7] + [3] * 20); t.poke('fh', 1); t.cpu.m[t.L['cmd'] + 1] = 5; t.cpu.m[t.L['cgrp'] + 1] = 2
tx = sim_bt.run_program(t, [' '] * 3, start=t.L['HACT']).transcript()
check(hp(t, 2) == 46 and 'Ba chops at Ca, and hits for 4 points of damage.' in tx,   # (C64 EA4 L4BB2: no weapon - "chops at")
      'member 1 hits member 2: %d hp left %r' % (hp(t, 2), tx[-50:]))
check(t.peek('fpv') == 0, 'the party-blow flag is cleared after the blow')
t = machine(); t.cpu.m[H(t, 2) + 0x3F] = 4; t.poke('tsac', 2); t.poke('pfrfo', 1); c = call_x(t, 'HEROAC', 2); check(c.a == 5, 'HEROAC: 4 + 2 - 1 = %d' % c.a)
# striking the ally (not an illusion) turns it hostile; an illusion does not
for ill, want in ((0, 1), (1, 0)):
    t = machine(rolls=[0] * 30); m = t.cpu.m; b0 = H(t, 0); m[b0] = ord('W'); m[b0 + 0x33] = 20; m[b0 + 0x17] = ill; t.poke('fh', 1)
    t.cpu.m[0xFC00:0xFC06] = bytes([0xA9, 0, 0x20, t.L['PATK'] & 255, t.L['PATK'] >> 8, 0x60]); sim_bt.run_program(t, [' '] * 3, start=0xFC00)
    check(m[b0 + 0x10] == want, 'the ally struck (illusion %d): hostile %d' % (ill, m[b0 + 0x10]))
# (PICKANY, C64 L5C5E: rnd & 7 = the slot: roll 2 = member 2)
# the forced action: hostile -> a party member; not hostile (possessed by a chest) -> the front group; insane -> a coin
t = machine(rolls=[2, 7, 7] + [3] * 20); m = t.cpu.m; m[H(t, 1) + 0x3E] = 6; m[H(t, 1) + 0x4E] = 1; t.poke('fh', 1)
sim_bt.run_program(t, [' '] * 3, start=t.L['FORCED']); check(hp(t, 2) < 50 and m[t.L['GHP']] == 60, 'possessed and hostile: strikes a party member (member 2: %d)' % hp(t, 2))
t = machine(rolls=[7, 7] + [3] * 20); m = t.cpu.m; m[H(t, 1) + 0x3E] = 6; t.poke('fh', 1)
sim_bt.run_program(t, [' '] * 3, start=t.L['FORCED']); check(m[t.L['GHP']] < 60 and all(hp(t, s) == 50 for s in range(2, 5)), 'possessed, not hostile: strikes the foes (%d)' % m[t.L['GHP']])
t = machine(rolls=[1, 2, 7, 7] + [3] * 20); m = t.cpu.m; m[H(t, 1) + 0x3E] = 7; t.poke('fh', 1)
sim_bt.run_program(t, [' '] * 3, start=t.L['FORCED']); check(hp(t, 2) < 50, 'insane, coin 1: a party member (%d)' % hp(t, 2))
t = machine(rolls=[0, 7, 7] + [3] * 20); m = t.cpu.m; m[H(t, 1) + 0x3E] = 7; t.poke('fh', 1)
sim_bt.run_program(t, [' '] * 3, start=t.L['FORCED']); check(m[t.L['GHP']] < 60, 'insane, coin 0: the foes')
# the round's command loop: a possessed hero gets no menu, the forced action; an impostor's chosen command is replaced
t = machine(); m = t.cpu.m; m[H(t, 2) + 0x3E] = 6; m[H(t, 3) + 0x4D] = 1
tx = sim_bt.run_program(t, ['D', 'D', 'D'], start=t.L['ROUND'], maxsteps=40_000_000).transcript()     # (stops at the Y-N question)
check([m[t.L['cmd'] + s] for s in range(1, 5)] == [0, 6, 6, 0] and tx.count('has these options') == 3, 'command loop: possessed -> 6 without a menu, impostor -> 6 after it: %r' % [m[t.L['cmd'] + s] for s in range(1, 5)])
# the Doppelganger / Mimic joins: a copy of a random member in the empty slot, the coin marks one of the two, the group is gone
for coin in (0, 1):
    t = machine(rolls=[2, coin], groups=((42, 2),)); m = t.cpu.m; t.poke('ftg', 0); t.poke('fcnt', 2)
    tx = sim_bt.run_program(t, [' '] * 2, start=t.L['FJOIN']).transcript()
    imp = 5 if coin == 0 else 2
    check(t.cpu.a == 0xFF and bytes(m[H(t, 5):H(t, 5) + 0x40]) == bytes(m[H(t, 2):H(t, 2) + 0x40]) and m[H(t, imp) + 0x4D] == 1 and m[H(t, imp) + 0x4E] == 1
          and m[H(t, 7 - imp) + 0x4D] == 0 and m[t.L['GCNT']] == 0 and t.peek('fcnt') == 1 and 'jumps into your party' in tx,
          'join, coin %d: member 2 copied into slot 5, the impostor is slot %d, the group gone: %r' % (coin, imp, tx[-40:]))
t = machine(rolls=[1, 0], groups=((42, 2),)); m = t.cpu.m
for s in (5, 6): m[H(t, s)] = ord('Z')
t.poke('ftg', 0); t.call(t.L['FJOIN']); check(t.cpu.a == 0 and m[t.L['GCNT']] == 2, 'no empty slot: it attacks instead')
t = machine(rolls=[2], groups=((42, 1),)); t.poke('ftg', 0); t.call(t.L['FOEAI']); check(t.cpu.a in (0, 0xFF), 'FOEAI hands $FE to the join (%x)' % t.cpu.a)
# the fight goes on while a hostile member stands; impostors are not the living party
t = machine(groups=()); t.cpu.m[H(t, 3) + 0x4E] = 1; t.call(t.L['ANYFOE']); check(t.cpu.a != 0, 'no foes but a hostile member: the fight goes on')
t.cpu.m[H(t, 3) + 0x3E] = 3; t.call(t.L['ANYFOE']); check(t.cpu.a == 0, '... until he is dead')
t = machine(groups=()); t.cpu.m[H(t, 0)] = ord('W'); t.cpu.m[H(t, 0) + 0x10] = 1; t.call(t.L['ANYFOE']); check(t.cpu.a != 0, 'a hostile ally keeps it going too')
t = machine(); m = t.cpu.m
for s in range(1, 5): m[H(t, s) + 0x3E] = 3
m[H(t, 4) + 0x3E] = 0; m[H(t, 4) + 0x4D] = 1; t.call(t.L['HEROESLEFT']); check(t.cpu.a == 0, 'only an impostor left standing: the party is lost')
m[H(t, 2) + 0x3E] = 1; t.call(t.L['HEROESLEFT']); check(t.cpu.a != 0, 'a poisoned hero is still the party')
# the cure of possession: status 0, no longer hostile, 1 hit point (EA4 $6C38)
t = machine(); m = t.cpu.m; m[H(t, 2) + 0x3E] = 6; m[H(t, 2) + 0x4E] = 1
for st, lvl, want in ((6, 0xC0, (0, 0, 1)), (6, 0x80, (6, 1, 30)), (7, 0x80, (0, 1, 30))):
    t = machine(); m = t.cpu.m; b2 = H(t, 2); m[b2 + 0x3E] = st; m[b2 + 0x4E] = 1; m[b2 + 0x32], m[b2 + 0x33] = 0, 30
    t.poke('fh2', 2); t.poke('spparam', 0); t.poke('sptype', lvl)
    sim_bt.run_program(t, [' '] * 3, start=t.L['HEALONE'])
    check((m[b2 + 0x3E], m[b2 + 0x4E], hp(t, 2)) == want, 'cure level %02X on status %d: %r (want %r)' % (lvl, st, (m[b2 + 0x3E], m[b2 + 0x4E], hp(t, 2)), want))
# the ally casts (EA4 $4A5D): AI byte 1 = ARFI at foe group 0, through the heroes' handlers, free; a hostile ally casts at the party (C3)
def ally_cast(hostile):
    t = machine(rolls=[0] + [3] * 40); m = t.cpu.m; b0 = H(t, 0); m[b0] = ord('W'); m[b0 + 1] = ord('o'); m[b0 + 0x33] = 20; m[b0 + 0x23] = 3
    m[b0 + 0x11:b0 + 0x15] = bytes([1, 1, 1, 1]); m[b0 + 0x10] = hostile
    tx = sim_bt.run_program(t, [' '] * 4, start=t.L['ALLYATK']).transcript(); return t, tx
t, tx = ally_cast(0); check('casts a spell' in tx and t.cpu.m[t.L['GHP']] < 60, 'the ally casts ARFI at group 0: %r hp %d' % (tx[-50:], t.cpu.m[t.L['GHP']]))
t, tx = ally_cast(1); check('casts a spell' in tx and t.cpu.m[t.L['GHP']] == 60, 'a hostile ally casts ARFI at the party, not the foes (C64 L4A71 -> L5C5E, C3): %r' % tx[-50:])
print('party against itself: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
