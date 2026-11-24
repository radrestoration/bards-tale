#!/usr/bin/env python3
"""Party tests in the headless simulator: roster rows vs an independent model, pack/unpack of the real hero records, Guild remove (party compaction),
create (every race with an eligible class: stat ranges, hit points, gold, class extras, name rules), abort paths, duplicate/full roster messages and the exit rule."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, bttext
M = btmap.load(); CITY = bttext.pool(M, 'city'); MAIN = bttext.pool(M, 'main'); MON = bttext.pool(M, 'monsters')
STAT = bytes(M[btmap.slot_ptr(M, 0x66):btmap.slot_ptr(M, 0x66) + 0x62])
RACEBASE = list(M[btmap.slot_ptr(M, 4):btmap.slot_ptr(M, 4) + 35])
ELIG, _ = btmap.expand(M, btmap.slot_ptr(M, 0x6F), 70)
HEROES = 0x5C83
def initial(i): return bytes(M[HEROES + (i + 1) * 0x65:HEROES + (i + 2) * 0x65])
CS = 0x65
bad = 0
def check(c, msg):
    global bad
    if not c: bad += 1; print('FAIL', msg)

def row_model(r):
    """one roster line (print_stats_table): name, AC pair, status or max hits, current hits, spell points, class pair"""
    if r[0] == 0: return ''
    name = ''.join(chr(b) if b < 0x80 else ' ' for b in r[:15])
    ac = min(r[0x3F], 0x14); acs = STAT[2 * ac:2 * ac + 2].decode()
    cond = r[0x32] << 8 | r[0x33]; status = r[0x3E]
    if cond == 0 and status == 0: status = 3
    if status: mid = STAT[0x42 + 4 * status:0x42 + 4 * status + 4].decode()
    else: mid = '%4d' % (r[0x30] << 8 | r[0x31])
    cl = min(r[0x38], 10); cls = STAT[0x2A + 2 * cl:0x2A + 2 * cl + 2].decode()
    return ('%s %s %s %4d %3d %s' % (name, acs, mid, cond, r[0x36] << 8 | r[0x37], cls)).rstrip()
def unpack_model(r):
    w0 = r[0x10] << 8 | r[0x11]; w1 = r[0x12] << 8 | r[0x13]
    return [w0 >> 11, (w0 >> 6) & 31, w0 & 31, w1 >> 11, (w1 >> 6) & 31, w1 & 31]

def hero(t, b): a = t.L['HEROES'] + b * CS; return bytes(t.cpu.m[a:a + CS])
def roster(v): return [v.text(0, 25 + b, 37, 25 + b)[0] for b in range(7)]
def typed(s): return list(s) + ['\r']
def to_guild(extra, t=None):
    t = t or sim_bt.BT(); v = sim_bt.run_program(t, [' '] + extra); return t, v

def main():
    # 1. start: the default party on the roster, rows match the model
    t, v = to_guild([])
    for b in range(7):
        want = row_model(initial(b)); got = roster(v)[b]
        check(got == want, 'start roster row %d %r vs %r' % (b, got, want))
    print('roster at start:'); [print('  ', r) for r in roster(v)]
    # 2. unpack/pack on the six real records: unpack matches the model, pack restores the packed bytes exactly
    for b in range(1, 7):
        t = sim_bt.BT(); a = t.L['HEROES'] + b * CS; rec = bytes(t.cpu.m[a:a + CS])
        t.cpu.m[t.L['pH']] = a & 255; t.cpu.m[t.L['pH'] + 1] = a >> 8
        t.call(t.L['UNPACKATTR']); got = list(t.cpu.m[t.L['ATTR']:t.L['ATTR'] + 6])
        check(got == unpack_model(rec), 'unpack hero %d %r vs %r' % (b, got, unpack_model(rec)))
        for k in range(4): t.cpu.m[a + 0x10 + k] = 0
        t.call(t.L['PACKATTR']); check(bytes(t.cpu.m[a + 0x10:a + 0x14]) == rec[0x10:0x14], 'pack hero %d' % b)
    # 3. remove MERLIN (slot 5): later heroes move up, last slot empty
    t, v = to_guild(['R'] + typed('MERLIN'))
    want = [initial(i) for i in (1, 2, 3, 4, 5, 6, 7)]
    names = [hero(t, b)[:15].decode('latin1').rstrip() for b in range(1, 7)]
    check(names == ['BRIAN THE FIST', 'EL CID', 'SAMSON', 'MARKUS', 'OMAR', ''] or names[:5] == ['BRIAN THE FIST', 'EL CID', 'SAMSON', 'MARKUS', 'OMAR'], 'remove names %r' % names)
    check(hero(t, 6)[0] == 0 and hero(t, 6)[0x0F] == 0xFF and not any(hero(t, 6)[0x10:0x64]), 'slot 6 emptied')
    for b in range(7): check(roster(v)[b] == row_model(hero(t, b)), 'roster after remove row %d %r' % (b, roster(v)[b]))
    check(v.text(1, 1, 22, 1)[0].strip() == 'The Guild', 'back on the Guild screen')
    # 3b. unknown name
    t, v = to_guild(['R'] + typed('NOBODY'))
    check(v.text(24, 3, 38, 23)[0] == "There's no", 'no such hero message %r' % v.text(24, 3, 38, 23)[:3])
    # 4. full roster: create is refused
    t, v = to_guild(['C'])
    check(v.text(24, 3, 38, 23)[:3] == ['', "The roster's", 'full.'] or "full." in ' '.join(v.text(24, 3, 38, 23)), 'roster full %r' % v.text(24, 3, 38, 23)[:4])
    t, v = to_guild(['C', 'x'])
    check(roster(v)[6] == row_model(initial(6)) and sum(1 for r in roster(v) if r) == 6, 'still the same six after the refusal')
    # 5. create, every race with one eligible class (extra runs for the classes with special fields)
    cases = []
    for r in range(7):
        cls = [c for c in range(10) if ELIG[10 * r + c]]
        cases.append((r, cls[r % len(cls)]))
        for c in (3, 4, 5, 6, 8):
            if c in cls and (r, c) not in cases and c != cls[r % len(cls)] and not any(cc == c for _, cc in cases): cases.append((r, c))
    for r, c in cases:
        nm = 'TEST%d%d' % (r, c)
        t, v = to_guild(['R'] + typed('OMAR') + ['C', str(r + 1), str(c)] + typed(nm.lower()))      # lower case is upper-cased
        rec = hero(t, 6)
        ok = rec[:15] == (nm.ljust(15)).encode() and rec[15] == 0xFF
        check(ok, 'case %s name %r' % ((r, c), rec[:16]))
        check(rec[0x39] == r and rec[0x38] == c, 'case %s race/class %d/%d' % ((r, c), rec[0x39], rec[0x38]))
        check(rec[0x20:0x24] == bytes([0, 1, 0, 1]), 'case %s levels %r' % ((r, c), rec[0x20:0x24].hex()))
        st = unpack_model(rec)
        for e in range(5):
            lo = RACEBASE[5 * r + e]; hi = min(lo + 7, 18)
            check(lo <= st[e] <= hi, 'case %s stat %d = %d not in %d..%d' % ((r, c), e, st[e], lo, hi))
        hp = rec[0x31]; check(4 <= hp <= 19 and rec[0x33] == hp and rec[0x30] == 0 and rec[0x32] == 0, 'case %s hp %d' % ((r, c), hp))
        check(st[5] == hp, 'case %s spare field %d != hp %d' % ((r, c), st[5], hp))
        g = rec[0x24:0x30]; gv = int(''.join(str(d) for d in g)) if all(d < 10 for d in g) else -1
        check(70 <= gv <= 197, 'case %s gold %r' % ((r, c), list(g)))
        extra = {0x41: 1 if c == 3 else 0, 0x42: 1 if c == 4 else 0, 0x44: 20 if c == 5 else 0, 0x45: 20 if c == 5 else 0, 0x46: 20 if c == 5 else 0, 0x49: 1 if c == 6 else 0, 0x48: 5 if c == 8 else 0}
        for off, val in extra.items(): check(rec[off] == val, 'case %s field %#x = %d want %d' % ((r, c), off, rec[off], val))
        if c in (3, 4): check(8 <= rec[0x37] <= 23 and rec[0x35] == rec[0x37], 'case %s spell points %d' % ((r, c), rec[0x37]))
        else: check(rec[0x35] == 0 and rec[0x37] == 0, 'case %s no spell points' % ((r, c),))
        check(not any(rec[0x14:0x20]) and rec[0x3E] == 0, 'case %s exp/status clear' % ((r, c),))
        check(roster(v)[6] == row_model(rec), 'case %s roster row %r vs %r' % ((r, c), roster(v)[6], row_model(rec)))
    print('create: %d race/class cases (%s)' % (len(cases), ' '.join('%d/%d' % x for x in cases)))
    # 5b. an ineligible class key is ignored (race 1 = Elf?): find a pair with ELIG == 0
    inel = next(((r, c) for r in range(7) for c in range(10) if not ELIG[10 * r + c]), None)
    if inel:
        r, c = inel; ok_c = next(cc for cc in range(10) if ELIG[10 * r + cc])
        t, v = to_guild(['R'] + typed('OMAR') + ['C', str(r + 1), str(c), str(ok_c)] + typed('ZED'))
        check(hero(t, 6)[0x38] == ok_c and hero(t, 6)[:3] == b'ZED', 'ineligible class %s ignored' % (inel,))
    # 6. aborts: ESC at the race menu, ESC at the class menu, ESC / empty name
    for keys, what in ((['C', '\x1b'], 'race menu'), (['C', '1', '\x1b'], 'class menu then race ESC'), (['C', '1', '0'] + ['\x1b'], 'name ESC'), (['C', '1', '0', '\r'], 'empty name')):
        t, v = to_guild(['R'] + typed('OMAR') + keys + (['\x1b'] if what.startswith('class') else []))
        check(hero(t, 6)[0] == 0, 'abort at %s leaves slot 6 empty' % what)
    # 7. duplicate name: message, press a key, then a new name works
    t, v = to_guild(['R'] + typed('OMAR') + ['C', '1', '0'] + typed('SAMSON'))
    check("already" in ' '.join(v.text(24, 3, 38, 23)), 'duplicate message %r' % v.text(24, 3, 38, 23)[:6])
    t, v = to_guild(['R'] + typed('OMAR') + ['C', '1', '0'] + typed('SAMSON') + ['x'] + typed('NEWGUY'))
    check(hero(t, 6)[:6] == b'NEWGUY', 'a new name after the duplicate message')
    # 8. exit rule: with nobody in the party E does not leave the Guild
    names = ['BRIAN THE FIST', 'EL CID', 'SAMSON', 'MARKUS', 'MERLIN', 'OMAR']
    keys = []
    for n in names: keys += ['R'] + typed(n)
    t, v = to_guild(keys + ['E'])
    check(all(hero(t, b)[0] == 0 for b in range(1, 7)), 'all removed')
    check((t.peek('posx'), t.peek('posy')) == (24, 15) and v.text(1, 1, 22, 1)[0].strip() == 'The Guild', 'cannot leave an empty-handed Guild')
    t, v = to_guild(['E'])
    check((t.peek('posx'), t.peek('posy')) == (25, 15), 'with a party E leaves')
    print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
