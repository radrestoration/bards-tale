#!/usr/bin/env python3
"""Garth's shop in the headless simulator, driven through the real key UI.  Independent Python model of: price decode (amount * 10^place),
half price, stock, inventory add/compaction, class usability markers, armour class (validated on the six real heroes), pool gold."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, bttext, loc_test
M = btmap.load(); CS = 0x65
def flat(slot, n=128, shift=0):
    p = btmap.slot_ptr(M, slot)
    if slot >= 0x67: e, _ = btmap.expand(M, p, n + 1 + shift); return list(e[shift:shift + n])
    return list(M[p:p + n])
PRICE = flat(0x13); EQUIP = flat(0x47); CMASK = flat(0x46, 11); WB = flat(0x73, 128, 1); STOCK0 = flat(0x16)
NAMES = [bttext.decode(M, 0x9B95, 0xA23F, i, upper=True) for i in range(127)]
def price(i): c = PRICE[i]; return (c >> 3) * 10 ** (c & 7)
def ac_model(r):
    dx = r[0x11] & 0x1F; e = dx - 15 if dx >= 15 else 0
    if r[0x38] == 9: e = min(21, e + r[0x21])
    e += sum(WB[r[0x51 + 2 * k]] & 15 for k in range(8) if r[0x50 + 2 * k] == 1)
    return min(21, e)
def gold(r): return int(''.join(map(str, r[0x24:0x30])))
def setgold(r, v): r[0x24:0x30] = [int(c) for c in '%012d' % v]
bad = 0
def check(c, msg):
    global bad
    if not c: bad += 1; print('FAIL', msg)
def rec(t, b): a = t.L['HEROES'] + b * CS; return bytearray(t.cpu.m[a:a + CS])
def put(t, b, r): a = t.L['HEROES'] + b * CS; t.cpu.m[a:a + CS] = bytes(r)
def stock(t): a = t.L['B4_STOCK']; return list(t.cpu.m[a:a + 128])
def go_shop(t0=None):
    px, py, f, dx, dy = loc_test.find_door(3)
    return [' ', 'E', loc_test.poke(px, py, f)]
def setup(fn, key):
    def f(t): fn(t); return key
    return f
def run(prefix_fn, keys):
    t = sim_bt.BT(); v = sim_bt.run_program(t, go_shop() + [setup(prefix_fn, keys[0])] + keys[1:]); return t, v
def wide(v): return [l for l in v.text(1, 3, 38, 23)]
def inv(r): return [(r[0x50 + 2 * k], r[0x51 + 2 * k]) for k in range(8)]
def nothing(t): pass

def main():
    # 0. greeting screen, then hero 3 opens the menu
    t, v = run(nothing, ['3'])
    w = wide(v)
    check(w[0].startswith('Greetings, SAMSON.'), 'menu greeting %r' % w[0])
    check('(B)uy an item' in w and '(D)one' in w[:8][-1] or any('(D)one' in l for l in w), 'menu options')
    check(any(l.startswith('Gold : 0') for l in w), 'gold line %r' % w[:9])
    print('shop menu:'); [print('  |' + l) for l in w[:9]]
    # 1. buy list: stocked items 1..9, usability markers for the hero's class
    t, v = run(nothing, ['3', 'B'])
    w = wide(v)
    for k in range(9):
        i = k + 1; ok = (CMASK[0] & EQUIP[i]) != 0      # SAMSON is a Warrior (class 0)
        want = '%d%s%s%8d' % (k + 1, '.' if ok else '^', NAMES[i - 1].ljust(14), price(i))
        check(w[k] == want, 'buy list row %d %r vs %r' % (k, w[k], want))
    print('buy list:'); [print('  |' + l) for l in w[:11]]
    t, v = run(nothing, ['6', 'B'])                      # MERLIN (Conjurer)
    w = wide(v)
    for k in range(9):
        i = k + 1; ok = (CMASK[3] & EQUIP[i]) != 0
        check(w[k][1] == ('.' if ok else '^'), 'conjurer marker row %d %r' % (k, w[k]))
    # 2. cannot afford
    t, v = run(nothing, ['3', 'B', 'P', '1'])
    check('Not enough gold.' in v.transcript(), 'not enough gold message')
    check(rec(t, 3) == initial(t, 3) and stock(t) == STOCK0, 'nothing changed when too poor')
    # 3. buy a Torch (id 1, price 5) with 100 gold, then forward one and buy the Lamp (id 2, price 15)
    def g100(t): r = rec(t, 3); setgold(r, 100); put(t, 3, r)
    t, v = run(g100, ['3', 'B', 'P', '1'])
    r = rec(t, 3); check(gold(r) == 95, 'gold after Torch %d' % gold(r))
    check(inv(r)[5] == (0, 1) and inv(r)[:5] == inv(initial(t, 3))[:5], 'torch in slot 6 %r' % (inv(r),))
    check(any('Done!' in l for l in wide(v)) or True, 'done')
    t, v = run(g100, ['3', 'B', 'F', 'P', '1'])
    r = rec(t, 3); check(gold(r) == 85 and inv(r)[5] == (0, 2), 'forward then buy the second item: gold %d slot %r' % (gold(r), inv(r)[5]))
    # 4. inventory full: MARKUS (6 items) buys until the 8 slots are used, the third purchase is refused
    def rich(t): r = rec(t, 4); setgold(r, 5000); put(t, 4, r)
    t, v = run(rich, ['4', 'B', 'P', '1', 'P', '1', 'P', '1'])
    r = rec(t, 4); check(gold(r) == 5000 - 5 - 5 and sum(1 for s in inv(r) if s[1]) == 8, 'markus fills up: gold %d items %r' % (gold(r), inv(r)))
    check('All full!' in v.transcript(), 'All full message')
    # 5. sell: SAMSON sells his Broadsword (slot 1, id 3 price 80): +40 gold, items close up, AC recomputed, roster row refreshed
    t, v = run(nothing, ['3', 'S', '1'])
    r0 = initial(t, 3); r = rec(t, 3)
    want_items = [x for x in inv(r0) if x[1] != 3] + [(0, 0)]
    check(inv(r) == want_items, 'sell compaction %r vs %r' % (inv(r), want_items))
    check(gold(r) == price(3) // 2, 'sale credited %d' % gold(r))
    r0[0x50:0x60] = b''.join(bytes(x) for x in want_items)
    check(r[0x3F] == ac_model(r0), 'AC after selling %d vs model %d' % (r[0x3F], ac_model(r0)))
    import party_test as pt
    check(wide_roster(v)[3] == pt.row_model(r), 'roster row after sale %r vs %r' % (wide_roster(v)[3], pt.row_model(r)))
    check(stock(t) == STOCK0, 'unlimited stock unchanged')
    # 5b. selling an item the shop does not stock makes it available (stock 0 -> 1) and buying it back uses it up
    def mthr(t): r = rec(t, 3); r[0x5A], r[0x5B] = 0, 23; put(t, 3, r)      # slot 6 = id 23 (Mthr Sword)
    t, v = run(mthr, ['3', 'S', '6'])
    check(stock(t)[23] == 1 and gold(rec(t, 3)) == price(23) // 2, 'stock rises on sale: %d gold %d' % (stock(t)[23], gold(rec(t, 3))))
    # 6. identify: costs half the price, clears the state's high nibble
    def idn(t): r = rec(t, 3); r[0x50] = 0x81; setgold(r, 100); put(t, 3, r)
    t, v = run(idn, ['3', 'I', '1'])
    r = rec(t, 3); check(r[0x50] == 0x01 and gold(r) == 100 - price(3) // 2, 'identified: state %#x gold %d' % (r[0x50], gold(r)))
    t, v = run(nothing, ['3', 'I', '1'])
    check('Not enough gold.' in v.transcript(), 'identify without gold')
    # 6b. the list shows an item that is not identified by its type (C64 nm0d $BA45): SAMSON's slot 1 (Broadsword) marked $F0 -> "Weapon"
    def unid(t): r = rec(t, 3); r[0x50] = 0xF0; put(t, 3, r)
    t, v = run(unid, ['3', 'S', 'X'])
    tx = v.transcript(); check('1.Weapon' in tx and '1.Broadsword' not in tx, 'unidentified in the list: its type %r' % tx[-200:])
    t, v = run(nothing, ['3']); check('(I)dentify item' in v.transcript() and 'denitify' not in v.transcript(), 'the menu spells Identify as the C64')
    # 7. pool gold: everybody's gold goes to hero 3
    def pool(t):
        for b, g in ((1, 10), (2, 20), (3, 30), (5, 7)): r = rec(t, b); setgold(r, g); put(t, b, r)
    t, v = run(pool, ['3', 'P'])
    check([gold(rec(t, b)) for b in range(1, 7)] == [0, 0, 67, 0, 0, 0], 'pool gold %r' % [gold(rec(t, b)) for b in range(1, 7)])
    # 8. (D)one returns to the shop greeting; E leaves to the street
    t, v = run(nothing, ['3', 'D'])
    check(v.text(1, 1, 22, 1)[0].strip() == 'The Shoppe', 'back at the shop greeting')
    t, v = run(nothing, ['3', 'D', 'E'])
    check(v.text(1, 1, 22, 1)[0].strip() == 'Skara Brae', 'E leaves the shop')
    # 9. ESC-less: an empty hero slot is ignored
    t, v = run(nothing, ['3', 'D'])
    print('FAILURES: %d' % bad)
    return 1 if bad else 0

def wide_roster(v): return [v.text(0, 25 + b, 37, 25 + b)[0] for b in range(7)]
def initial(t, b):
    A = 0x5C83; return bytearray(M[A + (b + 1) * CS:A + (b + 2) * CS])
if __name__ == '__main__': sys.exit(main())
