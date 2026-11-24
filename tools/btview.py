#!/usr/bin/env python3
"""City view geometry: which map cells a street view looks at (render_3d_view, checked against upstream/levels/city/code/EFD2*.asm) and which
location picture, if any, fills the view.  The street map is the C64's (btc64.city_map).  The pieces themselves are drawn from the C64 art (btc64)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import btmap, btc64
M = btmap.load()
PICMAP = list(M[btmap.slot_ptr(M, 9):btmap.slot_ptr(M, 9) + 24])      # CELL_PICTURE_MAP: location code -> picture id ($FF = none)
CELLS = list(btc64.city_map(btc64.Disc()))                           # the street map: 30 x 30, flat index (29 - y) * 30 + x, building style in bits 0-2

def cells(x, y, f):
    """the 9 cells sampled for a view from (x, y) facing f (0N 1E 2S 3W): far-left, far-right, far-centre, mid-left, mid-right, mid-centre,
    near-left, near-right, ahead"""
    def cell(cx, cy):
        if not (0 <= cx < 30 and 0 <= cy < 30): return 0
        return CELLS[(29 - cy) * 30 + cx]
    fx, fy = [(0, 1), (1, 0), (0, -1), (-1, 0)][f]
    rx, ry = fy, -fx                          # right-hand vector
    at = lambda ahead, side: cell(x + fx*ahead + rx*side, y + fy*ahead + ry*side)
    c = [0]*9
    c[0], c[1], c[2] = at(2, -1), at(2, 1), at(3, 0)
    c[3], c[4], c[5] = at(1, -1), at(1, 1), at(2, 0)
    c[6], c[7], c[8] = at(0, -1), at(0, 1), at(1, 0)
    return c

def view(x, y, f):
    """(picture id, cells) when a location picture fills the view, else (None, cells)"""
    c = cells(x, y, f)
    ahead = c[8]
    if ahead and PICMAP[ahead >> 3] != 0xFF: return PICMAP[ahead >> 3], c
    return None, c
