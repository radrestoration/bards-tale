#!/usr/bin/env python3
"""Bard's Tale text pools: own decoder from the Z80 routine (upstream/code/C06A-C10E__print_msg_A.asm), read straight from the memory image.
5-bit codes MSB-first; 0..28 index the active alphabet, 29/30/31 shift to set 0 (lower, sticky) / 1 (UPPER, one-shot) / 2 (digits/punct, sticky);
a string starts in UPPER when its id < lengths[0] (the carry from `cp (hl)`); each string starts on a byte boundary; length in codes at lengths[id+1].
CR ($0D) is the newline; '\\' (lower set 26) is the inflection / end-of-line marker used in names (not present in the strings we print)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btmap
LOWER = "abcdefghijklmnopqrstuvwxyz\\. "
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ,!\r"
DIGITS = "0123456789-#()<[].+!':?> ,**"   # last entry: filler
SETS = (LOWER, UPPER, DIGITS)
# pools: name -> (lengths address, bitstream address, number of ids)  (addresses from upstream docs/BARDSTALE_TEXT_FORMAT.md)
POOLS = {'main': (0x9B0D, 0x9CDE, 135), 'items': (0x9B95, 0xA23F, 127), 'monsters': (0x9C20, 0xA5EC, 189), 'city': (0xC2E0, 0xC373, 146)}

def decode(m, lengths, bits, mid, upper=False):
    """upper=True: always start in the upper set (item names: set_item_tables enters with carry set)"""
    off = sum((m[lengths + 1 + i] * 5 + 7) // 8 for i in range(mid))
    n = m[lengths + 1 + mid]
    bitpos = off * 8; active = 1 if (upper or mid < m[lengths]) else 0; saved = 0; out = []
    for _ in range(n):
        code = 0
        for b in range(5):
            byte = m[bits + (bitpos >> 3)]; code = code << 1 | (byte >> (7 - (bitpos & 7))) & 1; bitpos += 1
        if code < 29:
            out.append(SETS[active][code] if code < len(SETS[active]) else '?')
            if active == 1: active = saved
        else:
            saved = active; active = code - 29
    return ''.join(out)

def pool(m, name):
    l, b, n = POOLS[name]
    return [decode(m, l, b, i) for i in range(n)]

if __name__ == '__main__':
    import importlib.util
    m = btmap.load()
    sp = importlib.util.spec_from_file_location('tc', os.path.join(os.path.dirname(__file__), '..', 'upstream', 'docs', 'bardstale_textcodec.py'))
    tc = importlib.util.module_from_spec(sp); sp.loader.exec_module(tc)
    root = os.path.join(os.path.dirname(__file__), '..', 'upstream')
    for name, rule in (('messages', 'main'), ('items', 'items'), ('monsters', 'monsters'), ('city', 'city')):
        L, B = tc.load_pool(root, name)
        ref = tc.decode_all(L, B, tc.POOLS[name].get('capitalise', 'threshold'))
        mine = pool(m, rule) if rule != 'items' else [decode(m, 0x9B95, 0xA23F, i).capitalize() if False else None for i in range(0)]
        if rule == 'items': print('items: skipped (always-capitalised rule, not needed yet)'); continue
        n = min(len(ref), len(mine)); bad = [i for i in range(n) if ref[i] != mine[i]]
        print('%-9s %3d strings compared, %d differ %s' % (name, n, len(bad), bad[:5]))
    print('compass words (monster pool ids 185..188):', [decode(m, 0x9C20, 0xA5EC, i) for i in range(185, 189)])
