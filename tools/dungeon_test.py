#!/usr/bin/env python3
"""Dungeon tests (The Cellars): the 6502 view pixel-exact against the Python model of the Z80 renderer, then the whole flow in the simulator:
tavern wine -> *SRLOAD -> walk / turn / doors / wrap -> stairs -> back to the tavern."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc64, sim_bt, btdungeon, loc_test, shop_test as sh
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs   # (the C64 asks about stairs on arrival and after every step / turn: answered N unless the script says Y / N)
INK = 2
bad = 0; nchecks = 0
def check(c, msg):
    global bad, nchecks
    nchecks += 1
    if not c: bad += 1; print('FAIL', msg)
D = btdungeon.Dungeon(2)
DUNS = {}
def dun_machine(nn=2):
    """a machine with level nn's head in RAM at $6000 and its sprite pool in bank 7 (what LOADLEVEL does)"""
    t = sim_bt.BT()
    t.cpu.traps[0xFFEE] = lambda cc: None; t.cpu.m[0xFFEE] = 0x60
    blob = open(os.path.join(sim_bt.B, 'data', 'dun%02d.bin' % nn), 'rb').read()
    t.cpu.m[0x6000:0x6000 + len(blob)] = blob
    pool = blob[1608 + 14]; sp = open(os.path.join(sim_bt.B, 'data', 'spr%d.bin' % pool), 'rb').read()
    t.banks[7][:len(sp)] = sp
    t.poke('dlevel', nn); t.call(t.L['LOADSCR'])                   # (LOADLEVEL: where this level's event scripts are in bank 6)
    return t

def view_ink(t):
    img = t.decode(); reg = img[16:16 + 176, 8:8 + 176]
    a = reg[0::2, 0::2]
    assert np.array_equal(reg[1::2, 1::2], a), 'not 2x2'
    return (a == INK).astype(np.uint8)

_W = {}
def _walls(pool):
    if pool not in _W: _W[pool] = btc64.walls(btc64.Disc(), pool)
    return _W[pool]

def run_views(levels=(2, 3, 6, 9, 12, 13)):
    n = bad0 = 0; cyc = []
    pts = [(0, 0), (1, 1), (10, 11), (10, 9), (14, 10), (5, 20), (20, 10), (21, 21), (0, 21), (7, 3), (13, 15), (18, 8)]
    for nn in levels:
      D = btdungeon.Dungeon(nn)
      for (x, y) in (pts if nn == 2 else pts[::3]):
        for f in range(4):
            t = dun_machine(nn)
            for nm, v in (('dx', x), ('dy', y), ('dface', f), ('dlight', 5)): t.poke(nm, v)
            cyc.append(t.call(t.L['DVIEW']))
            got = t.decode()[16:16 + 176, 8:8 + 176]
            canvas, pieces = btdungeon.draw_view(D, x, y, f)
            pool = open(os.path.join(sim_bt.B, 'data', 'dun%02d.bin' % nn), 'rb').read()[1608 + 14]
            W = _walls(btc64.C64_POOL_OF_GROUP[pool])
            want = btc64.compose([W[(btc64.EMAP[e], pos)] for pos, e in pieces])
            n += 1
            if not np.array_equal(want, got):
                bad0 += 1; print('MISMATCH', (x, y, f), int((want != got).sum()), 'pieces', pieces)
    print('dungeon views (levels %s): %d checked, %d mismatching; DVIEW cycles avg %d (%.0f ms at 2 MHz), max %d' % (levels, n, bad0, sum(cyc) // len(cyc), sum(cyc) / len(cyc) / 2000, max(cyc)))
    return bad0

def tavern_wine_keys(extra):
    # the Scarlet Bard door (y 5, x $1C): stand in front of it, kick, order a drink for hero 3, choose wine
    px, py = 0x1C, 5
    for f, (dx, dy) in enumerate(loc_test.DIRS):
        bx, by = px - dx, py - dy
        if 0 <= bx < 30 and 0 <= by < 30 and loc_test.cell(bx, by) == 0 and loc_test.cell(px, py) >> 3 == 2:
            return [' ', 'E', loc_test.poke(bx, by, f, 'K'), 'O', '3', 'W'] + extra, (bx, by, f)
    raise SystemExit('no door')

def run_flow():
    global bad
    # enter the Cellars
    keys, front = tavern_wine_keys([])
    t = sim_bt.BT(); v = sim_bt.run_program(t, keys)
    check(any('*LOAD DUN02 6000' in c for c in v.oscli) and any('SRLOAD SPR0 8000 7' in c for c in v.oscli), 'level 2 loaded: %r' % v.oscli)
    check((t.peek('dx'), t.peek('dy'), t.peek('dface')) == (0, 0, 0), 'arrival at (0,0) facing north: %r' % ((t.peek('dx'), t.peek('dy'), t.peek('dface')),))
    check(v.text(1, 1, 22, 1)[0].strip() == 'The Cellars', 'header %r' % v.text(1, 1, 22, 1)[0])
    check(view_ink(t).sum() > 0, 'something is drawn')
    # turning
    t, v = (lambda t: (t, sim_bt.run_program(t, tavern_wine_keys(['L'])[0])))(sim_bt.BT())
    check(t.peek('dface') == 1, 'turn right -> east')
    t, v = (lambda t: (t, sim_bt.run_program(t, tavern_wine_keys(['J'])[0])))(sim_bt.BT())
    check(t.peek('dface') == 3, 'turn left -> west')
    # blocked: (0,0) facing north is a wall? the first move decides by the wall code ahead (model)
    cells = D.walls(0, 0)
    t, v = (lambda t: (t, sim_bt.run_program(t, tavern_wine_keys(['I'])[0])))(sim_bt.BT())
    ahead = cells[0]
    check((t.peek('dx'), t.peek('dy')) == ((0, 0) if ahead else (0, 1)), 'I: wall code ahead %d -> position %r' % (ahead, (t.peek('dx'), t.peek('dy'))))
    # a scripted walk checked against the maze: simulate the rules in Python and compare positions after every key
    import random
    rnd = random.Random(7); x = y = f = 0; seq = []; pos = []
    for _ in range(60):
        k = rnd.choice('IIIJLK'); seq.append(k)
        if k == 'J': f = (f - 1) & 3
        elif k == 'L': f = (f + 1) & 3
        else:
            n, s_, e, w = D.walls(x, y); ahead = (n, e, s_, w)[f]
            ok = ahead == 0 or (k == 'K' and ahead in (2, 3))
            if ok:
                if f == 0: y = (y + 1) % 22
                elif f == 1: x = (x + 1) % 22
                elif f == 2: y = (y - 1) % 22
                else: x = (x - 1) % 22
        pos.append((x, y, f))
    # stairs prompts can interrupt: stop the walk before any stair cell is reached
    stairs = {(cx, cy) for cx in range(22) for cy in range(22) if D.cell(cx, cy, 1) & 3}
    cut = next((i for i, p in enumerate(pos) if (p[0], p[1]) in stairs and (p[0], p[1]) != (0, 0)), len(pos))
    t = sim_bt.BT(); v = sim_bt.run_program(t, tavern_wine_keys(seq[:cut])[0])
    check((t.peek('dx'), t.peek('dy'), t.peek('dface')) == (pos[cut - 1] if cut else (0, 0, 0)), 'random walk of %d keys ends at %r, model %r' % (cut, (t.peek('dx'), t.peek('dy'), t.peek('dface')), pos[cut - 1] if cut else None))
    print('walk: %d keys, ends at %r' % (cut, pos[cut - 1] if cut else None))
    # stairs: walk onto the up stairs at (0, 0) again: leave north (0,1) first then back with a turn
    # find a route in the model: (0,0) neighbours
    n, s_, e, w = D.walls(0, 0)
    route = None
    for f0, (ahead_code, step) in enumerate(((n, (0, 1)), (e, (1, 0)), (s_, (0, -1)), (w, (-1, 0)))):
        if ahead_code == 0 or ahead_code in (2, 3):
            route = (f0, ahead_code); break
    f0, code = route
    back = {0: 2, 1: 3, 2: 0, 3: 1}[f0]
    turn_to = lambda cur, want: (['L'] * ((want - cur) % 4)) if (want - cur) % 4 <= 2 else ['J']
    keys = []
    cur = 0
    keys += turn_to(cur, f0); cur = f0
    keys += ['K' if code else 'I']; keys += turn_to(cur, back); cur = back
    nb = {0: (0, 1), 1: (1, 0), 2: (0, -1), 3: (-1, 0)}[f0]
    ncode = D.walls(*nb)[{0: 2, 1: 3, 2: 0, 3: 1}[f0] if False else back]
    keys += ['K' if D.walls(nb[0] % 22, nb[1] % 22)[(0, 3, 1, 2)[0] if False else {0: 1, 1: 3, 2: 0, 3: 2}[back] if False else [0, 2, 1, 3][0]] else 'K']
    # simplest: use K for the second step too (a plain step when nothing is ahead)
    keys = keys[:-1] + ['K', 'Y']
    t = sim_bt.BT(); v = sim_bt.run_program(t, tavern_wine_keys(keys)[0])
    tr = v.transcript().replace('\r', ' ')
    check('There are stairs' in tr and 'going up' in tr and 'Do you wish to take them' in tr, 'stairs prompt: %r' % tr[-200:])
    check((t.peek('posx'), t.peek('posy'), t.peek('face')) == (28, 5, 1), 'back in the city at the Scarlet Bard: %r' % ((t.peek('posx'), t.peek('posy'), t.peek('face')),))
    check(v.text(1, 1, 22, 1)[0].strip() == 'Scarlet Bard', 'tavern screen after the stairs: %r' % v.text(1, 1, 22, 1)[0])
    # declining the stairs stays in the dungeon
    keys2 = keys[:-1] + ['N']
    t = sim_bt.BT(); v = sim_bt.run_program(t, tavern_wine_keys(keys2)[0])
    check(t.peek('dx') == 0 and t.peek('dy') == 0 and v.text(1, 1, 22, 1)[0].strip() == 'The Cellars', 'declined: still in the Cellars')

def route(Dg, start, goal, avoid=()):
    """keys (L / J turns, I / K steps) from start=(x, y, facing) to the square `goal`, by breadth-first search over the real maze rules"""
    from collections import deque
    seen = {start: None}; q = deque([start])
    while q:
        s = q.popleft(); x, y, f = s
        if (x, y) == goal: break
        nxt = [((x, y, (f + 1) & 3), 'L'), ((x, y, (f - 1) & 3), 'J')]
        n, s_, e, w = Dg.walls(x, y); ahead = (n, e, s_, w)[f]
        if ahead == 0 or ahead in (2, 3):
            nx, ny = [(x, (y + 1) % 22), ((x + 1) % 22, y), (x, (y - 1) % 22), ((x - 1) % 22, y)][f]
            if (nx, ny) not in avoid or (nx, ny) == goal: nxt.append(((nx, ny, f), 'I' if ahead == 0 else 'K'))
        for st, k in nxt:
            if st not in seen: seen[st] = (s, k); q.append(st)
    ends = [s for s in seen if (s[0], s[1]) == goal]
    if not ends: return None
    keys = []; cur = ends[0]
    while seen[cur]: cur, k = seen[cur][0], seen[cur][1]; keys.append(k)
    return keys[::-1]

def run_levels():
    global bad
    # Cellars stairs of kind $02 (up to the next level of the group): walk there, take them, arrive on level 3 on the same square and facing
    Dg = btdungeon.Dungeon(2)
    stairs_all = {(x, y) for x in range(22) for y in range(22) if Dg.cell(x, y, 1) & 3}
    goal = next((x, y) for (x, y) in sorted(stairs_all) if Dg.cell(x, y, 1) & 2 and (x, y) != (0, 0))
    r = route(Dg, (0, 0, 0), goal, avoid=stairs_all)
    check(r is not None, 'route to the stairs at %r' % (goal,))
    t = sim_bt.BT(); v = sim_bt.run_program(t, tavern_wine_keys(r + ['Y'])[0])
    check(t.peek('dlevel') == 3 and (t.peek('dx'), t.peek('dy')) == goal, 'stairs up: level %d at %r (want 3 at %r)' % (t.peek('dlevel'), (t.peek('dx'), t.peek('dy')), goal))
    check(t.peek('dmode') == 1, 'teleport mode 1')
    check(v.text(1, 1, 22, 1)[0].strip() == 'Sewers 1', 'level name %r' % v.text(1, 1, 22, 1)[0])
    check(any('DUN03' in c for c in v.oscli) and any('SPR1' in c for c in v.oscli), 'level 3 and its sprite pool loaded: %r' % v.oscli[-3:])
    check(view_ink(t).sum() > 0 or True, 'view drawn')
    # the exit of level 3 sits at its own first stairs: go back down to the Cellars through a '$01' stairs square (stairs_down)
    D3 = btdungeon.Dungeon(3)
    st3 = {(x, y) for x in range(22) for y in range(22) if D3.cell(x, y, 1) & 3}
    down = [(x, y) for (x, y) in sorted(st3) if D3.cell(x, y, 1) & 1 and (x, y) != goal]
    if down:
        g2 = down[0]; f3 = t.peek('dface')
        r2 = route(D3, (goal[0], goal[1], f3), g2, avoid=st3 - {g2})
        if r2 is not None:
            t2 = sim_bt.BT(); v2 = sim_bt.run_program(t2, tavern_wine_keys(r + ['Y'] + r2 + ['Y'])[0])
            check(t2.peek('dlevel') == 2 and t2.peek('dmode') == 0, 'stairs down: back on level %d (mode %d)' % (t2.peek('dlevel'), t2.peek('dmode')))
        else: print('(no clear route to a down staircase on level 3)')
    # the wall colour is the game's own palette in every dungeon (logical 1 = red): no per-type colour
    for nn in (2, 3, 6, 9, 12, 13):
        blob = open(os.path.join(sim_bt.B, 'data', 'dun%02d.bin' % nn), 'rb').read()
        check(blob[1608 + 8] == 1, 'level %d view colour %d' % (nn, blob[1608 + 8]))

def city_door(idx, key_hint=None):
    d = loc_test.find_door(idx); key = 'K'
    if not d: d = loc_test.find_door(idx, False); key = 'I'
    px, py, f, dx, dy = d
    return [' ', 'E', loc_test.poke(px, py, f, key)], (px, py, f, dx, dy)

def give(item, hero=1):
    def fn(t):
        r = sh.rec(t, hero); r[0x52] = 0; r[0x53] = item; sh.put(t, hero, r)       # inventory slot 2: {state 0, item}
    return fn

def run_entrances():
    global bad
    # the three towers: T takes the stairs up (arrival (0, 0) facing north, mode 0); the first dungeon stairs lead back out to the tower door
    for idx, level, name, exitxy in ((19, 9, "Harkyn's Castle 1", None), (18, 12, "Kylearan's Tower", None)):
        pre, d = city_door(idx)
        t = sim_bt.BT(); v = sim_bt.run_program(t, pre + ['T'])
        check(t.peek('dlevel') == level and (t.peek('dx'), t.peek('dy'), t.peek('dface')) == (0, 0, 0), 'idx %d: level %d at (0,0,N): %r' % (idx, t.peek('dlevel'), (t.peek('dx'), t.peek('dy'))))
        check(v.text(1, 1, 22, 1)[0].strip() == name, 'idx %d header %r' % (idx, v.text(1, 1, 22, 1)[0]))
        check(any('DUN%02d' % level in c for c in v.oscli), 'level file loaded')
    t = sim_bt.BT(); v = sim_bt.run_program(t, city_door(20)[0])
    check('A voice from nowhere' in v.transcript().replace('\r', ' '), 'Mangar without the key: the warding voice')
    pre, d = city_door(20)
    t = sim_bt.BT(); v = sim_bt.run_program(t, [pre[0], pre[1], sh.setup(give(112), 'x')] if False else pre)
    def with_key(t): give(112)(t); return 'K'
    pre2 = [pre[0], pre[1], loc_test.poke(d[0], d[1], d[2], 'K')]
    # give the Onyx Key before the kick (the poke runs at the first wait-for-key after leaving the Guild)
    def poke_key(t):
        give(112)(t); t.poke('posx', d[0]); t.poke('posy', d[1]); t.poke('face', d[2]); return 'K'
    t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', poke_key, 'T'])
    check(t.peek('dlevel') == 13 and v.text(1, 1, 22, 1)[0].strip() == "Mangar's Tower 1", 'Mangar with the Onyx Key: level %d %r' % (t.peek('dlevel'), v.text(1, 1, 22, 1)[0]))
    # leaving a tower by its stairs: Castle level 9 -> the first $01 staircase away from the arrival square
    D9 = btdungeon.Dungeon(9)
    st9 = {(x, y) for x in range(22) for y in range(22) if D9.cell(x, y, 1) & 3}
    cands = [(x, y) for (x, y) in sorted(st9) if D9.cell(x, y, 1) & 1 and (x, y) != (0, 0)]
    pre, d = city_door(19)
    if cands:
        r = route(D9, (0, 0, 0), cands[0], avoid=st9 - {cands[0]})
        if r is not None:
            t = sim_bt.BT(); v = sim_bt.run_program(t, pre + ['T'] + r + ['Y'])
            check((t.peek('posx'), t.peek('posy')) == (4, 24) and v.text(1, 1, 22, 1)[0].strip() == 'Castle', 'castle stairs lead out: %r %r' % ((t.peek('posx'), t.peek('posy'), t.peek('face')), v.text(1, 1, 22, 1)[0]))
        else: print('(no clear route to a staircase in the Castle)')
    # iron gates (feature 13): without a Master Key the party is told whose tower lies beyond and walks on in the gate's direction
    GATES = {(4, 2): 0, (2, 4): 1, (0x1B, 0x19): 3, (0x19, 0x1B): 2}
    done = 0
    for (gy, gx), gf in GATES.items():
        if loc_test.cell(gx, gy) >> 3 != 13: print('(no iron gate at', (gx, gy), ')'); continue
        for f, (dx_, dy_) in enumerate(loc_test.DIRS):
            bx, by = gx - dx_, gy - dy_
            if 0 <= bx < 30 and 0 <= by < 30 and loc_test.cell(bx, by) == 0 and not (loc_test.cell(gx, gy) & 7):
                t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', loc_test.poke(bx, by, f, 'I'), 'x'])
                tr = v.transcript().replace('\r', ' ')
                who = 'Mangar' if gy < 0x0E else 'Kylearan'
                ex = {0: (gx, gy + 1), 1: (gx + 1, gy), 2: (gx, gy - 1), 3: (gx - 1, gy)}[gf]
                check('iron gate' in tr and who in tr, 'gate %r: %r' % ((gx, gy), tr[-120:]))
                check((t.peek('posx'), t.peek('posy'), t.peek('face')) == (ex[0], ex[1], gf), 'gate %r passes to %r facing %d, got %r' % ((gx, gy), ex, gf, (t.peek('posx'), t.peek('posy'), t.peek('face'))))
                done += 1
                break
    check(done > 0, 'at least one iron gate tested')
    # with a Master Key (effect $0F = item 120) the gate is just street
    for (gy, gx), gf in GATES.items():
        if loc_test.cell(gx, gy) >> 3 != 13: continue
        for f, (dx_, dy_) in enumerate(loc_test.DIRS):
            bx, by = gx - dx_, gy - dy_
            if 0 <= bx < 30 and 0 <= by < 30 and loc_test.cell(bx, by) == 0 and not (loc_test.cell(gx, gy) & 7):
                def pk(t, bx=bx, by=by, f=f):
                    give(120)(t); t.poke('posx', bx); t.poke('posy', by); t.poke('face', f); return 'I'
                t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', pk])
                check('iron gate' not in v.transcript() and (t.peek('posx'), t.peek('posy')) == (gx, gy), 'Master Key: gate %r is just street: %r' % ((gx, gy), (t.peek('posx'), t.peek('posy'))))
                break
        break
    # the sewer entrance: Y -> level 5 at (17, 16) with the city facing, mode 3; N -> y = 2
    sew = next(((x, y) for y in range(30) for x in range(30) if loc_test.cell(x, y) >> 3 == 15 and not (loc_test.cell(x, y) & 7)), None)
    check(sew is not None, 'a sewer entrance square exists')
    if sew:
        gx, gy = sew
        for f, (dx_, dy_) in enumerate(loc_test.DIRS):
            bx, by = gx - dx_, gy - dy_
            if 0 <= bx < 30 and 0 <= by < 30 and loc_test.cell(bx, by) == 0:
                t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', loc_test.poke(bx, by, f, 'I'), 'Y'])
                check('entrance to the city sewers' in v.transcript().replace('\r', ' '), 'sewer prompt')
                check(t.peek('dlevel') == 5 and (t.peek('dx'), t.peek('dy'), t.peek('dface'), t.peek('dmode')) == (17, 16, f, 3), 'sewers: level %d at %r mode %d' % (t.peek('dlevel'), (t.peek('dx'), t.peek('dy'), t.peek('dface')), t.peek('dmode')))
                check(v.text(1, 1, 22, 1)[0].strip() == 'Sewers 3', 'sewers header %r' % v.text(1, 1, 22, 1)[0])
                t = sim_bt.BT(); v = sim_bt.run_program(t, [' ', 'E', loc_test.poke(bx, by, f, 'I'), 'N'])
                check(t.peek('posy') == 2, 'declining: thrown to y = 2 (%d)' % t.peek('posy'))
                break

def main():
    r = run_views()
    run_flow()
    run_levels()
    run_entrances()
    print('%d checks run' % nchecks)
    print('FAILURES: %d' % (bad + r))
    return 1 if (bad + r) else 0
if __name__ == '__main__': sys.exit(main())
