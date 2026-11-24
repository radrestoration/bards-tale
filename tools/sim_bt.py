"""Headless BBC Master harness for the Bard's Tale demo: main RAM, shadow RAM (ACCCON.X swaps &3000-&7FFF),
sideways banks (ROMSEL), the images from build/.  Built on sim6502.py (from the PETSCII Robots BBC port)."""
import os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim6502 import CPU
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'build')

def labels(bdir=B):
    d = {}
    for l in open(os.path.join(bdir, 'bt.dbg')):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if f.get('type') == 'lab' and 'val' in f: d[f['name'].strip('"')] = int(f['val'], 16)
    for l in open(os.path.join(ROOT, 'source', 'defs.s')):          # equates (zero page etc.)
        m = re.match(r'^(\w+)\s*=\s*\$([0-9A-Fa-f]+)', l)
        if m: d.setdefault(m.group(1), int(m.group(2), 16))
    for l in open(os.path.join(B, 'data', 'bank4.inc')):             # bank 4's tail: the fight's hit point buffer
        m = re.match(r'^(GHP|B4_\w+)\s*=\s*\$([0-9A-Fa-f]+)', l)
        if m: d.setdefault(m.group(1), int(m.group(2), 16))
    return d

DEFAULT_KEYFILTER = None      # (dungeon tests: no_stairs, below)
class BT:
    def __init__(self, real=False, fov=False):
        """real=True: the shipped build with the game's own text engine drawing on the screen; real=False (the default): the legacy test build (-D LEGACY, build/legacy), where the
        engine's entry points are replaced by the VDU text model and the old column-wrap text path is used, so tests can read text"""
        self.keyfilter = DEFAULT_KEYFILTER
        self.real_text = real; self.bdir = B if real else os.path.join(B, 'legacy')
        self.cpu = CPU(); self.L = labels(self.bdir); m = self.cpu.m
        for off, name in ((0x0E00, 'bt-low.bin'), (0x3000, 'bt-mid.bin'), (0x6000, 'bt-city.bin')):   # the city overlay is what *LOAD CITY 6000 brings in
            b = open(os.path.join(self.bdir, name), 'rb').read(); m[off:off + len(b)] = b
        self.banks = {n: bytearray(0x4000) for n in range(16)}
        for n, p in ((4, 'data/bank4.bin'), (5, 'data/bank5.bin'), (6, os.path.join(self.bdir, 'bank6full.bin'))):      # bank 6 = the data + the fight overlay (join_bank6.py)
            b = open(p if os.path.isabs(p) else os.path.join(B, p), 'rb').read(); self.banks[n][:len(b)] = b
        p9 = os.path.join(self.bdir, 'bt-p9.bin')                    # the code of &0900-&0AFF (the loader copies it there from !BOOT)
        if os.path.exists(p9): b = open(p9, 'rb').read(); m[0x0900:0x0900 + len(b)] = b
        ini = os.path.join(self.bdir, 'bt-init.bin')                 # INIT's one-shot part (the loader copies it to page 4 from !BOOT)
        if os.path.exists(ini): b = open(ini, 'rb').read(); m[0x0400:0x0400 + len(b)] = b
        mus = os.path.join(self.bdir, 'bt-mus.bin')                  # the music (snd.s), *SRLOAD MUS B800 7 at boot
        if os.path.exists(mus): b = open(mus, 'rb').read(); self.banks[7][0x3800:0x3800 + len(b)] = b
        self.andy = bytearray(0x1000); self.andy_in = False                       # ANDY: the loader unpacks the text of segment STRA to &8000 (bt-andy.bin)
        an = os.path.join(self.bdir, 'bt-andy.bin')
        if os.path.exists(an): b = open(an, 'rb').read(); self.andy[0:len(b)] = b
        an = os.path.join(self.bdir, 'bt-andy2.bin')                                 # (and &8900: segment STRK)
        if os.path.exists(an): b = open(an, 'rb').read(); self.andy[0x900:0x900 + len(b)] = b
        self.rom = 0; self.shadow = bytearray(0x5000); self.x = 0; m[0xF4] = 4       # the OS's copy of the current ROM bank (the text engine restores it)
        self.cpu.write_hooks.append(self._hook)
        self.cpu.m[0xC000:0xE000] = b'\xEA' * 0x2000                                # (reads there see ROM, not zeros)
        self.select_bank(4)
        h = open(os.path.join(B, 'data', 'heroes.bin'), 'rb').read(); m[0x0500:0x0500 + len(h)] = h        # the initial party (the loader unpacks it there from !BOOT)
        if fov: self.install_fov()
        self.cpu.m[self.L['encon']] = 0              # no random encounters unless a test asks for them
        if 'cspeed' in self.L: self.cpu.m[self.L['cspeed']] = 0xFF   # the pause after each action of a round (fight.s PACE reads keys): off unless a test sets a speed
        # (not a trap at PACE: the fight overlay and the city overlay share &6000-&7FFF, a trap there would also hit the city's code)
        self.cpu.m[self.L['sprbank']] = 4           # INIT sets this in the real game (direct calls skip INIT)
    def install_fov(self):
        """put the fight overlay at $6000 (what the game's OVLIN does): tests that call the overlay's routines directly need it; tests that go through FIGHT / the dungeon do not"""
        src = int(re.search(r'FOV_SRC = \$([0-9A-Fa-f]+)', open(os.path.join(B, 'data', 'font.inc')).read()).group(1), 16)
        import btlz
        z = bytes(self.banks[6][src - 0x8000:]) if self.rom != 6 else bytes(self.cpu.m[src:0xC000])        # (the overlay is stored packed in bank 6)
        fov = btlz.unpack(z)
        self.cpu.m[0x6000:0x6000 + len(fov)] = fov
        self.cpu.m[0x6000 + len(fov):0x7F00] = bytes(0x1F00 - len(fov))      # its variables (segment BSSF, right after it) start at zero: OVLIN clears them
        return self
    def select_bank(self, n):
        """ROMSEL: bank n & 15 at &8000-&BFFF; bit 7 = ANDY (4 KB of private RAM) over &8000-&8FFF (Master Reference Manual F.2-1)"""
        m = self.cpu.m
        if self.andy_in: self.andy[:] = m[0x8000:0x9000]; self.banks[self.rom][0x1000:] = m[0x9000:0xC000]
        else: self.banks[self.rom][:] = m[0x8000:0xC000]
        self.rom = n & 15; self.andy_in = bool(n & 0x80)
        m[0x8000:0xC000] = self.banks[self.rom]
        if self.andy_in: m[0x8000:0x9000] = self.andy
    def _hook(self, a, v):
        if 0xC000 <= a < 0xE000: self.cpu.m[a] = 0xEA; return    # the MOS's VDU code: HAZEL is not paged in while the game runs (ACCCON.Y clear, Master Reference Manual F.2-3) - writes are lost
        if a == 0xFE30: self.select_bank(v & 0x8F)
        elif a == 0xFE34:
            x = (v >> 2) & 1
            if x != self.x:
                m = self.cpu.m; main = bytes(m[0x3000:0x8000]); m[0x3000:0x8000] = self.shadow; self.shadow[:] = main; self.x = x
    def call(self, addr, a=0, x=0, y=0, maxcyc=20_000_000):
        c = self.cpu; sentinel = 0xFFF0
        c.a, c.x, c.y = a, x, y
        c.push((sentinel - 1) >> 8); c.push((sentinel - 1) & 0xFF); c.pc = addr; c.i = 0
        start = c.cycles
        while c.pc != sentinel:
            c.step()
            if c.cycles - start > maxcyc: raise RuntimeError('runaway at $%04X' % c.pc)
        assert self.x == 0, 'returned with the shadow screen still paged in'
        return c.cycles - start
    def attach_vdu(self):
        """route OSWRCH / OSNEWL / OSBYTE to a VDU text model so single routines can be called directly"""
        v = VDU(); c = self.cpu
        for a, f in ((0xFFEE, lambda cc: v.put(cc.a)), (0xFFE7, lambda cc: (v.put(10), v.put(13))), (0xFFF4, lambda cc: None),
                     (self.L['WRCH'], lambda cc: v.put(cc.a)), (self.L['NEWL'], lambda cc: (v.put(10), v.put(13)))):
            c.traps[a] = f; c.m[a] = 0x60
        return v
    def peek(self, name): return self.cpu.m[self.L[name]]
    def poke(self, name, v): self.cpu.m[self.L[name]] = v
    def screen(self):
        return bytes(self.shadow if self.x == 0 else self.cpu.m[0x3000:0x8000])
    def decode(self, cols=40, rows=32):
        s = self.screen(); img = np.zeros((rows * 8, cols * 8), np.uint8)
        for r in range(rows):
            for c in range(cols):
                base = (r * cols + c) * 16
                for half in (0, 1):
                    for y in range(8):
                        b = s[base + half * 8 + y]
                        for p in range(4):
                            img[r * 8 + y, c * 8 + half * 4 + p] = (((b >> (7 - p)) & 1) << 1) | ((b >> (3 - p)) & 1)
        return img

class Stop(Exception): pass

class VDU:
    """Minimal model of the OS text output in a 40 x 32 mode: windows, cursor, CLS, scrolling, the VDU codes the demo uses."""
    NPARAM = {17: 1, 18: 2, 19: 5, 22: 1, 23: 9, 28: 4, 29: 4, 31: 2}
    def __init__(self):
        self.g = [[' '] * 40 for _ in range(32)]; self.win = (0, 31, 39, 0); self.cx = self.cy = 0
        self.pend = []; self.need = 0; self.bells = 0; self.log = []
        self.pal = {0: 0, 1: 1, 2: 4, 3: 7}          # logical -> BBC physical colour (the game's palette: black, red, blue, white)
    def put(self, b):
        if self.need:
            self.pend.append(b); self.need -= 1
            if not self.need: self.exec_code(self.pend[0], self.pend[1:]); self.pend = []
            return
        if b in self.NPARAM: self.pend = [b]; self.need = self.NPARAM[b]; return
        l, bt, r, t = self.win
        if b == 7: self.bells += 1
        elif b == 8: self.cx = max(l, self.cx - 1)
        elif b == 10: self.lf()
        elif b == 12:
            for y in range(t, bt + 1):
                for x in range(l, r + 1): self.g[y][x] = ' '
            self.cx, self.cy = l, t
        elif b == 13: self.cx = l
        elif b == 26: self.win = (0, 31, 39, 0); self.cx = self.cy = 0
        elif b >= 32:
            if self.cx > r: self.cx = l; self.lf()          # lazy wrap: a full line wraps when the next character comes (as the game's own text engine does)
            self.log.append(chr(b))
            self.g[self.cy][self.cx] = chr(b); self.cx += 1
    def lf(self):
        l, bt, r, t = self.win
        if self.cy < bt: self.cy += 1
        else:
            for y in range(t, bt):
                for x in range(l, r + 1): self.g[y][x] = self.g[y + 1][x]
            for x in range(l, r + 1): self.g[bt][x] = ' '
    def exec_code(self, c, p):
        if c == 19: self.pal[p[0] & 3] = p[1] & 7
        elif c == 28: self.win = (p[0], p[1], p[2], p[3]); self.cx, self.cy = p[0], p[3]
        elif c == 31:
            self.cx = self.win[0] + p[0]; self.cy = self.win[3] + p[1]
        elif c == 22: self.__init__()
    def transcript(self): return ''.join(self.log)
    def text(self, x0, y0, x1, y1): return [''.join(self.g[y][x0:x1 + 1]).rstrip() for y in range(y0, y1 + 1)]

def run_program(t, keys, maxsteps=400_000_000, start=None, files=None, disc_error=None):
    """Run from START with OS traps: OSWRCH -> VDU model, OSRDCH/OSNEWL.  `keys`: characters, or callables(t) that poke state and return a key.
    Stops when the keys run out (the next OSRDCH).  Returns the VDU model."""
    c = t.cpu; v = VDU(); ks = list(keys)
    def wrch(c): v.put(c.a)
    def newl(c): v.put(10); v.put(13)
    def filt():                              # t.keyfilter(t, next key) -> a key to deliver first (the next one stays queued), or None
        f = getattr(t, 'keyfilter', None)
        return f(t, ks[0]) if f and ks else None
    def rdch(c):
        if not ks: raise Stop()
        k = filt() or ks.pop(0)
        if callable(k): k = k(t)
        c.a = ord(k); c.c = 0
    v.ticks = 0
    def osbyte(c):
        if c.a == 129:                       # INKEY with a 20 ms timeout: the next key, or a timeout for each ('tick', n) the test queued
            while ks and isinstance(ks[0], tuple) and ks[0][0] == 'tick':
                if ks[0][1] > 0:
                    ks[0] = ('tick', ks[0][1] - 1); v.ticks += 1; c.x = 0; c.y = 0xFF; return
                ks.pop(0)
            if not ks: raise Stop()
            k = filt() or ks.pop(0)
            if callable(k): k = k(t)
            c.x = ord(k); c.y = 0; return
        if c.a == 134:                       # text cursor position, window relative
            c.x = v.cx - v.win[0]; c.y = v.cy - v.win[3]
        elif c.a not in (0, 129): c.x = 0xCA; c.y = 0x55      # (the real OS returns junk in X and Y for OSBYTE calls like 19: code that keeps a counter in X across the call never ends - it hung the game in b-em)
    def oscli(c):          # *LOAD NAME ADDR (into main RAM) / *SRLOAD NAME ADDR BANK (into a sideways bank): DUNnn and SPRk files from build/data
        cmd = bytes(t.cpu.m[c.x | c.y << 8:][:60]).split(b'\r')[0].decode()
        p = cmd.split(); name = p[1].upper() if len(p) > 1 else ''
        path = None
        if name == 'CITY': path = os.path.join(t.bdir, 'bt-city.bin')
        elif name.startswith('DUN'): path = os.path.join(B, 'data', 'dun%s.bin' % name[3:])
        elif name.startswith('MON'): path = os.path.join(B, 'data', 'mon%s.bin' % name[3:])
        elif name.startswith('SPR'): path = os.path.join(B, 'data', 'spr%s.bin' % name[3:])
        if name == 'BTPARTY':                                  # the save file: *SAVE name start end / *LOAD name addr; a DOS error goes through BRKV like the real DFS
            m = t.cpu.m; word = lambda i: int(p[i], 16)
            if p[0].upper() == '*SAVE':
                if getattr(v, 'disc_error', None): return fail(c, v.disc_error)
                v.files['BTPARTY'] = bytes(m[word(2):word(3)])
            elif 'BTPARTY' in v.files: m[word(2):word(2) + len(v.files['BTPARTY'])] = v.files['BTPARTY']
            else: return fail(c, 'File not found')
            v.oscli.append(cmd); return
        if path and os.path.exists(path):
            data = open(path, 'rb').read(); addr = int(p[2], 16)
            if p[0].upper() == '*LOAD': t.cpu.m[addr:addr + len(data)] = data
            else:
                bank = int(p[3])
                if t.rom == bank: t.cpu.m[addr:addr + len(data)] = data
                else: t.banks[bank][addr - 0x8000:addr - 0x8000 + len(data)] = data
        v.oscli.append(cmd)
    v.oscli = []; v.files = {} if files is None else files; v.disc_error = disc_error      # files: the disc's save files, kept between runs
    def fail(c, msg):                      # a DOS error: the error block at $0100 (number, text), then the trap's RTS lands on the BRKV vector
        blk = 0x0100; t.cpu.m[blk:blk + len(msg) + 2] = bytes([0]) + msg.encode() + b'\0'
        t.cpu.m[0xFD] = blk & 255; t.cpu.m[0xFE] = blk >> 8
        vec = t.cpu.m[0x202] | t.cpu.m[0x203] << 8
        c.push((vec - 1) >> 8); c.push((vec - 1) & 255)
        v.oscli.append('error: ' + msg)
    traps = [(0xFFEE, wrch), (0xFFE0, rdch), (0xFFE7, newl), (0xFFF4, osbyte), (0xFFF7, oscli)]
    if not t.real_text: traps += [(t.L['WRCH'], wrch), (t.L['NEWL'], newl)]      # the game's text engine -> the VDU text model
    for a, f in traps:
        c.traps[a] = f; c.m[a] = 0x60
    if start is None:
        c.sp = 0xFF; c.pc = t.L['START']; c.i = 0
        ini = os.path.join(t.bdir, 'bt-init.bin')            # (a boot again: INIT back in page 4, as the loader puts it - the game has used page 4 since: ENCBUF, S6BUF)
        if os.path.exists(ini): b = open(ini, 'rb').read(); c.m[0x0400:0x0400 + len(b)] = b
    else:                                    # call a routine: it returns to a trapped sentinel address
        def done(c): raise Stop()
        c.traps[0xFD00] = done; c.m[0xFD00] = 0x60
        c.m[0x1FF] = 0xFC; c.m[0x1FE] = 0xFF; c.sp = 0xFD; c.pc = start; c.i = 0     # RTS pops $FCFF + 1 = $FD00
    try:
        n = 0
        while True:
            c.step(); n += 1
            if n > maxsteps: raise RuntimeError('too many steps')
    except Stop: pass
    return v

def in_routine(t, start, end):
    """is a return address into [start, end) on the 6502 stack (the game is waiting inside that routine)?"""
    m = t.cpu.m; sp = t.cpu.sp
    return any(start <= (m[0x100 + i] | m[0x101 + i] << 8) + 1 < end for i in range(sp + 1, 0xFF))
def no_stairs(t, nxt):
    """key filter: the dungeon's stairs question (C64: asked on arrival and after every step / turn onto stairs) is answered N unless the script's next key is Y / N"""
    if isinstance(nxt, str) and nxt.upper() in ('Y', 'N'): return None
    return 'N' if in_routine(t, t.L['DSTAIRS'], t.L['DTAKE']) else None

class _Both:
    def __init__(self, a, b): self.a = a; self.b = b
    def transcript(self): return self.a.transcript() + self.b.transcript()
def command_and_turn(t, keys, hero=1, after=(' ', ' ')):
    """A fight's command for one hero, then his turn: CMDASK with `keys` (the option key first, e.g. ['C', 'W', 'O', 'H', 'L', '\\r', '2']) records it (nothing happens yet),
    then HACT carries it out (`after`: keys for any prompt on the turn).  The fight overlay must be in (BT(fov=True)).  Returns both transcripts joined."""
    t.poke('fh', hero); t.poke('incombat', 1); t.cpu.m[t.L['cmd'] + hero] = 0
    for g in range(4): t.cpu.m[t.L['gorig'] + g] = g          # (ROUND sets it: the groups' numbers at the start of the round)
    a = run_program(t, keys, start=t.L['CMDASK'])
    t.poke('fh', hero)
    b = run_program(t, list(after), start=t.L['HACT'])
    return _Both(a, b)
