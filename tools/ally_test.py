#!/usr/bin/env python3
"""The ally (source/ally.s, hero slot 0): the record built for a monster, its turn (one of the 4 AI bytes: 0 = attack), the foes picking it as a target, its release, a whole round with it."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def mk(seed=1, rolls=None):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    t.poke('rnd0', seed & 255); t.poke('rnd1', 1)
    if rolls is not None:
        q = list(rolls)
        def rnd(c): c.a = q.pop(0) if q else 1
        t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    return t
def rec(t, s=0): b = t.L['HEROES'] + s * CH; return bytes(t.cpu.m[b:b + CH])
tab = lambda t, name, i: t.cpu.m[int(re.search(name + r' = \$([0-9A-F]+)', open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read()).group(1), 16) + i]
mmagic = lambda t, i: t.banks[6][int(re.search(r'MMAGIC = \$([0-9A-F]+)', open(os.path.join(sim_bt.B, 'data', 'spell.inc')).read()).group(1), 16) - 0x8000 + i]

# the record
for mid in (1, 5, 30, 60, 90):
    t = mk(mid); t.call(t.L['ALLYMAKE'], a=mid); r = rec(t)
    nm = r[:r.index(0)].decode('ascii') if 0 in r else ''
    hpbase = tab(t, 'B4_MHPAC', mid) >> 4
    check(len(nm) >= 3 and nm[0].isalpha(), 'monster %d: a name %r' % (mid, nm))
    check(r[0x38] == 0x0A and r[0x16] == mid and r[0x3E] == 0, 'monster %d: class $0A, id kept, status 0' % mid)
    hp = r[0x32] << 8 | r[0x33]; mx = r[0x30] << 8 | r[0x31]
    check(hp >= hpbase and hp == r[0x31] and mx == hp, 'monster %d: hit points %d (at least the base %d), current = maximum' % (mid, hp, hpbase))
    check(r[0x3F] == tab(t, 'B4_MHPAC', mid) & 15, 'monster %d: the armour class' % mid)
# a new ally replaces the old one
t = mk(); t.call(t.L['ALLYMAKE'], a=5); t.call(t.L['ALLYMAKE'], a=9); check(rec(t)[0x16] == 9 and rec(t)[0x3E] == 0, 'a new ally replaces the old')
# cleanup: dead / stoned / no hit points -> released; a healthy one stays
t = mk(); t.call(t.L['ALLYMAKE'], a=5); t.call(t.L['ALLYCHECK']); check(rec(t)[0] != 0, 'a healthy ally stays')
t.cpu.m[t.L['HEROES'] + 0x3E] = 3; t.call(t.L['ALLYCHECK']); check(rec(t) == bytes(CH), 'a dead ally is released')
t = mk(); t.call(t.L['ALLYMAKE'], a=5); t.cpu.m[t.L['HEROES'] + 0x32] = 0; t.cpu.m[t.L['HEROES'] + 0x33] = 0; t.call(t.L['ALLYCHECK']); check(rec(t) == bytes(CH), 'an ally without hit points is released')

# the foes' target (C64 L5BFC): the ally and heroes 1-3; without an ally, slot 0's share goes to hero 1
def picks(ally, N=700):
    t = mk(3); 
    if ally: t.call(t.L['ALLYMAKE'], a=5)
    cnt = [0] * 7
    for i in range(N):
        t.call(t.L['PICKHERO']); cnt[t.peek('hb')] += 1
    return cnt
c = picks(True); check(all(120 <= x <= 230 for x in c[:4]) and c[4:] == [0, 0, 0], 'with an ally the front (C64 L5BFC: ally and heroes 1-3) about 1 in 4 each: %r' % c)
c = picks(False); check(c[0] == 0 and 270 <= c[1] <= 430 and all(120 <= x <= 230 for x in c[2:4]) and c[4:] == [0, 0, 0], 'without an ally heroes 1-3 (slot 0 empty: the next one, hero 1, 1 in 2): %r' % c)

# the ally's turn: attack, miss, spell / nothing byte
def foes(t, mid=3, n=3, hp=20):
    m = t.cpu.m; L = t.L; m[L['GCNT']] = n; m[L['GMON']] = mid
    for i in range(n): m[L['GHP'] + i] = hp
    for g in range(1, 4): m[L['GCNT'] + g] = 0
mid_melee = next(i for i in range(1, 100) if all(mmagic(sim_bt.BT(), 4 * i + 2 + k) == 0 for k in range(4)))
t = mk(rolls=[1, 0, 0, 7, 7, 0, 3, 3, 3, 3]); t.call(t.L['ALLYMAKE'], a=mid_melee); foes(t); t.cpu.m[t.L['GHP']:t.L['GHP'] + 3] = bytes([20, 20, 20])
nm = rec(t)[:rec(t).index(0)].decode()
v = sim_bt.run_program(t, [' '], start=t.L['ALLYATK']); tx = v.transcript()
check(nm in tx and ', and hits ' in tx and ' at a ' in tx, 'a melee ally attacks (C64 EA4 L4B8F: "<ally> <verb> a <foe>, and hits for ..."): %r' % tx[-60:])
check(t.cpu.m[t.L['GHP']] < 20 or t.cpu.m[t.L['GCNT']] < 3, 'its blow hurts a foe')
t = mk(rolls=[1, 0, 0, 0, 0, 1, 1]); t.call(t.L['ALLYMAKE'], a=mid_melee); foes(t, mid=20)
v = sim_bt.run_program(t, [' '], start=t.L['ALLYATK']); check(', but misses!' in v.transcript(), 'a low roll misses: %r' % v.transcript()[-40:])
mid_spell = next(i for i in range(1, 100) if mmagic(sim_bt.BT(), 4 * i + 2) != 0)
t = mk(rolls=[1, 0, 0, 7, 7, 0, 3]); t.call(t.L['ALLYMAKE'], a=mid_spell); foes(t)
v = sim_bt.run_program(t, [' '], start=t.L['ALLYATK']); check('casts a spell' in v.transcript(), 'a spell-caster ally (AI byte not 0) casts at the foes (EA4 $4A5D): %r' % v.transcript())
# a breath (AI byte $4F..$59, EA4 L4AC5): BREATHD[code - $4F] d4 for every member of the front group, each saving (the party's group handler)
t = mk(seed=5); t.call(t.L['ALLYMAKE'], a=mid_melee); foes(t, hp=200)
for k in range(4): t.cpu.m[t.L['HEROES'] + 0x11 + k] = 0x57            # (16 d4: Blue dragon)
v = sim_bt.run_program(t, [' '] * 3, start=t.L['ALLYATK']); tx = v.transcript()
hp3 = list(t.cpu.m[t.L['GHP']:t.L['GHP'] + 3])
check('breathes' in tx and 'is fried for' in tx or 'breathes' in tx and 'is ' in tx and any(h < 200 for h in hp3) and all(h >= 200 - 64 for h in hp3), 'an ally breathes on the front group: %r %r' % (hp3, tx[-60:]))
t.cpu.m[t.L['HEROES'] + 0x10] = 1; t.cpu.m[t.L['GHP']:t.L['GHP'] + 3] = bytes([200] * 3)
v = sim_bt.run_program(t, [' '] * 3, start=t.L['ALLYATK'])
check(list(t.cpu.m[t.L['GHP']:t.L['GHP'] + 3]) == [200] * 3, 'a hostile ally does not breathe on the foes')
HP = lambda t, s: t.cpu.m[t.L['HEROES'] + s * CH + 0x32] * 256 + t.cpu.m[t.L['HEROES'] + s * CH + 0x33]
def hostile(ai, seed=5):
    t = mk(seed=seed); t.call(t.L['ALLYMAKE'], a=mid_melee); foes(t, hp=200)
    for s in range(1, 7):
        b = t.L['HEROES'] + s * CH; t.cpu.m[b + 0x32] = 1; t.cpu.m[b + 0x33] = 0; t.cpu.m[b + 0x3E] = 0
    for k in range(4): t.cpu.m[t.L['HEROES'] + 0x11 + k] = ai
    t.cpu.m[t.L['HEROES'] + 0x10] = 1
    v = sim_bt.run_program(t, [' '] * 4, start=t.L['ALLYATK'])
    return t, v.transcript(), [HP(t, s) for s in range(1, 7) if t.cpu.m[t.L['HEROES'] + s * CH]]
t, tx, hp = hostile(0x57)
check('breathes at the party...' in tx and sum(h < 256 for h in hp) + tx.count('repelled the spell') == len(hp) and t.peek('fally') == 0, 'C3: a hostile ally breathes on the whole party (L66B3): %r %r' % (hp, tx[-50:]))
t, tx, hp = hostile(1)
check('casts a spell' in tx and sum(h < 256 for h in hp) <= 1, 'C3: a hostile ally casts ARFI at one party member: %r %r' % (hp, tx[-50:]))
t, tx, hp = hostile(3)
check(all(h == 256 for h in hp) and t.cpu.m[t.L['hatk']] > 0 and all(t.cpu.m[t.L['gatk'] + g] == 0 for g in range(4)),
      'C3: a hostile ally\'s BASK strengthens the ally itself (hatk slot 0), no foe group (the C64 gave it to the hero it aimed at - original bug fixed): hatk %d %r' % (t.cpu.m[t.L['hatk']], tx[-50:]))
t = mk(); t.call(t.L['ALLYMAKE'], a=mid_melee); foes(t); t.cpu.m[t.L['HEROES'] + 0x3E] = 4
v = sim_bt.run_program(t, [' '], start=t.L['ALLYATK']); check(v.transcript() == '', 'a stoned ally does nothing')

# a whole round: the ally takes part (its line shows up)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
seen = 0
for seed in range(1, 9):
    t = mk(seed); t.poke('encon', 1); t.poke('dunder', 1); t.poke('c_copy', 1)
    t.call(t.L['ALLYMAKE'], a=mid_melee)
    nm = rec(t)[:rec(t).index(0)].decode()
    v = sim_bt.run_program(t, ['F', 'A', 'A', 'A', 'B', 'D', 'Y', ' '] * 40, start=t.L['FIGHT_O'], maxsteps=80_000_000)
    seen += nm in v.transcript() and (', and hits ' in v.transcript() or ', but misses!' in v.transcript())
check(seen >= 6, 'in a fight the ally takes its turns (%d of 8 fights show its line)' % seen)
print('ally: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
