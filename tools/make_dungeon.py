#!/usr/bin/env python3
"""Export the dungeon levels for the BBC build (build/data/):
  dunNN.bin  level head, loaded to RAM $6000 by `*LOAD DUNNN 6000`:  maze walls (484) | maze features (484) | piece records (16 x 5 x 8) | parameter block (64) | text table + level texts
  sprK.bin   wall-piece planes shared by a group of levels, loaded into sideways bank 7 by `*SRLOAD SPRK 8000 7`
  dunlist.inc  per-level tables for the assembler.
A piece record is the city sprite-record format DRAW_SPRITE draws: [cols, rows, view col, view row, ink ptr (2), opaque ptr (2)] (pointers into the bank-7 pool; ink = opaque
because dungeon pieces are OR-composited).  Mirrored pieces are stored already mirrored (2-bit pairs reversed per byte, strips in drawing order).
Parameter block: 0 exit x, 1 exit y, 2 exit facing, 3 stairs flag, 4-7 teleport list, 8 view colour (BBC physical), 9-13 level text ids (stairs / here / down / up / ask), 14 sprite pool, 15 level."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btlevel, btdungeon, bttext
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'data')
# special_dispatch_table: (event type, entries, offset in special_loc_list).  1 scripts, 2 anti-magic, 3 teleport, 4 spin, 5 message (smoke), 6 damage, 7 regeneration,
# 8 stuck, 9 location name, 10 guardian (C64 nm02 $B09C-$B175, Z80 ev_*; the C64's meaning of 2 / 6 / 7 / 8: $F3, LB1B4, $EE, $EF - see NOTES "COMPLETENESS AUDIT").
# Type 1 = the level's scripted events (tools/make_events.py).
EVENT_TYPES = [(1, 8, 0x20), (2, 16, 0x40), (3, 8, 0x60), (4, 8, 0x80), (5, 8, 0x90), (6, 16, 0xA0), (7, 8, 0xC0), (8, 8, 0xD0), (9, 8, 0xE0), (10, 8, 0xF0)]
PARAMS = 1608; EVENTS = 1672; EVSIZE = 5 * 64 + 1; TEXT = EVENTS + EVSIZE      # EVENTS: 5-byte records [type, y, x, p1, p2], $FF ends (source/dungeon.s DUN_TEXT must match)
# view colour: logical 1 stays the game's red (see view_colour)
def view_colour(nn): return 1      # the C64's own colours (brown -> red, blue, white): the real Castle window has screen byte $96 = brown / blue (checked 2026-11-16); the per-type colours were a guess

class Mem:                         # address -> byte view of the level image, for the text decoder
    def __init__(self, L): self.L = L
    def __getitem__(self, a): return self.L.mem[a - btlevel.BASE]

import btc64
EMAP = [0, 2, 1, 3, 4, 6, 5, 7, 8, 10, 9, 11, 12, 13, 14, 15]
_DISC = btc64.Disc(); _WALLS = {}
def pieces_of(D, pool=None):
    """pool None: the Spectrum art (used only to group levels); else the C64 art of that pool (its own dimensions, rows and flags; the element order differs from the Spectrum's)"""
    out = []
    if pool is not None and pool not in _WALLS: _WALLS[pool] = btc64.walls(_DISC, pool)
    for e in range(16):
        for p in range(5):
            dim, flag, row, ptr = D.element(p, e)
            cols, rows, data = D.sprite(ptr)
            if pool is not None:        # the C64 table orders the side pieces (left, right, left special, right special); the Spectrum's is (left, left special, right, right special)
                dim, flag, row, cols, rows, data = _WALLS[pool][(EMAP[e], p)]
            col = (dim >> 3) - 1 - 1
            strips = [data[c * rows:(c + 1) * rows] for c in range(cols)]
            if flag: strips = [bytes((btc64.mirror_byte(v) if pool is not None else D.xlat[v]) for v in st) for st in reversed(strips)]
            x0 = col - (cols - 1) if flag else col
            assert 0 <= x0 and x0 + cols <= 11 and row + rows <= 88, (e, p, x0, cols, row, rows)
            out.append((cols, rows, x0, row, b''.join(strips)))
    return out

def export_all():
    os.makedirs(OUT, exist_ok=True)
    levels = {nn: btdungeon.Dungeon(nn) for nn in range(2, 18)}
    # sprite groups: levels whose wall-piece sets are byte-identical share one pool file
    import hashlib
    groups = {}; gof = {}
    for nn, D in levels.items():
        h = hashlib.md5()
        for cols, rows, x0, row, data in pieces_of(D): h.update(data)
        gof[nn] = groups.setdefault(h.hexdigest(), len(groups))
    pools = [bytearray() for _ in groups]
    for nn, D in levels.items():                          # union of the pieces of each group
        for cols, rows, x0, row, data in pieces_of(D, btc64.C64_POOL_OF_GROUP[gof[nn]]):
            if pools[gof[nn]].find(data) < 0: pools[gof[nn]] += data
    for k, p in enumerate(pools):
        assert len(p) <= 0x4000
        open(os.path.join(OUT, 'spr%d.bin' % k), 'wb').write(p)
    info = []
    for nn, D in levels.items():
        L = D.L; s = L.syms; m = Mem(L)
        base = lambda a: a - btlevel.BASE
        w0 = s['MAZE_WALLS'] - btlevel.BASE + 22          # skip the pad row
        maze0 = bytes(L.mem[w0:w0 + 484]); maze1 = bytes(L.mem[w0 + 0x1E4:w0 + 0x1E4 + 484])
        recs = bytearray()
        for cols, rows, x0, row, data in pieces_of(D, btc64.C64_POOL_OF_GROUP[gof[nn]]):
            o = 0x8000 + pools[gof[nn]].find(data)
            recs += bytes([cols, rows, x0, row, o & 255, o >> 8, o & 255, o >> 8])
        lens = s['MESSAGES_TABLE']; bits = s['MESSAGES_TEXTS']
        n = 0
        while n < 100 and lens + 1 + n < lens + 0x40 + 40 and m[lens + 1 + n] != 0: n += 1
        texts = [bttext.decode(m, lens, bits, i) for i in range(n)]
        a = s['handle_stairs']; code = bytes(L.mem[base(a):base(a) + 80])
        ids = [code[i + 2] for i in range(len(code) - 2) if code[i] == 0xD7 and code[i + 1] == 0x0B][:5]
        assert len(ids) == 5, (nn, ids)
        sp = s['special_loc_list']
        prm = bytearray(64)
        prm[0:4] = bytes([L.rd(sp + 0x14), L.rd(sp + 0x13), L.rd(sp + 0x1F), L.rd(sp + 0x15)])      # exit x, y (the list stores y then x), facing, stairs flag
        prm[4:8] = bytes(L.rd(sp + i) for i in range(4))
        prm[8] = view_colour(nn)
        prm[9:14] = bytes([ids[0], ids[1], ids[2], ids[3], ids[4]])
        prm[14] = gof[nn]; prm[15] = nn
        prm[20:36] = bytes(L.rd(sp + i) for i in range(16))      # the whole teleport list (8 floors) and its APAR flags (8): P_LIST / P_TOK
        prm[16] = L.rd(sp + 0x11)                       # 1 = Phase Door does not work here (spell_reveal_secret reads CITY_MAP_DATA+$26A = this byte underground; C64 $FC11): levels 8 10 15 16 17
        tbl = bytearray(); body = bytearray()
        start = TEXT + 2 * len(texts)
        for t in texts:
            tbl += bytes([(start + len(body)) & 255, (start + len(body)) >> 8]); body += t.encode('ascii') + b'\0'
        ev = bytearray()
        for typ, cnt, off in EVENT_TYPES:               # special_dispatch_table order: the lower record wins when two events name one cell
            for i in range(cnt):
                y, x = L.rd(sp + off + 2 * i), L.rd(sp + off + 2 * i + 1)
                if y == 0xFF: continue
                if typ == 1: p1, p2 = i, 0                                                           # scripted event: index of its script (tools/make_events.py)
                elif typ == 3: p1, p2 = L.rd(sp + off + 16 + 2 * i), L.rd(sp + off + 17 + 2 * i)      # teleport: destination y, x (payload 15 bytes after the x byte)
                elif typ == 10: p1, p2 = L.rd(sp + off + 16 + 2 * i), L.rd(sp + off + 17 + 2 * i)   # guardian: monster id, combat flag
                elif typ == 9: p1, p2 = 0x22 + i, 0                                                 # location name: level text $22 + index
                else: p1 = p2 = 0
                ev += bytes([typ, y, x, p1, p2])
        print('events level', nn, len(ev) // 5) if len(ev) // 5 > 12 else None
        assert len(ev) + 1 <= EVSIZE, (nn, len(ev))
        ev += b'\xff' * (EVSIZE - len(ev))
        blob = maze0 + maze1 + bytes(recs) + bytes(prm) + bytes(ev) + bytes(tbl) + bytes(body)
        assert len(recs) == 640 and 968 + 640 == PARAMS and PARAMS + 64 == EVENTS
        assert 0x6000 + len(blob) <= 0x8000, (nn, len(blob))
        open(os.path.join(OUT, 'dun%02d.bin' % nn), 'wb').write(blob)
        info.append((nn, len(blob), len(texts), gof[nn], tuple(prm[0:8]), ids))
    with open(os.path.join(OUT, 'dunlist.inc'), 'w') as f:
        f.write('; generated by tools/make_dungeon.py\n')
        f.write('LVLNAME:\n')
        names = ['The Cellars', 'Sewers 1', 'Sewers 2', 'Sewers 3', 'Catacombs 1', 'Catacombs 2', 'Catacombs 3', "Harkyn's Castle 1", "Harkyn's Castle 2", "Harkyn's Castle 3",
                 "Kylearan's Tower", "Mangar's Tower 1", "Mangar's Tower 2", "Mangar's Tower 3", "Mangar's Tower 4", "Mangar's Tower 5"]
        for nm in ['', ''] + names: f.write('        .byte "%s",0\n' % nm)
    return info, [len(p) for p in pools]

if __name__ == '__main__':
    info, pl = export_all()
    for i in info: print('level %2d: head %5d bytes, %2d texts, pool %d, exit/stairs/list %r, stair ids %r' % i)
    print('sprite pools:', pl)
