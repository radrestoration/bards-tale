#!/usr/bin/env python3
"""What the foes do besides hitting (source/foespell.s): the AI byte of a monster's turn, damage spells at one hero, breath at the whole party, MAST / HYIM (the party loses its blows),
STTO / DEST, POST / MIWP, the hero's saving throw (full / half / repelled), the group's own attack bonus, and whole rounds against casters.
2026-11-18: FRFO, CURS, PHBL / INVI / MIMI, WIST, the summons (real and illusion groups), the party seeing through illusions after a round, the party's
two-hero saving throw (L6961), what the new modifiers do to the blows, the per-group state moving / clearing, SPBI and illusions."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
AISPELL = [0,1,4,6,8,0x0B,0x0C,0x0E,0x10,0x11,0x12,0x0B,0x17,0x19,0x38,0x1D,0x1E,0x21,0x23,0x24,0x25,0x11,0x28,0x29,0x2A,0x31,0x34,0x35,0x36,0x37,0x38,0x39,0x3D,0x41,0x42,0x44,0x46,0x48,0x4E]
def machine(rolls=()):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    return t
def party(t, hp=100):
    m = t.cpu.m; L = t.L
    for s in range(1, 7):
        b = L['HEROES'] + s * CH
        m[b] = ord('A') + s; m[b + 0x32] = 0; m[b + 0x33] = hp; m[b + 0x3E] = 0; m[b + 0x3F] = 6; m[b + 0x38] = 0; m[b + 0x23] = 4; m[b + 0x22] = 0; m[b + 0x12] = 0
        for k in range(8): m[b + 0x4F + 2 * k] = 0
def group(t, mon, n_=1):
    m = t.cpu.m; L = t.L; m[L['GCNT']] = n_; m[L['GMON']] = mon
    for g in range(1, 4): m[L['GCNT'] + g] = 0
    t.poke('ftg', 0); t.poke('encon', 1)
hp = lambda t, s: t.cpu.m[t.L['HEROES'] + s * CH + 0x32] << 8 | t.cpu.m[t.L['HEROES'] + s * CH + 0x33]
st = lambda t, s: t.cpu.m[t.L['HEROES'] + s * CH + 0x3E]
tab = lambda t, k: int(re.search(k + r' = \$([0-9A-F]+)', open(os.path.join(sim_bt.B, 'data', 'spell.inc')).read()).group(1), 16)
def spell_no(name):
    d = bytes(sim_bt.BT().banks[6]); b = tab(None, 'SP_NAMES') - 0x8000
    return [d[b + 4 * i:b + 4 * i + 4].decode() for i in range(79)].index(name)

# the AI byte: MONST_MAGIC[4 * id + 2 + rnd(0..3)] (the C64's alignment; the dragons come out as [0, breath, breath, 0], a Magician as [$19 $13 $1B 0])
t = machine([2]); party(t); group(t, 22); t.call(t.L['FOEAI']); check(t.cpu.a == 0x1B, "FOEAI: the Magician's third AI byte (roll 2) is $1B: %x" % t.cpu.a)
t = machine([0]); party(t); group(t, 21); t.call(t.L['FOEAI']); check(t.cpu.a == 1, "FOEAI: the Conjuror's first byte is 1: %x" % t.cpu.a)
t = machine([1]); party(t); group(t, 47); t.call(t.L['FOEAI']); check(t.cpu.a == 0x57, "FOEAI: a Blue dragon's second byte is the breath code $57: %x" % t.cpu.a)
t = machine([3]); party(t); group(t, 47); t.call(t.L['FOEAI']); check(t.cpu.a == 0, 'FOEAI: ... and its fourth is 0 (melee)')

def run(code, rolls, mon=22, members=1, hpv=100):
    t = machine(rolls); party(t, hpv); group(t, mon, members)
    v = sim_bt.run_program(t, [' '] * 3, start=t.L['FOESPELL'], maxsteps=20_000_000) if False else None
    # (a trampoline: a holds the AI byte)
    c = t.cpu
    t.call(t.L['FOESPELL'], a=code)
    return t
def runtx(code, rolls, mon=22, members=1, hpv=100, setup=None):
    t = machine(rolls); party(t, hpv); group(t, mon, members)
    if setup: setup(t)
    # lda #code; jsr FOESPELL; rts: assembled at $FC00
    m = t.cpu.m; m[0xFC00:0xFC06] = bytes([0xA9, code, 0x20, t.L['FOESPELL'] & 255, t.L['FOESPELL'] >> 8, 0x60])
    v = sim_bt.run_program(t, [' '] * 3, start=0xFC00, maxsteps=20_000_000)
    return t, v.transcript()
# hero rating for the test party (level 4, class 0, speed 0, no items: 2 + class term + 2 ...) against monster 22 (rating 2 + r)
def _find():
    res = {}
    for r1 in range(8):
        for r2 in range(8):
            t = machine([r1, r2]); party(t); group(t, 22); t.poke('hb', 2)
            t.call(t.L['FSAVE']); res.setdefault({2: 'full', 1: 'half', 0: 'resisted'}[t.peek('fsav')], (r1, r2))
    return res
_SV = _find()
assert set(_SV) == {'full', 'half', 'resisted'}, _SV
def sv(out): return _SV[out]
# the hero is picked first (PICKHERO, C64 L5BFC: rnd & 3 = the slot: value 2 = hero 2), then the dice, then the hero's rnd and the monster's rnd
from_ai = lambda idx: idx
# AI byte 1 -> spell 1 (ARFI, parameter 1): one d4 (roll 3 = 4 points)
t0 = machine(); party(t0); 
t, tx = runtx(1, [2, 3, *sv('full')]);     check(hp(t, 2) == 96 and 'casts a spell' in tx and hp(t, 1) == 100, 'ARFI at full effect: 4 points to the picked hero (%d): %r' % (hp(t, 2), tx[-60:]))
t, tx = runtx(1, [2, 3, *sv('half')]);     check(hp(t, 2) == 98, 'a partial save halves it (%d)' % hp(t, 2))
t, tx = runtx(1, [2, 3, *sv('resisted')]); check(hp(t, 2) == 100 and 'but it had no effect!' in tx, 'a resisted spell does nothing (EA4 L65BC: "... casts a spell at <hero> but it had no effect!"): %r' % tx[-50:])
# breath: code $57 (Blue dragon): 16 d4 to EVERY hero, each saving on its own
t, tx = runtx(0x57, [3] * 16 + list(sv('full')) + [3] * 16 + list(sv('half')) + [3] * 16 + list(sv('resisted')) + [3] * 48 + [0, 7] * 3)
dm = [100 - hp(t, s) for s in range(1, 7)]
check(dm[:3] == [64, 32, 0] and 'breathes' in tx and 'repelled the spell' in tx, 'breath $57: 16 d4 each, full / half / repelled for the first three heroes: %r' % dm)
# MAST (spell 8: AI index 4): the party's blows are lost.  The party's saving throw (C64 L6961): hero 1, then hero 2; a full effect on either = it works
t, tx = runtx(4, [*sv('full')]); check(t.peek('ploss') == 1 and 'misses an attack' in tx, 'MAST: the party loses its blows: %r' % tx[-50:])
t, tx = runtx(4, [*sv('half'), *sv('full')]); check(t.peek('ploss') == 1, 'MAST: hero 1 saves, hero 2 does not: it works')
t, tx = runtx(4, [*sv('half'), *sv('resisted')]); check(t.peek('ploss') == 0 and 'no effect' in tx, 'MAST: neither hero 1 nor hero 2 fully hit: "but it had no effect!" %r' % tx[-40:])
# STTO / DEST (spell $3D = AI index 32; $41 = index 33): the hero is stoned / dead unless repelled
t, tx = runtx(32, [2, *sv('full')]); check(st(t, 2) == 4 and hp(t, 2) == 0 and 'struck down' in tx, 'STTO: stoned (%d)' % st(t, 2))
t, tx = runtx(33, [2, *sv('half')]); check(st(t, 2) == 3 and hp(t, 2) == 0, 'DEST: dead (a partial save does not help) (%d)' % st(t, 2))
t, tx = runtx(33, [2, *sv('resisted')]); check(st(t, 2) == 0 and hp(t, 2) == 100, 'DEST repelled')
# POST (spell 14 = AI index 13? AISPELL[7] = $0E) poison; MIWP (spell $29 = AI index 23) nuts
t, tx = runtx(7, [2, *sv('full')]); check(st(t, 2) == 1 and 'poisoned' in tx, 'POST: poisoned (%d) %r' % (st(t, 2), tx[-40:]))
t, tx = runtx(23, [2, *sv('full')]); check(st(t, 2) == 7 and 'nuts' in tx, 'MIWP: nuts (%d)' % st(t, 2))
t, tx = runtx(7, [2, *sv('full')], setup=lambda t: t.cpu.m.__setitem__(t.L['HEROES'] + 2 * CH + 0x3E, 3)); 
# an afflicted hero takes no new ailment (hero 2 is already dead: PICKHERO skips him, so the next hero is hit instead)
# whole rounds against casters and dragons: they cast / breathe now and then, nothing hangs, the party can die from it
seen = {'breathes': 0, 'casts': 0}
for seed in range(1, 25):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; m = t.cpu.m; L = t.L
    t.poke('rnd0', seed & 255); t.poke('rnd1', 1); t.poke('encon', 1)
    mon = (47, 22, 21, 71, 112)[seed % 5]
    m[L['GCNT']] = 2; m[L['GMON']] = mon
    for g in range(1, 4): m[L['GCNT'] + g] = 0
    m[L['GHP']] = 200; m[L['GHP'] + 1] = 200
    v = sim_bt.run_program(t, ['D'] * 6 + ['Y'] + [' '] * 6, start=L['ROUND'], maxsteps=80_000_000)
    tx = v.transcript(); seen['breathes'] += ' breathes' in tx; seen['casts'] += ' casts a spell' in tx
check(seen['breathes'] >= 2 and seen['casts'] >= 2, 'in 24 rounds against dragons and mages they breathe / cast: %r' % seen)
# ---- the rest of the monsters' spells (2026-11-18, C64 EA4 handlers) ----
G = lambda t, k, i=0: t.cpu.m[t.L[k] + i]
# FRFO (AI 2): the party's armour class - 1 for the fight (pfrfo, the C64's $3F); the party's saving throw
t, tx = runtx(2, [*sv('full')]); check(t.peek('pfrfo') == 1 and '...' in tx, 'foe FRFO: the party 1 lower in armour class: %r' % tx[-30:])
t, tx = runtx(2, [*sv('resisted'), *sv('half')]); check(t.peek('pfrfo') == 0 and 'no effect' in tx, 'foe FRFO saved')
# CURS (AI $11): our blows + 3 harder and - 3 damage (pcurse, $DF); FEAR is not on any monster's list
t, tx = runtx(0x11, [*sv('full')]); check(t.peek('pcurse') == 3, 'foe CURS: pcurse 3 (%d)' % t.peek('pcurse'))
t = machine(); t.poke('pcurse', 3); t.poke('fdl', 10); t.poke('fdh', 0); t.call(t.L['CURSDMG']); check((t.peek('fdl'), t.peek('fdh')) == (7, 0), 'CURSDMG: 10 - 3')
t = machine(); t.poke('pcurse', 3); t.poke('fdl', 2); t.poke('fdh', 0); t.call(t.L['CURSDMG']); check((t.peek('fdl'), t.peek('fdh')) == (0, 0), 'CURSDMG: not below 0')
t = machine(); t.poke('pcurse', 3); t.poke('fdl', 1); t.poke('fdh', 1); t.call(t.L['CURSDMG']); check((t.peek('fdl'), t.peek('fdh')) == (254, 0), 'CURSDMG: 257 - 3')
# PHBL (AI $0C) +1, INVI ($13) +4, MIMI ($1C) +3: the caster's own group harder to hit, no saving throw (gbon; the C64's wrap-around bug fixed)
for ai, want in ((0x0C, 1), (0x13, 4), (0x1C, 3)):
    t, tx = runtx(ai, []); check(G(t, 'gbon') == want and 'casts a spell' in tx, 'foe %02X: its group + %d armour class (%d)' % (ai, want, G(t, 'gbon')))
# WIST (AI $19): partial or full - the four parameters go to the backup (+$60) and the template takes their place, status 2; not again on a withered hero
TPL = bytes.fromhex('08410840')
def wist(rolls, status=0):
    def su(t):
        b = t.L['HEROES'] + 2 * CH; t.cpu.m[b + 0x10:b + 0x14] = bytes([0x91, 0x8A, 0x70, 0x62]); t.cpu.m[b + 0x3E] = status
    return runtx(0x19, rolls, setup=su)
t, tx = wist([2, *sv('half')]); b = t.L['HEROES'] + 2 * CH
check(bytes(t.cpu.m[b + 0x10:b + 0x14]) == TPL and bytes(t.cpu.m[b + 0x60:b + 0x64]) == bytes([0x91, 0x8A, 0x70, 0x62]) and st(t, 2) == 2 and 'withers' in tx,
      'WIST: swapped to the template, the backup kept, status 2: %r %r' % (bytes(t.cpu.m[b + 0x10:b + 0x14]).hex(), tx[-30:]))
t, tx = wist([2, *sv('resisted')]); check(bytes(t.cpu.m[b + 0x10:b + 0x14]) == bytes([0x91, 0x8A, 0x70, 0x62]) and st(t, 2) == 0, 'WIST resisted')
t, tx = wist([2, *sv('full')], status=1); check(bytes(t.cpu.m[b + 0x60:b + 0x64]) == bytes([0x91, 0x8A, 0x70, 0x62]) and st(t, 2) == 1, 'WIST on a poisoned hero: swapped, status stays 1')
def su2(t):
    b = t.L['HEROES'] + 2 * CH; t.cpu.m[b + 0x10:b + 0x14] = TPL; t.cpu.m[b + 0x60:b + 0x64] = bytes([0x91, 0x8A, 0x70, 0x62]); t.cpu.m[b + 0x3E] = 1
t, tx = runtx(0x19, [2, *sv('full')], setup=su2)
check(bytes(t.cpu.m[b + 0x60:b + 0x64]) == bytes([0x91, 0x8A, 0x70, 0x62]), 'WIST again on a withered hero: the backup is kept (original bug fixed)')
# POST at a partial save: poisoned now (EA4 $65A2: a partial save only halves the damage)
t, tx = runtx(7, [2, *sv('half')]); check(st(t, 2) == 1, 'POST: a partial save does not stop it (%d)' % st(t, 2))
# the summons: INWO (AI 6, parameter 0 -> SUMMON_CREAT[0] = $10) a real group; WIWO (AI $10, parameter $80) the same creature as an ILLUSION
d6 = bytes(sim_bt.BT().banks[6]); SC = d6[tab(None, 'SUMMON_CREAT') - 0x8000]
t, tx = runtx(6, [5]); check((G(t, 'GCNT', 1), G(t, 'GMON', 1), G(t, 'gill', 1), G(t, 'gorig', 1)) == (1, SC, 0, 0xFF) and 'appears' in tx and G(t, 'GHP', 100) > 0,
                            'INWO: a new group of one %d in slot 1, not an illusion, acts next round: %r hp %d' % (SC, tx[-40:], G(t, 'GHP', 100)))
t, tx = runtx(0x10, [5]); check((G(t, 'GCNT', 1), G(t, 'gill', 1)) == (1, 1), 'WIWO: an illusion group')
def full4(t):
    for g in range(4): t.cpu.m[t.L['GCNT'] + g] = 1
t, tx = runtx(6, [5], setup=full4); check(tx.rstrip().endswith('...') and G(t, 'GMON', 1) == 0, 'a summon with four groups out: "..." %r' % tx[-30:])
def dirty(t):
    m = t.cpu.m; m[t.L['fkill'] + 1] = 2; m[t.L['fkid'] + 1] = 5
t, tx = runtx(6, [5], setup=dirty); check(G(t, 'GCNT', 2) == 1 and G(t, 'GCNT', 1) == 0 and G(t, 'fkill', 1) == 2, 'a slot with another monster\'s kills is skipped (the experience stays right)')
# after the round: the party sees through an illusion group (L6ABC)
def runat(addr, rolls, setup):
    t = machine(rolls); party(t); group(t, 22); setup(t)
    m = t.cpu.m; m[0xFC00:0xFC04] = bytes([0x20, addr & 255, addr >> 8, 0x60])
    return t, sim_bt.run_program(t, [' '] * 3, start=0xFC00, maxsteps=20_000_000).transcript()
def ill(fd):
    def su(t):
        m = t.cpu.m; m[t.L['GCNT'] + 1] = 2; m[t.L['GMON'] + 1] = 16; m[t.L['gill'] + 1] = 1; m[t.L['GCNT'] + 2] = 1; m[t.L['GMON'] + 2] = 30; t.poke('fdisb', fd)
    return su
t, tx = runat(t.L['FOEDISB'], [], ill(1))
check(G(t, 'GMON', 1) == 30 and G(t, 'GCNT', 1) == 1 and G(t, 'GCNT', 2) == 0 and G(t, 'fkill', 1) == 0 and 'disbelieves' in tx and t.peek('fdisb') == 0,
      'DISB: the illusion group goes (one kill), the groups close up, the flag ends with the round: %r' % tx[-40:])
t, tx = runat(t.L['FOEDISB'], [], ill(0xFF)); check(G(t, 'GMON', 1) == 30 and t.peek('fdisb') == 0xFF, "DIIL: gone too, DIIL's flag lasts the fight")
t, tx = runat(t.L['FOEDISB'], [*sv('resisted')], ill(0)); check(G(t, 'GMON', 1) == 30, 'no DISB: hero 1 repels it - gone')
t, tx = runat(t.L['FOEDISB'], [*sv('half')], ill(0)); check(G(t, 'GMON', 1) == 16 and G(t, 'gill', 1) == 1, 'no DISB: a partial save - the illusion holds')
# the illusion flag, the group armour and attack bonus move with their group when the groups close up; a new fight clears them
def mv(t):
    m = t.cpu.m; m[t.L['GCNT'] + 1] = 0; m[t.L['GCNT'] + 2] = 1; m[t.L['GMON'] + 2] = 30
    for k, v in (('gill', 1), ('gbon', 4), ('gatk', 7)): m[t.L[k] + 2] = v
t = machine(); party(t); group(t, 22); mv(t); t.call(t.L['COMPACT'])
check([G(t, k, 1) for k in ('gill', 'gbon', 'gatk')] == [1, 4, 7] and [G(t, k, 2) for k in ('gill', 'gbon', 'gatk')] == [0, 0, 0], 'COMPACT moves gill / gbon / gatk')
t = machine(); t.poke('pfrfo', 2); t.poke('pcurse', 3); t.poke('fdisb', 1); t.cpu.m[t.L['gatk']] = 4; t.cpu.m[t.L['gill'] + 3] = 1; t.call(t.L['FIGHTPREP'])
check((t.peek('pfrfo'), t.peek('pcurse'), t.peek('fdisb'), G(t, 'gatk'), G(t, 'gill', 3)) == (0, 0, 0, 0, 0), 'a new fight clears the foes\' spell state (gatk was never cleared before)')
# the numbers in the blows: the foe's to-hit target (the hero's armour class, read at the to-hit roll) and the hero's target number
def foe_ac(**pokes):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; q = [3, 1]; seen = []
    def rnd(c):
        seen.append(t.peek('tmp3')); c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd; party(t); group(t, 22)
    for k, v in pokes.items(): t.poke(k, v)
    t.cpu.m[0xFC00:0xFC04] = bytes([0x20, t.L['FOEATK'] & 255, t.L['FOEATK'] >> 8, 0x60])
    sim_bt.run_program(t, [' '] * 4, start=0xFC00, maxsteps=20_000_000)
    return seen[3]                                    # (FOEAI, PICKHERO, the blow's verb (FHEAD), then the to-hit roll)
a0 = foe_ac(); check(a0 == 6, 'the foe rolls against the hero\'s armour class 6 (%d)' % a0)
check(foe_ac(pfrfo=2) == 4, "a foe's FRFO x2: 2 lower (%d)" % foe_ac(pfrfo=2))
check(foe_ac(pfrfo=9) == 0, 'not below 0 (%d)' % foe_ac(pfrfo=9))
check(foe_ac(tsac=3) == 9, "The Traveller's Tune on the road: 3 higher (%d)" % foe_ac(tsac=3))
def hero_tgt(pcurse=0, gb=0):
    t = machine([0] * 6); party(t); group(t, 22); t.poke('fh', 1); t.poke('fgsel', 0); t.poke('pcurse', pcurse); t.cpu.m[t.L['gbon']] = gb
    t.cpu.m[0xFC00:0xFC04] = bytes([0x20, t.L['HEROATK'] & 255, t.L['HEROATK'] >> 8, 0x60])
    sim_bt.run_program(t, [' '] * 3, start=0xFC00, maxsteps=20_000_000); return t.peek('ftgt')
h0 = hero_tgt(); check(hero_tgt(pcurse=3) == min(21, h0 + 3), "a foe's CURS: our target number 3 higher (%d -> %d)" % (h0, hero_tgt(pcurse=3)))
check(h0 < 21 and hero_tgt(gb=20) == 21 and hero_tgt(gb=1) >= h0, 'the group\'s own PHBL / INVI / MIMI: its armour class higher (%d, %d)' % (h0, hero_tgt(gb=20)))
# SPBI does not take a creature from an illusion group (C64 L60FA)
t = machine(); party(t); group(t, 22, 2); t.cpu.m[t.L['gill']] = 1; t.poke('ftg', 0); t.cpu.m[t.L['HEROES']] = 0
t.call(t.L['SPSUMMON']); check(G(t, 'GCNT') == 2 and t.cpu.m[t.L['HEROES']] == 0, 'SPBI: not from an illusion')
# (R)un (fight_or_run): first the saving throw of hero 1 against group 0 (disbelieve_roll: the hero clearly better = away), then 1 in 8, then above ground by day 1 in 4
def runchk(mon, rolls, under=1):
    t = machine(rolls); party(t); group(t, mon); t.poke('dunder', under); t.poke('c_part', 0)
    t.call(t.L['RUNCHK']); return t.cpu.c
check(runchk(1, [0, 0, 1, 1]) == 1, 'run: hero 1 clearly better than a weak monster (rating 0): away on the saving throw')
check(runchk(120, [0, 0, 1, 1]) == 0, 'run: against a strong monster (rating 15) the saving throw fails, then 1 in 8 and the dungeon rule: no escape')
check(runchk(120, [0, 0, 0]) == 1, 'run: ... unless the 1 in 8 roll comes up')
check(runchk(120, [0, 0, 1, 0], under=0) == 1, 'run: above ground by day, 1 in 4 more')
# " point(s) of damage." (the C64's " point/\\s\\ of damage"): no "s" for exactly 1
for v_, want in ((1, ' point of damage'), (2, ' points of damage'), (256, ' points of damage')):   # (the line's end, "." or ", killing him!", is DMGTAIL's)
    t = machine(); t.poke('fdl', v_ & 255); t.poke('fdh', v_ >> 8); t.poke('ep', 0); t.call(t.L['APPTS'])
    got = bytes(t.cpu.m[0x0400:0x0400 + t.peek('ep')]).decode('latin1')
    check(got == want, 'damage wording for %d: %r' % (v_, got))
print('foe spell test: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
