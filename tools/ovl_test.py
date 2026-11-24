#!/usr/bin/env python3
"""The fight overlay manager (source/ovl.s): OVLIN saves &6000..&7FFF to bank 7 and copies the overlay in from bank 6, OVLOUT puts the original back; nesting, registers, flags, pS / pQ."""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
t = sim_bt.BT(); m = t.cpu.m
random.seed(3); pat = bytes(random.randrange(256) for _ in range(0x2000)); m[0x6000:0x8000] = pat
fov = open(os.path.join(t.bdir, 'bt-fov.bin'), 'rb').read(); pages = (len(fov) + 255) // 256
m[0x72], m[0x73], m[0x74], m[0x75] = 1, 2, 3, 4
def call(name, a=0x5A, x=0x11, y=0x22, carry=0):
    t.cpu.c = carry; r = t.call(t.L[name], a=a, x=x, y=y); return t.cpu
c = call('OVLIN')
check(bytes(m[0x6000:0x6000 + len(fov)]) == fov, 'OVLIN: the overlay is at $6000')
check(bytes(t.banks[7][0x1900:0x1900 + pages * 256]) == pat[:pages * 256], 'OVLIN: the old $6000..$7FFF is in bank 7')
check((c.a, c.x, c.y) == (0x5A, 0x11, 0x22) and t.peek('ovin') == 1, 'OVLIN keeps A, X, Y')
c = call('OVLIN'); check(t.peek('ovin') == 2 and bytes(t.banks[7][0x1900:0x1900 + pages * 256]) == pat[:pages * 256], 'a nested OVLIN does not save again')
c = call('OVLOUT', a=0x80, carry=1); check(t.peek('ovin') == 1 and bytes(m[0x6000:0x6000 + len(fov)]) == fov, 'a nested OVLOUT leaves the overlay in')
c = call('OVLOUT', a=0x80, carry=1); check(t.peek('ovin') == 0 and bytes(m[0x6000:0x8000]) == pat, 'OVLOUT: the head is back')
check(c.a == 0x80 and c.c == 1 and (c.x, c.y) == (0x11, 0x22), 'OVLOUT keeps A, X, Y and the carry')
check(list(m[0x72:0x76]) == [1, 2, 3, 4], 'pS / pQ are kept')
print('overlay manager: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
