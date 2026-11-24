#!/usr/bin/env python3
"""Example screens of the BBC combat screen: the opening encounter for a few monsters (as on the C64), a round report, the spoils, the wipe-out.
-> build/fight_sheet.png (and the individual build/fight_*.png).  Text is drawn with a stand-in font; the graphics are the real screen memory."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fight_test as ft, sim_bt, bttext, btmap
import numpy as np
from PIL import Image
M = btmap.load()
NAMES = [bttext.decode(M, 0x9C20, 0xA5EC, i) for i in range(127)]
class Stop(Exception): pass

def first_prompt(seed, under, part):
    """run to the first key wait; return the monster id of the front group"""
    t = sim_bt.BT(); t.cpu.traps[0xFFEE] = lambda c: None
    t.poke('rnd0', seed & 255); t.poke('rnd1', (seed >> 8) | 1); t.poke('dunder', under); t.poke('c_copy', part); t.poke('c_part', 0)
    got = {}
    def key(tt):
        got['m'] = tt.cpu.m[tt.L['GMON']]; raise sim_bt.Stop()
    sim_bt.run_program(t, [key], start=t.L['FIGHTDEMO']); return got.get('m')

def find(name, under, part):
    for seed in range(1, 3000):
        m = first_prompt(seed, under, part)
        if m and NAMES[m - 1].lower().startswith(name): return seed
    return None

def main():
    shots = []
    for name, under, part in (('wolf', 0, 1), ('kobold', 0, 0), ('hobgoblin', 0, 1), ('nomad', 0, 0)):
        seed = find(name, under, part)
        if seed is None: print('no seed for', name); continue
        ft.run_fight(seed, ['F'], tag='enc_' + name, shots=(1,), under=under, part=part, maxkeys=1)
        shots.append(os.path.join(sim_bt.B, 'fight_enc_%s_1.png' % name)); print(name, 'seed', seed)
    # a fight in full: round report, then the spoils / the wipe-out
    ft.run_fight(7, ['F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' '], tag='win', shots=(2, 3, 4, 5), under=0, part=2)
    ft.run_fight(11, ['F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' ', 'F', ' '], tag='lose', shots=tuple(range(2, 20)), under=1, part=5)
    ims = [Image.open(p) for p in shots if os.path.exists(p)]
    if ims:
        w, h = ims[0].size; sh = Image.new('RGB', (w * 2, h * ((len(ims) + 1) // 2)))
        for i, im in enumerate(ims): sh.paste(im, ((i % 2) * w, (i // 2) * h))
        sh.save(os.path.join(sim_bt.B, 'fight_sheet.png'))
main()
