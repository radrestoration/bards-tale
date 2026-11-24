#!/usr/bin/env python3
"""The credits (C64 NM16): building type 16 (the square x 26, y 15) shows Michael Cranford's picture (C64 42), "Bard's Tale" in the header, the C64's five paragraphs
with its waits (30, 20, 15, 8 x 5 units of 0.2 s = 10 frames each), "(Press a key to exit)", then the party turns round and steps out (as from any building)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
t = sim_bt.BT(); pics = []; frames = [0]
def mp(c): pics.append(c.a)
t.cpu.traps[t.L['MONPIC2']] = mp; t.cpu.m[t.L['MONPIC2']] = 0x60
t.poke('posx', 26); t.poke('posy', 15); t.poke('face', 1); t.poke('encon', 0)
v = sim_bt.run_program(t, [' ', ' '], start=t.L['DISPATCH'])
tx = v.transcript()
check(42 in pics, 'the picture of Michael Cranford (C64 42): %r' % pics)
for s in ('Michael Cranford, pictured at left.', 'Interplay Productions, in Irvine, California.', 'Dave Lowery', '(Artwork)', 'Larry Holland', 'Brian Fargo', 'Bill Heineman',
          '(Anim. Packer)', 'sunglasses when we go out to eat)', '(Press a key to exit)'):
    check(s in tx, 'the text: %r' % s)
check("Bard's Tale" in tx, 'the header')
check('There is' not in tx and 'empty' not in tx.lower(), 'not the empty building of the Spectrum: %r' % tx[-80:])
check((t.peek('posx'), t.peek('face')) == (25, 3), 'out: turned round and stepped back (%d, face %d)' % (t.peek('posx'), t.peek('face')))
print('credits: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
