#!/usr/bin/env python3
"""UI proposal: renders the new font sheet and three whole-screen mockups (build/ui_font.png, build/ui_guild.png, build/ui_street.png, build/ui_dungeon.png).
The pictures / views in the middle are the real ones from the headless simulator; everything around them is the proposal, drawn with tools/btfont.py.
Screen = 320 x 256 in the game's four logical colours: 0 black, 1 red, 2 blue, 3 white.  Text x positions are multiples of 4 pixels (a screen byte), y is free."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btfont, sim_bt, loc_test, dungeon_test
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build')
PAL = [(0, 0, 0), (221, 0, 0), (0, 0, 221), (255, 255, 255)]
K, R, U, W = 0, 1, 2, 3

def save(img, name, scale=3):
    a = np.array(PAL, np.uint8)[img]
    Image.fromarray(a).resize((img.shape[1] * scale, img.shape[0] * scale), Image.NEAREST).save(os.path.join(B, name))

def glyph(img, x, y, ch, col, shadow=None):
    g = btfont.GLYPH.get(ch, btfont.GLYPH['?'])
    for dy, row in enumerate(g):
        for dx in range(8):
            if row >> (7 - dx) & 1:
                if shadow is not None and 0 <= y + dy + 1 < img.shape[0] and x + dx + 1 < img.shape[1]: img[y + dy + 1, x + dx + 1] = shadow
    for dy, row in enumerate(g):
        for dx in range(8):
            if row >> (7 - dx) & 1 and 0 <= y + dy < img.shape[0] and 0 <= x + dx < img.shape[1]: img[y + dy, x + dx] = col

def text(img, x, y, s, col=W, shadow=None, step=8):
    for i, ch in enumerate(s): glyph(img, x + i * step, y, ch, col, shadow)

# ---- proportional text: each glyph is trimmed to its ink columns, advance = ink width + 1 pixel, space = 3, a few kerning pairs pull 1 pixel closer ----
_ink = btfont.ink
def pwidth(s):
    t = 0
    for i, ch in enumerate(s):
        lo, hi = _ink(ch); t += hi - lo + 2
        if i: t += btfont.pair_adj(s[i - 1], ch)
    return max(t - 1, 0)
def ptext(img, x, y, s, col=W, shadow=None):
    prev = ''
    for ch in s:
        if prev: x += btfont.pair_adj(prev, ch)
        if ch != ' ':
            lo, _ = _ink(ch); glyph(img, x - lo, y, ch, col, shadow)
        lo, hi = _ink(ch); x += hi - lo + 2; prev = ch
    return x
def pwrap(s, width):
    out = ['']
    for word in s.split(' '):
        t = (out[-1] + ' ' + word) if out[-1] else word
        if pwidth(t) > width and out[-1]: out.append(word)
        else: out[-1] = t
    return out

def rect(img, x0, y0, x1, y1, col): img[y0:y1 + 1, x0:x1 + 1] = col

def frame(img, x0, y0, x1, y1):
    """a 5-pixel frame: white outer line, a 3-pixel red band with white studs every 16 pixels, white inner line; a stepped corner block"""
    rect(img, x0, y0, x1, y1, W); rect(img, x0 + 1, y0 + 1, x1 - 1, y1 - 1, R); rect(img, x0 + 4, y0 + 4, x1 - 4, y1 - 4, K)
    rect(img, x0 + 1, y0 + 1, x1 - 1, y1 - 1, R)
    rect(img, x0 + 4, y0 + 4, x1 - 4, y1 - 4, W); rect(img, x0 + 5 - 1 + 1, y0 + 5, x1 - 5, y1 - 5, K) if False else None
    img[y0 + 4:y1 - 3, x0 + 4:x1 - 3] = W
    # inner line is 1 px wide: clear the interior again (the caller draws content over a black interior)
    img[y0 + 5:y1 - 4, x0 + 5:x1 - 4] = K
    for x in range(x0 + 8, x1 - 8, 16): img[y0 + 2, x:x + 2] = W; img[y1 - 2, x:x + 2] = W
    for y in range(y0 + 8, y1 - 8, 16): img[y:y + 2, x0 + 2] = W; img[y:y + 2, x1 - 2] = W
    for cx, cy in ((x0, y0), (x1 - 4, y0), (x0, y1 - 4), (x1 - 4, y1 - 4)):
        img[cy:cy + 5, cx:cx + 5] = W; img[cy + 1:cy + 4, cx + 1:cx + 4] = R; img[cy + 2, cx + 2] = W

def chrome(img):
    """one frame for the whole play area: an outer border (5 px) and a single divider between the view and the message panel, built as ONE shape - a red band with a white
    outline on every side that touches black - so the joins at the top and bottom merge, studs on the bands every 16 px"""
    S = np.zeros((256, 320), bool)
    S[11:16, 3:317] = True; S[192:197, 3:317] = True; S[11:197, 3:8] = True; S[11:197, 312:317] = True      # outer border
    S[11:197, 186:191] = True                                                                              # divider
    edge = np.zeros_like(S)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)): edge |= S & ~np.roll(np.roll(S, dy, 0), dx, 1)
    img[S] = R; img[edge] = W
    for x in range(24, 312, 16):
        if not 180 < x < 196: img[13, x] = W; img[194, x] = W
    for y in range(24, 190, 16): img[y, 5] = W; img[y, 314] = W; img[y, 188] = W

def header(img, name, prop=False):
    n = pwidth(name) if prop else len(name) * 8; x = (320 - n) // 2 // 4 * 4
    rect(img, 8, 5, x - 8, 5, W); rect(img, 8, 7, x - 8, 7, R)
    rect(img, x + n + 8, 5, 311, 5, W); rect(img, x + n + 8, 7, 311, 7, R)
    (ptext(img, x, 1, name, W) if prop else text(img, x, 1, name, W))

def bar(img, x, y, w, frac, col):
    rect(img, x, y, x + w - 1, y + 5, W); rect(img, x + 1, y + 1, x + w - 2, y + 4, K)
    n = int((w - 2) * frac + .5)
    if n: rect(img, x + 1, y + 1, x + n, y + 4, col)

HEROES = [('BRIAN THE FIST', 'Pa', 3, 30, 30, 0), ('EL CID', 'Ba', 2, 20, 20, 0), ('SAMSON', 'Wa', 3, 28, 28, 0),
          ('MARKUS', 'Ro', 4, 24, 24, 0), ('MERLIN', 'Co', 9, 9, 16, 20), ('OMAR', 'Ma', 9, 20, 20, 14)]
def roster(img, hp_cur=None, prop=False):
    text(img, 8, 199, 'Name', R); text(img, 136, 199, 'Cl', R); text(img, 160, 199, 'AC', R); text(img, 188, 199, 'Hits', R); text(img, 272, 199, 'Spell', R) if False else None
    text(img, 252, 199, 'Spell pts', R) if False else None
    y = 208
    for i, (nm, cl, ac, hp, mhp, sp) in enumerate(HEROES):
        yy = y + i * 8
        (ptext(img, 8, yy, nm.title(), W) if prop else text(img, 8, yy, nm, W))
        text(img, 140, yy, cl, W); text(img, 164, yy, '%2d' % (10 - i % 3), W)
        text(img, 188, yy, '%3d' % hp, W); bar(img, 216, yy + 1, 44, hp / mhp, R)
        if sp: text(img, 264, yy, '%2d' % sp, W); bar(img, 284, yy + 1, 32, sp / 20, U)
        else: text(img, 264, yy, ' -', W)

def screen(view, head, lines, legend=True, prop=False):
    img = np.zeros((256, 320), np.uint8)
    header(img, head, prop)
    chrome(img)                               # the view: 176 x 176 at (8, 16); the message panel: text from x = 192
    img[16:192, 8:184] = view
    if prop: lines = pwrap(' '.join(lines), 118)                        # 1 pixel inside the frame on each side: x 193..310
    for i, l in enumerate(lines[:22]):
        (ptext(img, 193, 17 + i * 8, l, W) if prop else text(img, 192, 16 + i * 8, l, W))
    roster(img, prop=prop)
    return img

def wrap_text(s, w=15):
    out = ['']
    for word in s.split(' '):
        if len(out[-1]) + len(word) + (1 if out[-1] else 0) > w: out.append(word)
        else: out[-1] = (out[-1] + ' ' + word).strip()
    return out

def sheet():
    img = np.zeros((256, 320), np.uint8)
    text(img, 8, 4, 'The Bard\'s Tale - font sheet', W, R)
    for i in range(95):
        text(img, 8 + (i % 32) * 9 // 1 if False else 8 + (i % 30) * 10, 24 + (i // 30) * 12, chr(32 + i), W)
    for i, l in enumerate(['Thou art in the Guild of Adventurers.', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789 .,;:!?\'"()[]-+*/=<>&%#@$',
                           'You face death itself, in the form of:', '3 Kobolds, 2 Wolves and a Sorcerer', 'Hail, Brian the Fist!  Gold: 4,210']):
        text(img, 8, 86 + i * 12, l, W if i else R)
    text(img, 8, 176, 'Header style (shadow):', W); text(img, 8, 190, 'Garth\'s Shoppe', W, R); text(img, 160, 190, 'Skara Brae', W, R)
    text(img, 8, 208, 'Highlight colours: ', W); text(img, 160, 208, '(B)uy', R); text(img, 208, 208, '(S)ell', U); text(img, 264, 208, '(E)xit', W)
    return img

def sheet_prop():
    """the proportional face only: every line is proportional (kerned), no shadow"""
    img = np.zeros((256, 320), np.uint8)
    ptext(img, 8, 4, "The Bard's Tale", W); rect(img, 8, 14, 311, 14, R)
    y = 22
    for l in ['ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789  .,;:!?\'"()[]-+*/=<>&%#@$', '',
              'Thou art in the Guild of Adventurers.', 'You face death itself, in the form of:', '3 Kobolds, 2 Wolves and a Sorcerer',
              'Hail, Brian the Fist!  Gold: 4,210', "Garth's Shoppe - Skara Brae - Tarjan", '',
              'illicit minimum nnnooo llliii HOMINID', 'AVATAR Tarjan Yoyo Wolves Type Fly.', 'Hit points: 30/30   AC: 10   Level 3']:
        ptext(img, 8, y, l, W); y += 12
    return img

def main():
    os.makedirs(B, exist_ok=True)
    save(sheet(), 'ui_font.png', 3)
    # real pictures / views from the simulator
    t = sim_bt.BT(); sim_bt.run_program(t, [' ']); guild = t.decode()[16:192, 8:184].copy()
    t = sim_bt.BT(); sim_bt.run_program(t, [' ', 'E']); street = t.decode()[16:192, 8:184].copy()
    t = dungeon_test.dun_machine(2)
    for nm, v in (('dx', 20), ('dy', 10), ('dface', 0), ('dlight', 5)): t.poke(nm, v)
    t.call(t.L['DVIEW']); dung = t.decode()[16:192, 8:184].copy()
    save(screen(guild, 'The Guild', wrap_text('Thou art in the Guild of Adventurers. Wilt thou (C)reate a character, (R)emove one, or (E)xit?')), 'ui_guild.png')
    save(screen(street, 'Skara Brae', wrap_text('You face east, in the city of Skara Brae.')), 'ui_street.png')
    save(screen(dung, 'The Cellars', wrap_text('There are stairs here, going up. Do you wish to take them? [Y-N]')), 'ui_dungeon.png')
    g = 'Thou art in the Guild of Adventurers. Wilt thou (C)reate a character, (R)emove one, or (E)xit?'
    save(screen(guild, 'The Guild', [g], prop=True), 'ui_guild_prop.png')
    save(screen(dung, 'The Cellars', ['There are stairs here, going up. Do you wish to take them? [Y-N]'], prop=True), 'ui_dungeon_prop.png')
    save(sheet_prop(), 'ui_font_prop.png')
    print('wrote build/ui_font.png ui_guild.png ui_street.png ui_dungeon.png')
if __name__ == '__main__': main()
