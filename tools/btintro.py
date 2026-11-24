#!/usr/bin/env python3
"""Bard's Tale C64 intro (ea2.prg at $4000) run in the 6502 simulator: the game's own slideshow code builds its multicolour
bitmap ($2000), screen RAM ($0400) and colour RAM ($D800); the stub is the delay loop at $4112, which is shortened.
frames(n) -> the first n distinct (bitmap + screen RAM + colour RAM) states, each bytes of 8000 + 1000 + 1000."""
import os, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc64
from sim6502 import CPU

def frames(n):
    d = btc64.Disc(); f = d.files['EA2.PRG'][0]; c = CPU(); c.m[0x4000:0x4000 + len(f) - 2] = f[2:]
    c.pc = 0x4000; c.sp = 0xFD
    out = []; seen = set(); steps = 0
    while len(out) < n:
        c.step(); steps += 1
        if steps > 80_000_000: raise RuntimeError('intro did not produce %d frames' % n)
        if c.pc == 0x4112 and c.m[0x2A] == 0: c.x = 1; c.y = 1            # shorten the wait for the next slide
        if c.pc == 0x410E:                                               # top of the wait loop: the screen is stable
            m = bytes(c.m[0x2000:0x3F40]) + bytes(c.m[0x400:0x7E8]) + bytes(c.m[0xD800:0xDBE8])
            h = hashlib.md5(m).digest()
            if h not in seen: seen.add(h); out.append(m)
    return out

C64RGB = [(0, 0, 0), (255, 255, 255), (136, 0, 0), (170, 255, 238), (204, 68, 204), (0, 204, 85), (0, 0, 170), (238, 238, 119),
          (221, 136, 85), (102, 68, 0), (255, 119, 119), (51, 51, 51), (119, 119, 119), (170, 255, 102), (0, 136, 255), (187, 187, 187)]

def colour_index(m):
    """frame -> 200 x 160 array of C64 colour numbers (0..15), after the per-cell colour lookup"""
    import numpy as np
    bm, sc, cr = m[:8000], m[8000:9000], m[9000:10000]
    img = np.zeros((200, 160), np.uint8)
    for cy in range(25):
        for cx in range(40):
            s = sc[cy * 40 + cx]; k = cr[cy * 40 + cx] & 15; cols = [0, s >> 4, s & 15, k]
            for l in range(8):
                b = bm[(cy * 40 + cx) * 8 + l]
                for p in range(4): img[cy * 8 + l, cx * 4 + p] = cols[(b >> (6 - 2 * p)) & 3]
    return img

TITLE_FRAME = 9            # the slide with the logo, the author line and the coloured tavern picture (the lyric lines below it are dropped)
BBC4 = [(0, 0, 0), (136, 0, 0), (0, 0, 170), (255, 255, 255)]      # Mode 1 logical 0..3 = black, red, blue, white (BBC physical 0, 1, 4, 7)
BBC4_PHYS = (0, 1, 4, 7)

def title_pixels():
    """200 x 160 logical colours 0..3 (nearest of black / red / blue / white to each C64 pixel's colour)"""
    import numpy as np
    ci = colour_index(frames(TITLE_FRAME + 1)[TITLE_FRAME]); ci[168:, :] = 0
    lut = np.array([min(range(4), key=lambda j: sum((a - b) ** 2 for a, b in zip(C64RGB[k], BBC4[j]))) for k in range(16)], np.uint8)
    return lut[ci]

def title_bytes(pix):
    """Mode 1 screen bytes in cell order: 25 cell rows x 40 cells x 16 bytes (a cell = two 4-pixel byte columns of 8 lines);
    each C64 pixel (160 across) is two BBC pixels wide, one line high"""
    out = bytearray()
    for cy in range(25):
        for cx in range(40):
            for half in range(2):                                       # a cell = two byte columns of 8 lines
                for line in range(8):
                    row = pix[cy * 8 + line]; p = row[cx * 4:cx * 4 + 4]
                    a, b = int(p[half * 2]), int(p[half * 2 + 1])
                    px = [a, a, b, b]                                   # four BBC pixels
                    v = 0
                    for i, c in enumerate(px): v |= ((c >> 1) & 1) << (7 - i) | (c & 1) << (3 - i)
                    out.append(v)
    return bytes(out)

BAR_X0, BAR_X1, BAR_Y0, BAR_Y1 = 39, 280, 249, 254      # the loading bar's outline (inclusive): interior x 40..279 = byte columns 10..69, lines 250..253 of character row 31
CREDIT = 'BBC Master port by Rad Restoration'
def title_extra():
    """character rows 28..31 under the picture: the credit line (the game's own font, proportional, red shadow) and the empty outline of the loading bar -> a 320 x 256 image of logical colours"""
    import numpy as np, btfont
    img = np.zeros((256, 320), np.uint8)
    def glyph(x, y, ch, col):
        for dy, row in enumerate(btfont.GLYPH[ch]):
            for dx in range(8):
                if row >> (7 - dx) & 1: img[y + dy, x + dx] = col
    def width(s): return max(sum(btfont.ink(c)[1] - btfont.ink(c)[0] + 2 for c in s) + sum(btfont.pair_adj(a, b) for a, b in zip(s, s[1:])) - 1, 0)
    x = (320 - width(CREDIT)) // 2; y = 232
    for shadow in (True, False):
        xx = x
        for i, ch in enumerate(CREDIT):
            if i: xx += btfont.pair_adj(CREDIT[i - 1], ch)
            lo, hi = btfont.ink(ch)
            if ch != ' ': glyph(xx - lo + (1 if shadow else 0), y + (1 if shadow else 0), ch, 1 if shadow else 3)
            xx += hi - lo + 2
    img[BAR_Y0, BAR_X0:BAR_X1 + 1] = 3; img[BAR_Y1, BAR_X0:BAR_X1 + 1] = 3
    img[BAR_Y0:BAR_Y1 + 1, BAR_X0] = 3; img[BAR_Y0:BAR_Y1 + 1, BAR_X1] = 3
    return img

def title_pixels_centered():
    """the title picture (140 of 160 columns used, flush left) moved 10 columns right = 20 screen pixels (a whole number of screen bytes), centred on the 320-pixel screen"""
    import numpy as np
    p = title_pixels(); assert not p[:, 140:].any()
    q = np.zeros_like(p); q[:, 10:150] = p[:, :140]
    return q

def title_image():
    """the whole title screen as a 256 x 320 picture of logical colours: the C64 slide centred (its own author line, drawn in wide monospaced C64 lettering, replaced by the
    same words in the game's font), the port credit line and the loading bar's outline under it"""
    import numpy as np, btfont
    img = np.zeros((256, 320), np.uint8)
    pic = title_pixels_centered().repeat(2, 1); pic[24:32, :] = 0             # (the C64's author line is on picture rows 24..31)
    img[24:224] = pic
    def width(s): return max(sum(btfont.ink(c)[1] - btfont.ink(c)[0] + 2 for c in s) + sum(btfont.pair_adj(a, b) for a, b in zip(s, s[1:])) - 1, 0)
    txt = 'By Michael Cranford'; x = (320 - width(txt)) // 2; y = 24 + 24
    for i, ch in enumerate(txt):
        if i: x += btfont.pair_adj(txt[i - 1], ch)
        lo, hi = btfont.ink(ch)
        if ch != ' ':
            for dy, row in enumerate(btfont.GLYPH[ch]):
                for dx in range(8):
                    if row >> (7 - dx) & 1: img[y + dy, x - lo + dx] = 3
        x += hi - lo + 2
    img[224:] = title_extra()[224:]
    return img

def title_stream():
    """marker, then literals / (marker, len 4..255, value); the BBC palette is fixed (BBC4_PHYS)"""
    import btchrome
    raw = btchrome.cells(title_image(), 3, 29); assert len(raw) == 16000 + 2560      # character rows 3..27 the picture, 28..31 the port credit line and the bar
    marker = next(m for m in range(256) if m not in set(raw)) if len(set(raw)) < 256 else None
    if marker is None:
        import collections
        marker = min(range(256), key=lambda m: raw.count(m))
    out = bytearray([marker]); i = 0
    while i < len(raw):
        j = i
        while j < len(raw) and raw[j] == raw[i] and j - i < 255: j += 1
        if j - i >= 4 or raw[i] == marker:
            n = j - i
            out += bytes([marker, n, raw[i]]); i = j
        else: out.append(raw[i]); i += 1
    return bytes(out), raw
