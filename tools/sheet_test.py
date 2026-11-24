#!/usr/bin/env python3
"""The walking keys of the C64 (EA4 L45AA) in the headless simulator: the hero sheet 1-6 (EA3 L124F: stats page, items page, (E)quip (T)rade (D)rop (P)ool),
(N)ew order (EA3 L1176), (P)arty attack while walking (EA4 $45C7: no foes, no question, "continue?" after each round, no treasure); in the city, in the Guild and
underground (the city overlay loaded over the level head, the head put back byte for byte)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, bttext, dungeon_test
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
M = btmap.load()
RACES = [bttext.decode(M, 0x9C20, 0xA5EC, i) for i in range(127, 134)]
CLASSES = [bttext.decode(M, 0x9C20, 0xA5EC, i) for i in range(134, 144)]
ITEMS = [bttext.decode(M, 0x9B95, 0xA23F, i, upper=True) for i in range(127)]
TYPES = ['Item', 'Weapon', 'Shield', 'Armor', 'Helm', 'Gloves', 'Instrument', 'Figurine', 'Ring', 'Wand', 'Misc. Item']
SHPIC = [0x10, 0x11, 0x1D, 0x11, 0x1D, 0x17, 0x10, 0x1F, 0x17, 0x1E]

def b4(t, name, i=0): return t.banks[4][t.L[name] - 0x8000 + i]
def H(t, s): return t.L['HEROES'] + s * CH
def hero(t, s, name, cls=0, race=0, attrs=(15, 12, 16, 14, 10, 9), lvl=3, sp=0, exp=1234, gold=500, arts=(0, 0, 0, 0), inv=()):
    m = t.cpu.m; b = H(t, s)
    for k in range(CH - 1): m[b + k] = 0
    nm = name.ljust(15)[:15]
    for k, ch in enumerate(nm): m[b + k] = ord(ch)
    m[b + 0x0F] = 0xFF
    st, iq, dx, cn, lk, hp = attrs
    m[b + 0x10] = st << 3 | iq >> 2; m[b + 0x11] = (iq & 3) << 6 | dx
    m[b + 0x12] = cn << 3 | lk >> 2; m[b + 0x13] = (lk & 3) << 6 | hp
    for k, d in enumerate('%012d' % exp): m[b + 0x14 + k] = int(d)
    m[b + 0x20], m[b + 0x21], m[b + 0x22], m[b + 0x23] = 0, lvl, 0, lvl
    for k, d in enumerate('%012d' % gold): m[b + 0x24 + k] = int(d)
    m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, 20, 0, 20
    m[b + 0x34], m[b + 0x35] = sp >> 8, sp & 255
    m[b + 0x38], m[b + 0x39] = cls, race
    for k, a in enumerate(arts): m[b + 0x40 + k] = a
    for k, (state, iid) in enumerate(inv): m[b + 0x50 + 2 * k] = state; m[b + 0x51 + 2 * k] = iid
def party(t, k=3):
    for s in range(7):
        for i in range(CH - 1): t.cpu.m[H(t, s) + i] = 0
    for s in range(1, k + 1): hero(t, s, 'Hero%d' % s)
def inv(t, s): return [(t.cpu.m[H(t, s) + 0x50 + 2 * k], t.cpu.m[H(t, s) + 0x51 + 2 * k]) for k in range(8)]
def gold(t, s): return int(''.join(str(t.cpu.m[H(t, s) + 0x24 + k]) for k in range(12)))
def itype(t, iid): return b4(t, 'B4_SPEC', iid) & 15
def usable(t, s, iid): return b4(t, 'B4_EQUIP', iid) & b4(t, 'B4_CLASSMASK', t.cpu.m[H(t, s) + 0x38]) != 0
def machine(k=3):
    t = sim_bt.BT(); party(t, k); return t
def sheet(t, s, keys):
    t.poke('hb', s); return sim_bt.run_program(t, keys, start=t.L['SHEET'])
words = lambda x: ' '.join(x.split())
ns = lambda x: ''.join(x.split())          # (the transcript has no line breaks: compare without any spacing)
# a few items by type (ids 1..126)
def ids_of(t, ty, use_cls=None, n=2):
    r = [i for i in range(1, 127) if itype(t, i) == ty and (use_cls is None or (b4(t, 'B4_EQUIP', i) & b4(t, 'B4_CLASSMASK', use_cls)) != 0)]
    return r[:n]

# ---- the stats page: name, race, class, the six packed values in pairs, level, spell points, experience, gold, the class's picture; ESCAPE leaves
for cls in range(10):
    t = machine(); pics = []
    t.cpu.traps[t.L['MONPIC2']] = lambda c, pics=pics: pics.append(c.a); t.cpu.m[t.L['MONPIC2']] = 0x60
    hero(t, 1, 'Arthur', cls=cls, race=cls % 5, attrs=(18, 7, 16, 9, 12, 14), lvl=12, sp=345, exp=987654, gold=4321)
    tx = sheet(t, 1, ['\x1b']).transcript()
    want = 'Arthur Race: %s Class: %s St:18 IQ: 7 Dx:16 Cn: 9 Lk:12 HP:14 Lvl:12 SpPt:345 Exper:987654 Gold :4321 Press Any Key...' % (RACES[cls % 5], CLASSES[cls])
    check(ns(tx) == ns(want), 'stats class %d: %r' % (cls, words(tx)))
    check(pics == [SHPIC[cls]], 'class %d picture %r' % (cls, pics))
    check(t.cpu.m[0x1FF] == 0xFC, 'ESCAPE returns from the sheet')
t = machine(); check(words(sheet(t, 5, ['x']).transcript()) == '', 'an empty slot: nothing')

# ---- the items page: "n)" + mark + name; an unidentified item by its type; the four arts; SPACE leaves
t = machine()
w = ids_of(t, 1, 0); a = ids_of(t, 3, 0); misc = ids_of(t, 10)
hero(t, 1, 'Arthur', arts=(3, 0, 12, 7), inv=[(1, w[0]), (0, w[1]), (2, a[0]), (0x80, misc[0]), (0x81, a[1])])
v = sheet(t, 1, ['x', ' ']); tx = v.transcript()
exp_items = '1)|%s 2) %s 3)^%s 4)?%s 5)|%s 6) 7) 8)' % (ITEMS[w[0] - 1], ITEMS[w[1] - 1], ITEMS[a[0] - 1], TYPES[10], TYPES[3])
check(ns(exp_items) in ns(tx), 'items list %r' % words(tx)[-180:])
check(ns('Sorc: 3 Conj: 0 Magi:12 Wizd: 7 Choose: [E,T,D,P]') in ns(tx), 'arts + prompt %r' % words(tx)[-60:])
check(t.cpu.m[0x1FF] == 0xFC, 'SPACE leaves the items page')

# ---- (E)quip: n = that item, the others of its type off (not a state 2 one); 0 = all off; state 2 refused; a type 0 item: nothing; armour class; the singer's song
t = machine(); w = ids_of(t, 1, 0, 3); a = ids_of(t, 3, 0); it0 = ids_of(t, 0)
hero(t, 1, 'Arthur', inv=[(1, w[0]), (0, w[1]), (2, w[2]), (1, a[0]), (0x80, it0[0])])
sheet(t, 1, ['x', 'E', '2', ' '])
check([s for s, _ in inv(t, 1)[:5]] == [0, 1, 2, 1, 0x80], 'equip 2: %r' % inv(t, 1)[:5])
sheet(t, 1, ['x', 'E', '0', ' '])
check([s for s, _ in inv(t, 1)[:5]] == [0, 0, 2, 0, 0x80], 'equip 0: %r' % inv(t, 1)[:5])
tx = sheet(t, 1, ['x', 'E', '3', ' ']).transcript()
check(ns("Can't use that!") in ns(tx) and [s for s, _ in inv(t, 1)[:5]] == [0, 0, 2, 0, 0x80], 'equip a state 2 item: refused %r' % inv(t, 1)[:5])
sheet(t, 1, ['x', 'E', '5', ' ']); check(inv(t, 1)[4][0] == 0x80, 'a type 0 item is not equipped')
sheet(t, 1, ['x', 'E', '7', ' ']); check([s for s, _ in inv(t, 1)[:5]] == [0, 0, 2, 0, 0x80], 'an empty slot: nothing')
t = machine(); a = ids_of(t, 3, 0, 1)
hero(t, 1, 'Arthur', attrs=(15, 12, 17, 14, 10, 9), inv=[(0, a[0])]); t.cpu.m[H(t, 1) + 0x3F] = 0
sheet(t, 1, ['x', 'E', '1', ' '])
want_ac = min(21, 2 + (b4(t, 'B4_WBONUS', a[0]) & 15))
check(t.cpu.m[H(t, 1) + 0x3F] == want_ac, 'armour class after equipping armour: %d (want %d)' % (t.cpu.m[H(t, 1) + 0x3F], want_ac))
for singer, want in ((1, 0xFF), (2, 0)):
    t = machine(); w = ids_of(t, 1, 0); hero(t, 1, 'Arthur', inv=[(0, w[0])])
    t.poke('tsong', 0); t.poke('tsing', singer)
    sheet(t, 1, ['x', 'E', '1', ' ']); check(t.peek('tsong') == want, 'equip by hero 1, singer %d: song %02X' % (singer, t.peek('tsong')))

# ---- (D)rop: not an equipped item; the rest move up
t = machine(); w = ids_of(t, 1, 0, 3)
hero(t, 1, 'Arthur', inv=[(1, w[0]), (0, w[1]), (0, w[2])])
tx = sheet(t, 1, ['x', 'D', '1', ' ']).transcript()
check(ns("That's equipped!") in ns(tx) and inv(t, 1)[0] == (1, w[0]), 'drop an equipped item: refused')
sheet(t, 1, ['x', 'D', '2', ' ']); check(inv(t, 1)[:3] == [(1, w[0]), (0, w[2]), (0, 0)], 'drop 2: %r' % inv(t, 1)[:3])

# ---- (T)rade an item: not equipped; to the receiver's first free slot, state by the receiver's class (the unidentified flag kept); "All full!"; an empty slot / nobody: nothing
t = machine(); w = ids_of(t, 1, 0, 2); wiz = [i for i in range(1, 127) if itype(t, i) == 1 and usable(t, 1, i) and not (b4(t, 'B4_EQUIP', i) & b4(t, 'B4_CLASSMASK', 1))]
hero(t, 1, 'Arthur', inv=[(1, w[0]), (0x80, w[1]), (0, wiz[0])]); hero(t, 2, 'Merlin', cls=1, inv=[(0, w[0])])
tx = sheet(t, 1, ['x', 'T', '1', ' ']).transcript(); check(ns("That's equipped!") in ns(tx) and inv(t, 1)[0] == (1, w[0]), 'trade an equipped item: refused')
sheet(t, 1, ['x', 'T', '2', '2', ' '])
check(inv(t, 1)[:3] == [(1, w[0]), (0, wiz[0]), (0, 0)] and inv(t, 2)[:2] == [(0, w[0]), (0x80 | (0 if usable(t, 2, w[1]) else 2), w[1])], 'trade 2 to Merlin: %r / %r' % (inv(t, 1)[:3], inv(t, 2)[:2]))
sheet(t, 1, ['x', 'T', '2', '2', ' '])
check(inv(t, 2)[2] == (2, wiz[0]), 'a weapon a wizard cannot use arrives as state 2: %r' % (inv(t, 2)[2],))
t = machine(); w = ids_of(t, 1, 0, 1)
hero(t, 1, 'Arthur', inv=[(0, w[0])]); hero(t, 2, 'Merlin', inv=[(0, w[0])] * 8)
tx = sheet(t, 1, ['x', 'T', '1', '2', ' ']).transcript(); check(ns('All full!') in ns(tx) and inv(t, 1)[0] == (0, w[0]), 'trade to a full hero: "All full!"')
sheet(t, 1, ['x', 'T', '1', '5', ' ']); check(inv(t, 1)[0] == (0, w[0]), 'trade to an empty slot: nothing')
sheet(t, 1, ['x', 'T', '4', '2', ' ']); check(inv(t, 2)[7] == (0, w[0]) and inv(t, 1)[0] == (0, w[0]), 'trade an empty item slot: nothing')

# ---- (T)rade G = gold: the amount typed (digits only), "Not enough gold.", taken from the giver only once the receiver is chosen, "Done!"
t = machine(); hero(t, 1, 'Arthur', gold=500); hero(t, 2, 'Merlin', gold=7)
tx = sheet(t, 1, ['x', 'T', 'G', '1', '2', '3', '\r', '2', ' ']).transcript()
check((gold(t, 1), gold(t, 2)) == (377, 130) and ns('Done!') in ns(tx), 'gold 123 to Merlin: %d / %d' % (gold(t, 1), gold(t, 2)))
tx = sheet(t, 1, ['x', 'T', 'g', '9', '9', '9', '\r', '2', ' ']).transcript()
check((gold(t, 1), gold(t, 2)) == (377, 130) and ns('Not enough gold.') in ns(tx), 'gold 999: not enough')
sheet(t, 1, ['x', 'T', 'G', '1', 'X', '\r', '2', ' ']); check((gold(t, 1), gold(t, 2)) == (377, 130), 'gold "1X": nothing')
sheet(t, 1, ['x', 'T', 'G', '5', '0', '\r', '9', ' ']); check((gold(t, 1), gold(t, 2)) == (377, 130), 'gold 50 to nobody: nothing taken')
sheet(t, 1, ['x', 'T', 'G', '3', '7', '7', '\r', '1', ' ']); check(gold(t, 1) == 377, 'gold to oneself: unchanged')

# ---- every prompt shows its own text
t = machine(); w = ids_of(t, 1, 0, 1); hero(t, 1, 'Arthur', inv=[(0, w[0])])
for keys, want in ((['x', 'E', 'z', ' '], 'Equip #(1-8) or 0'), (['x', 'D', 'z', ' '], 'Drop Item #(1-8)'), (['x', 'T', 'z', ' '], 'Trade #(1-8),Gold'),
                   (['x', 'T', '1', 'z', ' '], 'To Who?  #(1-6)')):
    tx = sheet(t, 1, keys).transcript(); check(ns(want) in ns(tx), 'prompt %r: %r' % (want, words(tx)[-60:]))
# ---- (P)ool gold
t = machine(); hero(t, 1, 'Arthur', gold=5); hero(t, 2, 'Merlin', gold=70); hero(t, 3, 'Gwen', gold=900)
sheet(t, 2, ['x', 'P', ' ']); check((gold(t, 1), gold(t, 2), gold(t, 3)) == (0, 975, 0), 'pool to Merlin: %r' % ((gold(t, 1), gold(t, 2), gold(t, 3)),))

# ---- (N)ew order: the hero's (old) number for each place, the last one by itself; a placed hero / a number past the party is ignored; +$64 stays with its slot; the song stops
def names(t, k): return [bytes(t.cpu.m[H(t, s):H(t, s) + 5]).decode() for s in range(1, k + 1)]
t = machine(4)
for s in range(1, 5): t.cpu.m[H(t, s) + 0x64] = 0x40 + s
t.poke('tsong', 2); t.poke('tsing', 3)
tx = sim_bt.run_program(t, ['3', '3', '9', '0', '1', '4'], start=t.L['NEWORD']).transcript()
check(names(t, 4) == ['Hero3', 'Hero1', 'Hero4', 'Hero2'], 'new order 3 1 4 (2): %r' % names(t, 4))
check([t.cpu.m[H(t, s) + 0x64] for s in range(1, 5)] == [0x41, 0x42, 0x43, 0x44], 'the party-position byte stays with the slot')
check(t.peek('tsong') == 0xFF, 'new order stops the travel song')
check(ns(tx).startswith(ns('New Order: 1> Hero3 2> Hero1 3> Hero4 4> Hero2')), 'new order text %r' % words(tx))
t = machine(2); sim_bt.run_program(t, ['2'], start=t.L['NEWORD']); check(names(t, 2) == ['Hero2', 'Hero1'], 'two heroes: %r' % names(t, 2))
t = machine(1); tx = sim_bt.run_program(t, [], start=t.L['NEWORD']).transcript(); check(tx == '' and names(t, 1) == ['Hero1'], 'one hero: nothing')

# ---- through the keys: the city (1-6, N, P), the Guild (1-6, N, no P), underground (the head put back)
t = machine(); v = sim_bt.run_program(t, [' ', 'E', lambda t: (party(t, 3), '2')[1], '\x1b'])
tx = v.transcript(); check('Hero2' in tx and 'Press Any Key' in tx, 'city: 2 shows the sheet')
p = [l for l in v.text(24, 3, 38, 23) if l]; check(p and p[0].startswith('You face'), 'city: the street again after the sheet %r' % p[:2])
t = machine(); v = sim_bt.run_program(t, [' ', 'E', lambda t: (party(t, 3), 'n')[1], '2', '1'])
check(names(t, 3) == ['Hero2', 'Hero1', 'Hero3'], 'city: N new order %r' % names(t, 3))
t = machine(); v = sim_bt.run_program(t, [' ', lambda t: (party(t, 3), '3')[1], '\x1b']); check('Hero3' in v.transcript() and 'Press Any Key' in v.transcript(), 'Guild: 3 shows the sheet')
t = machine(); sim_bt.run_program(t, [' ', lambda t: (party(t, 3), 'N')[1], '3', '2']); check(names(t, 3) == ['Hero3', 'Hero2', 'Hero1'], 'Guild: N new order %r' % names(t, 3))
t = machine(); fights = []
t.cpu.traps[t.L['FIGHT']] = lambda c: fights.append(1); t.cpu.m[t.L['FIGHT']] = 0x60
sim_bt.run_program(t, [' ', lambda t: (party(t, 3), 'P')[1], 'E', 'P']); check(len(fights) == 1, 'P: no party attack in the Guild, one in the city (%d)' % len(fights))
# (P)arty attack while walking: the fight overlay with pflag - no foes, "There is dissention ...", the round's commands, "continue?", N ends it: no treasure
t = sim_bt.BT(fov=True); party(t, 2); t.poke('pflag', 1)
v = sim_bt.run_program(t, ['D', 'D', 'Y', 'N'], start=t.L['FIGHT_O'], maxsteps=60_000_000); tx = v.transcript()
check(ns('There is dissention in your ranks...') in ns(tx) and ns('Do you wish to continue? [Y-N]') in ns(tx) and 'Treasure' not in tx, 'party attack: %r' % words(tx)[-160:])
check(t.cpu.m[0x1FF] == 0xFC and t.peek('GCNT') == 0, 'party attack ends, no foes')
check('Will your stalwart band' not in tx, 'party attack: no "(F)ight or (R)un"')
# underground: the sheet loads CITY over the level head and puts the head back
snap = {}
def snapkey(t):
    snap['head'] = bytes(t.cpu.m[0x6000:0x7F00]); snap['tail'] = bytes(t.cpu.m[0x7F00:0x8000]); return '1'
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs
keys, _ = dungeon_test.tavern_wine_keys([snapkey, '\x1b', 'J'])
t = sim_bt.BT(); v = sim_bt.run_program(t, keys)
check('*LOAD CITY 6000' in ' '.join(v.oscli) and 'Press Any Key' in v.transcript(), 'dungeon: the sheet via *LOAD CITY: %r' % v.oscli[-3:])
check(bytes(t.cpu.m[0x6000:0x7F00]) == snap['head'] and bytes(t.cpu.m[0x7F00:0x8000]) == snap['tail'], 'dungeon: the level head put back byte for byte')
check(t.peek('dunder') == 1, 'dungeon: still underground')
print('sheet: %d checks' % n)
print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
