#!/usr/bin/env python3
"""The new interface in the real game code (real text engine, no text-model trap): the play-area frame is drawn and never overwritten on any screen (city, street, shop, dungeon),
the header band has its rules with a gap round the centred name, and the roster's HP / SP bars show the right fraction."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btchrome, loc_test, shop_test as sh, dungeon_test as dt
bad = 0; nchk = 0
def check(c, msg):
    global bad, nchk
    nchk += 1
    if not c: bad += 1; print('FAIL', msg)
def real():
    t = sim_bt.BT(real=True); return t
PANEL, WIDE = btchrome.shape(True), btchrome.shape(False)
def frame_intact(img, shape, msg):
    m = shape != 0
    n = int((img[m] != shape[m]).sum())
    check(n == 0, '%s: %d frame pixels overwritten' % (msg, n))
    if n:
        ys, xs = np.nonzero(m & (img != shape)); print('   first at x %d y %d' % (xs[0], ys[0]))

def main():
    # 1. frames on every kind of screen
    for name, keys, shape in (('guild', [' '], PANEL), ('street', [' ', 'E'], PANEL), ('shop menu', sh.go_shop() + ['3'], WIDE), ('shop buy list', sh.go_shop() + ['3', 'B'], WIDE),
                              ('shop, back out', sh.go_shop() + ['3', 'D'], PANEL), ('dungeon', dt.tavern_wine_keys(['I', 'I'])[0], PANEL)):
        t = real(); sim_bt.run_program(t, keys); frame_intact(t.decode(), shape, name)
    # 2. every location screen of the city keeps the frame
    for idx in (0, 2, 4, 5, 14, 17, 18, 19):
        d = loc_test.find_door(idx) or loc_test.find_door(idx, False)
        if not d: continue
        px, py, f, dx, dy = d
        t = real(); sim_bt.run_program(t, [' ', 'E', loc_test.poke(px, py, f, 'K' if loc_test.find_door(idx) else 'I')])
        frame_intact(t.decode(), PANEL, 'location %d' % idx)
    # 3. header band: white rule on line 3, red rule on line 5 of character row 0 across x 8..311, except round the name
    t = real(); sim_bt.run_program(t, [' ']); img = t.decode()
    band = img[0:8]
    ink = np.nonzero((band[:, 8:312] != 0).sum(0) > 2)[0] + 8          # columns where the band has more than a rule: the name and its shadow
    check(len(ink) > 30, 'header name drawn (%d columns)' % len(ink))
    lo, hi = ink.min(), ink.max()
    check(70 < lo < 150 and 170 < hi < 250, 'header centred: ink %d..%d' % (lo, hi))
    for x in list(range(8, lo - 8)) + list(range(hi + 8, 312)):
        if band[3, x] != 3 or band[5, x] != 1: check(False, 'header rules at x %d: %d %d' % (x, band[3, x], band[5, x])); break
    else: check(True, '')
    check(band[:, 0:8].sum() == 0 and band[:, 312:].sum() == 0, 'header band empty at the edges')
    check((band[:, lo:hi + 1] == 1).any() and (band[:, lo:hi + 1] == 3).any(), 'header has a red shadow and white letters')
    # 4. roster bars: HP bar fill = cur * 38 // max, SP likewise (34 wide: 32 inside), after changing the hit points
    t = real(); sim_bt.run_program(t, [' '])
    H = t.L['HEROES']
    cases = [(1, 30, 30, 0), (2, 10, 20, 0), (3, 1, 28, 0), (4, 0, 24, 0), (5, 8, 16, 5), (6, 20, 20, 14)]
    for slot, cur, mx, sp in cases:
        b = H + slot * 0x65; m = t.cpu.m
        m[b + 0x30], m[b + 0x31] = mx >> 8, mx & 255; m[b + 0x32], m[b + 0x33] = cur >> 8, cur & 255
    t.call(t.L['ROSTER']); img = t.decode()
    for slot, cur, mx, sp in cases:
        row = (25 + slot) * 8
        want = min(38, cur * 38 // mx)
        got = int((img[row + 3, 213:251] == 1).sum())                   # a line inside the bar (line 3): red fill pixels between the outline
        check(got == want, 'hero %d HP bar: %d red pixels, want %d' % (slot, got, want))
        check(img[row + 1, 212:252].tolist() == [3] * 40 and img[row + 6, 212:252].tolist() == [3] * 40, 'hero %d HP bar outline' % slot)
    # spell points: hero 5 and 6 are casters (max SP 20): current SP is the hero record's own; set 5 -> 10 of 20
    b = H + 5 * 0x65; t.cpu.m[b + 0x36], t.cpu.m[b + 0x37] = 0, 10
    t.call(t.L['ROSTER']); img = t.decode(); row = (25 + 5) * 8
    got = int((img[row + 3, 283:315] == 2).sum()); mxsp = t.cpu.m[b + 0x35] | t.cpu.m[b + 0x34] << 8
    check(got == min(32, 10 * 32 // mxsp), 'hero 5 SP bar: %d blue pixels (max SP %d)' % (got, mxsp))
    check(not img[(25 + 1) * 8 + 2:(25 + 1) * 8 + 6, 282:316].any(), 'no SP bar for a hero without spell points')
    frame_intact(img, PANEL, 'after the roster redraw')
    # 5. the roster redraws only what changed: an unchanged roster costs a hash per hero and draws nothing; one hero's change redraws only that hero's row
    t = real(); sim_bt.run_program(t, [' ']); a = t.decode().copy()
    cyc = t.call(t.L['ROSTER']); b = t.decode()
    check(cyc < 40000 and np.array_equal(a, b), 'unchanged roster: %d cycles, %d pixels differ' % (cyc, int((a != b).sum())))
    H = t.L['HEROES']; base = H + 3 * 0x65; t.cpu.m[base + 0x33] = 7; t.cpu.m[base + 0x32] = 0       # hero 3: 7 hit points left
    cyc = t.call(t.L['ROSTER']); c = t.decode()
    rows = sorted(set(np.nonzero((a != c).any(1))[0] // 8))
    check(rows == [28], 'one hero changed: rows redrawn %r, want [28]' % rows)
    check(cyc < 250000, 'one hero changed: %d cycles' % cyc)
    t.call(t.L['RINVAL']); cyc = t.call(t.L['ROSTER']); d = t.decode()
    check(cyc > 500000 and np.array_equal(c, d), 'a forced redraw draws every row again, with the same result (%d cycles)' % cyc)
    # 6. the header band: a long name then a short one leaves exactly what the short one alone draws (no remains of the first; rules and text are each drawn once, in their own place)
    def header_image(names):
        t = real(); m = t.cpu.m
        for nm in names:
            m[0x0500:0x0500 + len(nm) + 1] = nm.encode() + b'\0'; m[t.L['pS']] = 0; m[t.L['pS'] + 1] = 5
            t.call(t.L['HEADER'])
        return t.decode()[0:8].copy(), t
    a, _ = header_image(["Harkyn's Castle Level 3", 'Skara Brae'])
    b, t = header_image(['Skara Brae'])
    check(np.array_equal(a, b), 'header: long then short name differs from the short name alone in %d pixels' % int((a != b).sum()))
    c, _ = header_image(['Skara Brae', "Harkyn's Castle Level 3"]); d, _ = header_image(["Harkyn's Castle Level 3"])
    check(np.array_equal(c, d), 'header: short then long name differs from the long name alone in %d pixels' % int((c != d).sum()))
    # the legend: shadow text on character row 25, centred, nothing outside the row; the frame and roster rows are untouched
    t = real(); sim_bt.run_program(t, [' ']); img = t.decode()
    leg = img[200:208]; cols = np.nonzero(leg.any(0))[0]
    check(cols.min() > 20 and cols.max() < 300 and abs((cols.min() + cols.max()) / 2 - 160) < 4, 'legend centred: ink %d..%d' % (cols.min(), cols.max()))
    check((leg == 1).any() and (leg == 3).any(), 'legend has a red shadow and white letters')
    # 7. the ally (slot 0) takes row 25 in place of the legend while it exists; when it is gone the legend comes back exactly; no other row changes
    before = img.copy()
    H = t.L['HEROES']; m = t.cpu.m
    m[H:H + 0x65] = bytes(0x65)
    m[H:H + 6] = b'Spider'                                              # zero-padded, as ALLYMAKE leaves it
    m[H + 0x30], m[H + 0x31], m[H + 0x32], m[H + 0x33] = 0, 18, 0, 9     # 9 of 18 hit points
    m[H + 0x38] = 0x0A                                                  # CH_CLASS: a creature
    m[H + 0x3F] = 6                                                     # CH_AC
    t.call(t.L['ROSTER']); al = t.decode().copy()
    rows = sorted(set(np.nonzero((before != al).any(1))[0] // 8))
    check(rows in ([25], [25, 26]), 'ally arrives: rows changed %r, want [25] (+ line 0 of 26)' % rows)
    check(not (al[26 * 8 + 1:32 * 8] != before[26 * 8 + 1:32 * 8]).any(), 'ally arrives: hero rows untouched')
    row = 25 * 8
    check(int((al[row + 3, 213:251] == 1).sum()) == 9 * 38 // 18, 'ally HP bar: %d red pixels, want 19' % int((al[row + 3, 213:251] == 1).sum()))
    check(al[row:row + 8, 0:120].any() and not (al[row:row + 8, 0:120] == 1).any(), 'ally name drawn without legend shadow')
    check(not al[row + 2:row + 6, 282:316].any(), 'no SP bar for the ally')
    frame_intact(al, PANEL, 'after the ally row')
    m[H] = 0                                                            # the ally is gone (ALLYCLEAR wipes the record)
    m[H:H + 0x65] = bytes(0x65)
    t.call(t.L['ROSTER']); gone = t.decode()
    check(np.array_equal(gone, before), 'ally gone: legend back, screen as before (%d pixels differ)' % int((gone != before).sum()))
    cyc = t.call(t.L['ROSTER'])
    check(cyc < 40000, 'no ally, unchanged: legend not redrawn (%d cycles)' % cyc)
    # 7. the pause after each action of a round (fight.s PACE) redraws the roster, whose last VDU 28 homes the cursor: the panel's cursor must come back as it was,
    #    or the round's next message overwrites the first lines (b-em 2026-11-20: "EL CID plays a T hits tune...")
    t = sim_bt.BT(real=True, fov=True); t.poke('cspeed', 0)
    t.cpu.traps[0xFFF4] = lambda c: (setattr(c, 'c', 1) if c.a == 0x81 else None)     # (INKEY: no key)
    t.poke('cxl', 0x2E); t.poke('cxh', 1); t.poke('cyr', 9)
    t.call(t.L['PACE'])
    check((t.peek('cxl'), t.peek('cxh'), t.peek('cyr')) == (0x2E, 1, 9), 'PACE keeps the panel cursor across the roster redraw: %r' % ((t.peek('cxl'), t.peek('cxh'), t.peek('cyr')),))
    print('ui: %d checks' % nchk); print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
