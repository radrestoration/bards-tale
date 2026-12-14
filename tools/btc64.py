#!/usr/bin/env python3
"""Bard's Tale (C64, Electronic Arts 1986) disk reader + picture/monster-table extraction, for the BBC port.

Source: the files tools/extract_c64.py took from the user's C64 .d81 once (folder: env BT_C64_DIR, else c64-files/ in this
repository, not committed: it is the original game), else the .d81 itself (path: env BT_C64_D81, else
~/retro/games/Bard's_Tale_1_1986_Electronic_Arts.d81).
Everything here was verified against the real disc (see NOTES.md, "C64 reference version"):
  * pictures: files NM(50+id) hold an RLE stream; decoded by RUNNING the game's own decoder (ea4.prg at $4000)
    in tools/sim6502 - no re-implementation.  860 bytes = 10 columns x 43 bytes, pass 0 even lines, pass 1 odd lines
    (the same layout as the Spectrum), but each byte is FOUR multicolour pixels (VIC bitmap mode: 00 = $D021 black,
    11 = colour RAM white, 01 / 10 = the picture's screen-RAM high / low nibble).
  * colour byte per picture: ea3.prg table at $0D99 (ids < $32), $26 for the rest (code at ea3 $0D41).
  * picture id of monster y (1-based): ea4.prg table at $7EA8[y]."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim6502 import CPU

D81 = os.environ.get('BT_C64_D81') or os.path.expanduser("~/retro/games/Bard's_Tale_1_1986_Electronic_Arts.d81")
C64_DIR = os.environ.get('BT_C64_DIR') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'c64-files')

def _sec(img, t, s):
    o = ((t - 1) * 40 + s) * 256
    return img[o:o + 256]

def _chain(img, t, s):
    out = b''; seen = set()
    while t and (t, s) not in seen:
        seen.add((t, s)); d = _sec(img, t, s)
        if d[0]: out += d[2:]; t, s = d[0], d[1]
        else: out += d[2:d[1] + 1]; break
    return out

def directory(path=D81):
    """[(name, file bytes incl. 2-byte load address)] in directory order, duplicates kept"""
    img = open(path, 'rb').read()
    t, s = 40, 3; ents = []; seen = set()
    while t and (t, s) not in seen:
        seen.add((t, s)); d = _sec(img, t, s)
        for i in range(8):
            e = d[i * 32:i * 32 + 32]
            if e[2] & 7:
                ents.append((bytes(e[5:21]).rstrip(b'\xa0').decode('latin1').upper(), _chain(img, e[3], e[4])))
        t, s = d[0], d[1]
    return ents

def extracted(folder=C64_DIR):
    """[(name, file bytes)] from a folder written by tools/extract_c64.py (index.json: the disc's names in directory order), or None"""
    try: index = json.load(open(os.path.join(folder, 'index.json')))
    except OSError: return None
    return [(n, open(os.path.join(folder, fn), 'rb').read()) for n, fn in index]

class Disc:
    def __init__(self, path=None):
        """path: a .d81; None: the extracted folder (C64_DIR) when it is there, else D81"""
        self.files = {}
        ents = (None if path else extracted()) or directory(path or D81)
        for n, d in ents: self.files.setdefault(n, []).append(d)
        self.ea3 = self.files['EA3.PRG'][0]; self.ea4 = self.files['EA4.PRG'][0]

    def decode(self, stream):
        """run the game's picture decoder ($4000 in ea4.prg) on stream; returns the 860 bytes in btpic order"""
        c = CPU()
        c.m[0x4000:0x4000 + len(self.ea4) - 2] = self.ea4[2:]
        for x in range(0x60):                      # stub screen: row/line x -> $D000 + x*$80 (+ 8 per cell column)
            a = 0xD000 + x * 0x80; c.m[0xC900 + x] = a & 255; c.m[0xCA00 + x] = a >> 8
        c.m[0xC000:0xC000 + len(stream)] = stream
        wr = {}
        c.write_hooks.append(lambda a, v: wr.__setitem__(a, v) if a >= 0xD000 else None)
        c.pc = 0x4000; c.sp = 0xFD; c.m[0x1FE] = 0xFF; c.m[0x1FF] = 0xFF
        n = 0
        while c.pc not in (0, 0x10000):
            c.step(); n += 1
            if n > 2_000_000: raise RuntimeError('decoder did not return')
        out = bytearray(860)
        for a, v in wr.items():
            x, o = divmod(a - 0xD000, 0x80)
            assert 8 <= x <= 93 and o % 8 == 0 and 16 <= o <= 88, (x, o)
            p, k = (x - 8) % 2, (x - 8) // 2
            out[p * 430 + (o // 8 - 2) * 43 + k] = v
        assert len(wr) == 860, len(wr)
        return bytes(out)

    def picture(self, pid):
        """raw 860 bytes of C64 picture id pid (0..$3E)"""
        cand = self.files['NM%02X' % (0x50 + pid)]
        outs = {self.decode(d[2:]) for d in cand}
        assert len(outs) == 1, ('duplicate files differ', pid)
        return outs.pop()

    def colour(self, pid):
        """screen-RAM colour byte: high nibble = colour of pixel value 01, low nibble = value 10"""
        return self.ea3[0xD99 - 0x800 + 2 + pid] if pid < 0x32 else 0x26

    def monster_pictures(self):
        """picture id for monster ids 1..128 (index 0 unused)"""
        o = 0x7EA8 - 0x4000 + 2
        t = self.ea4[o:o + 129]
        return list(t)

def mirror_byte(v):
    """reverse the four 2-bit pixels of a byte (a mirrored piece)"""
    return ((v & 3) << 6) | ((v & 0xC) << 2) | ((v & 0x30) >> 2) | ((v >> 6) & 3)

# The four wall-piece sets on the disc (NM05..NM08) against the exporter's four level groups (numbered in order of first appearance: 0 = Cellars + Castle + Kylearan, 1 = Sewers,
# 2 = Catacombs, 3 = Mangar's Tower).  VERIFIED on a real C64 (VICE, 2026-11-16): in Harkyn's Castle the set in RAM at $E000 is NM06 byte for byte, so group 0 -> set 1;
# the others are inferred (the Sewers group's ink pattern correlates best with the other early set; Catacombs / Mangar keep their own).
C64_POOL_OF_GROUP = {0: 1, 1: 0, 2: 2, 3: 3}

def walls(disc, k):
    """dungeon wall pieces of pool k (0 cellars/castle/Kylearan, 1 sewers, 2 catacombs, 3 Mangar): NM05+k.  80 pointers (16 elements x 5 depths,
    the Spectrum wall_element_table order) -> 5-byte records [x dim, mirror flag, row, block ptr] -> block [w, h-1, ?] + w*h bytes, column-major.
    Returns {(element, depth): (dim, flag, row, w, h, data)}; the files load at $1000 and are relocated to $E000 by the game."""
    c = disc.files['NM%02X' % (5 + k)][0][2:]; out = {}
    for e in range(16):
        for pos in range(5):
            t = c[(e * 5 + pos) * 2] | c[(e * 5 + pos) * 2 + 1] << 8; o = t - 0xE000; r = c[o:o + 5]; p = (r[3] | r[4] << 8) - 0xE000
            w, h = c[p], c[p + 1] + 1
            out[(e, pos)] = (r[0], r[1], r[2], w, h, bytes(c[p + 3:p + 3 + w * h]))
    return out

def city_blocks(disc):
    """the 20 blocks of NM04 (pointer table of 20 at the start): (w, h, ?, data); blocks 10-14 = the five city sprites"""
    c = disc.files['NM04'][0][2:]; out = []
    for i in range(20):
        p = (c[2 * i] | c[2 * i + 1] << 8) - 0xE000; w, h = c[p], c[p + 1] + 1
        out.append((w, h, c[p + 2], bytes(c[p + 3:p + 3 + w * h])))
    return out

EMAP = [0, 2, 1, 3, 4, 6, 5, 7, 8, 10, 9, 11, 12, 13, 14, 15]    # Spectrum wall element number -> C64 element (side pieces are ordered left, right, left special, right special)

def compose(parts, sky=False):
    """the C64 view window as logical colours: 176 x 176 array.  parts = [(dim, mirror flag, first line, w, h, data)] OR-ed in order over black, or over
    the city's background (sky = pixel value 2 in the top 40 lines, ground = value 1 below).  A part's leftmost (unmirrored) or rightmost (mirrored)
    byte column is (dim >> 3) - 2; mirrored pieces use the bytes with their four 2-bit pixels reversed."""
    import numpy as np
    cv = np.zeros((88, 11), np.uint8)
    if sky: cv[:40, :] = 0xAA; cv[40:, :] = 0x55
    for dim, flag, row, w, h, data in parts:
        col = (dim >> 3) - 2
        for cc in range(w):
            bx = col - cc if flag else col + cc
            for r in range(h):
                v = data[cc * h + r]
                if flag: v = mirror_byte(v)
                assert 0 <= bx < 11 and 0 <= row + r < 88
                cv[row + r, bx] |= v
    pix = np.zeros((88, 44), np.uint8)
    for i in range(4): pix[:, i::4] = (cv >> (6 - 2 * i)) & 3
    return pix.repeat(2, 0).repeat(4, 1)

def city_map(disc):
    """the 30 x 30 street map (the same flat layout as the Spectrum's: index (29 - y) * 30 + x).  It sits in NM04 (loaded at $1000, relocated to
    $F800): bits 3-7 = the location / picture code as on the Spectrum, bits 0-2 = the building style 1..4 (the Spectrum only has 1)."""
    f = disc.files['NM04'][0]
    return bytes(f[6146:6146 + 900])

def street_map(disc):
    """the city '?' data (C64 module NM10, run at $B600): street id per square, flat [y * 30 + x] (y = the Spectrum's y, as posy).  NM10 indexes
    $FC00 + its row table (lo $B678, hi $B696: $FC00 + row offset) - that is NM04 (relocated to $F800) at file offset $0400 + $1800 = 7168.
    0 = an alleyway, bit 7 = the Gran Plaz, else 1..19 = street_names()[id] (non-street squares hold building values; never read)."""
    n4 = disc.files['NM04'][0][2:]; n10 = disc.files['NM10'][0][2:]
    out = []
    for y in range(30):
        a = n10[0x78 + y] | n10[0x96 + y] << 8
        out += n4[7168 + a:7168 + a + 30]
    return bytes(out)

def nm10_string(disc, addr):
    """a NM10 string ($B600 base): high-bit ASCII, $00 = new line, $DC ('\\') ends it"""
    n10 = disc.files['NM10'][0][2:]; o = addr - 0xB600; r = ''
    while n10[o] != 0xDC:
        r += '\r' if n10[o] == 0 else chr(n10[o] & 0x7F); o += 1
    return r

def street_names(disc):
    """the 20 entries of NM10's name table ($B6B4); entry 0 is never used (id 0 = the alleyway)"""
    n10 = disc.files['NM10'][0][2:]
    return [nm10_string(disc, n10[0xB4 + 2 * i] | n10[0xB5 + 2 * i] << 8) for i in range(20)]

def time_words(disc):
    """the 8 time-of-day words of NM10 ($B804)"""
    n10 = disc.files['NM10'][0][2:]
    return [nm10_string(disc, n10[0x204 + 2 * i] | n10[0x205 + 2 * i] << 8) for i in range(8)]

# slots of the street view (CELL order), their piece (index in a set of five), mirror flag and column (as the Spectrum's; rows come from the blocks)
SLOT_K = [2, 2, 3, 1, 1, 4, 0, 0]
SLOT_MIRROR = [0, 1, 0, 0, 1, 0, 0, 1]
SLOT_COL = [2, 0x0C, 6, 2, 0x0C, 5, 2, 0x0C]
NEAR_SLOTS = (6, 7)

def extent_mask(data, w, h):
    """opacity of every pixel of a near piece (h x 4w booleans, original orientation): inside the wall's own extent, i.e. up to its last non-zero
    pixel in the row (zero pixels after it - towards the street - show the sky / ground); a row without any non-zero pixel is transparent.
    Derived from the real C64 screen (a captured street view): wall interiors keep their black pixels, silhouettes show the sky."""
    import numpy as np
    a = np.frombuffer(data, np.uint8).reshape(w, h).T
    px = np.zeros((h, 4 * w), np.uint8)
    for c in range(w):
        for i in range(4): px[:, c * 4 + i] = (a[:, c] >> (6 - 2 * i)) & 3
    op = np.zeros((h, 4 * w), bool)
    for r in range(h):
        nz = np.nonzero(px[r])[0]
        if len(nz): op[r, :nz[-1] + 1] = True
    return px, op

def city_view(cells, blocks):
    """the street view model: 88 x 44 logical colours.  cells = the nine CELL bytes.  Flat sky (2) over ground (1); a far piece is not drawn when the
    piece nearer on its side is (slots 0 / 1 behind 3 / 4); near pieces (6, 7) are opaque within their extent, all others only where their pixels are
    non-zero.  Piece set = building style - 1 (blocks 5 * set + k of NM04), rows from the blocks, columns as the Spectrum's."""
    import numpy as np
    c = list(cells)
    if c[3] & 7: c[0] = 0
    if c[4] & 7: c[1] = 0
    pix = np.zeros((88, 44), np.uint8); pix[:40] = 2; pix[40:] = 1
    for s in range(8):
        t = c[s] & 7
        if not t: continue
        w, h, row, data = blocks[(min(t, 4) - 1) * 5 + SLOT_K[s]]
        px, op = extent_mask(data, w, h)
        if s not in NEAR_SLOTS: op = px != 0
        if SLOT_MIRROR[s]: px = px[:, ::-1]; op = op[:, ::-1]
        x0 = (SLOT_COL[s] - 2 - (w - 1) if SLOT_MIRROR[s] else SLOT_COL[s] - 2) * 4
        for r in range(h):
            for i in range(4 * w):
                if op[r, i] and 0 <= x0 + i < 44 and row + r < 88: pix[row + r, x0 + i] = px[r, i]
    return pix

# Spectrum picture id -> C64 picture id.  Ids 0-12 and 15-27 are byte-identical to the Spectrum art (asserted in make_data);
# 13 (Guild) and 14 (Garth's shop) differ: the C64 shop module loads picture id 1 (NM51) and the Guild is NM50 (id 0).
SPEC_TO_C64 = {0: 15, 1: 16, 2: 17, 3: 18, 4: 20, 5: 23, 6: 24, 7: 36, 8: 26, 9: 36, 10: 23, 11: 41, 12: 36, 13: 0, 14: 1,
               15: 2, 16: 3, 17: 4, 18: 5, 19: 6, 20: 12, 21: 12, 22: 12, 23: 12, 24: 36, 25: 36, 26: 37, 27: 38}

# C64 colour -> BBC physical colour (Mode 1 logical colours 1 and 2 are re-programmed per picture).
# BBC: 0 black 1 red 2 green 3 yellow 4 blue 5 magenta 6 cyan 7 white
C64_TO_BBC = {0: 0, 1: 7, 2: 1, 3: 6, 4: 5, 5: 2, 6: 4, 7: 3, 8: 1, 9: 1, 10: 1, 11: 4, 12: 6, 13: 2, 14: 6, 15: 7}

def palette(cb):
    """(BBC physical colour for logical 1, for logical 2) of a C64 colour byte"""
    return C64_TO_BBC[cb >> 4], C64_TO_BBC[cb & 15]

def pixels(raw):
    """860 raw bytes -> 86 x 40 array of 2-bit pixel values (the picture as the C64 shows it)"""
    import numpy as np
    a = np.frombuffer(raw, np.uint8); rows = np.zeros((86, 10), np.uint8)
    for p in range(2):
        for c in range(10):
            for k in range(43): rows[2 * k + p, c] = a[p * 430 + c * 43 + k]
    pix = np.zeros((86, 40), np.uint8)
    for i in range(4): pix[:, i::4] = (rows >> (6 - 2 * i)) & 3
    return pix

def encode(raw, pal):
    """BBC stream: [phys1, phys2, marker, ...] then the game's Spectrum-style RLE: marker,len-3,val for runs, literals
    otherwise, every data byte complemented (the runtime decoder complements again -> raw)."""
    assert len(raw) == 860
    stored = [b ^ 0xFF for b in raw]
    used = set(stored)
    marker = next(m for m in range(256) if m not in used)
    out = bytearray([pal[0], pal[1], marker]); i = 0
    while i < 860:
        j = i
        while j < 860 and stored[j] == stored[i] and j - i < 258: j += 1
        if j - i >= 4: out += bytes([marker, j - i - 3, stored[i]]); i = j
        else: out.append(stored[i]); i += 1
    return bytes(out)

if __name__ == '__main__':
    d = Disc()
    for pid in range(0x3F):
        try: r = d.picture(pid)
        except KeyError: continue
        e = encode(r, palette(d.colour(pid)))
        print('id %2d  NM%02X  colour $%02X  stream %4d bytes' % (pid, 0x50 + pid, d.colour(pid), len(e)))
