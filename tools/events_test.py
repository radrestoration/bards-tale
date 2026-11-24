#!/usr/bin/env python3
"""Scripted dungeon events (events.s / make_events.py) in the simulator: riddles, quest items, throne, robes, keymaster, walls that open, Mangar's bonus, portals."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt, make_events
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def setb(t, s, off, v): t.cpu.m[t.L['HEROES'] + s * CH + off] = v
def getb(t, s, off): return t.cpu.m[t.L['HEROES'] + s * CH + off]
def items(t, s): b = t.L['HEROES'] + s * CH + 0x50; return [(t.cpu.m[b + 2 * k], t.cpu.m[b + 2 * k + 1]) for k in range(8)]
def clean(t):
    for s in range(1, 7):
        for k in range(8): setb(t, s, 0x50 + 2 * k, 0); setb(t, s, 0x51 + 2 * k, 0)
def give(t, s, item, state=0):
    for k in range(8):
        if getb(t, s, 0x51 + 2 * k) == 0: setb(t, s, 0x50 + 2 * k, state); setb(t, s, 0x51 + 2 * k, item); return
def has(t, item): return any(it[1] == item for s in range(1, 7) for it in items(t, s))
def machine(level, x=3, y=3):
    t = dt.dun_machine(level); clean(t)
    t.poke('dlevel', level); t.poke('dx', x); t.poke('dy', y); t.poke('dunder', 1); t.poke('encon', 0); t.poke('dleave', 0)
    t.call(t.L['LOADSCR'])
    return t
def mz(level, y, x, plane=0): return 0x6000 + plane * 484 + y * 22 + x
def run(t, idx, keys=()):
    t.cpu.a = idx
    return sim_bt.run_program(t, list(keys), start=t.L['EVRUN'])
def txt(s): return list(s) + ['\r']

# every type-1 square of every level has a script
for lv in range(2, 18):
    blob = open(os.path.join(sim_bt.B, 'data', 'dun%02d.bin' % lv), 'rb').read()[1672:1873]
    ev = [tuple(blob[i:i + 5]) for i in range(0, 200, 5) if blob[i] != 255]
    one = [e for e in ev if e[0] == 1]
    check(len(one) == len(make_events.LEVELS.get(lv, [])) and [e[3] for e in one] == list(range(len(one))), 'level %d: %d scripted squares, %d scripts' % (lv, len(one), len(make_events.LEVELS.get(lv, []))))

# level 10: the wizened man
t = machine(10); v = run(t, 0, [' ', 'A'] + txt('VAMPIRE') + [' ']); tr = v.transcript()
check('Pass at your leisure' in tr and t.cpu.m[mz(10, 3, 3, 1)] & 4 == 0, 'VAMPIRE passes and clears the square')
t = machine(10); v = run(t, 0, [' ', 'A'] + txt('BAT') + [' ', ' ', 'G']); check("'Wrong,'" in v.transcript() and t.peek('dx') == 8, 'a wrong answer asks again; Go back moves to column 8')
t = machine(10); v = run(t, 0, [' ', 'F']); check(t.peek('dx') == 3 or t.cpu.m[mz(10, 3, 3, 1)] & 4 == 0, 'fighting the sorceror (fights off = won)')
# the silver square: given once
t = machine(10); run(t, 1); check(has(t, 0x7A), 'the silver square is found'); n0 = sum(len(items(t, s)) for s in range(1, 7))
t = machine(10); give(t, 3, 0x7A); run(t, 1); check(sum(1 for s in range(1, 7) for it in items(t, s) if it[1] == 0x7A) == 1, 'a second square is not given')
# the One God verse
t = machine(10); v = run(t, 2, [' ', ' '] + txt('SHIELDS')); check(has(t, 0x66) and 'found a' in v.transcript(), 'SHIELDS gives the shield')
t = machine(10); run(t, 2, [' ', ' '] + txt('SPEARS')); check(not has(t, 0x66), 'a wrong verse gives nothing')
# level 9: the throne (only a Bard), the robes
t = machine(9); hp0 = [getb(t, s, 0x33) for s in range(1, 7)]
for s in range(1, 7): setb(t, s, 0x38, 0); setb(t, s, 0x32, 0); setb(t, s, 0x33, 50)
v = run(t, 0, ['1', ' ', '2', ' ', 'X']); check(getb(t, 1, 0x33) == 35 and getb(t, 2, 0x33) == 35 and 'That hurt' in v.transcript(), 'non-bards take 15 points on the throne (%d)' % getb(t, 1, 0x33))
t = machine(9, 9, 14)
for s in range(1, 7): setb(t, s, 0x38, 0); setb(t, s, 0x32, 0); setb(t, s, 0x33, 50)
setb(t, 3, 0x38, 6)
cell = mz(9, 14, 9); t.cpu.m[cell] = 0
v = run(t, 0, ['3', ' ']); check(t.cpu.m[cell] == 0x52 and 'grating stone' in v.transcript(), 'a Bard opens the passage (wall byte $52)')
t = machine(9); v = run(t, 2, [' ', ' ']); check( all(any(it[1] == 0x10 for it in items(t, s)) for s in range(1, 7)), 'every hero gets the green robes')
# level 11: the barracks let robed heroes through
t = machine(11)
for s in range(1, 7): give(t, s, 0x10, 1)
t.cpu.m[mz(11, 3, 3, 1)] = 4; run(t, 0); check(t.cpu.m[mz(11, 3, 3, 1)] & 4 == 0, 'six robed heroes pass the barracks')
# level 12: the sinister riddle opens (6,1)
t = machine(12); v = run(t, 1, txt('SINISTER')); check(t.cpu.m[mz(12, 6, 1)] == 0x58 and 'Right' in v.transcript(), 'SINISTER opens the wall')
t = machine(12); t.cpu.m[mz(12, 6, 1)] = 1; run(t, 1, txt('WRONG')); check(t.cpu.m[mz(12, 6, 1)] == 1, 'a wrong answer leaves the wall')
t = machine(12); run(t, 0, txt('STONE GOLEM')); check((t.peek('dy'), t.peek('dx')) == (8, 9), 'the golem riddle teleports to (8,9)')
t = machine(12); run(t, 4, [' '] * 5); check(has(t, 0x70), 'Kylearan gives the onyx key')
# level 15: the keymaster and the seven words
def gold(t, s, v):
    d = '%012d' % v
    for i in range(12): setb(t, s, 0x24 + i, int(d[i]))
def goldv(t, s): return int(''.join(str(getb(t, s, 0x24 + i)) for i in range(12)))
t = machine(15); gold(t, 2, 60000); v = run(t, 0, [' ', 'B', '2', ' ']); check(goldv(t, 2) == 10000 and has(t, 0x78), 'the key costs 50,000 gold (%d)' % goldv(t, 2))
t = machine(15); gold(t, 2, 40000); v = run(t, 0, [' ', 'B', '2', ' ', ' ', 'E']); check(goldv(t, 2) == 40000 and not has(t, 0x78), 'too poor: no key')
t = machine(15); v = run(t, 1, txt('LIE') + txt('WITH') + txt('PASSION') + txt('AND') + txt('BE') + txt('FOREVER') + txt('DAMNED') + [' '])
check(t.cpu.m[mz(15, 9, 3, 1)] == 2 and 'Well done' in v.transcript(), 'the seven words bring back the stairs')
t = machine(15); t.cpu.m[mz(15, 9, 3, 1)] = 0; run(t, 1, txt('LIE') + txt('WITH') + txt('SIN') + [' ']); check(t.cpu.m[mz(15, 9, 3, 1)] == 0, 'a wrong word stops the sequence')
# level 16: every wall goes
t = machine(16); run(t, 3); check(all(t.cpu.m[0x6000 + i] == 0 for i in range(484)) and t.cpu.m[0x6000 + 484] is not None, 'remap: no walls left')
# level 17: three shapes, Spectre Snare, Mangar
t = machine(17)
for k, it in enumerate((0x7A, 0x7B, 0x7C)): give(t, 1 + k, it)
run(t, 0, [' ']); check(t.cpu.m[mz(17, 15, 10)] == 0x52, 'the three shapes open the wall')
t = machine(17); give(t, 1, 0x7A); t.cpu.m[mz(17, 15, 10)] = 1; run(t, 0, [' ']); check(t.cpu.m[mz(17, 15, 10)] == 1, 'one shape is not enough')
t = machine(17); v = run(t, 1, txt('SPECTRE SNARE')); check(has(t, 0x7F), 'the Spectre Snare is given')
t = machine(17); gold(t, 1, 5); v = run(t, 7, [' '] * 8)
check(t.peek('mangar') == 1 and goldv(t, 1) == 300005 and t.cpu.m[mz(17, 1, 1)] == 8 and t.cpu.m[mz(17, 2, 7)] == 0x48 and t.peek('dy') == 0x13, 'Mangar dies: bonus, walls, mangar flag (gold %d)' % goldv(t, 1))
exp = int(''.join(str(getb(t, 1, 0x14 + i)) for i in range(12))); check(exp >= 300000, 'experience bonus')
# who is paid (C64 nm44 / Z80 check_hero_status): status < 3 or >= 6, hit points do not matter; the paid ones get +$4C = $80
t = machine(17); gold(t, 2, 0); gold(t, 3, 0); gold(t, 4, 0); setb(t, 2, 0x3E, 1); setb(t, 2, 0x30, 0); setb(t, 2, 0x31, 0); setb(t, 3, 0x3E, 3); setb(t, 4, 0x3E, 6)
for k in (2, 3, 4): setb(t, k, 0x4C, 0)
v = run(t, 7, [' '] * 8)
check(goldv(t, 2) == 300000 and getb(t, 2, 0x4C) == 0x80, 'Mangar bonus: a poisoned hero with no hit points is paid and marked (%d)' % goldv(t, 2))
check(goldv(t, 3) == 0 and getb(t, 3, 0x4C) == 0, 'Mangar bonus: a dead hero is not paid (%d)' % goldv(t, 3))
check(goldv(t, 4) == 300000, 'Mangar bonus: a possessed hero is paid (%d)' % goldv(t, 4))
t = machine(17); t.poke('mangar', 1); run(t, 7); check(goldv(t, 1) == 0 or goldv(t, 1) == goldv(machine(17), 1), 'Mangar already dead: nothing')
# portals: the long stairs up from the Sewers (once)
t = machine(5); run(t, 0, ['Y']); check(t.peek('dleave') == 2 and t.peek('dnext') == 2, 'level 5: the long stairs lead to level 2')
t = machine(5); run(t, 0, ['N']); check(t.peek('dleave') == 0, 'declining stays')
t = machine(5); run(t, 0, ['N']); run(t, 0, ['Y']); check(t.peek('dleave') == 0, 'the offer comes only once per visit')
# stepping on the square runs its script (DFEATURES -> DSPECIAL -> EVRUN)
t = machine(5, 17, 16); t.cpu.m[mz(5, 16, 17, 1)] |= 4; sim_bt.run_program(t, ['Y'], start=t.L['DFEATURES'])
check(t.peek('dleave') == 2 and t.peek('dnext') == 2, 'a scripted square fires from DFEATURES')
# a scripted fight really starts: the sphinx's dragon, two groups of berserkers
t = machine(7); t.poke('encon', 1); v = run(t, 1, [' '] + ['F', 'A', 'A', 'A', 'D', ' '] * 40)
check('dragon' in v.transcript().lower(), 'the sphinx fight shows the dragon')
t = machine(9); t.poke('encon', 1); v = run(t, 2, [' '] + ['F', 'A', 'A', 'A', 'D', ' '] * 60)
check('berserker' in v.transcript().lower(), 'the robed men fight shows berserkers')
# the burning ray hurts (day) and turning back reverses the facing
t = machine(4); t.poke('c_part', 0)
for s in range(1, 7): setb(t, s, 0x32, 0); setb(t, s, 0x33, 90); setb(t, s, 0x30, 0); setb(t, s, 0x31, 90)
run(t, 0, ['Y']); check(getb(t, 1, 0x33) == 60, 'the burning ray: 30 points (%d)' % getb(t, 1, 0x33))
t = machine(4); t.poke('c_part', 0); t.poke('dface', 0); run(t, 0, ['N']); check(t.peek('dface') == 2, 'No turns the party round')
t = machine(4); t.poke('c_part', 1)
for s in range(1, 7): setb(t, s, 0x33, 90)
run(t, 0, ['Y']); check(getb(t, 1, 0x33) == 90, 'the ray only works by day')
import re as _re
PV = int(_re.search(r'^pV\s*=\s*\$([0-9A-Fa-f]+)', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'source', 'events.s')).read(), _re.M).group(1), 16)
# PIC: under $80 a picture of bank 5 (SHOW_PIC with that id), $80 + n = C64 picture n from the MON files (MONPIC2 with n)
for pid, want, ev in ((2, 1, 0), (27, 1, 0), (0x80 + 45, 0, 1), (0x80 + 44, 0, 1)):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; calls = []
    def sp(c): calls.append(c.a)
    t.cpu.traps[t.L['SHOW_PIC']] = sp; t.cpu.m[t.L['SHOW_PIC']] = 0x60
    evc = []
    def ep(c): evc.append(c.a)
    t.cpu.traps[t.L['MONPIC2']] = ep; t.cpu.m[t.L['MONPIC2']] = 0x60
    t.cpu.m[0x7F00] = pid; t.cpu.m[PV] = 0; t.cpu.m[PV + 1] = 0x7F
    t.call(t.L['OP_PIC'])
    check(len(calls) == want and (not want or calls == [pid]) and evc == ([pid & 0x7F] if ev else []), 'PIC %d: %s' % (pid, 'bank 5' if want else 'MON files'))
# every event picture is the one the C64's module shows (make_events.P: the C64 ids are written at the scripts)
import make_events as _mev
check(_mev.P(45) == 0x80 + 45 and _mev.P(23) < 28 and 45 in _mev.MONPICS and {43, 44, 29, 40, 14, 46, 34, 25} <= _mev.MONPICS, 'event pictures: C64 ids, bank 5 or the MON files')
print('events: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
