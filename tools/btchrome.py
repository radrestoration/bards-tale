#!/usr/bin/env python3
"""The play-area frame: one shape - an outer border (5 px) and, for the panel layout, a single divider between the view and the message panel - drawn as a red band with a
white outline on every side that touches black, studs every 16 px.  Used by the mockup and (as a compressed screen-memory stream in bank 6) by the game.
Screen rows 1..24 (y 8..199) are the part of the screen the frame covers; the stream is in Mode 1 cell order like the title picture."""
import numpy as np
R, W = 1, 3
ROW0, ROWS = 1, 24                      # character rows covered by the stream

def shape(divider=True):
    S = np.zeros((256, 320), bool)
    S[11:16, 3:317] = True; S[192:197, 3:317] = True; S[11:197, 3:8] = True; S[11:197, 312:317] = True
    if divider: S[11:197, 186:191] = True
    edge = np.zeros_like(S)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)): edge |= S & ~np.roll(np.roll(S, dy, 0), dx, 1)
    img = np.zeros((256, 320), np.uint8); img[S] = R; img[edge] = W
    for x in range(24, 312, 16):
        if not (divider and 180 < x < 196): img[13, x] = W; img[194, x] = W
    for y in range(24, 190, 16):
        img[y, 5] = W; img[y, 314] = W
        if divider: img[y, 188] = W
    return img

def cells(img, row0=None, rows=None):
    """the character rows row0..row0+rows-1 (default: the frame's rows) of a 320 x 256 picture of logical colours as Mode 1 bytes (cell = two byte columns of 8 lines)"""
    out = bytearray(); row0 = ROW0 if row0 is None else row0; rows = ROWS if rows is None else rows
    for cy in range(row0, row0 + rows):
        for cx in range(40):
            for half in range(2):
                for line in range(8):
                    p = img[cy * 8 + line, cx * 8 + half * 4: cx * 8 + half * 4 + 4]
                    v = 0
                    for i, c in enumerate(p): v |= ((int(c) >> 1) & 1) << (7 - i) | (int(c) & 1) << (3 - i)
                    out.append(v)
    return bytes(out)

def stream(raw):
    """marker, then literals / (marker, len 4..255, value) - the format TITLE_DRAW reads"""
    marker = next(m for m in range(256) if m not in set(raw)) if len(set(raw)) < 256 else None
    assert marker is not None
    out = bytearray([marker]); i = 0
    while i < len(raw):
        j = i
        while j < len(raw) and raw[j] == raw[i] and j - i < 255: j += 1
        if j - i >= 4 or raw[i] == marker: out += bytes([marker, j - i, raw[i]]); i = j
        else: out.append(raw[i]); i += 1
    return bytes(out)

def streams():
    return stream(cells(shape(True))), stream(cells(shape(False)))

if __name__ == '__main__':
    a, b = streams(); print('chrome streams: panel %d bytes, wide %d bytes' % (len(a), len(b)))
