#!/usr/bin/env python3
"""Spells that act on a foe group: MAST / HYIM (the group loses its next turn), FRFO (it is easier to hit), FEAR / CURS (its attacks hit less often); the per-group state follows the
groups when they are squeezed together, and the foes' to-hit roll and a hero's blow use it."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
inc = open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read()
def tab(name): return int(re.search(name + r' = \$([0-9A-F]+)', inc).group(1), 16)
def machine(rolls):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 0
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    return t
def model(t, lvl, cls, speed, mon, defbon, gear2, r1, r2):
    r = min(lvl // 2, 18) + defbon
    r += t.cpu.m[tab('B4_PALAC') + min(lvl // 2, 15)] if cls == 7 else t.cpu.m[tab('B4_CLASSAC') + cls]
    r += (speed & 7) + (2 if gear2 else 0)
    L = r + r1 + 1
    A = ((mon if mon else 0x20) >> 3) + r2
    if A < L: return 'full'
    return 'resisted' if max(A - 4, 0) >= L else 'half'
def setup(code, rolls, members=1, mon=90, lvl=3):
    t = machine(rolls); b = t.L['HEROES'] + CH; m = t.cpu.m
    for off, val in ((0x40, 5), (0x41, 5), (0x42, 5), (0x43, 5), (0x23, lvl), (0x22, 0), (0x38, 3), (0x12, 0), (0x36, 0), (0x37, 40)): m[b + off] = val
    m[b] = ord('A'); m[b + 0x4F] = 0
    m[t.L['GCNT']] = members; m[t.L['GMON']] = mon
    for g in range(1, 4): m[t.L['GCNT'] + g] = 0
    t.poke('fh', 1); t.poke('incombat', 1)
    return t
def cast(t, code):
    if t.peek('incombat'): return sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r']).transcript()     # chosen at command time, cast on the turn
    v = sim_bt.run_program(t, list(code) + ['\r', ' ', ' '], start=t.L['SPCAST']); return v.transcript()
t0 = machine([]); outs = {}
for r1 in range(8):
    for r2 in range(8): outs.setdefault(model(t0, 3, 3, 0, 90, 0, True, r1, r2), (r1, r2))
full, half, res = outs['full'], outs['half'], outs['resisted']
g = lambda t, name, i=0: t.cpu.m[t.L[name] + i]
# MAST: full effect only
t = setup('MAST', list(full)); tx = cast(t, 'MAST'); check(g(t, 'gpend') == 1 and 'no effect' not in tx, 'MAST at full effect: the group is queued to skip: pend %d %r' % (g(t, 'gpend'), tx[-40:]))
for name, o in (('partial', half), ('resisted', res)):
    t = setup('MAST', list(o)); tx = cast(t, 'MAST'); check(g(t, 'gpend') == 0 and 'no effect' in tx, 'MAST %s: nothing happens: %r' % (name, tx[-40:]))
t = setup('HYIM', list(full)); tx = cast(t, 'HYIM'); check(g(t, 'gpend') == 1, 'HYIM: the same')
# FEAR +1, CURS +3 on the group's armour class modifier
t = setup('FEAR', list(full)); tx = cast(t, 'FEAR'); check(g(t, 'gacm') == 1, 'FEAR: +1 (%d) %r' % (g(t, 'gacm'), tx[-30:]))
t = setup('CURS', list(full)); cast(t, 'CURS'); check(g(t, 'gacm') == 3, 'CURS: +3 (%d)' % g(t, 'gacm'))
t = setup('CURS', list(half)); tx = cast(t, 'CURS'); check(g(t, 'gacm') == 0 and 'no effect' in tx, 'CURS needs a full effect')
# FRFO: one lower armour class for our blows; the saving throw first, as MAST's (C64 EA4 $6888: jsr L6961)
t = setup('FRFO', list(full)); tx = cast(t, 'FRFO'); check(g(t, 'gdmg') == 1 and 'casts a spell' in tx, 'FRFO: the group is easier to hit')
t = setup('FRFO', list(half)); tx = cast(t, 'FRFO'); check(g(t, 'gdmg') == 0 and 'no effect' in tx, 'FRFO needs a full effect of the saving throw')

# PHBL / INVI / MIMI: the party's armour class bonus (+1 / +4 / +3) for the fight, stacking; SOSH / VANI / AIAR: the caster's own (+1 / +5 / +1); no saving throw
for code, want in (('PHBL', 1), ('INVI', 4), ('MIMI', 3)):
    t = setup(code, []); tx = cast(t, code); check(g(t, 'spac') == want and 'casts a spell' in tx, '%s: party AC +%d (%d)' % (code, want, g(t, 'spac')))
t = setup('PHBL', []); t.poke('spac', 4); cast(t, 'PHBL'); check(g(t, 'spac') == 5, 'party bonuses stack')
for code, want in (('SOSH', 1), ('VANI', 5), ('AIAR', 1)):
    t = setup(code, []); cast(t, code); check(g(t, 'hac', 1) == want and g(t, 'spac') == 0 and all(g(t, 'hac', i) == 0 for i in (0, 2, 3)), '%s: the caster\'s own AC +%d (%d)' % (code, want, g(t, 'hac', 1)))

# SPBI: a creature of the group joins as the ally, with the front member's hit points; the group is one weaker (the last member takes his place); resisted: nothing
t = setup('SPBI', list(full)); m = t.cpu.m; L = t.L; m[L['GCNT']] = 3
for i, hpv in enumerate((30, 20, 10)): m[L['GHP'] + i] = hpv
tx = cast(t, 'SPBI'); r = m[L['HEROES']:L['HEROES'] + CH]
check(r[0x16] == 90 and r[0x38] == 0x0A and r[0x33] == 30 and r[0x31] == 30, 'SPBI: the ally is a monster 90 with 30 hit points: id %d hp %d' % (r[0x16], r[0x33]))
check(g(t, 'GCNT') == 2 and [g(t, 'GHP', i) for i in range(3)] == [10, 20, 0], 'SPBI: the group is one weaker, the last member in front: %r' % [g(t, 'GHP', i) for i in range(3)])
check('joins your party' in tx, 'SPBI: announced')
t = setup('SPBI', list(res)); m = t.cpu.m; m[t.L['GHP']] = 30; tx = cast(t, 'SPBI'); check(m[t.L['HEROES']] == 0 and g(t, 'GCNT') == 1 and 'no effect' in tx, 'SPBI resisted: no ally, the group stays')
t = setup('SPBI', list(full)); m = t.cpu.m; m[t.L['GHP']] = 7; cast(t, 'SPBI'); check(g(t, 'GCNT') == 0 and m[t.L['HEROES'] + 0x33] == 7, 'SPBI on the last member empties the group')

# BASK / WROV / OGST: a chosen hero's attack bonus; VOPL / MAGA: extra d8 dice (hero 3 chosen by key); outside a fight nothing happens
def hbuff(code, hero='3'):
    t = setup(code, []); m = t.cpu.m
    for off in (0x40, 0x41, 0x42, 0x43): m[t.L['HEROES'] + CH + off] = 9
    m[t.L['HEROES'] + 3 * CH] = ord('C')
    v = sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r', hero]); return t
for code, want in (('BASK', 4), ('WROV', 10), ('OGST', 7)):
    t = hbuff(code); check(g(t, 'hatk', 3) == want and g(t, 'hatk', 1) == 0 and g(t, 'hdice', 3) == 0, '%s: hero 3 gets +%d to hit and damage (%d)' % (code, want, g(t, 'hatk', 3)))
for code, want in (('VOPL', 1), ('MAGA', 2)):
    t = hbuff(code); check(g(t, 'hdice', 3) == want and g(t, 'hatk', 3) == 0, '%s: hero 3 gets %d extra d8 (%d)' % (code, want, g(t, 'hdice', 3)))
t = hbuff('BASK'); t2 = machine([]); 
def blow(hatk=0, hdice=0, rolls=(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)):
    t = machine(list(rolls)); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
    m[b] = ord('A'); m[b + 0x4F] = 0; m[b + 0x38] = 0; m[b + 0x10] = 0; m[b + 0x4F + 0x00] = 0
    for k in range(8): m[b + 0x4F + 2 * k] = 0
    m[L['GCNT']] = 1; m[L['GMON']] = 90; m[L['GHP']] = 250
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    m[L['hatk'] + 1] = hatk; m[L['hdice'] + 1] = hdice; t.poke('fh', 1); t.poke('fgsel', 0)
    sim_bt.run_program(t, [' '], start=L['HEROATK']); return 250 - m[L['GHP']]
d0 = blow(rolls=(0, 0) + (0,) * 8); d40 = blow(hatk=40, rolls=(0, 0) + (0,) * 8)
check(d0 == 0 and d40 > 0, 'the attack bonus turns a miss into a hit (%d -> %d)' % (d0, d40))
da = blow(hatk=40, rolls=(7, 7, 0)); db = blow(hatk=45, rolls=(7, 7, 0))
check(db - da == 5, 'and adds its points to the damage (%d -> %d)' % (da, db))
dd = blow(hatk=40, rolls=(7, 7, 0)); de = blow(hatk=40, hdice=2, rolls=(7, 7, 0, 7, 7))
check(de - dd == 16, 'extra dice add d8 each: 2 x (7 + 1) (%d -> %d)' % (dd, de))

T3 = ('ARFI', 'POST', 'MIJA', 'MIFI', 'MIWP', 'HOWA', 'WIST', 'SPTO', 'STTO', 'DEST', 'DEBA')     # the C64's target type 3: a member, S or a foe group (EA4 L9606 & 7)
# HOWA / DEBA / REDE / DMST: only the listed monsters are hurt (the others: "but it fizzled!", EA4 L6498); `parameter` d4 per target (HOWA 6, DEBA 32; REDE 16, DMST 32 per member)
def anti(code, mon, members=1, nd=0, full_roll=True):
    # rolls: nd d4 rolls per target (value 3 -> 4 points), then the saving throw's two rolls (a full effect)
    rolls = []
    for i in range(members): rolls += [3] * nd + [7, 0]
    t = machine(rolls); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
    for off in (0x40, 0x41, 0x42, 0x43): m[b + off] = 9
    m[b] = ord('A'); m[b + 0x23] = 3; m[b + 0x22] = 0; m[b + 0x38] = 3; m[b + 0x12] = 0; m[b + 0x36] = 0; m[b + 0x37] = 60; m[b + 0x4F] = 0
    m[L['GCNT']] = members; m[L['GMON']] = mon
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    for i in range(members): m[L['GHP'] + i] = 250
    t.poke('fh', 1); t.poke('incombat', 1)
    v = sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r'] + (['A'] if code in T3 else []))     # (type 3: asked even with one group - EA4 L62CA)
    return [250 - m[L['GHP'] + i] for i in range(members)], v.transcript()
dmg, tx = anti('HOWA', 0x0A, nd=6); check(dmg == [24] and ' and drains it for 24 points of damage' in tx, 'HOWA on a listed monster (list A, id 10): 6 d4 = 24: %r %r' % (dmg, tx[-40:]))
dmg, tx = anti('HOWA', 5, nd=6); check(dmg == [0] and 'fizzled' in tx, 'HOWA on another monster: fizzles')
dmg, tx = anti('HOWA', 0x4E, nd=6); check(dmg == [0] and 'fizzled' in tx, 'HOWA does not hurt a list B monster')
dmg, tx = anti('DEBA', 0x4E, nd=32); check(dmg == [128], 'DEBA on a list B monster (id $4E): 32 d4 = 128: %r' % dmg)
dmg, tx = anti('DEBA', 0x0A, nd=32); check(dmg == [0] and 'fizzled' in tx, 'DEBA does not hurt a list A monster')
dmg, tx = anti('REDE', 0x14, members=3, nd=16); check(dmg == [64, 64, 64], 'REDE hits every member of a list A group: 16 d4 each: %r' % dmg)
dmg, tx = anti('DMST', 0x5F, members=2, nd=32); check(dmg == [128, 128], 'DMST hits every member of a list B group: 32 d4 each: %r' % dmg)
dmg, tx = anti('REDE', 0x5F, members=2, nd=16); check(dmg == [0, 0] and 'fizzled' in tx, 'REDE on a list B group: fizzles')

# STTO / DEST remove one foe unless the saving throw resists completely (partial does not help); POST MIWP WIST ANDE do nothing to foes; ANMA +2 defence (max 6); SPTO 12 d4
def kill(code, o, members=3):
    t = machine(list(outs[o])); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
    for off in (0x40, 0x41, 0x42, 0x43): m[b + off] = 9
    m[b] = ord('A'); m[b + 0x23] = 3; m[b + 0x22] = 0; m[b + 0x38] = 3; m[b + 0x12] = 0; m[b + 0x36] = 0; m[b + 0x37] = 60; m[b + 0x4F] = 0
    m[L['GCNT']] = members; m[L['GMON']] = 90
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    for i in range(members): m[L['GHP'] + i] = 99
    t.poke('fh', 1); t.poke('incombat', 1)
    v = sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r'] + (['A'] if code in T3 else []))
    return m[L['GCNT']], v.transcript(), t
for code in ('STTO', 'DEST'):
    for o in ('full', 'half'):
        n_, tx, t = kill(code, o); check(n_ == 2 and ('and stones it!' if code == 'STTO' else 'and critically hits it!') in tx, '%s (%s): one foe is removed: %d left %r' % (code, o, n_, tx[-40:]))
    n_, tx, t = kill(code, 'resisted'); check(n_ == 3 and 'no effect' in tx, '%s resisted: nothing' % code)
for code in ('POST', 'MIWP', 'WIST'):                   # (ANDE is cast at a party member only: spelltarget_test.py)
    n_, tx, t = kill(code, 'full'); check(n_ == 3 and 'casts a spell' in tx, '%s: no effect on a foe' % code)
# DISB / DIIL (C64 EA4 $61BC): no illusion foes here, so nothing happens to the foes; their cost is paid; DIIL renames an impostor (CH_NEG = $4D) "Doppleganger", DISB does not
for code, cost in (('DISB', 4), ('DIIL', 8)):
    def imp(t):
        m = t.cpu.m; H = t.L['HEROES']
        for s, nm, neg in ((2, b'Bob', 1), (3, b'Carl', 0)):
            b = H + s * CH; m[b:b + 15] = nm.ljust(15); m[b + 0x4D] = neg
        return m, H
    t = machine([]); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
    for off in (0x40, 0x41, 0x42, 0x43): m[b + off] = 9
    m[b] = ord('A'); m[b + 0x23] = 3; m[b + 0x22] = 0; m[b + 0x38] = 3; m[b + 0x12] = 0; m[b + 0x36] = 0; m[b + 0x37] = 60; m[b + 0x4F] = 0
    m[L['GCNT']] = 2; m[L['GMON']] = 90
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    t.poke('fh', 1); t.poke('incombat', 1); m, H = imp(t)
    tx = sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r']).transcript()
    check('casts a spell' in tx and 'not in this version' not in tx and m[b + 0x37] == 60 - cost and m[L['GCNT']] == 2, '%s: cast, %d points paid, foes untouched: %r' % (code, cost, tx[-50:]))
    n2, n3 = bytes(m[H + 2 * CH:H + 2 * CH + 15]), bytes(m[H + 3 * CH:H + 3 * CH + 15])
    if code == 'DIIL': check(n2 == b'Doppleganger   ' and n3 == b'Carl'.ljust(15), 'DIIL unmasks the impostor only: %r %r' % (n2, n3))
    else: check(n2 == b'Bob'.ljust(15), 'DISB renames nobody: %r' % n2)
t = setup('ANMA', []); cast(t, 'ANMA'); check(g(t, 'defbon') == 2, 'ANMA: defence bonus +2'); t.poke('defbon', 5); cast(t, 'ANMA'); check(g(t, 'defbon') == 6, 'ANMA: at most 6')
dmg, tx = anti('SPTO', 90, nd=12) if False else (None, None)
t = machine([3] * 12 + [7, 0]); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
for off in (0x40, 0x41, 0x42, 0x43): m[b + off] = 9
m[b] = ord('A'); m[b + 0x23] = 3; m[b + 0x22] = 0; m[b + 0x38] = 3; m[b + 0x12] = 0; m[b + 0x36] = 0; m[b + 0x37] = 60; m[b + 0x4F] = 0
m[L['GCNT']] = 1; m[L['GMON']] = 90; m[L['GHP']] = 250
for gg in range(1, 4): m[L['GCNT'] + gg] = 0
t.poke('fh', 1); t.poke('incombat', 1); sim_bt.command_and_turn(t, ['C'] + list('SPTO') + ['\r', 'A'])
check(250 - m[L['GHP']] == 48, 'SPTO: 12 d4 once = 48 (%d)' % (250 - m[L['GHP']]))

# the summon-monster spells: count -> SUMMON_CREAT -> a canned ally (< 5) or a monster; a wizard's spell (parameter bit 7) makes an illusion
SC = bytes.fromhex('101d000f6579020a144e333c5f7c6b6f7e3b551d624f7f6b04707c1966 5d'.replace(' ', ''))
def summon(code, rolls=(), incombat=1):
    t = setup(code, list(rolls) + [1]); m = t.cpu.m
    for off in (0x40, 0x41, 0x42, 0x43): m[t.L['HEROES'] + CH + off] = 9
    t.poke('incombat', incombat)
    tx = cast(t, code); return t, tx, bytes(m[t.L['HEROES']:t.L['HEROES'] + CH])
t, tx, r = summon('INWO'); check(r[0x16] == SC[0] and r[0x38] == 0x0A and r[0x17] == 0 and r[0] != 0, 'INWO: count 0 -> monster %d joins: id %d class %d' % (SC[0], r[0x16], r[0x38]))
t, tx, r = summon('TADU'); check(r[0x16] == 0 and r[0x38] == 0x0B and r[0x17] == 1 and bytes(r[:5]) == b'Dummy' and r[0x33] in (1, 2, 3, 4), 'TADU: count 2 -> Dummy, as an illusion (class $0B, flag): %r hp %d' % (bytes(r[:12]), r[0x33]))
check(list(r[0x11:0x16]) == [255, 255, 255, 255, 1] and r[0x3F] == 11, 'Dummy: AI bytes $FF, attack spec 1, AC 11')
t, tx, r = summon('ANSW'); check(bytes(r[:13]) == b'Joe the Sword' and r[0x33] == 20 and r[0x3F] == 13 and r[0x15] == 5 and r[0x38] == 0x0A and r[0x17] == 0, 'ANSW: count 6 -> Joe the Sword, 20 hit points, AC 13, strength 5')
t, tx, r = summon('SUDE', [0]); check(r[0x16] == SC[7], 'SUDE (bit 6): count 7 + rnd(0..1) = 7 -> monster %d (%d)' % (SC[7], r[0x16]))
t, tx, r = summon('SUDE', [1]); check(r[0x16] == SC[8], 'SUDE: count 8 -> monster %d (%d)' % (SC[8], r[0x16]))
t, tx, r = summon('GRSU', [1]); check(r[0x16] == SC[16], 'GRSU: count 16 -> monster %d (%d)' % (SC[16], r[0x16]))
t, tx, r = summon('WIGI'); check(r[0x38] == 0x0B and r[0x17] == 1 and r[0x16] == SC[5], 'WIGI: an illusion of monster %d' % SC[5])
t, tx, r = summon('INWO', incombat=0); check(r[0] == 0 and 'joins' not in tx, 'outside a fight a summon spell does nothing (and does not crash)')
# an existing ally is replaced
t = setup('INWO', [1]); m = t.cpu.m; t.call(t.L['ALLYMAKE'], a=3)
for off in (0x40, 0x41, 0x42, 0x43): m[t.L['HEROES'] + CH + off] = 9
cast(t, 'INWO'); check(m[t.L['HEROES'] + 0x16] == SC[0], 'a new summon replaces the old ally')
# the illusion is tested after every round: held on a full saving throw, else seen through
def illusion(outcome):
    t = machine([1] + list(outcomes[outcome])); m = t.cpu.m; L = t.L; b = L['HEROES']
    m[b + CH] = ord('A'); m[b + CH + 0x23] = 3; m[b + CH + 0x22] = 0; m[b + CH + 0x38] = 3; m[b + CH + 0x12] = 0; m[b + CH + 0x4F] = 0
    t.call(L['ALLYCANNED'], a=0); m[b + 0x17] = 1; m[b + 0x38] = 0x0B
    m[L['GCNT']] = 1; m[L['GMON']] = 90
    v = sim_bt.run_program(t, [' '], start=L['ALLYDISB']); return m[b] != 0, v.transcript()
outcomes = {'full': full, 'half': half, 'resisted': res}
kept, tx = illusion('full'); check(kept and 'see through' not in tx, 'an illusion holds on a full saving throw')
for o in ('half', 'resisted'):
    kept, tx = illusion(o); check(not kept and 'see through your illusion' in tx, 'an illusion is seen through (%s): the ally is released' % o)

# the per-group state follows the groups when an empty one is squeezed out (the Z80 moves only some of its tables)
t = machine([]); m = t.cpu.m; L = t.L
m[L['GCNT']] = 0; m[L['GCNT'] + 1] = 2; m[L['GMON'] + 1] = 7; m[L['GCNT'] + 2] = 1; m[L['GMON'] + 2] = 8
for nm, vals in (('gskip', (0, 1, 0)), ('gpend', (0, 0, 1)), ('gdmg', (0, 2, 0)), ('gacm', (0, 0, 3))):
    for i, v in enumerate(vals): m[L[nm] + i] = v
t.call(L['COMPACT'])
check([g(t, 'gskip', i) for i in range(3)] == [1, 0, 0] and [g(t, 'gpend', i) for i in range(3)] == [0, 1, 0] and [g(t, 'gdmg', i) for i in range(3)] == [2, 0, 0] and [g(t, 'gacm', i) for i in range(3)] == [0, 3, 0],
      'COMPACT moves the group state down with its group')

# a foe group's blows: its armour class modifier is added to the target's (CURS: harder to hit).  One foe, hero AC 6, strength 0: roll 7 + 7 + 2 = 16 against 6 hits; with +12 (18) it misses
def foe(mod, tune=0):
    t = machine([0, 0, 0, 7, 7, 0, 0, 0, 0, 0, 0, 0]); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH      # (AI byte, the target, the blow's verb, then the to-hit roll)
    m[b] = ord('A'); m[b + 0x3F] = 6; m[b + 0x32] = 0; m[b + 0x33] = 50; m[b + 0x3E] = 0
    for s in range(2, 7): m[L['HEROES'] + s * CH] = 0
    m[L['GCNT']] = 1; m[L['GMON']] = 1
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    m[L['gacm']] = mod; t.poke('songac', tune); t.poke('ftg', 0)
    v = sim_bt.run_program(t, [' '], start=L['FOEATK']); return v.transcript()
check(', and hits for ' in foe(0), 'a foe hits an unprotected hero: %r' % foe(0)[-60:])
tx = foe(12); check(', but misses!' in tx, 'with +12 the same roll misses: %r' % tx[-50:])
tx = foe(0, 12); check(', but misses!' in tx, "the Traveller's Tune (+12) makes the foe miss (it used to help the foes): %r" % tx[-50:])

# the foe's roll against the hero's AC includes both bonuses
def foe2(spac=0, hac=0):
    t = machine([0, 0, 0, 7, 7, 0, 0, 0, 0, 0, 0, 0]); m = t.cpu.m; L = t.L; b = L['HEROES'] + CH
    m[b] = ord('A'); m[b + 0x3F] = 6; m[b + 0x32] = 0; m[b + 0x33] = 50; m[b + 0x3E] = 0
    for s_ in range(2, 7): m[L['HEROES'] + s_ * CH] = 0
    m[L['GCNT']] = 1; m[L['GMON']] = 1
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    m[L['spac']] = spac; m[L['hac'] + 1] = hac; t.poke('ftg', 0)
    return sim_bt.run_program(t, [' '], start=L['FOEATK']).transcript()
check(', and hits for ' in foe2(), 'baseline: the foe hits')
check(', but misses!' in foe2(spac=12), 'the party bonus makes it miss')
check(', but misses!' in foe2(hac=12), "the hero's own bonus makes it miss")

# a round: a group with a queued skip strikes in the round after, and not the one after that; a frozen group does not attack
def rnd_run(gskip, gpend=0):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; m = t.cpu.m; L = t.L
    m[L['GCNT']] = 2; m[L['GMON']] = 5
    for gg in range(1, 4): m[L['GCNT'] + gg] = 0
    m[L['GHP']] = 30; m[L['GHP'] + 1] = 30
    m[L['gskip']] = gskip; m[L['gpend']] = gpend
    v = sim_bt.run_program(t, ['D'] * 6 + ['Y'] + [' '] * 4, start=L['ROUND'], maxsteps=60_000_000)
    return t, v.transcript()
blows = lambda tx: ', and hits for ' in tx or ', but misses!' in tx     # (a foe's blow: the heroes only defend here)
t, tx = rnd_run(0); check(blows(tx), 'a group that is free attacks')
t, tx = rnd_run(1); check(not blows(tx), 'a group with a skip does not attack')
t, tx = rnd_run(0, 1); check(blows(tx) and g(t, 'gskip') == 1 and g(t, 'gpend') == 0, 'a queued skip applies from the next round: skip %d pend %d' % (g(t, 'gskip'), g(t, 'gpend')))
t, tx = rnd_run(1); check(g(t, 'gskip') == 0, 'and it is used up after one round')

# a hero's blow: the group's armour class is lowered by FRFO's modifier
print('group spell test: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
