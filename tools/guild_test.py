#!/usr/bin/env python3
"""Guild (S)ave / (L)oad party: the file round trip, and DOS errors (no such file, disc full) caught through BRKV."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
def mk():
    t = sim_bt.BT(); t.cpu.traps[0xFFEE] = lambda c: None; return t
LEN = 7 * 0x65
t = mk(); H = t.L['HEROES']; orig = bytes(t.cpu.m[H:H + LEN]); disc = {}
v = sim_bt.run_program(t, [' ', ' '], start=t.L['GSAVE'], files=disc)
check(v.oscli == ['*SAVE BTPARTY %04X %04X' % (H, H + LEN)], 'save command %r' % v.oscli)
check('Done' in v.transcript(), 'done message'); check(disc.get('BTPARTY') == orig, 'the file holds the hero records')
t.cpu.m[H:H + LEN] = bytes([0xEE]) * LEN                         # trash the roster, load it back
v = sim_bt.run_program(t, [' ', ' '], start=t.L['GLOAD'], files=disc)
check(v.oscli[0] == '*LOAD BTPARTY %04X' % H, 'load command %r' % v.oscli); check(bytes(t.cpu.m[H:H + LEN]) == orig, 'the party is back after the load')
# errors: no file / disc full: the message is shown, the program carries on (the stack is unwound to the caller)
t = mk(); v = sim_bt.run_program(t, [' ', ' '], start=t.L['GLOAD'], files={})
check('File not found' in v.transcript() and 'Done' not in v.transcript(), 'no file: %r' % v.transcript()[-60:])
t = mk(); v = sim_bt.run_program(t, [' ', ' '], start=t.L['GSAVE'], files={}, disc_error='Disc full')
check('Disc full' in v.transcript() and 'Done' not in v.transcript(), 'disc full: %r' % v.transcript()[-60:])
check(t.cpu.m[t.L['HEROES']:t.L['HEROES'] + LEN] == orig, 'the roster is untouched after an error')
print('guild: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
