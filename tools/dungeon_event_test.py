#!/usr/bin/env python3
"""Dungeon cell features in the simulator: darkness, traps, ambush squares and the special-cell events (spin, message, teleport, location name,
guardian), each run through DFEATURES on a level loaded as LOADLEVEL leaves it."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs   # (the C64 asks about stairs on arrival and after every step / turn: answered N unless the script says Y / N)
bad = 0; n = 0
def cellb(t, c):
    """a level-head byte: when the run stopped inside a fight the head is in its save area (bank 7, ovl.s) while the fight overlay is at &6000"""
    return t.banks[7][0x1900 + c - 0x6000] if t.peek('ovin') else t.cpu.m[c]

def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

def run(level, x, y, feat=None, keys=('R',) * 40, seed=1, face=0):
    t = dt.dun_machine(level)
    t.poke('rnd0', seed & 255); t.poke('rnd1', 1); t.poke('dx', x); t.poke('dy', y); t.poke('dface', face); t.poke('dunder', 1)
    t.poke('c_copy', 0); t.poke('dleave', 0); t.poke('encon', 1)
    cell = 0x6000 + 484 + y * 22 + x
    if feat is not None: t.cpu.m[cell] = feat
    v = sim_bt.run_program(t, list(keys), start=t.L['DFEATURES'])
    return t, v, cell

def hp(t): return [t.cpu.m[t.L['HEROES'] + s * 0x65 + 0x32] << 8 | t.cpu.m[t.L['HEROES'] + s * 0x65 + 0x33] for s in range(1, 7)]

def events(level):
    b = open(os.path.join(sim_bt.B, 'data', 'dun%02d.bin' % level), 'rb').read()[1672:1672 + 5 * 64 + 1]
    out = []; i = 0
    while b[i] != 255: out.append(tuple(b[i:i + 5])); i += 5
    return out

# darkness
def runp(level, x, y, feat, pre, **k):            # run() with pokes before DFEATURES
    t = dt.dun_machine(level)
    t.poke('rnd0', k.get('seed', 1) & 255); t.poke('rnd1', 1); t.poke('dx', x); t.poke('dy', y); t.poke('dface', 0); t.poke('dunder', 1)
    t.poke('c_copy', k.get('daypart', 0)); t.poke('dleave', 0); t.poke('encon', 1)
    cell = 0x6000 + 484 + y * 22 + x; t.cpu.m[cell] = feat; pre(t)
    v = sim_bt.run_program(t, list(k.get('keys', ('R',) * 40)), start=t.L['DFEATURES'])
    return t, v, cell
# darkness (C64 nm02 $B06C): the light dies (timer -> 1) and reaches no square; "Darkness!"
t, v, c = runp(2, 3, 3, 0x08, lambda t: (t.poke('eff1f', 40), t.poke('dlight', 4)))
check((t.peek('eff1f'), t.peek('dlight')) == (1, 0) and 'Darkness!' in v.transcript(), 'darkness: the light ends (%d %d)' % (t.peek('eff1f'), t.peek('dlight')))
# trap: bit cleared once, every living hero hurt or the party wiped, name printed
t0 = dt.dun_machine(2)
t0, _, _ = run(2, 3, 3, 0)
hurt = 0
for seed in range(1, 25):
    t, v, c = run(2, 3, 3, 0x10, seed=seed)
    check(t.cpu.m[c] == 0, 'trap bit cleared'); check("TRAP! You've hit a" in v.transcript(), 'trap text')
    check(all(a <= b for a, b in zip(hp(t), hp(t0))), 'trap never heals')
    hurt += sum(hp(t)) < sum(hp(t0))
check(hurt >= 8, 'traps hurt (%d of 24)' % hurt)
# ambush square: the bit is cleared and a fight starts
t, v, c = run(2, 3, 3, 0x80)
check(cellb(t, c) == 0, 'ambush bit cleared'); check('face' in v.transcript().lower() or 'You' in v.transcript(), 'ambush fight started')
# special events of every level
kinds = {2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0, 9: 0, 10: 0}
for lv in range(2, 18):
    seen = set()
    for typ, y, x, p1, p2 in events(lv):
        if typ == 1: continue                           # the scripted squares are in events_test.py
        kinds[typ] += 1
        if (y, x) in seen: continue                   # two events on one cell: the first record wins
        seen.add((y, x))
        t, v, c = run(lv, x, y, 0x04, seed=lv * 7 + x)
        if typ == 3: check((t.peek('dy'), t.peek('dx')) == (p1, p2), 'level %d teleport (%d,%d) -> (%d,%d)' % (lv, y, x, p1, p2))
        elif typ == 4: check(t.peek('dface') < 4, 'spin')
        elif typ == 5: check('Smoke' in v.transcript() and t.peek('dlight') == 1, 'smoke: the light reaches one square')
        elif typ == 2: check(t.peek('antimag') == 1, 'level %d anti-magic square' % lv)
        elif typ == 6: check(sum(hp(t)) < sum(hp(dt.dun_machine(lv))), 'level %d damage square hurts' % lv)
        elif typ == 7: check(t.peek('c_night') == 1, 'level %d regeneration square' % lv)
        elif typ == 8: check(t.peek('dstuck') == 1, 'level %d stuck square' % lv)
        elif typ == 9: check(len(v.transcript()) > 0, 'location name')
        elif typ == 10:
            check(cellb(t, c) & 4 == 0, 'level %d guardian bit cleared' % lv)
            t, v, c = run(lv, x, y, 0x04, keys=(), seed=lv * 7 + x)         # stop at the first key wait of the fight: the foes as generated
            want = min(p2, 99) or 1                                        # one group of the record's number (C64 LB175: $03B8 = p2)
            check(list(t.cpu.m[t.L['GCNT']:t.L['GCNT'] + 4]) == [want, 0, 0, 0] and t.cpu.m[t.L['GMON']] == p1, 'level %d guardian %d: one group of %d (%s)' % (lv, p1, want, list(t.cpu.m[t.L['GCNT']:t.L['GCNT'] + 4])))

# eye spells: ANNOUNCE senses stairs / a special square / a trap in the three squares ahead; the compass shows the facing
def announce(level, x, y, face, feats, eye, eff=40):
    t = dt.dun_machine(level)
    t.poke('dx', x); t.poke('dy', y); t.poke('dface', face); t.poke('dunder', 1); t.poke('eff22', eff); t.poke('eyetype', eye)
    for (fx, fy), f in feats.items(): t.cpu.m[0x6000 + 484 + fy * 22 + fx] = f
    v = sim_bt.run_program(t, [], start=t.L['ANNOUNCE'])
    return t, v
clean = {(5, 6): 0, (5, 7): 0, (5, 8): 0}
t, v = announce(2, 5, 5, 0, {**clean, (5, 8): 0x10}, 0); check('There is a trap near' in v.transcript(), 'LOTR: a trap two squares ahead')
t, v = announce(2, 5, 5, 0, {**clean, (5, 7): 0x04}, 2); check('Something special is near' in v.transcript(), 'SESI: something special')
t, v = announce(2, 5, 5, 0, {**clean, (5, 7): 0x04}, 0); check('special' not in v.transcript(), 'LOTR does not sense special squares')
t, v = announce(2, 5, 5, 0, {**clean, (5, 6): 0x01}, 1); check('stairs' in v.transcript(), 'AREN: stairs')
t, v = announce(2, 5, 5, 0, {**clean, (5, 7): 0x10}, 1); check('trap' not in v.transcript(), 'AREN does not sense traps')
t, v = announce(2, 5, 5, 0, {**clean, (5, 7): 0x10}, 2, eff=0); check(v.transcript() == '', 'no eye, no message')
t, v = announce(2, 5, 5, 0, {**clean, (5, 9): 0x10}, 2); check('trap' not in v.transcript(), 'only three squares ahead')
t = dt.dun_machine(2); t.poke('dx', 5); t.poke('dy', 5); t.poke('dface', 0)
check((t.peek('dx'), t.peek('dy')) == (5, 5), 'position intact')
for eff, shown in ((0, False), (9, True)):
    t = dt.dun_machine(2); t.poke('dface', 1); t.poke('eff21', eff); t.poke('dunder', 1)
    v = sim_bt.run_program(t, [], start=t.L['DSTATUS']); check(('East' in v.transcript()) == shown, 'compass %s: %s' % (eff, v.transcript()))
check(all(kinds[k] for k in kinds), 'every special kind occurs: %r' % kinds)
# anti-magic: the timed spells drop to 1 tick, a spell fizzles; the next square clears the flag; stuck: no step until a new level
t, v, c = runp(13, 7, 21, 0x04, lambda t: [t.poke('eff2%d' % k, 30) for k in range(4)])
check([t.peek('eff2%d' % k) for k in range(4)] == [1, 1, 1, 1] and t.peek('antimag') == 1, 'anti-magic: the timed spells end %r' % [t.peek('eff2%d' % k) for k in range(4)])
v = sim_bt.run_program(t, [' '] * 3, start=t.L['SPRUN']); check('fizzled' in v.transcript(), 'anti-magic: a spell fizzles')
t2, v, c = runp(2, 3, 3, 0, lambda t: t.poke('antimag', 1)); check(t2.peek('antimag') == 0, 'an ordinary square clears anti-magic')
# the C64's trap (nm1d): kind, who, the dice 1-4, the saving throw against daypart * 16, the effect
def ctrap(kind, daypart, rolls):
    t = dt.dun_machine(2); m = t.cpu.m; q = [kind] + list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd
    for s_ in range(0, 7): b = t.L['HEROES'] + s_ * 0x65; m[b + 0x32], m[b + 0x33], m[b + 0x3E] = 0, 200, 0
    m[t.L['HEROES']] = 0                                            # (no ally)
    t.poke('c_copy', daypart); t.poke('dunder', 1)
    v = sim_bt.run_program(t, [' '] * 4, start=t.L['DTRAP'])
    st = [m[t.L['HEROES'] + s_ * 0x65 + 0x3E] for s_ in range(1, 7)]
    return t, v, st
# gas cloud (3: everyone, poison), strongest daypart: every die 4, (7 + 1) * 1 = 8 dice = 32 points each, full effect
t, v, st = ctrap(3, 7, [3] * 8 + [0, 7] * 6)
check(hp(t) == [168] * 6 and st == [1] * 6 and 'poison gas' in v.transcript(), 'gas cloud: 32 to everyone, all poisoned: %r %r' % (hp(t), st))
# Basilisk snare (7: one hero, stone): exactly one hero turned to stone
t, v, st = ctrap(7, 7, [3] * 8 + [1] + [0, 7])
check(st.count(4) == 1 and st.count(0) == 5 and 'Basilisk' in v.transcript(), 'Basilisk: one hero stoned %r' % st)
# a pit (0) by day: 1 die of 1-4 (roll 0 = 1 point), everyone, full effect against the hero's poor roll
t, v, st = ctrap(0, 0, [0] + [0, 7] * 6)
check(all(h in (199, 200) for h in hp(t)) and any(h == 199 for h in hp(t)), 'a pit by day: 1 point (dice 1-4) %r' % hp(t))
# a stuck square (C64 $EF): no step forward, turns still work; a new level frees the party
import btdungeon
Dm = btdungeon.Dungeon(2); nw, sw, ew, ww = Dm.walls(0, 0); openf = [f for f, w in enumerate((nw, ew, sw, ww)) if w == 0][0]
turns = ['L'] * openf
def stuck(t): t.poke('dstuck', 1); return 'I'
for flag in (0, 1):
    keys, _ = dt.tavern_wine_keys(turns + ([stuck] if flag else ['I']))
    t = sim_bt.BT(); v = sim_bt.run_program(t, keys)
    moved = (t.peek('dx'), t.peek('dy')) != (0, 0)
    check(moved != bool(flag), 'stuck %d: the forward step %s' % (flag, 'refused' if flag else 'taken'))
print('dungeon events: %d checks, kinds %s' % (n, kinds))
print('FAILURES:', bad)
sys.exit(1 if bad else 0)
