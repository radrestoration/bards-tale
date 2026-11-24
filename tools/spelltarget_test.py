#!/usr/bin/env python3
"""The target of a combat spell as the C64 asks it (EA4 L62CA: the spell's type byte & 7) and a party member as the target of a spell aimed at foes (impostor.s SPMEMBER):
type 3 (ARFI MIJA MIFI POST MIWP HOWA WIST SPTO STTO DEST DEBA) "Cast at member #(1-n,S) or (F)oe group (A..)", asked even with one group; type 1 (WOHL FLRE OGST) members or S;
type 0 (ANDE ...) members only; MIBL (type 6) no prompt, the front group.  At a member: the saving throw (caster's rating against the target's), the damage / effect,
the ally struck turns hostile (L654A), HOWA / DEBA fizzle on a hero (L6492), stoned / paralysed / dead targets "...", ANDE raises the dead possessed with 100 hit points (L572D)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def H(t, s): return t.L['HEROES'] + s * CH
def hp(t, s): return t.cpu.m[H(t, s) + 0x32] << 8 | t.cpu.m[H(t, s) + 0x33]
def machine(caster_lvl=30, target_lvl=0, ally=False, groups=1, mon=90):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    t.cpu.traps[t.L['RND']] = lambda c: setattr(c, 'a', 0); t.cpu.m[t.L['RND']] = 0x60
    m = t.cpu.m
    for s in range(7):
        for k in range(CH): m[H(t, s) + k] = 0
    for s in (1, 2, 3):
        b = H(t, s); m[b] = ord('A') + s; m[b + 1] = ord('a')
        m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, 200, 0, 50
        m[b + 0x38] = 3; m[b + 0x23] = target_lvl
    b = H(t, 1); m[b + 0x23] = caster_lvl; m[b + 0x36] = 0; m[b + 0x37] = 200
    for off in (0x40, 0x41, 0x42, 0x43): m[b + off] = 7
    if ally:
        b = H(t, 0); m[b] = ord('W'); m[b + 1] = ord('a'); m[b + 0x16] = ally; m[b + 0x38] = 0x0A
        m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, 200, 0, 60
    for g in range(4):
        m[t.L['GCNT'] + g] = 2 if g < groups else 0; m[t.L['GMON'] + g] = mon
    for i in range(400): m[t.L['GHP'] + i] = 60
    t.poke('fh', 1); t.poke('incombat', 1)
    return t
def cast(t, code, *keys):
    return sim_bt.command_and_turn(t, ['C'] + list(code) + ['\r'] + list(keys)).transcript()
g = lambda t, name, i=0: t.cpu.m[t.L[name] + i]

# the prompts
t = machine(ally=22); tx = cast(t, 'ARFI', 'A')
check('Cast at member #(1-3,S) or (F)oe group (A)' in tx, 'type 3, one group: asked, S offered: %r' % tx[-120:])
check(g(t, 'GHP') < 60 and hp(t, 2) == 50, 'ARFI at group A: the foe is hurt (%d), no hero' % g(t, 'GHP'))
t = machine(groups=3); tx = cast(t, 'ARFI', 'C')
check('Cast at member #(1-3) or (F)oe group (A-C)' in tx and g(t, 'GHP', 200) < 60 and g(t, 'GHP') == 60, 'type 3, three groups, no ally: (A-C), C hits the third: %r' % tx[-80:])
t = machine(ally=22); tx = cast(t, 'WOHL', 'S')
check('Cast at member #(1-3,S)' in tx and 'Foe' not in tx and hp(t, 0) > 60, 'WOHL (type 1): members or S - the ally is healed (%d)' % hp(t, 0))
t = machine(ally=22); m = t.cpu.m; m[H(t, 2) + 0x3E] = 3; m[H(t, 2) + 0x33] = 0; tx = cast(t, 'ANDE', '2')
check('Cast at member #(1-3)' in tx and ',S' not in tx and 'Foe' not in tx, 'ANDE (type 0): members only: %r' % tx[-60:])
check(m[H(t, 2) + 0x3E] == 6 and hp(t, 2) == 100 and 'possessed' in tx, 'ANDE raises the dead hero possessed, 100 hit points (status %d hp %d)' % (m[H(t, 2) + 0x3E], hp(t, 2)))
t = machine(); tx = cast(t, 'ANDE', '2')
check(t.cpu.m[H(t, 2) + 0x3E] == 0 and hp(t, 2) == 50 and '...' in tx, 'ANDE at a living hero: "..."')
t = machine(groups=2); tx = cast(t, 'MIBL')
check('Cast at' not in tx and 'which group' not in tx and g(t, 'GHP') < 60 and g(t, 'GHP', 100) == 60, 'MIBL (type 6): no prompt, the front group')
t = machine(); tx = cast(t, 'ARFI', '5')
check(t.peek('cmd') == 0 and g(t, 'cmd', 1) == 0, 'a member past the last: abandoned')

# at a member
t = machine(); tx = cast(t, 'ARFI', '2')
check(hp(t, 2) == 50 - 30 and g(t, 'GHP') == 60 and 'casts a spell at Ca and fries him for 30 points of damage.' in tx, 'ARFI at hero 2: 30 levels x 1d4 (rolls 1): %d %r' % (hp(t, 2), tx[-60:]))
t = machine(caster_lvl=0, target_lvl=36); tx = cast(t, 'ARFI', '2')
check(hp(t, 2) == 50 and 'no effect' in tx, 'the target\'s saving throw: resisted (%d) %r' % (hp(t, 2), tx[-40:]))
t = machine(ally=22); tx = cast(t, 'ARFI', 'S')
check(t.cpu.m[H(t, 0) + 0x10] == 1 and hp(t, 0) < 60, 'ARFI at the ally: hurt and turned hostile (L654A)')
t = machine(); tx = cast(t, 'STTO', '3')
check(t.cpu.m[H(t, 3) + 0x3E] == 4 and hp(t, 3) == 0, 'STTO at hero 3: stoned')
t = machine(); tx = cast(t, 'POST', '2')
check(t.cpu.m[H(t, 2) + 0x3E] == 1 and 'poisoned' in tx, 'POST at hero 2: poisoned')
t = machine(); t.cpu.m[H(t, 2) + 0x3E] = 4; tx = cast(t, 'ARFI', '2')
check('...' in tx and hp(t, 2) == 50, 'a stoned target: "..."')
t = machine(); tx = cast(t, 'HOWA', '2')
check('fizzled' in tx and hp(t, 2) == 50, 'HOWA at a hero: "but it fizzled!" (L6492)')
t = machine(ally=0x0A); tx = cast(t, 'HOWA', 'S')
check(hp(t, 0) < 60 and t.cpu.m[H(t, 0) + 0x10] == 1, 'HOWA at an undead ally (list A): hurt, hostile')
t = machine(ally=22); tx = cast(t, 'HOWA', 'S')
check('fizzled' in tx and hp(t, 0) == 60 and t.cpu.m[H(t, 0) + 0x10] == 0, 'HOWA at an ally not on the list: fizzles, stays friendly')
t = machine(mon=22); tx = cast(t, 'HOWA', 'A')
check('fizzled' in tx and g(t, 'GHP') == 60, 'HOWA at a group not on the list: "but it fizzled!" (L6498 $92EB)')
print('spell targets: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
