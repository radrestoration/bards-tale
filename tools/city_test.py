#!/usr/bin/env python3
"""Temple, Roscoe's, tavern and Review Board advancement through the real key UI in the headless simulator, against an independent model."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, bttext, loc_test, shop_test as sh
import numpy as np
M = btmap.load(); CS = 0x65
CITY = bttext.pool(M, 'city')
XP = sh.flat(0x49, 130)
TEMPLE = [M[btmap.slot_ptr(M, 0x12) + 2 * s] | M[btmap.slot_ptr(M, 0x12) + 2 * s + 1] << 8 for s in range(9)]
HPMASK = sh.flat(0x0E, 10); RUMOR = sh.flat(0x0B, 20); TPL = list(M[0x7DB4:0x7DB8])
bad = 0
def check(c, msg):
    global bad
    if not c: bad += 1; print('FAIL', msg)
def xpcode(c): return (c >> 3) * 10 ** (c & 7)
def xpreq(cls, L):
    if L <= 12: return xpcode(XP[cls * 13 + L])
    return xpcode(XP[cls * 13 + 12]) + 200000 * (L - 12)
rec, put = sh.rec, sh.put
gold, setgold = sh.gold, sh.setgold
def exp(r): return int(''.join(map(str, r[0x14:0x20])))
def setexp(r, v): r[0x14:0x20] = [int(c) for c in '%012d' % v]
def level(r): return r[0x22] << 8 | r[0x23]
def hits(r): return r[0x30] << 8 | r[0x31]
def cond(r): return r[0x32] << 8 | r[0x33]
def door(idx, xy=None):
    d = loc_test.find_door(idx); key = 'K'
    if not d: d = loc_test.find_door(idx, False); key = 'I'
    px, py, f, dx, dy = d; return [' ', 'E', loc_test.poke(px, py, f, key)]
def run(idx, pre, keys):
    t = sim_bt.BT(); v = sim_bt.run_program(t, door(idx) + [sh.setup(pre, keys[0])] + keys[1:]); return t, v
def nothing(t): pass

def temple():
    # wounds: 10 gold per missing hit point, any hero may pay (here hero 1 pays for hero 3)
    def hurt(t):
        r = rec(t, 3); r[0x32], r[0x33] = 0, 10; put(t, 3, r)
        r = rec(t, 1); setgold(r, 500); put(t, 1, r)
    t, v = run(4, hurt, ['3', '1'])
    r = rec(t, 3); r1 = rec(t, 1)
    check(cond(r) == hits(r) == 28, 'wounds healed: %d/%d' % (cond(r), hits(r)))
    check(gold(r1) == 500 - 10 * 18, 'wound price 10/hp: gold %d' % gold(r1))
    check('It will cost 180' in v.transcript() or 'cost 180' in v.transcript().replace('  ', ' '), 'quoted 180: %r' % v.transcript()[-120:])
    # cannot pay
    t, v = run(4, hurt, ['3', '3'])
    check(cond(rec(t, 3)) == 10 and 'Not enough gold.' in v.transcript(), 'too poor leaves the wounds')
    # ailments: price = word[status] * min(level, 13)
    for status, name in ((1, 'poisoned'), (3, 'dead'), (4, 'stoned'), (5, 'paralyzed'), (6, 'possessed'), (7, 'nuts')):
        def ail(t, status=status):
            r = rec(t, 3); r[0x3E] = status
            if status == 3: r[0x32] = r[0x33] = 0
            put(t, 3, r); r = rec(t, 1); setgold(r, 99999); put(t, 1, r)
        t, v = run(4, ail, ['3', '1'])
        r = rec(t, 3); lv = level(r)
        want = TEMPLE[status] * min(lv, 13)
        check(gold(rec(t, 1)) == 99999 - want, '%s price %d gold %d' % (name, want, gold(rec(t, 1))))
        check(r[0x3E] == 0 and r[0x4E] == 0, '%s cured' % name)
        if status in (3, 6): check(cond(r) == 1, '%s revived with 1 hp (%d)' % (name, cond(r)))
        else: check(cond(r) == 28, '%s hit points kept (%d)' % (name, cond(r)))
    # level multiplier is capped at 13
    def high(t):
        r = rec(t, 3); r[0x3E] = 1; r[0x22], r[0x23] = 0, 40; r[0x20], r[0x21] = 0, 40; put(t, 3, r); r = rec(t, 1); setgold(r, 99999); put(t, 1, r)
    t, v = run(4, high, ['3', '1'])
    check(gold(rec(t, 1)) == 99999 - 400 * 13, 'level cap 13: gold %d' % gold(rec(t, 1)))
    # drained level: restored to the max level, experience = the threshold of the level below
    def drain(t):
        r = rec(t, 3); r[0x20], r[0x21] = 0, 5; put(t, 3, r); r = rec(t, 1); setgold(r, 99999); put(t, 1, r)
    t, v = run(4, drain, ['3', '1'])
    r = rec(t, 3)
    check(level(r) == 5 and exp(r) == xpreq(r[0x38], 4), 'level restored: %d exp %d want %d' % (level(r), exp(r), xpreq(r[0x38], 4)))
    check(gold(rec(t, 1)) == 99999 - TEMPLE[8] * 2, 'drain price %d' % gold(rec(t, 1)))
    # drained stats: the parameters equal the template; they come back from the backup
    def stats(t):
        r = rec(t, 3); r[0x60:0x64] = r[0x10:0x14]; r[0x10:0x14] = bytes(TPL); put(t, 3, r); r = rec(t, 1); setgold(r, 99999); put(t, 1, r)
    t, v = run(4, stats, ['3', '1'])
    r = rec(t, 3); r0 = sh.initial(t, 3)
    check(bytes(r[0x10:0x14]) == bytes(r0[0x10:0x14]) and r[0x3E] == 0, 'stats restored from the backup')
    check(gold(rec(t, 1)) == 99999 - TEMPLE[2] * 2, 'stat price')
    # nothing wrong
    t, v = run(4, nothing, ['3'])
    check('does not require any healing' in v.transcript().replace('\r', ' '), 'healthy hero turned away')

def roscoe():
    def drained(t):
        r = rec(t, 5); r[0x37] = 5; put(t, 5, r); r = rec(t, 5); setgold(r, 1000); put(t, 5, r)
    t, v = run(17, drained, ['5', '5'])
    r = rec(t, 5)
    check(r[0x37] == r[0x35] == 20 and gold(r) == 1000 - 15 * 15, 'Roscoe: sp %d gold %d' % (r[0x37], gold(r)))
    t, v = run(17, nothing, ['5'])
    check('does not require restoration' in v.transcript(), 'full spell points turned away')
    t, v = run(17, lambda t: (lambda r: (r.__setitem__(0x37, 5), put(t, 5, r)))(rec(t, 5)), ['5', '5'])
    check('Not enough gold.' in v.transcript() and rec(t, 5)[0x37] == 5, 'Roscoe too poor')

def tavern():
    for key, what in (('A', '(Burp!) Not too bad.'), ('B', '(Burp!) Not too bad.'), ('M', '(Burp!) Not too bad.'), ('F', "You don't feel too well."),
                      ('G', 'not impressed')):
        t, v = run(2, nothing, ['O', '3', key])
        check(what in v.transcript().replace('\r', ' '), 'drink %s: %r' % (key, what))
    # a Bard's songs come back
    def bard(t): r = rec(t, 2); r[0x49] = 0; put(t, 2, r)
    t, v = run(2, bard, ['O', '2', 'A'])
    r = rec(t, 2); check(r[0x49] == r[0x23], 'bard songs = level: %d' % r[0x49])
    # wine only at the Scarlet Bard (y = 5, x = $1C)
    t, v = run(2, nothing, ['O', '3'])
    check('(W)ine' not in v.transcript(), 'no wine at an ordinary inn')
    sb = next(((x, y) for y in range(30) for x in range(30) if (y, x) == (5, 0x1C)), None)
    px = 0x1C; py = 5
    keys = None
    for f, (dx, dy) in enumerate(loc_test.DIRS):
        bx, by = px - dx, py - dy
        if 0 <= bx < 30 and 0 <= by < 30 and loc_test.cell(bx, by) == 0 and loc_test.cell(px, py) >> 3 == 2: keys = [' ', 'E', loc_test.poke(bx, by, f, 'K')]
    if keys:
        t = sim_bt.BT(); v = sim_bt.run_program(t, keys + ['O', '3'])
        check('(W)ine' in v.transcript() and 'Scarlet' in v.text(1, 1, 22, 1)[0], 'wine at the Scarlet Bard: %r' % v.text(1, 1, 22, 1)[0])
    else: print('(no walkable door at the Scarlet Bard found)')
    # talking: the tip is paid and a rumour for its size is told
    def rich(t): r = rec(t, 3); setgold(r, 1000); put(t, 3, r)
    for tip, b in ((3, 0), (7, 2), (30, 4), (70, 6), (300, 8), (800, 10)):
        t, v = run(2, rich, ['T', '3'] + list(str(tip)) + ['\r'])
        ok_ids = RUMOR[b:b + 4]
        txt = v.transcript().replace('\r', ' ')
        check(gold(rec(t, 3)) == 1000 - tip, 'tip %d paid: %d' % (tip, gold(rec(t, 3))))
        check(any(CITY[i].replace('\r', ' ') in txt for i in ok_ids) and 'whispers' in txt, 'rumour for a tip of %d' % tip)
    t, v = run(2, rich, ['T', '3', '0', '\r'])
    check('Money talks' in v.transcript(), 'a tip of nothing')
    t, v = run(2, nothing, ['T', '3', '5', '\r'])
    check('Not enough gold.' in v.transcript(), 'tip without gold')
    t, v = run(2, rich, ['T', '3', '1', '2', '3', '4', '\r'])
    check(gold(rec(t, 3)) == 1000, 'a four-digit tip is refused')

def advancement():
    # not enough experience: the shortfall is quoted (SAMSON, Warrior level 2, 2030 xp; level 3 needs 4000)
    t, v = run(5, nothing, ['A', '3'])
    r = rec(t, 3)
    check('still needeth 1970' in v.transcript().replace('\r', ' ') or '1970' in v.transcript(), 'shortfall quoted: %r' % v.transcript()[-100:])
    check(level(r) == 2, 'level unchanged')
    # enough experience: level, max level, hit points, a stat
    def rich(t): r = rec(t, 3); setexp(r, 4000); put(t, 3, r)
    for hero, name in ((3, 'warrior'), (4, 'rogue'), (5, 'conjurer'), (2, 'bard'), (1, 'paladin')):
        def xp(t, hero=hero): r = rec(t, hero); setexp(r, 999999); put(t, hero, r)
        t0 = sim_bt.BT(); r0 = rec(t0, hero)
        t, v = run(5, xp, ['A', str(hero)])
        r = rec(t, hero)
        check(level(r) == level(r0) + 1 and r[0x21] == r0[0x21] + 1, '%s level %d -> %d' % (name, level(r0), level(r)))
        gain = hits(r) - hits(r0)
        iq = ((r0[0x10] << 8 | r0[0x11]) >> 6) & 31
        lo = 1 + max(0, iq - 14); hi = HPMASK[r0[0x38]] + 1 + max(0, iq - 14)
        check(lo <= gain <= hi and cond(r) - cond(r0) == gain, '%s hp gain %d in %d..%d (cond %+d)' % (name, gain, lo, hi, cond(r) - cond(r0)))
        # exactly one stat went up by one (unless all are at 18)
        import party_test as pt
        a0 = pt.unpack_model(r0); a1 = pt.unpack_model(r)
        diff = [(a1[i] - a0[i]) for i in range(5)]
        check(sorted(diff) in ([0, 0, 0, 0, 0], [0, 0, 0, 0, 1]) and a1[5] == a0[5], '%s stat change %r' % (name, diff))
        check('hath earned a level of advancement' in v.transcript() and ('+1 to' in v.transcript() or sorted(diff) == [0, 0, 0, 0, 0]), '%s messages' % name)
        cls = r0[0x38]
        if cls in (1, 2, 3, 4):
            sg = r[0x37] - r0[0x37]; check(1 + max(0, iq - 14) <= sg <= 3 + 1 + max(0, iq - 14) and r[0x35] - r0[0x35] == sg, '%s spell point gain %d' % (name, sg))
        if cls == 5:
            dx = ((r0[0x10] << 8 | r0[0x11]) & 31)
            for k in range(3): check(r[0x44 + k] >= r0[0x44 + k] or r[0x44 + k] == 255, 'rogue skill %d grew' % k)
        if cls in (0, 7, 9): check(r[0x4F] == min(7, (level(r) - 1) >> 2), 'attacks per round %d' % r[0x4F])
        check(r[0x3F] == sh.ac_model(r), 'AC recomputed')
    # a dead hero cannot be reviewed
    def dead(t): r = rec(t, 3); r[0x3E] = 3; setexp(r, 999999); put(t, 3, r)
    t, v = run(5, dead, ['A', '3'])
    check(level(rec(t, 3)) == 2, 'dead hero not reviewed')

def review_spells():
    # spell acquisition: Conjurer MERLIN (slot 5, class 3, level 2, conj level 1): (2+1)/2 = 1 is not above 1 -> not yet; at level 4 -> offered, costs SPELL_LEVEL_COST[1]
    SP = sh.flat(0x0C, 8)
    t, v = run(5, nothing, ['S', '5'])
    check('acquire new spells yet' in v.transcript().replace('\r', ' '), 'too low a level for new spells')
    def lvl4(t): r = rec(t, 5); r[0x23] = 4; r[0x21] = 4; setgold(r, 99999); put(t, 5, r)
    t, v = run(5, lvl4, ['S', '5', 'Y'])
    r = rec(t, 5); cost = sh.price.__globals__['PRICE'][0] * 0
    code = SP[1]; price = (code >> 3) * 10 ** (code & 7)
    check(r[0x41] == 2 and gold(r) == 99999 - price, 'spell level bought: conj %d gold %d (cost %d)' % (r[0x41], gold(r), price))
    check('Conjurer spell level 2 will cost thee %d' % price in v.transcript().replace('\r', ' '), 'offer text %r' % v.transcript()[-160:])
    t, v = run(5, lvl4, ['S', '5', 'N'])
    check(rec(t, 5)[0x41] == 1, 'declined')
    def poor(t): lvl4(t); r = rec(t, 5); setgold(r, 5); put(t, 5, r)
    t, v = run(5, poor, ['S', '5'])
    check('refuse to teach you' in v.transcript().replace('\r', ' '), 'too poor for the Spell Sages')
    def top(t): r = rec(t, 5); r[0x41] = 7; put(t, 5, r)
    t, v = run(5, top, ['S', '5'])
    check('highest level of spell ability' in v.transcript(), 'capped at level 7')
    t, v = run(5, nothing, ['S', '3'])
    check('not a spell caster' in v.transcript(), 'a warrior cannot learn spells')
    # class change: needs 3 levels of the present art; becomes a Sorcerer here; level 1, no experience
    def mage(t): r = rec(t, 5); r[0x41] = 3; r[0x22] = 0; r[0x23] = 6; r[0x21] = 6; setexp(r, 123456); put(t, 5, r)
    t, v = run(5, mage, ['C', '5', 'S'])
    r = rec(t, 5)
    check(r[0x38] == 2 and r[0x40] == 1 and level(r) == 1 and r[0x21] == 1 and exp(r) == 0, 'class change: class %d sorc %d level %d exp %d' % (r[0x38], r[0x40], level(r), exp(r)))
    check('(S)orcerer' in v.transcript().replace('\r', ' ') and '(W)izard' not in v.transcript().replace('\r', ' '), 'wizard not offered with one known class')
    t, v = run(5, lambda t: (mage(t), (lambda r: (r.__setitem__(0x40, 2), put(t, 5, r)))(rec(t, 5))), ['C', '5', 'W'])
    r = rec(t, 5); check(r[0x38] == 1 and r[0x43] == 1, 'Wizard needs two other arts: class %d' % r[0x38])
    t, v = run(5, mage, ['C', '5', 'C'])
    check(rec(t, 5)[0x38] == 3, 'an art he already knows cannot be chosen again')
    t, v = run(5, nothing, ['C', '5'])
    check('at least 3 spell levels' in v.transcript().replace('\r', ' '), 'needs 3 levels first')
    t, v = run(5, mage, ['C', '5', '\x1b'])
    check(rec(t, 5)[0x38] == 3, 'ESC aborts the class change')

def main():
    temple(); roscoe(); tavern(); advancement(); review_spells()
    print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
