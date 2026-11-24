#!/usr/bin/env python3
"""Render every location picture through the real 6502 SHOW_PIC (headless sim) with its BBC palette -> build/bbc_pictures.png"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btc64
from PIL import Image, ImageDraw
BBC = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255)]
disc = btc64.Disc(); seen = {}; tiles = []
for pid, cid in sorted(btc64.SPEC_TO_C64.items()):
    if cid in seen: continue
    seen[cid] = pid
    t = sim_bt.BT(); t.cpu.traps[0xFFEE] = lambda cc: None; t.cpu.m[0xFFEE] = 0x60; t.call(t.L['SHOW_PIC'], a=pid)
    img = t.decode()[16:16 + 172, 8 + 8:8 + 8 + 160]
    p1, p2 = btc64.palette(disc.colour(cid)); pal = [BBC[0], BBC[p1], BBC[p2], BBC[7]]
    tiles.append((pid, cid, Image.fromarray(np.array(pal, np.uint8)[img])))
W, H = 160 * 2, 172 * 2
cols = 3; rows = -(-len(tiles) // cols)
sheet = Image.new('RGB', (cols * (W + 6), rows * (H + 16)), (40, 40, 40)); d = ImageDraw.Draw(sheet)
for i, (pid, cid, im) in enumerate(tiles):
    x, y = (i % cols) * (W + 6), (i // cols) * (H + 16)
    sheet.paste(im.resize((W, H), Image.NEAREST), (x, y + 14))
    d.text((x + 3, y + 2), 'spectrum id %d  C64 id %d' % (pid, cid), fill=(255, 255, 255))
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build', 'bbc_pictures.png')
sheet.save(out); print(out, sheet.size, len(tiles), 'pictures')
