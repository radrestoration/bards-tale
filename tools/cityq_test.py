#!/usr/bin/env python3
"""The city '?' (C64 module NM10) in the headless simulator: CITYQ on every square the party can stand on, against NM10's own data read straight
from the C64 disc (NM04's street map through NM10's row table, NM10's strings) - not through the run table make_data.py builds."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btc64
D = btc64.Disc(); N10 = D.files['NM10'][0][2:]; N4 = D.files['NM04'][0][2:]; CM = btc64.city_map(D)
bad = 0
def check(c, msg):
    global bad
    if not c: bad += 1; print('FAIL', msg)
def sid(x, y):
    a = N10[0x78 + y] | N10[0x96 + y] << 8
    return N4[7168 + a + x]
def s(addr):
    o = addr - 0xB600; r = ''
    while N10[o] != 0xDC: r += '\n' if N10[o] == 0 else chr(N10[o] & 0x7F); o += 1
    return r
def expect(x, y, outer):
    v = sid(x, y)
    if v == 0: t = s(0xB6F0)
    elif v & 0x80: t = s(0xB707)
    else:
        t = s(0xB6DC) + s(N10[0xB4 + 2 * v] | N10[0xB5 + 2 * v] << 8)
        if v != 0x0C: t += s(0xB6E8)
    i = ((outer ^ 0x1F) >> 1) & 0x0E
    return t + s(0xB7F8) + s(N10[0x204 + i] | N10[0x205 + i] << 8)
def words(t): return ''.join(t.split())        # (the direct call has no panel window: compare the text without its spacing)
def lines(t): return t.replace('\r', '').count('\n')

t = sim_bt.BT(); n = 0
for y in range(30):
    for x in range(30):
        c = CM[(29 - y) * 30 + x]
        if c != 0 and c >> 3 not in (12, 13): continue          # the street, the guardians' squares and the iron gate (the party stands there)
        outer = 1 + (x + y) % 31
        t.poke('posx', x); t.poke('posy', y); t.poke('c_outer', outer)
        v = sim_bt.run_program(t, [], start=t.L['CITYQ'])
        got = v.transcript(); exp = expect(x, y, outer)
        check(words(got) == words(exp), '(%d,%d): %r vs %r' % (x, y, got, exp))
        n += 1
for outer in range(1, 32):                                     # every time word
    t.poke('posx', 24); t.poke('posy', 15); t.poke('c_outer', outer)
    got = sim_bt.run_program(t, [], start=t.L['CITYQ']).transcript()
    check(words(got) == words(expect(24, 15, outer)), 'outer %d: %r' % (outer, got))
# through the key UI (boot, leave the Guild, stand somewhere, press '?'): the panel's layout - the time after a blank line, the view not redrawn
def at(x, y, outer):
    def f(t): t.poke('posx', x); t.poke('posy', y); t.poke('face', 0); t.poke('c_outer', outer); return '?'
    return f
for x, y in ((25, 0), (1, 20), (13, 17), (3, 2)):          # Sinister Street, an alleyway, the Gran Plaz, Night Archer Street
    t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', at(x, y, 9)])
    p = [l for l in v.text(24, 3, 38, 23)]
    k = [i for i, l in enumerate(p) if l.startswith("It's now")]
    check(len(k) == 1 and p[k[0] - 1] == '' and p[k[0] - 2] != '', '(%d,%d) panel %r' % (x, y, p[:8]))
    check(words(''.join(p)) == words(expect(x, y, 9)), '(%d,%d) panel text %r' % (x, y, p[:8]))
# ESCAPE while walking: "[Pausing]" in the cleared panel until a key, no game time meanwhile (the sim's OSRDCH = the wait), then the street again
c0 = []
def esc(t): c0.append((t.peek('c_inner'), t.peek('c_octr'), t.peek('c_outer'))); return '\x1b'
t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', at(25, 0, 9), esc])
p = [l for l in v.text(24, 3, 38, 23) if l]
check(p == ['[Pausing]'], 'pause panel %r' % p)
t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', at(25, 0, 9), esc, 'x'])
p = [l for l in v.text(24, 3, 38, 23) if l]
check(p and p[0].startswith('You face'), 'after the pause %r' % p)
check((t.peek('c_inner'), t.peek('c_octr'), t.peek('c_outer')) == c0[-1], 'the clock stood still')
# the empty building (flags 0): an ambush on the way in, 1 in 4 (C64 NM0F: rnd and 3), only with random fights on; the building's screen after it
import loc_test
px, py, f, dx, dy = loc_test.find_door(0) or loc_test.find_door(0, False)
key = 'K' if loc_test.find_door(0) else 'I'
fights = 0; seen_screen = 0
for trial in range(80):
    t = sim_bt.BT(); hit = []
    def fight(c, hit=hit): hit.append(1); c.c = 0          # (FIGHT stubbed: won, carry clear)
    t.cpu.traps[t.L['FIGHT']] = fight; t.cpu.m[t.L['FIGHT']] = 0x60
    def go(t, trial=trial):
        t.poke('encon', 1); t.poke('rnd0', (trial * 37 + 11) & 255); t.poke('rnd1', (trial * 91 + 5) & 255)
        return loc_test.poke(px, py, f, key)(t)
    v = sim_bt.run_program(t, [' ', 'E', go])
    fights += len(hit); seen_screen += 'empty building' in ' '.join(v.text(24, 3, 38, 23))
check(10 <= fights <= 32, 'empty building ambushes %d / 80 (1 in 4 expected)' % fights)
check(seen_screen == 80, 'the building screen every time (%d)' % seen_screen)
hit = []
for trial in range(20):                 # (a fresh machine each time: INIT runs once in page 4, which then holds ENCBUF / S6BUF)
    t = sim_bt.BT()
    t.cpu.traps[t.L['FIGHT']] = lambda c: (hit.append(1), setattr(c, 'c', 0)); t.cpu.m[t.L['FIGHT']] = 0x60
    sim_bt.run_program(t, [' ', 'E', loc_test.poke(px, py, f, key)])
check(not hit, 'no ambush with random fights off')
print('empty building: %d ambushes in 80 entries' % fights)
# the city's guardians (C64 NM11): the screen, (L)eave, (A)ttack won / ran, passing from the gate's own side, the night picture
import re
G = open(os.path.join(sim_bt.B, 'data', 'guard.inc')).read()
def gl(nm): return [int(v.replace('$', '0x'), 0) for v in re.search(nm + r': \.byte ([^\n]+)', G).group(1).split(',')]
GY, GX, GMONS, GDIRS = gl('GDY'), gl('GDX'), gl('GDMON'), gl('GDDIR')
DIRS = [(0, 1), (1, 0), (0, -1), (-1, 0)]
def approach(i, want_pass):
    gx, gy = GX[i], GY[i]
    for f, (dx, dy) in enumerate(DIRS):
        px, py = gx - dx, gy - dy
        if 0 <= px < 30 and 0 <= py < 30 and CM[(29 - py) * 30 + px] == 0 and (f == GDIRS[i]) == want_pass: return px, py, f
def gstub(t, log, ran=0):
    def f(c): log.append(('FIGHT', t.peek('fforce'))); t.poke('fran', ran); c.c = 0
    t.cpu.traps[t.L['FIGHT']] = f; t.cpu.m[t.L['FIGHT']] = 0x60
def gcell(t, i):
    a = t.L['B4_MAP'] if 'B4_MAP' in t.L else None
    return t.banks[4][0x0000] if a is None else None
ng = 0
for i in range(10):
    ap = approach(i, False)
    if not ap: continue
    px, py, f = ap; ng += 1
    def go(t, px=px, py=py, f=f): t.poke('posx', px); t.poke('posy', py); t.poke('face', f); return 'I'
    t = sim_bt.BT(); log = []; gstub(t, log)
    v = sim_bt.run_program(t, [' ', 'E', go])
    p = ' '.join(l for l in v.text(24, 3, 38, 23) if l)
    check('You stand before a gate' in p and '(A)ttack it' in p and v.text(1, 1, 22, 1)[0].strip() == 'Guardian', 'guardian %d screen %r' % (i, p))
    check((t.peek('posx'), t.peek('posy')) == (GX[i], GY[i]), 'guardian %d: on its square' % i)
    t = sim_bt.BT(); log = []; gstub(t, log)
    v = sim_bt.run_program(t, [' ', 'E', go, 'L'])
    check((t.peek('posx'), t.peek('posy'), t.peek('face')) == (px, py, f) and not log, 'guardian %d: L steps back, facing kept' % i)
    t = sim_bt.BT(); log = []; gstub(t, log)
    v = sim_bt.run_program(t, [' ', 'E', go, 'A'])
    p = ' '.join(l for l in v.text(24, 3, 38, 23) if l)
    check(log == [('FIGHT', GMONS[i])] and p.startswith('You face'), 'guardian %d: A fights monster %d and passes: %r %r' % (i, GMONS[i], log, p))
    v = sim_bt.run_program(t, ['L', 'L', 'I'])                   # turn round twice and step again: the statue is gone
    check(log == [('FIGHT', GMONS[i])] and (t.peek('posx'), t.peek('posy')) != (GX[i], GY[i]) or 'You stand before' not in v.transcript(), 'guardian %d gone after the fight' % i)
    t = sim_bt.BT(); log = []; gstub(t, log, ran=1)
    v = sim_bt.run_program(t, [' ', 'E', go, 'A'])
    check(len(log) == 1 and v.transcript().count('You stand before a gate') == 2, 'guardian %d: ran -> the screen again' % i)
check(ng >= 5, 'guardians approached: %d' % ng)
# from the gate's own side: passes without a word
for i in range(10):
    ap = approach(i, True)
    if not ap: continue
    px, py, f = ap
    def go(t, px=px, py=py, f=f): t.poke('posx', px); t.poke('posy', py); t.poke('face', f); return 'I'
    t = sim_bt.BT(); log = []; gstub(t, log)
    v = sim_bt.run_program(t, [' ', 'E', go])
    check('You stand before' not in v.transcript() and not log and (t.peek('posx'), t.peek('posy')) == (GX[i], GY[i]), 'guardian %d passed from its side' % i)
    break
# by night the other picture (C64 $3F through the monster-picture loader)
ap = approach(0, False); px, py, f = ap; pics = []
def go(t): t.poke('posx', px); t.poke('posy', py); t.poke('face', f); t.poke('c_part', 1); return 'I'
t = sim_bt.BT()
def mp(c): pics.append(c.a)
t.cpu.traps[t.L['MONPIC2']] = mp; t.cpu.m[t.L['MONPIC2']] = 0x60
sim_bt.run_program(t, [' ', 'E', go])
check(pics == [0x3F], 'night picture %r' % pics)
print('guardians: %d approached' % ng)
print('cityq_test: %d squares + 31 times, %d failures' % (n, bad))
sys.exit(1 if bad else 0)
