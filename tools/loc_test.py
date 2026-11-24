#!/usr/bin/env python3
"""Location-screen tests in the headless simulator: walk up to every kind of door, press K, check the name header, the message panel
(text wrapped with the original print_from_buffer rule, computed independently here) and the picture; then E and check where the party ends up."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, btpic, bttext, btview, btc64
DISC = btc64.Disc()
M = btmap.load(); CITY = bttext.pool(M, 'city'); MAIN = bttext.pool(M, 'main')
CITY[0x5B] += '\r(N)ew order\r(1-6) View member'             # (as make_data.py: the C64 Guild's two walking-key entries)
W = 15; ROWS = 21
INNS = [tuple(M[0xE8DE + 3 * i:0xE8DE + 3 * i + 3]) for i in range(7)]
CELLS = btview.CELLS
def cell(x, y): return CELLS[(29 - y) * 30 + x] if 0 <= x < 30 and 0 <= y < 30 else 0

def wrap(parts):
    """print_from_buffer: words end at ' ' or CR (included); a word that would pass the right edge starts a new line unless it begins '.' or ','"""
    lines = ['']; 
    for s in parts:
        word = ''
        for ch in s + '\0':
            if ch != '\0': word += ch
            if ch in ' \r' or (ch == '\0' and word):
                if word[0] not in '.,' and len(lines[-1]) + len(word) > W: lines.append('')
                for w in word:
                    if w == '\r': lines.append('')
                    else: lines[-1] += w
                word = ''
    return [l.rstrip() for l in lines][-ROWS:] if len(lines) > ROWS else [l.rstrip() for l in lines] + [''] * (ROWS - len(lines))

def name_for(default_id, x, y):
    for so, we, i in INNS:
        if so == y and we == x: return CITY[i]
    return CITY[default_id]
def header(v): return v.text(1, 1, 22, 1)[0].strip()

DIRS = [(0, 1), (1, 0), (0, -1), (-1, 0)]
def find_door(idx, walled=True):
    """a door cell (feature idx; wall type set when `walled`) with an open street cell in front of it -> (x, y, facing) of the party before kicking"""
    for y in range(30):
        for x in range(30):
            if cell(x, y) >> 3 == idx and bool(cell(x, y) & 7) == walled:
                for f, (dx, dy) in enumerate(DIRS):
                    px, py = x - dx, y - dy
                    if 0 <= px < 30 and 0 <= py < 30 and cell(px, py) == 0: return px, py, f, x, y
    return None

def poke(x, y, f, key='K'):
    def fn(t): t.poke('posx', x); t.poke('posy', y); t.poke('face', f); return key
    return fn

def check(cond, msg):
    global bad
    if not cond: bad += 1; print('FAIL', msg)
bad = 0

def main():
    t = sim_bt.BT()
    # 1. the party starts on the Guild square: the Guild screen; E leaves (turn round, step out) onto the street
    v = sim_bt.run_program(t, [' '])
    check(header(v) == 'The Guild', 'start header %r' % header(v))
    exp = wrap([CITY[m] for m in (0x14, 0x5B, 8, 0)]); got = v.text(24, 3, 38, 23)
    check(got == exp, 'start panel %r vs %r' % (got, exp))
    print('start:', header(v), '|', got[0])
    t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E'])
    check(header(v) == 'Skara Brae', 'after leaving the guild: header %r' % header(v))
    exp = wrap([MAIN[35], 'east.']); got = v.text(24, 3, 38, 23)       # (the compass word without the Z80's ", ": user 2026-11-21)
    check(got == exp, 'street panel %r vs %r' % (got, exp))
    check((t.peek('posx'), t.peek('posy'), t.peek('face')) == (25, 15, 1), 'guild exit position')
    print('after E:', header(v), '|', got[0], (t.peek('posx'), t.peek('posy'), t.peek('face')))
    pics = btpic.pictures(btpic.load_mem(os.path.join(os.path.dirname(__file__), '..', 'upstream', 'original', 'game_5B00-FFFF.mem')))
    mem = btpic.load_mem(os.path.join(os.path.dirname(__file__), '..', 'upstream', 'original', 'game_5B00-FFFF.mem'))
    from make_data_ref import LOC_EXPECT
    for idx, (obj, pic, msgs, anykey) in LOC_EXPECT.items():
        d = find_door(idx); key = 'K'
        if not d: d = find_door(idx, False); key = 'I'
        if not d: print('no square for idx', idx); continue
        px, py, f, dx_, dy_ = d
        t = sim_bt.BT()
        v = sim_bt.run_program(t, [' ', 'E', poke(px, py, f, key)])      # the poke returns 'K'; stop at the following OSRDCH (the location's key wait)
        want_name = name_for(obj + 0x34, dx_, dy_)
        check(header(v) == want_name, 'idx %d header %r want %r' % (idx, header(v), want_name))
        exp = wrap([CITY[m] for m in msgs])
        got = v.text(24, 3, 38, 23)
        check(got == exp, 'idx %d panel\n  got %r\n  exp %r' % (idx, got, exp))
        if pic is not None:
            pid = pic
            want = btc64.pixels(DISC.picture(btc64.SPEC_TO_C64[pid])).repeat(2, 0).repeat(4, 1)
            gotp = t.decode()[16:16 + 172, 16:16 + 160]
            check(np.array_equal(want, gotp), 'idx %d picture %#x differs' % (idx, pid))
        # leave with the exit key: turned round and one step out, street screen again
        t2 = sim_bt.BT(); v2 = sim_bt.run_program(t2, [' ', 'E', poke(px, py, f, key), 'E' if not anykey else 'X'])
        pos = (t2.peek('posx'), t2.peek('posy'), t2.peek('face'))
        exp_pos = (px, py, (f + 2) % 4)
        # leaving steps one square along the reversed facing, from the DOOR square: that is back onto (px, py)
        check(pos == exp_pos, 'idx %d exit position %r want %r' % (idx, pos, exp_pos))
        print('idx %2d  %-14s panel[0]=%r  exit -> %r' % (idx, want_name, got[0], pos))
    # the Temple of the Mad God: (S)peak asks for a name; only TARJAN (6 letters) admits the party to Catacombs 1 (level 6, arrival (0, 0) facing north)
    px, py, f, dx_, dy_ = find_door(14)
    def at(*more): return [' ', 'E', poke(px, py, f, 'K')] + list(more)
    for tag, typed, enter in (('wrong', 'GARTH', False), ('short', 'TARJA', False), ('long', 'TARJANX', False), ('lower', 'tarjan', True), ('right', 'TARJAN', True)):
        t = sim_bt.BT(); v = sim_bt.run_program(t, at('S', *typed, '\r'), maxsteps=900_000_000)
        loaded = [c for c in v.oscli if 'DUN06' in c.upper()]
        check(bool(loaded) == enter, 'mad god %s: level load %r' % (tag, v.oscli))
    t = sim_bt.BT(); v = sim_bt.run_program(t, at('S', '\x1b'))
    check(not [c for c in v.oscli if 'DUN' in c.upper()], 'mad god ESC loads a level')
    check(wrap([CITY[m] for m in (0x25, 8, 0x7B)]) == v.text(24, 3, 38, 23), 'mad god ESC returns to the temple screen')
    print('mad god: 5 name cases + ESC')
    print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
