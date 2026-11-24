#!/usr/bin/env python3
"""Dungeon 3D view model, following upstream levels/level_NN/code/{D3F7 render_dungeon_view, D448 maze_cell_addr + render_wall_face0..3,
D92D draw_view_elements/draw_wall_column, DA4D draw_wall_element}.asm LITERALLY (including which gate guards which scan).
Level data comes from btlevel (parsed from the source).  usage: btdungeon.py LEVEL X Y FACING out.png"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btlevel

class Dungeon:
    def __init__(self, nn):
        self.L = L = btlevel.Level(nn); self.nn = nn
        s = L.syms
        self.maze = s['MAZE_WALLS']
        self.table = s['wall_element_table']
        self.shift_page = s['pixel_shift_table']
        self.xlat = bytes(L.mem[self.shift_page - btlevel.BASE:self.shift_page - btlevel.BASE + 256])
    def cell(self, x, y, plane=0):        # maze_cell_addr: MAZE_WALLS + (row+1)*22 + col
        return self.L.rd(self.maze + (y + 1) * 22 + x + plane * 0x1E4)
    def walls(self, x, y):
        v = self.cell(x, y); return v & 3, (v >> 2) & 3, (v >> 4) & 3, (v >> 6) & 3      # north, south, east, west
    def sprite(self, ptr):
        m = self.L.mem; i = ptr - btlevel.BASE
        cols, rows1 = m[i], m[i + 1]; rows = rows1 + 1
        return cols, rows, bytes(m[i + 3:i + 3 + cols * rows])
    def element(self, pos, e):
        a = self.table + e * 25 + pos * 5
        r = self.L.mem
        i = a - btlevel.BASE
        return r[i], r[i + 1], r[i + 2], r[i + 3] | r[i + 4] << 8        # dim, flag(lo), row(hi), sprite ptr

def wrap(v): return 21 if v < 0 else (0 if v >= 22 else v)

def scan(D, x, y, facing, light=5):
    """-> state arrays A17, A18, A19, A1a, A1b, A1c, A1d (index = depth 0..4) exactly as the five render_wall_faceN calls fill them"""
    S = {k: [0] * 5 for k in (0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d)}
    vx, vy = x, y
    for b in range(5):
        n, s, e, w = D.walls(vx, vy)
        if facing == 0: S[0x19][b], S[0x17][b], S[0x18][b] = n, e, w
        if facing == 2: S[0x19][b], S[0x18][b], S[0x17][b] = s, e, w
        if facing == 1: S[0x18][b], S[0x17][b], S[0x19][b] = n, s, e
        if facing == 3: S[0x17][b], S[0x18][b], S[0x19][b] = n, s, w
        west = lambda: D.walls(wrap(vx - 1), vy)       # wall_scan_b
        east = lambda: D.walls(wrap(vx + 1), vy)       # wall_scan_a
        north = lambda: D.walls(vx, wrap(vy - 1))      # wall_scan_c
        south = lambda: D.walls(vx, wrap(vy + 1))      # wall_scan_d   (the Z80 'north' is +y: see below)
        if facing == 0:
            if not S[0x17][b]: S[0x1b][b] = west()[0]
            if not S[0x18][b]: S[0x1a][b] = east()[0]
        elif facing == 2:
            if not S[0x18][b]: S[0x1a][b] = west()[1]
            if not S[0x17][b]: S[0x1b][b] = east()[1]
        elif facing == 1:
            if not S[0x18][b]: S[0x1b][b] = south()[2]
            if not S[0x17][b]: S[0x1a][b] = north()[2]
        else:
            if not S[0x17][b]: S[0x1a][b] = south()[3]
            if not S[0x18][b]: S[0x1b][b] = north()[3]
        f = D.cell(vx, vy, 1); S[0x1d][b] = f & 0x20; S[0x1c][b] = f & 0x40
        if facing == 0: vy = wrap(vy + 1)
        elif facing == 2: vy = wrap(vy - 1)
        elif facing == 1: vx = wrap(vx + 1)
        else: vx = wrap(vx - 1)
    return S

def draw_element(D, canvas, pos, e):
    dim, flag, row, ptr = D.element(pos, e)
    col = (dim >> 3) - 1 - 1                    # screen byte column - 1 = column inside the 11-byte view window
    cols, rows, data = D.sprite(ptr)
    y0 = row + 8
    for c in range(cols):
        bx = col - c if flag else col + c
        for r in range(rows):
            v = data[c * rows + r]
            if flag: v = D.xlat[v]
            y = y0 + r
            if 0 <= bx < 11 and 0 <= y < 8 + 96: canvas[y, bx] |= v

def draw_view(D, x, y, facing, reveal=0, light=5):
    canvas = np.zeros((8 + 96, 11), np.uint8)
    S = scan(D, x, y, facing)
    pieces = []
    def sel(v, plain, special):
        if v == 0: return None
        if v == 1: return plain
        if v == 2: return special
        return special if reveal else plain
    for b in range(5):
        if b == light: break
        s18, s17, s19, s1a, s1b, s1c, s1d = (S[k][b] for k in (0x18, 0x17, 0x19, 0x1a, 0x1b, 0x1c, 0x1d))
        # side A (left): near 0/1, middle 4/5, far 8/9
        el = sel(s18, 0, 1)
        if el is not None: pieces.append((b, el))
        elif s1b:
            pieces.append((b, sel(s1b, 4, 5)))
            if b and not S[0x18][b - 1] and not S[0x1b][b - 1]:                 # far piece only through openings on both slots
                pieces.append((b, 8 if s1b == 1 else 9))       # elem8 block has no `or a` after reveal_secret: only code 1 reaches 8
        el = sel(s17, 2, 3)
        if el is not None: pieces.append((b, el))
        elif s1a:
            pieces.append((b, sel(s1a, 6, 7)))
            if b and not S[0x17][b - 1] and not S[0x1a][b - 1]:
                a = sel(s1a, 10, 11)
                if a is not None: pieces.append((b, a))
        if s19:
            pieces.append((b, sel(s19, 12, 13)))
            break                                                                # a view-blocking wall: nothing further back
        if b:
            if s1d: pieces.append((b, 14))
            if s1c: pieces.append((b, 15))
    for pos, e in pieces: draw_element(D, canvas, pos, e)
    return canvas, pieces

def to_img(canvas, scale=4):
    img = np.unpackbits(canvas, axis=1)[8:8 + 88]
    return Image.fromarray(((1 - img) * 255).astype(np.uint8)).resize((img.shape[1] * scale, img.shape[0] * scale), Image.NEAREST)

if __name__ == '__main__':
    D = Dungeon(int(sys.argv[1]))
    pos = [(1, 1), (10, 11), (10, 9), (14, 10), (5, 20), (20, 10)]
    tiles = []
    for (x, y) in pos:
        row = [to_img(draw_view(D, x, y, f)[0], 3) for f in range(4)]
        tiles.append(row)
    W = tiles[0][0].width; H = tiles[0][0].height
    sheet = Image.new('L', (4 * (W + 6), len(pos) * (H + 6)), 128)
    for r, row in enumerate(tiles):
        for c, t in enumerate(row): sheet.paste(t, (c * (W + 6), r * (H + 6)))
    sheet.save(sys.argv[2]); print('wrote', sys.argv[2])
