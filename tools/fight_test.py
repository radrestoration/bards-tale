#!/usr/bin/env python3
"""Combat in the headless simulator: FIGHT is run with scripted keys from fixed random seeds; checks the invariants (hit points never wrap, a finished
fight ends with all foes gone, all heroes down or a successful escape), the spoils and the screens; writes example screens to build/fight_*.png
(graphics from the real screen memory, text from the VDU model drawn with a stand-in font)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
B = sim_bt.B
BBC = np.array([[0, 0, 0], [255, 0, 0], [0, 255, 0], [255, 255, 0], [0, 0, 255], [255, 0, 255], [0, 255, 255], [255, 255, 255]], np.uint8)

def hero(t, slot, off, n=1):
    a = t.cpu.m[t.L['HEROES'] + slot * 0x65 + off:][:n]; return int(a[0]) if n == 1 else bytes(a)

def screenshot(t, v, path, palette=None):
    img = t.decode()                       # 320 x 256 logical colours
    rgb = BBC[[v.pal[i] for i in range(4)]][img]
    im = Image.fromarray(rgb).resize((640, 512), Image.NEAREST)
    d = ImageDraw.Draw(im)
    try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 15)
    except Exception: f = ImageFont.load_default()
    for y in range(32):
        for x in range(40):
            ch = v.g[y][x]
            if ch != ' ' and not (3 <= y <= 24 and x < 24 and False): d.text((x * 16, y * 16 + 1), ch, fill=(255, 255, 255), font=f)
    im.save(path)

class Rec:
    """key source that also records screenshots"""
    def __init__(self, t, tag, seq, shots):
        self.t = t; self.tag = tag; self.seq = list(seq); self.n = 0; self.shots = shots; self.v = None
    def __call__(self, t):
        self.n += 1
        if self.n in self.shots: screenshot(t, self.v, os.path.join(sim_bt.B, 'fight_%s_%d.png' % (self.tag, self.n)))
        return self.seq[(self.n - 1) % len(self.seq)]

def run_fight(seed, keys, tag=None, shots=(), under=0, part=0, maxkeys=400):
    t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None
    t.poke('rnd0', seed & 255); t.poke('rnd1', (seed >> 8) | 1); t.poke('dunder', under); t.poke('c_copy', part); t.poke('c_part', 0)
    t.poke('encon', 1)
    r = Rec(t, tag or 's%d' % seed, keys, shots)
    ks = [r] * maxkeys
    # run_program builds its own VDU; wire the recorder to it
    import types
    v_holder = {}
    orig = sim_bt.VDU
    class V(orig):
        def __init__(s): orig.__init__(s); v_holder['v'] = s; r.v = s
    sim_bt.VDU = V
    try: v = sim_bt.run_program(t, ks, start=t.L['FIGHTDEMO'])
    finally: sim_bt.VDU = orig
    return t, v, r

def main():
    bad = 0; n = 0; stats = {'won': 0, 'fled': 0, 'lost': 0, 'front down': 0, 'timeout': 0}
    for seed in range(1, 61):
        t0 = sim_bt.BT(fov=True)
        t, v, r = run_fight(seed, ['F', 'A', 'A', 'A', 'B', 'D', ' ', 'Y'], maxkeys=3000, under=seed & 1, part=seed % 6)
        n += 1
        L = t.L
        gc = list(t.cpu.m[L['GCNT']:L['GCNT'] + 4])
        heroes_up = 0
        for s in range(1, 7):
            base = L['HEROES'] + s * 0x65
            cur = t.cpu.m[base + 0x32] << 8 | t.cpu.m[base + 0x33]; mx = t.cpu.m[base + 0x30] << 8 | t.cpu.m[base + 0x31]
            if t.cpu.m[base] and cur > 0 and t.cpu.m[base + 0x3E] == 0: heroes_up += 1
            if cur > mx + 1000: bad += 1; print('FAIL seed', seed, 'hero', s, 'hp wrapped', cur, mx)
        txt = v.transcript()
        front_down = all(t.cpu.m[L['HEROES'] + s * 0x65] == 0 or t.cpu.m[L['HEROES'] + s * 0x65 + 0x3E] in (3, 4) for s in (1, 2, 3))
        if 'adventurer heaven' in txt: stats['lost'] += 1
        elif sum(gc) == 0: stats['won'] += 1
        elif front_down: stats['front down'] += 1          # (C64 L5BFC: blows reach only the ally and heroes 1-3; these keys only make heroes 4-6 defend)
        else: stats['fled'] += 1
        if sum(gc) == 0 and 'adventurer heaven' not in txt and 'experience points' not in txt: bad += 1; print('FAIL seed', seed, 'won without spoils')
    print('fights: %d run, %s' % (n, stats))
    if stats['fled'] or stats['timeout']:            # (no R is ever pressed: an undecided fight means the script got stuck, as it did at the round's Y-N question)
        bad += 1; print('FAIL: fights that did not finish:', stats)
    # example screens: the opening screen, one round, the spoils
    run_fight(7, ['F', 'A', 'A', 'A', 'B', 'D', ' ', 'Y'], tag='a', shots=(1, 2, 3, 4, 5, 6, 8, 12), under=0, part=2)
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
