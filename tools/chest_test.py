#!/usr/bin/env python3
"""Treasure chests (source/chest.s, the level's handle_chest) and the spoils they hold back (fight.s VICTORY): the trap rolled by the time of day, examine / open / disarm /
trap zap / leave, the damage and effects of the traps, the gold and item rules."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
KIND = [0,0,1,1, 1,1,2,3, 3,4,4,5, 3,4,5,5, 5,6,6,7, 5,6,7,7]            # chest_attr_table +$10
def hb(t, s, off): return t.cpu.m[t.L['HEROES'] + s * CH + off]
def hp(t, s): return hb(t, s, 0x32) << 8 | hb(t, s, 0x33)

def machine(part=0, rolls=()):
    """level 2's head in RAM, daypart `part`; RND returns the queued values (then 1s)"""
    t = sim_bt.BT(fov=True); q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 1
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    t.poke('c_copy', part); t.poke('chestm', 0)
    t.q = q
    return t

def chest(t, keys):
    v = sim_bt.run_program(t, keys, start=t.L['CHEST'])
    return v, v.transcript()

# the trap by time of day: daypart * 4 + a roll of 0..3
for part in range(6):
    for r in range(4):
        t = machine(part, [r]); v, tx = chest(t, ['L'])
        want = KIND[part * 4 + r]
        check(t.peek('chestf') == want + 1, 'daypart %d roll %d: trap %d (left: %d)' % (part, r, want, t.peek('chestf') - 1))

# leave = no treasure even from an empty chest
t = machine(0, [0]); chest(t, ['L']); check(t.peek('chestf') == 1, 'leaving forfeits the treasure')

# open an empty chest: back with nothing sprung
t = machine(0, [0]); hp0 = [hp(t, s) for s in range(1, 7)]; v, tx = chest(t, ['O', '1']); check(t.peek('chestf') == 0 and [hp(t, s) for s in range(1, 7)] == hp0 and 'set off' not in tx, 'opening an untrapped chest')

# the prompts: a hero number outside 1-6 cancels back to the menu (the next key is read at the menu again)
t = machine(0, [0]); v, tx = chest(t, ['O', 'X', 'L']); check(t.peek('chestf') == 1 and tx.count('There is a chest here') == 2, 'a cancelled prompt goes back to the menu')

# the traps (C64 nm1c $BC81): dice = CHESTDICE[kind] x (level + 1), each 1..4; kinds 1-2 hit the one who opened it, 3-7 every slot (the ally's too); each target takes
# its own saving throw against "monster" level * 16 + 15 (full / half / nothing at all) - stubbed to "full" here (fsav = 2), the throw itself is checked below
def strong(t, hpv=200):
    for s in range(1, 7):
        if hb(t, s, 0): t.cpu.m[t.L['HEROES'] + s * CH + 0x30] = 0; t.cpu.m[t.L['HEROES'] + s * CH + 0x31] = hpv; t.cpu.m[t.L['HEROES'] + s * CH + 0x32] = 0; t.cpu.m[t.L['HEROES'] + s * CH + 0x33] = hpv
def fullsave(t, v=2):
    def tr(c): t.poke('fsav', v)
    t.cpu.traps[t.L['FSAVEA']] = tr; t.cpu.m[t.L['FSAVEA']] = 0x60
# dp 1 roll 2 -> kind 2 (BLADES, plain, 2 dice per (dp + 1)): only the one who opens it: 4 dice of 2 (roll 1)
t = machine(1, [2]); strong(t); fullsave(t); v, tx = chest(t, ['O', '3']); h = [200 - hp(t, s) for s in range(1, 7)]
check('You set off a BLADES' in tx, 'the trap is named as on the C64: %r' % tx[-60:])
check(h == [0, 0, 8, 0, 0, 0], 'blades: 4 dice of 2 to the hero who opened it only: %r' % h)
check(hb(t, 3, 0x3E) == 0 and t.peek('chestf') == 0, 'blades (type 0): no ailment, the trap is spent')
# kind 4 (GAS CLOUD, poison; dp 2 roll 1): everyone, 3 x 3 = 9 dice of 2
t = machine(2, [1]); strong(t); fullsave(t); v, tx = chest(t, ['O', '3']); h = [200 - hp(t, s) for s in range(1, 7)]
check('GAS CLOUD' in tx and h == [18] * 6 and all(hb(t, s, 0x3E) == 1 for s in range(1, 7)), 'gas cloud: 18 points and poison for everyone: %r' % h)
# kind 3 (DARTS: 4 dice per (dp + 1), plain): dp 2 roll 0, 12 dice of 2
t = machine(2, [0]); strong(t); fullsave(t); v, tx = chest(t, ['O', '1']); h = [200 - hp(t, s) for s in range(1, 7)]
check('DARTS' in tx and h == [24] * 6 and all(hb(t, s, 0x3E) == 0 for s in range(1, 7)), 'darts: 24 points to everyone, no ailment: %r' % h)
# crazycloud: dp 4 roll 1 -> kind 6: 5 dice, status 7 ("nuts")
t = machine(4, [1]); strong(t); fullsave(t); v, tx = chest(t, ['O', '1']); h = [200 - hp(t, s) for s in range(1, 7)]
check('CRAZYCLOUD' in tx and h == [10] * 6 and all(hb(t, s, 0x3E) == 7 for s in range(1, 7)), 'crazycloud: 10 points and "nuts" to everyone: %r' % h)
# mindtrap: dp 4 roll 3 -> kind 7: status 6, 100 hit points, hostile (CH_HOST) - the dead too (EA4 L55EE: status 3 takes effect 5)
t = machine(4, [3]); strong(t); fullsave(t); t.cpu.m[t.L['HEROES'] + 2 * CH + 0x3E] = 3; v, tx = chest(t, ['O', '1'])
check('MINDTRAP' in tx and all(hb(t, s, 0x3E) == 6 and hp(t, s) == 100 and hb(t, s, 0x4E) == 1 for s in range(1, 7)), 'mindtrap: possessed, 100 hit points, hostile - hero 2 although dead')
# the ally in slot 0 is hit by the party traps; a stoned hero is not
t = machine(2, [0]); strong(t); fullsave(t); m = t.cpu.m; H0 = t.L['HEROES']; m[H0] = ord('W'); m[H0 + 0x32] = 0; m[H0 + 0x33] = 90; m[H0 + 0x3E] = 0
m[H0 + 4 * CH + 0x3E] = 4; v, tx = chest(t, ['O', '1'])
check(hp(t, 0) == 90 - 24 and hp(t, 4) == 200, 'darts reach the ally (%d), not a stoned hero (%d)' % (hp(t, 0), hp(t, 4)))
# the saving throw: half / nothing
t = machine(2, [0]); strong(t); fullsave(t, 1); v, tx = chest(t, ['O', '1']); h = [200 - hp(t, s) for s in range(1, 7)]
check(h == [12] * 6, 'a partial save halves the damage: %r' % h)
t = machine(2, [1]); strong(t); fullsave(t, 0); v, tx = chest(t, ['O', '1']); h = [200 - hp(t, s) for s in range(1, 7)]
check(h == [0] * 6 and all(hb(t, s, 0x3E) == 0 for s in range(1, 7)), 'a resisted throw: no damage, no poison: %r' % h)
t = machine(0, [2]); strong(t)                    # the real throw: level-36 heroes against "monster" 15 (rating 1 + 1): resisted
for s in range(1, 7): t.cpu.m[t.L['HEROES'] + s * CH + 0x23] = 36
v, tx = chest(t, ['O', '1']); check(hp(t, 1) == 200, 'strong heroes resist a weak trap: %d' % hp(t, 1))

# disarm (nm1c $BBDF): the whole name must have been typed (more after it does not matter), else the trap goes off; then the disarm skill (+$44) against a roll:
# success "You disarmed it!", failure one time in four sets it off, else "Disarm failed!"
def skill(t, s, v): t.cpu.m[t.L['HEROES'] + s * CH + 0x44] = v
t = machine(2, [1, 100]); skill(t, 1, 200); h0 = [hp(t, s) for s in range(1, 7)]; v, tx = chest(t, ['D', '1'] + list('GAS CLOUD') + ['\r', 'O', '1'])
check('You disarmed it!' in tx and t.peek('chestf') == 0 and [hp(t, s) for s in range(1, 7)] == h0, 'disarm with the whole name and the skill, then open')
t = machine(2, [1, 100]); skill(t, 1, 200); v, tx = chest(t, ['D', '1'] + list('GAS CLOUDS') + ['\r', 'L'])
check('You disarmed it!' in tx, 'letters after the name do not matter')
t = machine(2, [1]); strong(t); fullsave(t); v, tx = chest(t, ['D', '1'] + list('GAS') + ['\r'])
check('You set off a GAS CLOUD' in tx and hp(t, 1) < 200, 'a beginning of the name is not enough: the trap goes off')
t = machine(2, [1]); strong(t); fullsave(t); v, tx = chest(t, ['D', '2'] + list('DART') + ['\r'])
check('You set off a GAS CLOUD' in tx and hp(t, 2) < 200, 'a wrong name springs the trap')
t = machine(2, [1, 100, 1]); skill(t, 1, 5); v, tx = chest(t, ['D', '1'] + list('GAS CLOUD') + ['\r', 'L'])
check('Disarm failed!' in tx and 'set off' not in tx and t.peek('chestf') == 5, 'the skill roll failed (and not 1 in 4): "Disarm failed!"')
t = machine(2, [1, 100, 4]); strong(t); fullsave(t); skill(t, 1, 5); v, tx = chest(t, ['D', '1'] + list('GAS CLOUD') + ['\r'])
check('You set off a GAS CLOUD' in tx, 'the skill roll failed, 1 in 4 (roll & 3 = 0): it goes off')
t = machine(2, [1]); v, tx = chest(t, ['D', '1', '\r', 'L']); check('disarmed' not in tx and t.peek('chestf') == 5, 'an empty entry goes back to the menu')

# examine (nm1c $BB64): spotted if the roll is not above the hero's trap-finding skill (+$45), once per hero ("He already checked.")
def det(t, s, v): t.cpu.m[t.L['HEROES'] + s * CH + 0x45] = v
t = machine(2, [1, 100]); det(t, 1, 200); v, tx = chest(t, ['E', '1', 'L'])
check('It looks like a GAS CLOUD' in tx, 'examine with a good roll names the trap: %r' % tx[-80:])
t = machine(2, [1, 100, 100]); det(t, 1, 200); v, tx = chest(t, ['E', '1', 'E', '1', 'L'])
check('He already checked' in tx, 'a second try by the same hero')
t = machine(2, [1, 100]); det(t, 1, 5); t.cpu.m[t.L['HEROES'] + 1 * CH + 0x3F] = 200; v, tx = chest(t, ['E', '1', 'L'])
check('You found nothing' in tx and 'looks like' not in tx, 'a roll above the skill finds nothing (the armour class does not count)')
t = machine(0, [0, 3]); det(t, 1, 200); v, tx = chest(t, ['E', '1', 'L'])
check('You found nothing' in tx, 'an untrapped chest shows nothing')
t = machine(2, [1, 100, 100]); det(t, 1, 200); det(t, 2, 200); v, tx = chest(t, ['E', '1', 'E', '2', 'L'])
check(tx.count('It looks like') == 2, 'a different hero may try too')

# trap zap: only the spell TRZP (and it is paid for); another spell is not cast at all
def caster(t, s=1, conj=5, lvl=5, sp=30):
    for off, val in ((0x41, conj), (0x23, lvl), (0x36, 0), (0x37, sp)): t.cpu.m[t.L['HEROES'] + s * CH + off] = val
t = machine(2, [1]); caster(t); v, tx = chest(t, ['T', '1'] + list('TRZP') + ['\r', 'O', '1'])
check('You disarmed it!' in tx and hb(t, 1, 0x37) < 30 and t.peek('chestf') == 0, 'trap zap disarms (spell points paid): sp %d' % hb(t, 1, 0x37))
t = machine(2, [1]); caster(t); v, tx = chest(t, ['T', '1'] + list('WOHL') + ['\r', 'L'])
check(hb(t, 1, 0x37) == 30 and 'disarmed' not in tx and t.peek('chestf') == 5, 'another spell at a chest costs nothing and does nothing')

# the spoils: a held-back chest (chestf != 0) gives no gold and no items; otherwise items by kills that rolled 0 (late in the day at least one), each to a hero with room
t = machine(4, [0, 1, 0, 1, 0, 1, 0, 1]); t.poke('chestf', 1); t.poke('itemn', 3)
b = bytes(t.cpu.m[t.L['HEROES']:t.L['HEROES'] + 7 * CH]); v = sim_bt.run_program(t, [], start=t.L['ITEMDROP'])
check(bytes(t.cpu.m[t.L['HEROES']:t.L['HEROES'] + 7 * CH]) == b and 'found' not in v.transcript(), 'a chest left or armed: no items')
t = machine(4, [3, 1, 3, 1, 3, 1, 3, 1]); t.poke('chestf', 0); t.poke('itemn', 5)
v = sim_bt.run_program(t, [' ', ' ', ' '], start=t.L['ITEMDROP']); check(v.transcript().count(' found a') == 2, 'daypart 4: at most two items however many rolled: %r' % v.transcript())
t = machine(1, [3, 1, 3, 1]); t.poke('chestf', 0); t.poke('itemn', 5)
v = sim_bt.run_program(t, [' ', ' '], start=t.L['ITEMDROP']); check(v.transcript().count(' found a') == 1, 'daypart 1: one item at most')
t = machine(1, [3, 1]); t.poke('chestf', 0); t.poke('itemn', 0)
v = sim_bt.run_program(t, [' '], start=t.L['ITEMDROP']); check(' found a' not in v.transcript(), 'daypart 1: no drop rolled, no item')
t = machine(4, [3, 1]); t.poke('chestf', 0); t.poke('itemn', 0)
v = sim_bt.run_program(t, [' '], start=t.L['ITEMDROP']); check(v.transcript().count(' found a') == 1, 'daypart 4: one item even if no kill rolled a drop')
# one time in eight the item is "special" (EA4 $5D9C: rnd & 7 = 7): state $F0 (not identified), announced by its type (LA3F7 & $0F -> the names at $A577)
import re as _re
_inc = open(os.path.join(sim_bt.B, 'data', 'bank4.inc')).read()
B4_SPEC = int(_re.search(r'B4_SPEC = \$([0-9A-F]+)', _inc).group(1), 16)
TYPES = ['Item', 'Weapon', 'Shield', 'Armor', 'Helm', 'Gloves', 'Instrument', 'Figurine', 'Ring', 'Wand', 'Misc. Item']
def drop(rolls):
    t = machine(4, rolls); t.poke('chestf', 0); t.poke('itemn', 1); m = t.cpu.m; H = t.L['HEROES']
    for s_ in range(1, 7):
        for k in range(16): m[H + s_ * CH + 0x50 + k] = 0
    tx = sim_bt.run_program(t, [' '] * 3, start=t.L['ITEMDROP']).transcript()
    got = [(s_, m[H + s_ * CH + 0x50], m[H + s_ * CH + 0x51]) for s_ in range(1, 7) if m[H + s_ * CH + 0x51]]
    return t, tx, got
t, tx, got = drop([3, 7, 2])
it = got[0][2] if got else 0; typ = TYPES[t.cpu.m[B4_SPEC + it] & 15] if it else '?'
check(len(got) == 1 and got[0][1] == 0xF0 and (' found a ' + typ) in tx, 'a special item: state $F0, announced as its type: %r %r' % (got, tx[-40:]))
t, tx, got = drop([3, 6, 2])
check(len(got) == 1 and got[0][1] == 0, 'otherwise state 0: %r' % got)

t = machine(2); t.poke('chestf', 1); t.poke('fgl', 0); t.poke('fgh', 0); sim_bt.run_program(t, [], start=t.L['PURSE']); check(t.peek('fgl') == 0 and t.peek('fgh') == 0, 'no gold while the chest is held back')
t = machine(2); t.poke('chestf', 0); t.poke('fgl', 0); t.poke('fgh', 0); sim_bt.run_program(t, [], start=t.L['PURSE']); check(t.peek('fgl') | t.peek('fgh') != 0, 'a purse otherwise')

print('chests: %d checks, %d failures' % (n, bad))
sys.exit(1 if bad else 0)
