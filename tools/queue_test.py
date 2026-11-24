#!/usr/bin/env python3
"""The round's commands are recorded first and carried out on each hero's turn (Z80 option_is_found / confirm_round / start_hero_turns, C64 EA4 $85C3):
"Use these commands? (Y-N)" (N = enter them again), spell points / item charges / songs are spent on the turn, "but it fizzled!" when the points are gone by then,
a caster who cannot act on his turn loses the spell (and keeps the points), a spell at a group that is gone is spent with "..." (deliver_spell_hit)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
ARFI = 1                                     # spell index: conjurer level 1, family 1 (one foe), 3 points
def machine(groups=1):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; m = t.cpu.m; L = t.L
    t.poke('rnd0', 7); t.poke('rnd1', 1); t.poke('incombat', 1)      # (FIGHT_O sets it)
    b = L['HEROES'] + CH                       # hero 1: a conjurer of level 5 with 30 points
    for off, val in ((0x41, 5), (0x23, 5), (0x22, 0), (0x36, 0), (0x37, 30)): m[b + off] = val
    for g in range(4):
        m[L['GCNT'] + g] = 2 if g < groups else 0; m[L['GMON'] + g] = 5 + g
    for i in range(8): m[L['GHP'] + i] = 60
    for g in range(4): m[L['gorig'] + g] = g
    return t
def sp(t, s=1): b = t.L['HEROES'] + s * CH; return t.cpu.m[b + 0x36] << 8 | t.cpu.m[b + 0x37]
def ghp(t): return list(t.cpu.m[t.L['GHP']:t.L['GHP'] + 2])
CASTK = ['C', 'A', 'R', 'F', 'I', '\r']
CAST = CASTK + ['A']                         # (ARFI is the C64's target type 3: a member, S or a foe group - asked even with one group, EA4 L62CA)
Q = 'Use these commands? (Y-N)'

# command time: nothing is spent, the choice is recorded
t = machine(); t.poke('fh', 1); t.poke('incombat', 1)
v = sim_bt.run_program(t, CAST, start=t.L['CMDASK'])
check(sp(t) == 30 and ghp(t) == [60, 60], 'choosing ARFI spends no points and hurts nobody (sp %d, hp %r)' % (sp(t), ghp(t)))
check((t.cpu.m[t.L['cmd'] + 1], t.cpu.m[t.L['carg'] + 1], t.cpu.m[t.L['cgrp'] + 1]) == (2, ARFI, 0), 'recorded: cast, ARFI, group 0')
t.poke('fh', 1); v = sim_bt.run_program(t, [' '], start=t.L['HACT']); tx = v.transcript()
check('casts a spell' in tx and sp(t) == 27, "on the hero's turn it is cast and paid (sp %d) %r" % (sp(t), tx))
# too few points by the turn: "but it fizzled!", nothing spent, no effect
t = machine(); t.poke('fh', 1); t.poke('incombat', 1); sim_bt.run_program(t, CAST, start=t.L['CMDASK'])
t.cpu.m[t.L['HEROES'] + CH + 0x37] = 2
t.poke('fh', 1); tx = sim_bt.run_program(t, [' '], start=t.L['HACT']).transcript()
check('but it fizzled!' in tx and sp(t) == 2 and ghp(t) == [60, 60], 'fizzled: %r sp %d hp %r' % (tx, sp(t), ghp(t)))
# the target group is gone by the turn: paid, "..."
t = machine(groups=2); t.poke('fh', 1); t.poke('incombat', 1); sim_bt.run_program(t, CASTK + ['B'], start=t.L['CMDASK'])
check(t.cpu.m[t.L['cgrp'] + 1] == 1, 'two groups: the second one chosen at command time')
t.cpu.m[t.L['GCNT'] + 1] = 0
t.poke('fh', 1); tx = sim_bt.run_program(t, [' '], start=t.L['HACT']).transcript()
check('...' in tx and sp(t) == 27 and ghp(t) == [60, 60], 'a group that is gone: spent, "..." %r sp %d' % (tx, sp(t)))
# a hero target is asked at command time; a key that is not a hero = the menu again, nothing recorded
t = machine(); m = t.cpu.m; b2 = t.L['HEROES'] + 2 * CH; m[t.L['HEROES'] + CH + 0x41] = 5
m[b2 + 0x32], m[b2 + 0x33], m[b2 + 0x30], m[b2 + 0x31] = 0, 10, 0, 40
t.poke('fh', 1); t.poke('incombat', 1); sim_bt.run_program(t, ['C', 'W', 'O', 'H', 'L', '\r', '9'], start=t.L['CMDASK'])
check(m[t.L['cmd'] + 1] == 0, 'WOHL, then not a hero: nothing recorded')
v = sim_bt.command_and_turn(t, ['C', 'W', 'O', 'H', 'L', '\r', '2'])
check(m[t.L['cgrp'] + 1] == 0x82 and 12 <= m[b2 + 0x33] <= 18 and sp(t) == 26, 'WOHL on hero 2: healed on the turn (hp %d sp %d)' % (m[b2 + 0x33], sp(t)))
# an item: chosen at command time, used up on the turn
t = machine(); m = t.cpu.m; inv = t.L['HEROES'] + CH + 0x50
for k in range(16): m[inv + k] = 0
m[inv], m[inv + 1] = 0, 1                     # a torch
t.poke('dlight', 1); t.poke('fh', 1); t.poke('incombat', 1); sim_bt.run_program(t, ['U', '1'], start=t.L['CMDASK'])
check(m[inv + 1] == 1 and t.peek('dlight') == 1 and m[t.L['cmd'] + 1] == 3, 'the torch is only chosen (still carried, no light)')
t.poke('fh', 1); tx = sim_bt.run_program(t, [' '], start=t.L['HACT']).transcript()
check(m[inv + 1] == 0 and t.peek('dlight') == 2 and 'makes a light' in tx, 'on the turn it burns and is used up: %r' % tx)
# a song: the tune at command time, the song spent and played on the turn
t = machine(); m = t.cpu.m; b2 = t.L['HEROES'] + 2 * CH
for k in range(16): m[b2 + 0x50 + k] = 0
m[b2 + 0x50], m[b2 + 0x51] = 1, 20           # an instrument (item 20, type 6), equipped
m[b2 + 0x49] = 2; t.poke('songdmg', 0); t.poke('c_copy', 0)
t.poke('fh', 2); t.poke('incombat', 1); sim_bt.run_program(t, ['B', '1'], start=t.L['CMDASK'])
check(m[b2 + 0x49] == 2 and t.peek('songdmg') == 0 and (m[t.L['cmd'] + 2], m[t.L['carg'] + 2]) == (4, 0), 'the tune is only chosen')
t.poke('fh', 2); tx = sim_bt.run_program(t, [' '], start=t.L['HACT']).transcript()
check(m[b2 + 0x49] == 1 and t.peek('songdmg') == 1 and 'plays a tune' in tx, 'on the turn: played, one song spent %r' % tx)

# the whole round: "Use these commands? (Y-N)"; N = the commands again (nothing happened); Y = the round is fought
t = machine()
v = sim_bt.run_program(t, CAST + ['D'] * 5 + ['N'] + ['D'] * 6 + ['Y'] + [' '] * 4, start=t.L['ROUND'], maxsteps=80_000_000); tx = v.transcript()
check(tx.count(Q) == 2 and sp(t) == 30 and 'casts a spell' not in tx, 'N: asked again, the spell never cast (sp %d, asked %d)' % (sp(t), tx.count(Q)))
t = machine()
v = sim_bt.run_program(t, CAST + ['D'] * 5 + ['Y'] + [' '] * 4, start=t.L['ROUND'], maxsteps=80_000_000); tx = v.transcript()
check(Q in tx and tx.index('casts a spell') > tx.index(Q) and sp(t) == 27, 'Y: cast in the round, after the question (sp %d)' % sp(t))
# the caster falls before his turn: the spell is lost, the points kept
def fall(t):
    b = t.L['HEROES'] + CH; t.cpu.m[b + 0x3E] = 3; t.cpu.m[b + 0x32] = 0; t.cpu.m[b + 0x33] = 0; return 'Y'
t = machine()
v = sim_bt.run_program(t, CAST + ['D'] * 5 + [fall] + [' '] * 4, start=t.L['ROUND'], maxsteps=80_000_000); tx = v.transcript()
check(sp(t) == 30 and 'casts a spell' not in tx, 'a caster who cannot act on his turn: no spell, points kept (sp %d)' % sp(t))
print('command queue: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
