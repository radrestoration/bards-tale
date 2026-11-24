#!/usr/bin/env python3
"""The text engine (source/text.s + the BLIT / WCLS / WSCROLL routines in low.s), pixel exact: the real 6502 code runs in the simulator (no text-model trap) and the screen it
leaves is compared with a reference renderer written here from tools/btfont.py and the rules in text.s's header (windows with a 1-pixel inset, fixed 8-pixel cells,
proportional text with kerning, word wrap by pixel width, scroll, clear, delete)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btfont, bttext, btmap

bad = 0; nchk = 0
def check(c, msg):
    global bad, nchk
    nchk += 1
    if not c: bad += 1; print('FAIL', msg)

class Ref:
    """reference model: a 256 x 320 canvas of logical colours (white text = 3) and the cursor / window state of the engine"""
    def __init__(self):
        self.img = np.zeros((256, 320), np.uint8); self.reset(); self.prop = 0; self.prev = ''; self.ydn = 0
    def reset(self):
        self.wl, self.wb, self.wr, self.wt, self.pad = 0, 31, 39, 0, 0; self.cy = 0; self.cx = 0; self.prev = ''; self.ydn = 0
    def col(self, c): self.cx = c * 8 + self.pad; self.prev = ''
    def cr(self): self.col(self.wl)
    def lf(self):
        self.prev = ''
        if self.cy >= self.wb: self.scroll()
        else: self.cy += 1
    def home(self): self.cy = self.wt; self.cr()
    def scroll(self):
        x0, x1 = self.wl * 8, (self.wr + 1) * 8
        for r in range(self.wt, self.wb): self.img[r * 8:r * 8 + 8, x0:x1] = self.img[(r + 1) * 8:(r + 1) * 8 + 8, x0:x1]
        self.img[self.wb * 8:self.wb * 8 + 8, x0:x1] = 0
    def cls(self):
        self.img[self.wt * 8:(self.wb + 1) * 8, self.wl * 8:(self.wr + 1) * 8] = 0
        if self.ydn == 3 and self.wt + 1 < 32: self.img[(self.wt + 1) * 8, self.wl * 8:(self.wr + 1) * 8] = 0      # line 0 of the row below: where descenders spill
        self.home()
    def window(self, l, b, r, t):
        self.wl, self.wb, self.wr, self.wt, self.pad = l, b, r, t, 1; self.ydn = (3 if t >= 26 else 1) if t == b else 2; self.home()
    def tab(self, x, y): self.col(self.wl + x); self.cy = self.wt + y
    def blit(self, x, clear_w, rows, ink_x):
        y0 = self.cy * 8
        self.img[y0:y0 + 8, x:x + clear_w] = 0
        for dy, row in enumerate(rows):
            for dx in range(8):
                if row >> (7 - dx) & 1 and 0 <= ink_x + dx < 320: self.img[y0 + dy, ink_x + dx] = 3
    def put(self, ch):
        o = ord(ch)
        if ch == '\r': self.cr(); return
        if ch == '\n': self.lf(); return
        if o == 127:
            if self.cx - 8 >= self.wl * 8:
                self.cx -= 8; self.blit(self.cx - self.pad, 8, [0] * 8, self.cx); self.prev = ''
            return
        g = btfont.GLYPH[ch]
        if not self.prop:
            adv, rows = 8, g
        else:
            lo, hi = btfont.ink(ch); adv = hi - lo + 2
            if self.prev:
                adj = btfont.pair_adj(self.prev, ch); self.cx += adj
                if adj > 0: self.img[self.cy * 8:self.cy * 8 + 8, self.cx - 1] = 0          # the column between two stems is cleared too
            rows = [(r << lo) & 255 for r in g]
        lim = (self.wr + 1) * 8 + (0 if self.prop else self.pad)
        if self.cx + adv > lim:
            if self.prop and ch == ' ': return
            self.cr(); self.lf()
        bx = self.cx if self.prop else self.cx - self.pad
        if self.ydn:                                  # one pixel lower; the last row (a descender) spills into line 0 of the row below (ydn 3)
            spill = rows[7]; rows = [0] + list(rows[:7])
        self.blit(bx, adv, rows, self.cx)
        if self.ydn >= 2 and self.cy < 31:
            y0 = (self.cy + 1) * 8
            if self.ydn == 3: self.img[y0, bx:bx + adv] = 0
            for dx in range(8):
                if spill >> (7 - dx) & 1 and 0 <= self.cx + dx < 320: self.img[y0, self.cx + dx] = 3
        self.cx += adv
        self.prev = ch if self.prop else ''
    def puts(self, s):
        for ch in s: self.put(ch)
    def width(self, w):
        t = 0
        for i, ch in enumerate(w):
            lo, hi = btfont.ink(ch); t += hi - lo + 2
            if i: t += btfont.pair_adj(w[i - 1], ch)
        return max(t - 1, 0)
    def pstr(self, s, pwid):
        """PSTR / FLUSHW: words end at a space or CR or after pwid characters; a word that does not fit starts a new line (not one beginning '.' or ',')"""
        i = 0; self.prop = 1
        while i < len(s):
            w = ''
            while i < len(s):
                c = s[i]; i += 1; w += c
                if c in ' \r' or len(w) >= pwid: break
            n = w[:-1] if w[-1] in ' \r' else w
            if w[0] not in '.,':
                lim = (self.wl + pwid) * 8 - self.pad
                if self.cx + self.width(n) > lim: self.put('\r'); self.put('\n')
            for c in w:
                if c == '\r': self.put('\r'); self.put('\n')
                else: self.put(c)
        self.prop = 0

class Dev:
    """the real engine in the simulator"""
    def __init__(self):
        t = self.t = sim_bt.BT(real=True)
        c = t.cpu; self.fwd = []
        c.traps[0xFFEE] = lambda cc: self.fwd.append(cc.a); c.m[0xFFEE] = 0x60       # the real OS: only the forwarded codes arrive here
        c.m[0xF4] = 4
    def put(self, ch): self.t.call(self.t.L['WRCH'], a=ord(ch) if isinstance(ch, str) else ch)
    def puts(self, s):
        for ch in s: self.put(ch)
    def vdu(self, *b):
        for x in b: self.put(x)
    def pstr(self, s, pwid):
        m = self.t.cpu.m; a = 0x0500
        m[a:a + len(s) + 1] = bytes(s, 'latin1') + b'\0'
        m[self.t.L['pS']] = a & 255; m[self.t.L['pS'] + 1] = a >> 8; m[self.t.L['pwid']] = pwid; m[self.t.L['pwid1']] = pwid + 1
        self.t.call(self.t.L['PSTR'])
    def img(self): return self.t.decode()

def same(dev, ref, msg):
    a = dev.img(); b = ref.img
    n = int((a != b).sum())
    check(n == 0, '%s: %d pixels differ' % (msg, n))
    if n:
        ys, xs = np.nonzero(a != b); print('   first at (x %d, y %d), rows %d..%d' % (xs[0], ys[0], ys.min(), ys.max()))

def main():
    # 1. fixed text on the whole screen: tab, a string, wrap at the right edge
    d, r = Dev(), Ref()
    d.vdu(31, 5, 3); r.tab(5, 3)
    s = 'Hello, World! 0123456789 The Bard\'s Tale'; d.puts(s); r.puts(s)
    same(d, r, 'fixed text')
    d.vdu(31, 30, 6); r.tab(30, 6); s = 'wraps around the right edge'; d.puts(s); r.puts(s)
    same(d, r, 'fixed text wrapping at the edge')
    # 2. a window: inset of 1 pixel, CR / LF, tab relative to the window, CLS, scroll past the bottom
    d, r = Dev(), Ref()
    d.vdu(28, 24, 23, 38, 3); r.window(24, 23, 38, 3)
    check(d.fwd == [], 'window codes are not forwarded to the OS: %r' % d.fwd)
    for i in range(24): s = 'line %d of the panel' % i; d.puts(s); d.vdu(13, 10); r.puts(s); r.put('\r'); r.put('\n')
    same(d, r, 'scrolling window');
    d.vdu(31, 2, 4); r.tab(2, 4); d.puts('tab'); r.puts('tab'); same(d, r, 'tab in a window')
    d.vdu(12); r.cls(); same(d, r, 'clear window')
    d.puts('abc'); r.puts('abc'); d.vdu(127, 127); r.put(chr(127)); r.put(chr(127)); d.puts('Z'); r.puts('Z'); same(d, r, 'delete')
    # 3. proportional text with kerning
    d, r = Dev(), Ref()
    d.vdu(28, 24, 23, 38, 3); r.window(24, 23, 38, 3)
    d.t.poke('propf', 1); r.prop = 1
    for s in ('Thou art in the Guild of Adventurers.', 'To Tay AV Wa Ye r. y, Te'):
        d.puts(s); d.vdu(13, 10); r.puts(s); r.put('\r'); r.put('\n')
    same(d, r, 'proportional text and kerning')
    # 4. PSTR: word wrap by pixel width
    texts = ['Thou art in the Guild of Adventurers. Wilt thou (C)reate a character, (R)emove one, or (E)xit?',
             'There are stairs here, going up. Do you wish to take them? [Y-N]',
             "You face death itself, in the form of:\r3 Kobolds, 2 Wolves, and a Sorcerer.",
             'Antidisestablishmentarianism is a word; so is Pneumonoultramicroscopic, wrapped.', 'Hail, Brian the Fist! 4,210 gold.']
    for wide in (0, 1):
        d, r = Dev(), Ref()
        if wide: d.vdu(28, 1, 23, 38, 3); r.window(1, 23, 38, 3); pw = 37
        else: d.vdu(28, 24, 23, 38, 3); r.window(24, 23, 38, 3); pw = 15
        for s in texts: d.pstr(s, pw); d.vdu(13, 10); r.pstr(s, pw); r.put('\r'); r.put('\n')
        same(d, r, 'PSTR word wrap (%s window)' % ('wide' if wide else 'panel'))
        im = d.img(); l8, r8 = (1 if wide else 24) * 8, 39 * 8
        check(not im[:, :l8].any() and not im[:, r8:].any() and not im[:24].any(), 'nothing drawn outside the %s window' % ('wide' if wide else 'panel'))
    # 5. game messages: every location message of the city pool in the panel
    M = btmap.load(); CITY = bttext.pool(M, 'city'); d, r = Dev(), Ref()
    d.vdu(28, 24, 23, 38, 3); r.window(24, 23, 38, 3)
    n = 0
    for i, s in enumerate(CITY[:120]):
        if not s or len(s) > 200: continue
        d.vdu(12); r.cls(); d.pstr(s, 15); r.pstr(s, 15); n += 1
        if i % 15 == 0: same(d, r, 'city message %d' % i)
    same(d, r, 'last city message')
    # 6. one-row windows: the status line (text one pixel lower, nothing spills) and a roster row (descenders spill into the row below; a clear removes them)
    d, r = Dev(), Ref()
    d.vdu(28, 24, 23, 38, 3); r.window(24, 23, 38, 3); d.puts('Row three'); r.puts('Row three')
    before = d.img()[24:32].copy()
    d.vdu(28, 24, 2, 38, 2, 12); r.window(24, 2, 38, 2); r.cls()
    for s in ('North  X 12  Y 5', 'Gypsy jqy'): d.puts(s); r.puts(s); d.vdu(12); r.cls()
    d.puts('East  X 3  Y 40'); r.puts('East  X 3  Y 40')
    same(d, r, 'status line (one pixel lower)')
    check(np.array_equal(d.img()[24:32], before), 'the status line does not touch the row below it')
    check(not d.img()[16].any() and d.img()[17:24].any(), 'status text starts one pixel below the top of its row')
    d, r = Dev(), Ref()
    for row in (26, 27, 31):
        d.vdu(28, 0, row, 39, row, 12); r.window(0, row, 39, row); r.cls()
        d.vdu(31, 1, 0); r.tab(1, 0)
        s = 'Gypsy Jasper Quimby'; d.puts(s); r.puts(s)
        d.vdu(31, 22, 0); r.tab(22, 0); d.puts('pqgjy 30'); r.puts('pqgjy 30')
    same(d, r, 'roster rows with descenders spilling into the next row')
    d.vdu(28, 0, 26, 39, 26, 12); r.window(0, 26, 39, 26); r.cls(); d.puts('Al'); r.puts('Al')
    same(d, r, 'a shorter text after a clear leaves no spilled descenders behind')
    print('text engine: %d checks (%d messages)' % (nchk, n))
    print('FAILURES: %d' % bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
