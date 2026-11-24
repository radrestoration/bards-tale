#!/usr/bin/env python3
"""The game clock in the headless simulator: the counters against an independent model of process_daynight, poison, regeneration,
the shop and Review Board closed at night, the Guild's reset to early morning, and the clock ticking while a key is awaited."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, loc_test, shop_test as sh, party_test as pt
M = btmap.load(); CS = 0x65
bad = 0; nchecks = 0
def check(c, msg):
    global bad, nchecks
    nchecks += 1
    if not c: bad += 1; print('FAIL', msg)
POISON = [1, 2, 4, 6, 8, 10, 16, 20]

class Clock:
    """process_daynight restated: inner (10 frames) -> outer ctr -> outer (31, flips at 15 and 0) -> mid (80) -> inner ctr (32)"""
    def __init__(self): self.inner = 10; self.octr = 10; self.outer = 31; self.part = 0; self.copy = 0; self.mid = 80; self.ictr = 32; self.under = 0
    flips = 0; regen = 0; poison = 0
    def tick(self):
        self.inner = (self.inner - 1) & 255
        if self.inner: return
        self.inner = 10
        self.octr = (self.octr - 1) & 255
        if self.octr:
            pass
        else:
            self.outer = (self.outer - 1) & 255
            flip = False
            if self.outer == 0: self.outer = 31; flip = True
            elif self.outer == 15: flip = True
            if flip:
                self.part ^= 1; self.flips += 1
                if not self.under: self.copy = self.part
        self.mid = (self.mid - 1) & 255
        if self.mid == 0:
            self.mid = 80
            if self.part == 0 and not self.under: self.regen += 1
        self.ictr = (self.ictr - 1) & 255
        if self.ictr == 0: self.ictr = 32; self.poison += 1

def state(t): return tuple(t.peek(n) for n in ('c_inner', 'c_octr', 'c_outer', 'c_part', 'c_copy', 'c_mid', 'c_ictr'))
def mstate(c): return (c.inner, c.octr, c.outer, c.part, c.copy, c.mid, c.ictr)
def rec(t, b): return sh.rec(t, b)
def put(t, b, r): sh.put(t, b, r)

def counters():
    # a long run: 45,000 frames cover the first flip to night (about 38,000)
    t = sim_bt.BT(); c = Clock(); mism = 0; last = None
    for n in range(45000):
        t.call(t.L['CLOCKTICK']); c.tick()
        if n % 500 == 0 or c.flips != last:
            last = c.flips
            if state(t) != mstate(c): mism += 1; print('state differs at tick', n, state(t), mstate(c)); break
    check(mism == 0 and state(t) == mstate(c), 'clock after 45000 ticks: %r vs %r' % (state(t), mstate(c)))
    check(c.flips >= 1 and t.peek('c_part') == c.part, 'a day/night flip happened (part %d)' % c.part)
    print('clock: part', t.peek('c_part'), 'outer', t.peek('c_outer'), 'after 45000 ticks; flips', c.flips)
    # underground: the visible daypart does not change
    t = sim_bt.BT(); t.poke('dunder', 1); t.poke('c_octr', 1); t.poke('c_outer', 16); t.poke('c_inner', 1)
    t.call(t.L['CLOCKTICK']); t.call(t.L['CLOCKTICK'])
    check(t.peek('c_part') == 1 and t.peek('c_copy') == 0, 'underground: day part flips, the visible one stays (%d %d)' % (t.peek('c_part'), t.peek('c_copy')))
    t = sim_bt.BT(); t.poke('c_octr', 1); t.poke('c_outer', 16); t.poke('c_inner', 1)
    t.call(t.L['CLOCKTICK'])
    check(t.peek('c_part') == 1 and t.peek('c_copy') == 1 and t.peek('c_outer') == 15, 'surface: dusk at outer 15')
    t = sim_bt.BT(); t.poke('c_octr', 1); t.poke('c_outer', 1); t.poke('c_inner', 1); t.poke('c_part', 1)
    t.call(t.L['CLOCKTICK'])
    check(t.peek('c_part') == 0 and t.peek('c_outer') == 31, 'dawn: outer wraps to 31 and flips to day')
    # timed light effect expires: the light distance drops to 0
    t = sim_bt.BT(); t.poke('eff1f', 1); t.poke('dlight', 5); t.poke('c_octr', 1); t.poke('c_outer', 20); t.poke('c_inner', 1)
    t.call(t.L['CLOCKTICK'])
    check(t.peek('eff1f') == 0 and t.peek('dlight') == 0, 'light spell expired -> no light')

def hero_effects():
    # poison
    for part in range(8):
        t = sim_bt.BT(); r = rec(t, 3); r[0x3E] = 1; r[0x32], r[0x33] = 0, 30; put(t, 3, r); t.poke('c_copy', part)
        t.call(t.L['POISON'])
        r = rec(t, 3)
        check(r[0x33] == 30 - POISON[part] and r[0x3E] == 1, 'poison at daypart %d: cond %d' % (part, r[0x33]))
    t = sim_bt.BT(); r = rec(t, 3); r[0x3E] = 1; r[0x32], r[0x33] = 0, 3; put(t, 3, r); t.poke('c_copy', 3)
    t.call(t.L['POISON']); r = rec(t, 3)
    check(r[0x3E] == 3 and r[0x32] == 0 and r[0x33] == 0, 'poison kills: status %d cond %d' % (r[0x3E], r[0x33]))
    t = sim_bt.BT(); r = rec(t, 3); r[0x3E] = 0; r[0x33] = 10; put(t, 3, r); t.call(t.L['POISON'])
    check(rec(t, 3)[0x33] == 10, 'a healthy hero is not poisoned')
    # daybreak regeneration: spell points +1 each (pair $34), not for the dead / stoned
    t = sim_bt.BT()
    for b, st, sp in ((5, 0, 5), (6, 0, 5), (4, 3, 5), (2, 4, 5)):
        r = rec(t, b); r[0x3E] = st; r[0x35] = 20; r[0x37] = sp; put(t, b, r)
    t.cpu.m[t.L['tmp4']] = 0; t.cpu.x = 0x34
    t.call(t.L['REGENALL'], x=0x34)
    sp = {b: rec(t, b)[0x37] for b in (5, 6, 4, 2)}
    check(sp == {5: 6, 6: 6, 4: 5, 2: 5}, 'spell point regeneration %r' % sp)
    # at the maximum nothing changes
    r = rec(t, 5); r[0x37] = 20; put(t, 5, r); t.call(t.L['REGENALL'], x=0x34)
    check(rec(t, 5)[0x37] == 20, 'regeneration stops at the maximum')
    # carry into the high byte
    r = rec(t, 5); r[0x34] = 1; r[0x35] = 0; r[0x36] = 0; r[0x37] = 255; put(t, 5, r); t.call(t.L['REGENALL'], x=0x34)
    r = rec(t, 5); check((r[0x36], r[0x37]) == (1, 0), 'low byte carries into the high byte: %r' % ((r[0x36], r[0x37]),))
    # equipment that regenerates (effect 2 -> pair $34 by the source's wiring; effect 1 -> pair $30)
    eff = sh.flat(0x67)
    e2 = next(i for i in range(1, 128) if eff[i] == 2); e1 = next((i for i in range(1, 128) if eff[i] == 1), None)
    t = sim_bt.BT(); r = rec(t, 3); r[0x50], r[0x51] = 1, e2; r[0x34] = 0; r[0x35] = 30; r[0x36] = 0; r[0x37] = 3; put(t, 3, r)
    t.call(t.L['REGENEQUIP']); check(rec(t, 3)[0x37] == 4, 'an equipped effect-2 item regenerates (item %d)' % e2)
    t = sim_bt.BT(); r = rec(t, 3); r[0x50], r[0x51] = 0, e2; r[0x35] = 30; r[0x37] = 3; put(t, 3, r)
    t.call(t.L['REGENEQUIP']); check(rec(t, 3)[0x37] == 3, 'a carried (not equipped) item does nothing')

def closed_at_night():
    def night(t): t.poke('c_part', 1); return 'K'
    for idx, text in ((3, 'closed'), (5, 'closed for the evening')):
        d = loc_test.find_door(idx); px, py, f, dx, dy = d
        def pk(t, px=px, py=py, f=f): t.poke('c_part', 1); t.poke('posx', px); t.poke('posy', py); t.poke('face', f); return 'K'
        t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', pk])
        tr = v.transcript().replace('\r', ' ')
        check(text in tr, 'idx %d closed at night: %r' % (idx, tr[-80:]))
        t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', pk, 'x'])
        check((t.peek('posx'), t.peek('posy')) == (px, py) and t.peek('face') == (f + 2) % 4, 'any key leaves the closed %s' % ('shop' if idx == 3 else 'board'))
    d = loc_test.find_door(4); px, py, f, dx, dy = d
    def pk4(t): t.poke('c_part', 1); t.poke('posx', px); t.poke('posy', py); t.poke('face', f); return 'K'
    t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', pk4]); check('Welcome' in v.transcript(), 'the temple is open at night')
    # in daylight both are open
    d = loc_test.find_door(3); px, py, f, dx, dy = d
    t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', loc_test.poke(px, py, f, 'K')])
    check('Welcome' in v.transcript(), 'the shop is open by day')

def guild_and_ticks():
    # leaving the Guild sets the clock to early morning
    t = sim_bt.BT(); t.poke('c_part', 1); t.poke('c_outer', 5); t.poke('c_copy', 1)
    v = sim_bt.run_program(t, [' ', 'E'])
    check((t.peek('c_part'), t.peek('c_outer'), t.peek('c_copy')) == (0, 31, 0), 'Guild exit = early morning: %r' % ((t.peek('c_part'), t.peek('c_outer'), t.peek('c_copy')),))
    # waiting for a key ticks the clock once per 20 ms
    t = sim_bt.BT(); v = sim_bt.run_program(t, [(' ',) if False else ' ', ('tick', 100), 'x'])
    check(v.ticks == 100, 'ticks while waiting: %d' % v.ticks)
    check((t.peek('c_octr'), t.peek('c_outer')) == (0, 30), 'after 100 frames the outer counter reached 0 and the day unit dropped: %r' % ((t.peek('c_octr'), t.peek('c_outer')),))
    # poison during a wait: after 32 frames the poisoned hero's roster row shows fewer hit points, and the text cursor is where it was
    def poison(t): r = rec(t, 3); r[0x3E] = 1; put(t, 3, r); return ' '
    t = sim_bt.BT(); t.poke('c_ictr', 1)
    keys = [' ', 'E', lambda t: (poison(t), 'R')[1], ('tick', 10), 'x']
    v = sim_bt.run_program(t, keys)
    r = rec(t, 3)
    check(r[0x33] == 27, 'poison tick during the wait (1 hp by day): cond %d' % r[0x33])
    row = v.text(0, 25 + 3, 37, 25 + 3)[0]
    check(row == pt.row_model(r), 'the roster was redrawn: %r vs %r' % (row, pt.row_model(r)))

def main():
    counters(); hero_effects(); closed_at_night(); guild_and_ticks()
    print('%d checks run' % nchecks)
    print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
