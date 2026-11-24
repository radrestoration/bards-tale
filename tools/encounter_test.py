#!/usr/bin/env python3
"""Encounter generation and the announcement text in the headless simulator, against the tables and rules of generate_encounter / calc_monster_hp."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btmap, bttext, loc_test, shop_test as sh
M = btmap.load()
HPAC = sh.flat(0x44, 128); ENC = sh.flat(0x71, 128); RM = sh.flat(0x64, 8)
DPM = list(M[0x5C55:0x5C5D]); DPA = list(M[0x5C5D:0x5C65])
MAIN = bttext.pool(M, 'main')
def inflect(n):
    p = n.split('\\')
    return (n, n) if len(p) == 1 else (p[0] + p[1], p[0] + p[2])
NAMES = [inflect(bttext.decode(M, 0x9C20, 0xA5EC, i)) for i in range(127)]
for _i, _ref in [(7, 21), (8, 22)] + [(b + k, 21 + k) for b in (35, 52, 67, 80) for k in range(4)]:      # the empty caster-tier names of the Z80 pool: the C64's names (make_data.py)
    NAMES[_i - 1] = NAMES[_ref - 1]
bad = 0; nchecks = 0
def check(c, msg):
    global bad, nchecks
    nchecks += 1
    if not c: bad += 1; print('FAIL', msg)

def gen(t):
    t.call(t.L['GENENC'])
    m = t.cpu.m; g = t.L['GCNT']; mo = t.L['GMON']; hp = t.L['GHP']
    n = m[t.L['NGRP']]
    return n, list(m[g:g + 4]), list(m[mo:mo + 4]), [list(m[hp + 100 * b:hp + 100 * b + 100]) for b in range(4)]

def invariants():
    seen = {}
    for under in (0, 1):
        for part in range(8):
            t = sim_bt.BT(fov=True); t.poke('dunder', under); t.poke('c_copy', part)
            lo = max(DPA[part], 1); hi = DPA[part] + DPM[part]
            ids = set(); ngroups = set(); counts = {}
            for run in range(60):
                n, cnt, mon, hp = gen(t)
                ngroups.add(n + 1)
                check((n == 0) if not under else (0 <= n <= 3), 'groups %d underground=%d' % (n + 1, under))
                for b in range(4):
                    if b <= n:
                        mid = mon[b]; ids.add(mid)
                        check(lo <= mid <= hi, 'daypart %d monster id %d outside %d..%d' % (part, mid, lo, hi))
                        enc = ENC[mid]; q = enc & 7; qmax = min(99, RM[q] + 1) if q else 1
                        check(1 <= cnt[b] <= qmax, 'monster %d count %d (max %d)' % (mid, cnt[b], qmax))
                        base = HPAC[mid] >> 4; spread = RM[enc >> 4]
                        for k in range(cnt[b]): check(base <= hp[b][k] <= min(255, base + spread), 'monster %d hp %d outside %d..%d' % (mid, hp[b][k], base, base + spread))
                        check(all(x == 0 for x in hp[b][cnt[b]:]), 'unused hit point slots are clear')
                    else:
                        check(cnt[b] == 0 and mon[b] == 0 and not any(hp[b]), 'group %d empty' % b)
            seen[(under, part)] = (ids, ngroups)
            if not under: check(ngroups == {1}, 'surface: always one group')
    # over enough runs the whole band of the daypart is reachable
    t = sim_bt.BT(fov=True); t.poke('c_copy', 0); ids = set()
    for run in range(600): ids.add(gen(t)[2][0])
    check(ids == set(range(1, 16)), 'daypart 0 reaches monsters 1..15: %r' % sorted(ids))
    t = sim_bt.BT(fov=True); t.poke('dunder', 1); t.poke('c_copy', 3); gs = set()
    for run in range(200): gs.add(gen(t)[0] + 1)
    check(gs == {1, 2, 3, 4}, 'underground reaches 1..4 groups: %r' % sorted(gs))
    print('encounter invariants: all dayparts, surface and underground')

def announcement():
    cases = [([(3, 1)], 'Kobolds'), ([(1, 1)], 'Kobold'), ([(3, 1), (1, 2)], 'Kobolds'), ([(3, 1), (1, 2), (2, 4)], 'Dwarves'), ([(2, 7), (5, 3), (1, 18), (9, 26)], 'Assassins')]
    for groups, _ in cases:
        t = sim_bt.BT(fov=True); v = t.attach_vdu()
        t.cpu.m[0xFFEE] = 0x60
        # window as the game sets it: the message panel
        for b in bytes([28, 24, 23, 39, 3]): v.put(b)
        t.poke('pwid', 15); t.poke('pwid1', 16)
        for b, (cnt, mid) in enumerate(groups): t.cpu.m[t.L['GCNT'] + b] = cnt; t.cpu.m[t.L['GMON'] + b] = mid
        t.call(t.L['PRINTENC'])
        parts = []
        for cnt, mid in groups: parts.append('%d %s' % (cnt, NAMES[mid - 1][0 if cnt == 1 else 1]))
        listing = ', '.join(parts[:-1]) + (' and ' if len(parts) > 1 else '') + parts[-1]
        want = loc_test.wrap([MAIN[0x23], MAIN[0x43], listing])
        got = v.text(24, 3, 38, 23)
        # compare the first len(want) rows
        check(got[:len(want)] == want[:len(want)], 'announcement %r\\n  got  %r\\n  want %r' % (groups, got[:8], want[:8]))
    print('announcement text checked')

def main():
    invariants(); announcement()
    print('%d checks run' % nchecks); print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
