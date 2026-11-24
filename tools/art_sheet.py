#!/usr/bin/env python3
"""Art overview of the BBC build, rendered by the real 6502 code in the headless simulator: build/art_sheet.png (+ build/art_*.png).
Colours follow the VDU 19 palette changes the game makes; text is drawn with a stand-in font."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import sim_bt, fight_test as ft, dungeon_test as dt
B = sim_bt.B

def tile(t, v): 
    path = os.path.join(B, '_tile.png'); ft.screenshot(t, v, path); return Image.open(path).convert('RGB')

def city(x, y, f):
    t = sim_bt.BT(); v = t.attach_vdu(); t.poke('posx', x); t.poke('posy', y); t.poke('face', f)
    t.call(t.L['ROSTER']); t.call(t.L['DRAW_VIEW']); return tile(t, v)

def pic(pid):
    t = sim_bt.BT(); v = t.attach_vdu(); t.call(t.L['ROSTER']); t.call(t.L['SHOW_PIC'], a=pid); return tile(t, v)

def dungeon(nn, x, y, f):
    t = dt.dun_machine(nn); v = t.attach_vdu()
    for nm, val in (('dx', x), ('dy', y), ('dface', f), ('dlight', 5)): t.poke(nm, val)
    t.call(t.L['ROSTER']); t.call(t.L['DVIEW']); return tile(t, v)

def title():
    t = sim_bt.BT(); v = sim_bt.run_program(t, [])
    path = os.path.join(B, '_tile.png'); ft.screenshot(t, v, path); return Image.open(path).convert('RGB')

def fight(seed, under, part, keys, n):
    t, v, r = ft.run_fight(seed, keys, tag='sheet', shots=(n,), under=under, part=part, maxkeys=n)
    return Image.open(os.path.join(B, 'fight_sheet_%d.png' % n)).convert('RGB')

def main():
    items = [('title', title()), ('Guild', pic(13)), ("Garth's", pic(14)), ('Temple', pic(4)), ('Tavern', pic(2)), ('Review Board', pic(5))]
    for i, (x, y, f) in enumerate([(10, 28, 3), (4, 28, 1), (1, 7, 1), (22, 12, 0)]):
        items.append(('street %d' % (i + 1), city(x, y, f)))
    for nn, x, y, f in ((2, 10, 11, 0), (3, 10, 9, 1), (6, 10, 11, 2), (13, 10, 11, 3), (9, 14, 10, 1), (2, 5, 20, 1)):
        items.append(('dungeon level %d' % nn, dungeon(nn, x, y, f)))
    items.append(('combat', fight(11, 0, 0, ['F'], 1)))
    items.append(('combat, round 1', fight(7, 0, 2, ['F', ' '], 2)))
    w, h = items[0][1].size
    cols = 3; rows = (len(items) + cols - 1) // cols
    sheet = Image.new('RGB', (w * cols // 2, h * rows // 2), (40, 40, 40))
    for i, (name, im) in enumerate(items):
        im = im.resize((w // 2, h // 2), Image.LANCZOS); d = ImageDraw.Draw(im); d.text((4, h // 2 - 14), name, fill=(255, 255, 0))
        sheet.paste(im, ((i % cols) * w // 2, (i // cols) * h // 2)); im.save(os.path.join(B, 'art_%02d.png' % i))
    sheet.save(os.path.join(B, 'art_sheet.png')); print('wrote build/art_sheet.png', sheet.size)
main()
