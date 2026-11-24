#!/usr/bin/env python3
"""PHDO, Phase Door (C64 EA4 $6DC0, Z80 spell_reveal_secret + the level's handle_move_key / render_dungeon_view): underground, unless the level's
special_loc_list+$11 forbids it, the wall straight ahead counts as open (and is drawn open) until the party turns or steps; then the scan is normal again."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs   # (the C64 asks about stairs on arrival and after every step / turn: answered N unless the script says Y / N)
def loaded(v, n): return any('*LOAD DUN%02d 6000' % n in c for c in v.oscli)
def nloads(v): return sum('*LOAD DUN' in c for c in v.oscli)       # (1 = only the Cellars on the way in)
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

def run(after, nophase=0, cast=True, poke=None):
    """in the Cellars: walls on all four sides of the party's square, hero 1 a magician of art level 9 with 50 spell points; then (optionally) PHDO, then `after`"""
    st = {}
    def prep(t):
        m = t.cpu.m; L = t.L
        m[0x6000 + t.peek('dy') * 22 + t.peek('dx')] = 0x55       # MZ0 = DUNRAM: four plain walls
        m[0x6000 + 1608 + 16] = nophase                                 # P_NOPHASE (DUNRAM + DUN_PARAMS + 16)
        b = L['HEROES'] + 0x65
        for a in (0x40, 0x41, 0x42, 0x43): m[b + a] = 9
        m[b + 0x36] = 0; m[b + 0x37] = 50
        if poke: poke(t)
        st['pos'] = (t.peek('dx'), t.peek('dy')); st['face'] = t.peek('dface')
        return 'L'
    keys = [prep, 'J']                                                 # turn away and back: the scan sees the new walls
    if cast: keys += ['C', '1'] + list('PHDO') + ['\r', ' ']
    keys += after
    k, _ = dt.tavern_wine_keys(keys)
    t = sim_bt.BT(); v = sim_bt.run_program(t, k)
    return t, v, st

t, v, st = run(['I'], cast=False)
check((t.peek('dx'), t.peek('dy')) == st['pos'], 'without the spell the wall stops the party')
t, v, st = run([])
check(t.peek('SA') == 0 and t.peek('dphase') == 1, 'PHDO: the wall ahead is open (SA %d, dphase %d)' % (t.peek('SA'), t.peek('dphase')))
check(t.cpu.m[t.L['HEROES'] + 0x65 + 0x37] == 50 - 9, 'PHDO costs 9 spell points (%d left)' % t.cpu.m[t.L['HEROES'] + 0x65 + 0x37])
check('not in this version' not in v.transcript(), 'PHDO is cast')
ink = dt.view_ink(t)
t0, _, _ = run([], cast=False); ink0 = dt.view_ink(t0)
check(int(ink.sum()) < int(ink0.sum()), 'the view is drawn with the wall ahead open (wall ink %d pixels, with the spell %d)' % (int(ink0.sum()), int(ink.sum())))
t, v, st = run(['I'])
check((t.peek('dx'), t.peek('dy')) != st['pos'] and t.peek('dphase') == 0, 'PHDO then I: the party steps through the wall: %r -> %r' % (st['pos'], (t.peek('dx'), t.peek('dy'))))
t, v, st = run(['J', 'L', 'I'])
check((t.peek('dx'), t.peek('dy')) == st['pos'], 'a turn ends the spell: the wall stops the party again')
t, v, st = run(['I'], nophase=1)
check((t.peek('dx'), t.peek('dy')) == st['pos'] and t.peek('dphase') == 0, 'a level that forbids Phase Door: nothing happens')
# SCSI (C64 EA4 $6E10): the C64's text, with the port's own position, facing and floor
import re
def scsi_text(tx):
    i = tx.find('casts a spell.'); j = tx.find('You face', i) if i >= 0 else -1; return re.sub(r'\s+', '', tx[j:]) if j >= 0 else ''
t, v, st = run(['C', '1'] + list('SCSI') + ['\r', ' '], cast=False)
dx, dy, f, mode = t.peek('dx'), t.peek('dy'), t.peek('dface'), t.peek('dmode')
pl = lambda k, w: w + ('' if k == 1 else 's')
want = 'You face %s, and are: %d %s %s, %d %s north %d %s east of the entry stairs.' % (('north', 'east', 'south', 'west')[f], mode, pl(mode, 'level'),
       'above' if t.cpu.m[0x6000 + 1608 + 3] else 'below', dy, pl(dy, 'square'), dx, pl(dx, 'square'))
got = scsi_text(v.transcript())
check(got.startswith(want.replace(' ', '')), 'SCSI underground:\n   want %r\n   got  %r' % (want, got))
check(t.cpu.m[t.L['HEROES'] + 0x65 + 0x37] == 50 - 2, 'SCSI costs 2 spell points')
# in the city (the Guild square): hero 1 gets magician level 1 and spell points first
def city_prep(t):
    b = t.L['HEROES'] + 0x65; t.cpu.m[b + 0x42] = 1; t.cpu.m[b + 0x36] = 0; t.cpu.m[b + 0x37] = 10; return 'C'
t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', city_prep, '1'] + list('SCSI') + ['\r', ' '])
got = scsi_text(v.transcript()); f = t.peek('face')
check(got.startswith(('You face %s, and are in Skara Brae.' % ('north', 'east', 'south', 'west')[f]).replace(' ', '')), 'SCSI in the city: %r' % got)
# APAR (C64 EA4 $6F97 / Z80 proc_teleport): offsets with I (+1) / J (-1), SPACE accepts, wrapped into 0..21; "Abort?" N = go; the floor must be in the list and open
def apar(offs, yn='N', poke=None):
    ks = ['C', '1'] + list('APAR') + ['\r']
    for o in offs: ks += (['I'] * o if o > 0 else ['J'] * -o) + [' ']
    return run(ks + [yn, ' '], cast=False, poke=poke)
t, v, st = apar([3, -2, 0]); x0, y0 = st['pos']
check((t.peek('dx'), t.peek('dy')) == ((x0 - 2) % 22, (y0 + 3) % 22) and t.peek('dmode') == 0 and not loaded(v, 3), 'APAR north +3, east -2, same floor: (%d, %d) -> (%d, %d)' % (x0, y0, t.peek('dx'), t.peek('dy')))
check('Teleport' in v.transcript() and 'Down' in v.transcript() and 'Abort?' in v.transcript(), 'APAR shows the chooser (Down: the Cellars go down)')
check(t.cpu.m[t.L['HEROES'] + 0x65 + 0x37] == 50 - 15, 'APAR costs 15 spell points')
t, v, st = apar([-21, 21, 0]); x0, y0 = st['pos']
check((t.peek('dx'), t.peek('dy')) == ((x0 + 21) % 22, (y0 - 21) % 22), 'APAR at the limits wraps: (%d, %d)' % (t.peek('dx'), t.peek('dy')))
t, v, st = apar([-22, 22, 0]); x0, y0 = st['pos']
check((t.peek('dx'), t.peek('dy')) == ((x0 + 21) % 22, (y0 - 21) % 22), 'APAR offsets stop at -21 / +21')
t, v, st = apar([1, 1, 1])
check(loaded(v, 3) and t.peek('dmode') == 1 and (t.peek('dx'), t.peek('dy')) == ((st['pos'][0] + 1) % 22, (st['pos'][1] + 1) % 22), 'APAR down 1: the next floor (DUN03) is loaded, the new square kept: mode %d' % t.peek('dmode'))
t, v, st = apar([1, 1, 1], yn='Y')
check(not loaded(v, 3) and (t.peek('dx'), t.peek('dy')) == st['pos'], 'APAR: Y aborts, nothing changes')
t, v, st = apar([0, 0, 8])
check(nloads(v) == 1 and t.peek('dmode') == 0 and t.peek('dunder') == 1, 'APAR down 8: past the 8-floor list - refused (the original read past it)')
t, v, st = apar([0, 0, 4])
check(t.peek('dmode') == 0 and nloads(v) == 1, 'APAR to a floor the list does not have ($FF): refused')
def closed(t): t.cpu.m[0x6000 + 1608 + 28 + 1] = 0xFF                 # P_TOK[1]: floor 1 closed to teleporting
t, v, st = apar([0, 0, 1], poke=closed)
check(t.peek('dmode') == 0 and nloads(v) == 1, 'APAR to a floor closed to teleporting: refused')
t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', city_prep, '1'] + list('APAR') + ['\r', ' '])
check('Teleport' not in v.transcript() and t.peek('dunder') == 0, 'APAR in the city: nothing ("...")')
print('phase door / SCSI / APAR test: %d checks, %d failures' % (n, bad)); sys.exit(1 if bad else 0)
