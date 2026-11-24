#!/usr/bin/env python3
"""Resolve ADDR_TABLE slots from the city image and expand the $FC,count,value RLE (slots >= $67).
Checks the reading in upstream/code/7144-719A__lookup_addr_table.asm: the map slot $6E must expand to 30x30 = 900 cells."""
import os, sys
BASE = 0x5B00; ADDR_TABLE = 0xC19E
def load(): 
    d = open(os.path.join(os.path.dirname(__file__), '..', 'upstream', 'original', 'game_5B00-FFFF.mem'), 'rb').read()
    m = bytearray(0x10000); m[BASE:] = d; return m
def slot_ptr(m, s):
    # ADDR_TABLE entries are `dw label+1` (resolve does dec hl); return the real start
    return (m[ADDR_TABLE + 2 * s] | m[ADDR_TABLE + 2 * s + 1] << 8) - 1
def expand(m, p, n):
    out = []
    while len(out) < n:
        b = m[p]
        if b == 0xFC: out += [m[p + 2]] * m[p + 1]; p += 3
        else: out.append(b); p += 1
    return out, p
if __name__ == '__main__':
    m = load()
    p = slot_ptr(m, 0x6E)
    print('slot $6E ->', hex(p))
    cells, end = expand(m, p, 900)
    print('expanded', len(cells), 'cells, consumed', end - p, 'bytes; overshoot', len(cells) - 900)
    # sample_view_cell: VIEW_MAP_BUFFER=$FFE2=-30, so index = (29-y)*30 + x: first stored row = y=29 (north)
    rows = [cells[i * 30:(i + 1) * 30] for i in range(30)]
    ch = ' #+*@%&?'   # wall type = low 3 bits
    for r in rows: print(''.join(ch[c & 7] if c else '.' for c in r))
    from collections import Counter
    print(sorted(Counter(c for c in cells).items())[:40])
