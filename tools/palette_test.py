#!/usr/bin/env python3
"""The palette split (source/snd.s, user's choice 2026-11-19): SETPAL records the top's colours; at the vertical sync (System VIA CA1) the interrupt writes them
to the video ULA (&FE21: index * 16 + physical EOR 7; logical 1 = indices 2 3 6 7, 2 = 8 9 12 13 - b-em video.c) and starts User VIA timer 2 for display line 198;
timer 2's interrupt writes the game's red / blue for the legend and the roster.  With the game's colours on top nothing is done."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
def irq(t, ca1, t2):
    """enter SNDIRQ as the OS does (A in $FC, P and the return address on the stack); returns the writes to &FE21 and to timer 2"""
    m = t.cpu.m; L = t.L; ula = []; tim = []
    def hk(a, v):
        if a == 0xFE21: ula.append(v)
        if a in (0xFE68, 0xFE69): tim.append((a, v))
    t.cpu.write_hooks.append(hk)
    m[0xFE4D] = 2 if ca1 else 0; m[0xFE6D] = 0x20 if t2 else 0
    m[0xFC00] = 0x60                                         # the OS's own IRQ1V (oldirq): here an RTS
    m[L['oldirq']], m[L['oldirq'] + 1] = 0x00, 0xFC
    c = t.cpu; c.sp = 0xFF; c.push(0xFF); c.push(0xFE if ca1 else 0xFF); c.pc = L['SNDIRQ']; k = 0     # (RTS adds 1 to its return address, RTI does not)
    if not ca1: c.push(c.p())                                # (the paths that end in RTI: P on top of the return address)
    while c.pc != 0xFFFF and k < 5000: c.step(); k += 1
    t.cpu.write_hooks.remove(hk)
    return ula, tim
def setpal(t, x, a):
    t.cpu.m[0xFC10:0xFC17] = bytes([0xA2, x, 0xA9, a, 0x20, t.L['SETPAL'] & 255, t.L['SETPAL'] >> 8]); t.cpu.m[0xFC17] = 0x60; t.call(0xFC10)
want = lambda p1, p2: sorted([i * 16 + (p1 ^ 7) for i in (2, 3, 6, 7)] + [i * 16 + (p2 ^ 7) for i in (8, 9, 12, 13)])
t = sim_bt.BT(real=True); t.cpu.traps[0xFFEE] = lambda c: None
u, tm = irq(t, True, False); check(u == [] and tm == [], 'the game palette on top: the sync does nothing (%r %r)' % (u, tm))
setpal(t, 1, 2); setpal(t, 2, 3)                              # a picture: logical 1 = green, 2 = yellow
u, tm = irq(t, True, False)
tl = t.L['T2LEN'] if 'T2LEN' in t.L else 238 * 64 - 20
check(sorted(u) == want(2, 3), 'the sync: the top gets the picture colours %r' % [hex(x) for x in u])
check(tm == [(0xFE68, (238 * 64 - 20) & 255), (0xFE69, (238 * 64 - 20) >> 8)], 'the sync starts timer 2 for line 198: %r' % tm)
u, tm = irq(t, False, True); check(sorted(u) == want(1, 4), 'timer 2: the legend and roster get red / blue %r' % [hex(x) for x in u])
setpal(t, 1, 1); setpal(t, 2, 4)                              # back to the game palette (WALLPAL)
u, tm = irq(t, True, False); check(u == [] and tm == [], 'back to the game palette: no split')
print('palette split: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
