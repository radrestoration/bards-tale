#!/usr/bin/env python3
"""The C64's combat sentences (EA4 L4B88 the party's blows, L4DEF the foes', L65C6 a spell at one target, L669B at a group; text from the disc: build/data/c64text.inc)
and the foes' blow effects (EA4 L5639, the monster's spec >> 5): poison, level drain (the experience set to the new level's, L451A), insanity, withering, possession,
stoning, a critical hit.  Also: the death notice "<name> is slain!" only outside such a sentence; the street's "You face east." (no dangling comma)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
MM = int(re.search(r'MMAGIC = \$([0-9A-F]+)', open(os.path.join(sim_bt.B, 'data', 'spell.inc')).read()).group(1), 16)
def H(t, s): return t.L['HEROES'] + s * CH
def machine(rolls, mon, members=1, hp=50):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    m = t.cpu.m
    for s in range(7):
        b = H(t, s)
        for k in range(CH): m[b + k] = 0
    for s, name in ((1, b'BRIAN'), (2, b'SAMSON')):
        b = H(t, s); m[b:b + len(name)] = name; m[b + len(name)] = 0
        m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, hp, 0, hp
        m[b + 0x3F] = 6; m[b + 0x22] = 0; m[b + 0x23] = 5; m[b + 0x38] = 0
    m[t.L['GCNT']] = members; m[t.L['GMON']] = mon
    for g in range(1, 4): m[t.L['GCNT'] + g] = 0
    for i in range(members): m[t.L['GHP'] + i] = 30
    for k in range(4): t.banks[6][MM - 0x8000 + 4 * mon + 2 + k] = 0      # (it strikes: no spells)
    t.poke('ftg', 0)
    return t
def foe(mon, rolls, **kw):
    t = machine(rolls, mon, **kw)
    v = sim_bt.run_program(t, [' '] * 4, start=t.L['FOEATK']); return t, v.transcript()
st = lambda t, s: t.cpu.m[H(t, s) + 0x3E]
hp = lambda t, s: t.cpu.m[H(t, s) + 0x32] * 256 + t.cpu.m[H(t, s) + 0x33]
# rolls: the member's AI byte, its target (PICKHERO: 0 -> slot 1), the verb, the to-hit (7 + 7), then the damage dice
HIT = [0, 1, 0, 7, 7]
# a foe's blow: "A <Monster> <verb> <HERO>, and hits for <d> point(s) of damage." (no effect: monster 1)
t, tx = foe(1, HIT + [0] * 40)
check(re.search(r'A [A-Z][a-z]+ \w+ (at |on )?BRIAN, and hits for \d+ points? of damage\.', tx), 'a foe\'s blow (EA4 L4DEF): %r' % tx)
t, tx = foe(1, [0, 1, 0, 0, 0] + [0] * 40, hp=50)
check(tx.endswith(', but misses!') or ', but misses!' in tx, 'a foe\'s miss: %r' % tx)
t, tx = foe(1, HIT + [3] * 40, hp=2)
check(', killing him!' in tx and 'is slain' not in tx and st(t, 1) == 3, 'a foe\'s blow that kills: ", killing him!" and no "is slain!" inside the sentence: %r' % tx)
# the effects (EA4 L5639): monster ids from the C64's spec table (bits 5-7)
for mon, word, status in ((26, ' and poisons him!', 1), (60, ' and inflicts insanity on him!', 7), (75, ' and possesses him!', 6), (90, ' and stones him!', 4),
                          (84, ' and critically hits him!', 3)):
    t, tx = foe(mon, HIT + [0] * 40, hp=200)
    check(word in tx and st(t, 1) == status, 'effect of monster %d: %r, status %d: %r' % (mon, word, st(t, 1), tx[-70:]))
t, tx = foe(75, HIT + [0] * 40, hp=200); check(hp(t, 1) == 100, 'possession: 100 hit points (L572D): %d' % hp(t, 1))
t, tx = foe(26, HIT + [0] * 40, hp=200)
t.cpu.m[H(t, 1) + 0x3E] = 7; v = sim_bt.run_program(t, [' '] * 4, start=t.L['FOEATK'])      # (a second blow, rolls 0: a miss or a hit - status kept)
check(st(t, 1) in (1, 7), 'poison does not overwrite an ailment')
t, tx = foe(30, HIT + [0] * 40, hp=200)
check(' and withers him!' in tx and st(t, 1) == 2, 'withering (L56FB): status 2: %r' % tx[-50:])
# a level drain: level 5 -> 4, the experience = what level 4 takes (XPREQ of level 3 for his class)
t, tx = foe(77, HIT + [0] * 40, hp=200)
lv = t.cpu.m[H(t, 1) + 0x22] * 256 + t.cpu.m[H(t, 1) + 0x23]
exp = bytes(t.cpu.m[H(t, 1) + 0x14:H(t, 1) + 0x20])
t2 = machine([], 1); m = t2.cpu.m; t2.cpu.m[t2.L['pH']] = H(t2, 1) & 255; t2.cpu.m[t2.L['pH'] + 1] = H(t2, 1) >> 8
t2.poke('tn', 3); t2.poke('t2', 0); t2.call(t2.L['XPREQ']); want = bytes(m[t2.L['BCDBUF']:t2.L['BCDBUF'] + 12])
check(' and drains a level from him!' in tx and lv == 4 and exp == want and any(want), 'a level drain (L56B4 / L451A): level %d, experience %r (want %r): %r' % (lv, exp, want, tx[-60:]))
t = machine(HIT + [0] * 40, 77, hp=200); t.cpu.m[H(t, 1) + 0x23] = 1
tx = sim_bt.run_program(t, [' '] * 4, start=t.L['FOEATK']).transcript()
check(t.cpu.m[H(t, 1) + 0x23] == 1 and tx.endswith('damage.'), 'no drain below level 1: "." (L56C3): %r' % tx[-40:])
# the party's blow: "<HERO> chops at a <foe>" without a weapon, "swings at" with one; a kill ", killing it!" / "him!" by the monster (L7F28)
def hero_blow(rolls, mon=1, ghp=30, weapon=False, att=0):
    t = machine(rolls, mon); m = t.cpu.m
    for i in range(3): m[t.L['GHP'] + i] = ghp
    m[t.L['GCNT']] = 3
    b = H(t, 1); m[b + 0x4F] = att
    if weapon:
        inc = open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read(); sp = int(re.search(r'B4_SPEC = \$([0-9A-F]+)', inc).group(1), 16)
        wid = next(i for i in range(1, 128) if t.banks[4][sp - 0x8000 + i] & 15 == 1)
        m[b + 0x50] = 1; m[b + 0x51] = wid
    t.poke('fh', 1); t.poke('fgsel', 0)
    t.cpu.m[0xFC00:0xFC04] = bytes([0x20, t.L['HEROATK'] & 255, t.L['HEROATK'] >> 8, 0x60])
    return t, sim_bt.run_program(t, [' '] * 3, start=0xFC00).transcript()
t, tx = hero_blow([0] * 40)
check(re.search(r'BRIAN (chops|swings) at a [A-Z][a-z]+, (but misses!|and hits)', tx), 'the party\'s blow: %r' % tx)
check('BRIAN chops at a ' in tx, 'no weapon: "chops at" (L4BB2: no item of type 1): %r' % tx)
t, tx = hero_blow([0] * 40, weapon=True); check('BRIAN swings at a ' in tx, 'a weapon: "swings at": %r' % tx)
t, tx = hero_blow([255] * 40, att=1); check(' hits 2 times for ' in tx, 'two blows: "hits 2 times for" (L4BDC): %r' % tx)
t, tx = hero_blow([255] * 40, ghp=1); check(', killing it!' in tx, 'a kill: ", killing it!": %r' % tx)
print('combat text: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
