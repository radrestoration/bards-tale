#!/usr/bin/env python3
"""The C64 intro's animation, music and timing, taken from the real EA2.PRG run in tools/sim6502 (the intro code itself is not re-implemented).

capture() runs EA2 ($4000) and records, in real C64 time (NTSC, 60 Hz frames):
  * every change of the picture (bitmap $2000, screen RAM $0400, colour RAM $D800 at the wait loop $410E) -> a list of
    (frame, state id); states are the distinct pictures (55 + the first one),
  * every SID register write ($D400-$D418) with its frame (the intro's jingle),
over one full pass of the loop (the intro repeats forever after the first pass).
Timing: the sim shortens the delay loop at $4112; the real loop's cycle count is measured once (calibrate()) and added back.
usage: btanim.py        prints a summary (cached in build/data/intro_capture.pkl)"""
import os, sys, pickle, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc64
from sim6502 import CPU

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(R, 'build', 'data', 'intro_capture.pkl')
NTSC_HZ = 1022727.0
FRAME = NTSC_HZ / 60.0                       # cycles per 60 Hz frame (the game's music tick)

def _cpu():
    d = btc64.Disc(); f = d.files['EA2.PRG'][0]
    c = CPU(); c.m[0x4000:0x4000 + len(f) - 2] = f[2:]; c.pc = 0x4000; c.sp = 0xFD
    return c

def calibrate():
    """cycles of one unshortened pass of the wait loop $410E -> $410E (no key: $2A = 0)"""
    c = _cpu(); last = None; seen = 0
    while seen < 3:
        c.step()
        if c.pc == 0x410E:
            seen += 1
            if seen == 2: last = c.cycles
            if seen == 3: return c.cycles - last
    raise RuntimeError

GAP = 4000                                   # cycles without a screen write = the end of a draw burst (a blit of 60 cells takes ~15000, a wipe step one frame)

def capture(force=False):
    """one pass of the loop, one sample at the end of every burst of screen writes (never a half-drawn blit):
    {'frames': [(frame, state id)] (frame = 60 Hz frame of the burst's last write, 0 = the first), 'states': [10000-byte screens],
     'sid': [(frame, reg, value)], 'period': frames in a pass}"""
    if not force and os.path.exists(CACHE): return pickle.load(open(CACHE, 'rb'))
    loop = calibrate()
    c = _cpu(); short = 0; sid = []; first = [None]; lastw = [None]; dirty = [False]; bstart = [None]; nextf = [0]
    def wr(a, v):
        if 0x2000 <= a < 0x3F40 or 0x400 <= a < 0x7E8 or 0xD800 <= a < 0xDBE8:
            now = c.cycles + short
            if not dirty[0]: bstart[0] = now
            lastw[0] = now; dirty[0] = True
            if first[0] is None: first[0] = lastw[0]
    c.write_hooks.append(wr)
    c.write_hooks.append(lambda a, v: sid.append((c.cycles + short, a - 0xD400, v)) if 0xD400 <= a <= 0xD418 else None)
    states = {}; frames = []; last = None
    PERIOD = 59.30 * NTSC_HZ                                   # (the loop restarts when the first screen is drawn again: measured)
    def snap(t):
        nonlocal last
        m = bytes(c.m[0x2000:0x3F40]) + bytes(c.m[0x400:0x7E8]) + bytes(c.m[0xD800:0xDBE8])
        h = hashlib.md5(m).digest()
        if h != last:
            if h not in states: states[h] = (len(states), m)
            frames.append((int(t // FRAME), states[h][0])); last = h
    while True:
        c.step()
        if c.pc == 0x4112 and c.m[0x2A] == 0: c.x = 1; c.y = 1; short += loop - 10
        if dirty[0] and c.cycles + short - bstart[0] > 3 * FRAME and c.cycles + short - lastw[0] <= GAP:
            t = c.cycles + short - first[0]                       # inside a long burst (a wipe: its steps are meant to be seen): one sample per frame
            if t >= nextf[0] * FRAME: nextf[0] = int(t // FRAME) + 1; snap(t)
        if dirty[0] and c.cycles + short - lastw[0] > GAP:
            dirty[0] = False
            t = lastw[0] - first[0]
            snap(t); nextf[0] = int(t // FRAME) + 1
            if t > PERIOD + NTSC_HZ: break
    out = dict(frames=frames, states=[m for _, (i, m) in sorted(states.items(), key=lambda kv: kv[1][0])],
               sid=[(int((t - first[0]) // FRAME), r, v) for t, r, v in sid if t >= first[0]], loop=loop)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    pickle.dump(out, open(CACHE, 'wb'))
    return out

if __name__ == '__main__' and len(sys.argv) == 1 or '-f' in sys.argv:
    d = capture(force='-f' in sys.argv)
    print('wait-loop pass: %d cycles = %.3f s NTSC' % (d['loop'], d['loop'] / NTSC_HZ))
    print('states', len(d['states']), 'changes', len(d['frames']), 'sid writes', len(d['sid']))
    print([(f, s) for f, s in d['frames'][:60]])


# ======================================================================================================================================
# The BBC program: the loop as timed ops over the 25 x 40 cell screen.  A cell is the 16 Mode 1 bytes of 4 C64 pixels (8 BBC pixels) x 8 lines: byte column A (8 lines)
# then byte column B.  Tiles: 8 bytes, either 2 bits per C64 pixel (doubled to 2 BBC pixels: the pictures) or 1 bit per BBC pixel (text in the game's font, white).
# ======================================================================================================================================
import collections
import numpy as np
import btintro, btfont, btlz

PERIOD = 3561                        # frames in one pass of the loop (the next pass's first wipe starts here)
PIC_ROWS = range(5, 21); PIC_COLS = range(0, 35)
LOGO_X0, LOGO_W = 8, 20              # the logo's cells (rows 0-1)
TEXT_ROWS = (22, 23, 24)
SPEED = 1.25                         # the animation runs this much faster than the C64's (the user found the C64's pace a bit slow on the BBC); the jingle keeps its tempo
CELL_X0 = 20                         # screen x of cell column 0 (the title is centred: 5 byte columns in)
PIXF = [0x00, 0x03, 0x30, 0x33, 0x0C, 0x0F, 0x3C, 0x3F, 0xC0, 0xC3, 0xF0, 0xF3, 0xCC, 0xCF, 0xFC, 0xFF]
BLANK = bytes(8)

def cs_anim(f): return int(round(f * 100 / 60 / SPEED))

def exp16(t8, mono=False):
    """a tile's 16 screen bytes"""
    if mono: return bytes((v >> 4) * 17 for v in t8) + bytes((v & 15) * 17 for v in t8)
    return bytes(PIXF[v >> 4] for v in t8) + bytes(PIXF[v & 15] for v in t8)

def _lut():
    return np.array([min(range(4), key=lambda j: sum((a - b) ** 2 for a, b in zip(btintro.C64RGB[k], btintro.BBC4[j]))) for k in range(16)], np.uint8)

def to_scr(q):
    """200 x 160 logical colours -> (1000, 8) packed rows (4 pixels per byte, first pixel in the high bits)"""
    out = np.zeros((1000, 8), np.uint8)
    for i in range(1000):
        cy, cx = divmod(i, 40); t = q[cy * 8:cy * 8 + 8, cx * 4:cx * 4 + 4].astype(np.uint8)
        out[i] = t[:, 0] << 6 | t[:, 1] << 4 | t[:, 2] << 2 | t[:, 3]
    return out

def logo_lines(scr):
    """the 16 x 20 bytes of the logo (cells 8..27 of rows 0-1), line y = row y>>3, line y&7"""
    return np.array([[scr[(y >> 3) * 40 + LOGO_X0 + k][y & 7] for k in range(LOGO_W)] for y in range(16)], np.uint8)

# --- text in the game's font -----------------------------------------------------------------------
def text_width(s): return max(sum(btfont.ink(c)[1] - btfont.ink(c)[0] + 2 for c in s) + sum(btfont.pair_adj(a, b) for a, b in zip(s, s[1:])) - 1, 0)

def text_cells(lines):
    """lines: [(cell row, text, x)]; x = ('l', left pixel) or ('c', centre pixel); white, the game's proportional font -> {cell: 8 bytes of 1 bit per pixel}"""
    img = {}
    for row, txt, (how, x) in lines:
        x0 = x if how == 'l' else x - text_width(txt) // 2
        xx = x0
        for i, ch in enumerate(txt):
            if i: xx += btfont.pair_adj(txt[i - 1], ch)
            lo, hi = btfont.ink(ch)
            if ch != ' ':
                for dy, r in enumerate(btfont.GLYPH[ch]):
                    for dx in range(8):
                        if r >> (7 - dx) & 1: img[(row, xx - lo + dx, dy)] = 1
            xx += hi - lo + 2
    cells = {}
    for (row, x, dy) in img:
        cx, bit = divmod(x - CELL_X0, 8)
        assert 0 <= cx <= 34, ('text outside the intro cells', x)
        t = cells.setdefault(row * 40 + cx, bytearray(8)); t[dy] |= 0x80 >> bit
    return {i: bytes(t) for i, t in cells.items()}

LYRICS = [['"The song I sing', 'Will tell the tale', 'Of a cold and wintery day;"'],
          ['"Of castle walls', 'and torchlit halls', 'And a price men had to pay."'],
          ['"When evil fled', 'and brave men bled', 'The Dark one came to stay,"'],
          ['"Till men of old', 'For blood and gold', 'Had rescued Skara Brae."']]
CREDITS = [(22, '(c) 1985'), (23, 'Interplay Productions')]
LYRIC_X = CELL_X0 + 8 * 4           # the C64's lyric block starts at cell column 4, each line one character further in
CREDIT_CX = CELL_X0 + 8 * 19        # the credit text sits between the two logos (cells 8..29)

class Program:
    pass

def build_program():
    d = capture(); lut = _lut(); F = d['frames']
    SC = [to_scr(lut[btintro.colour_index(m)]) for m in d['states']]
    st = lambda f: [s for ff, s in F if ff <= f][-1]
    P = Program(); P.SC = SC; P.F = F
    raw = btintro.title_stream()[1]                            # the loader's screen: character rows 3.. (cells at +40 bytes)
    P.base = np.array([[raw[(i // 40) * 640 + 40 + (i % 40) * 16 + k] for k in range(16)] for i in range(1000)], np.uint8)
    # the text rows: the C64's lettering is replaced by the game's font (the logos stay pictures)
    key = lambda s: tuple(SC[s][i].tobytes() for i in range(880, 1000))
    refs = [st(f) for f in (265, 760, 1370, 1905, 2480)]       # the credits and the four lyrics, each at a settled moment
    cls_of = {key(s): n for n, s in enumerate(refs)}
    assert len(cls_of) == 5
    # the C64 redraws a lyric over a frame or two; a sample in between shows part of the old and the new text: such a state takes the class of the next settled one
    tc = [None] * len(F); nxt = None
    for n in range(len(F) - 1, -1, -1):
        k = key(F[n][1])
        if k in cls_of: nxt = cls_of[k]; tc[n] = nxt
        elif any(any(b) for b in k): tc[n] = nxt
        else: tc[n] = None
    txt = []
    c = text_cells([(r, t, ('c', CREDIT_CX)) for r, t in CREDITS]); cred = {i: (t, True) for i, t in c.items()}
    for i in range(880, 1000):
        if i % 40 <= 7 or i % 40 >= 30:
            if SC[refs[0]][i].any(): cred[i] = (SC[refs[0]][i].tobytes(), False)      # the two logos
    txt.append(cred)
    for ly in LYRICS:
        c = text_cells([(22 + k, t, ('l', LYRIC_X + 8 * k)) for k, t in enumerate(ly)]); txt.append({i: (t, True) for i, t in c.items()})
    P.txt = txt; P.tc = tc
    def cell(fi, i):
        """the content of cell i at timeline entry fi: (8 bytes, mono)"""
        if i >= 880:
            return txt[tc[fi]].get(i, (BLANK, False)) if tc[fi] is not None else (BLANK, False)
        return (SC[F[fi][1]][i].tobytes(), False)
    P.cell = cell
    sA = st(21); sE = st(750)
    P.W = np.array([list(exp16(SC[sA][i].tobytes())) for i in range(1000)], np.uint8)
    P.C = np.array([list(exp16(SC[sE][i].tobytes())) for i in range(1000)], np.uint8)
    P.Wt = SC[sA]; P.Ct = SC[sE]
    ops = []                                                  # (frame, kind, args)
    def wipe(f0, f1, src, tag):
        prev = st(f0 - 1)
        for ff, s in F:
            if f0 <= ff <= f1:
                a, b = SC[prev], SC[s]
                ch = [i for i in range(1000) if i < 880 and not np.array_equal(a[i], b[i])]
                assert ch, (tag, ff)
                par = set()
                for i in ch:
                    for y in range(8):
                        if a[i][y] != b[i][y]: par.add(y & 1)
                assert len(par) == 1, (tag, ff, par)
                cols = [i % 40 for i in ch]
                ops.append((ff, 'wipe', (src, par.pop(), min(cols), max(cols))))
                prev = s
    wipe(3561, 3578, 'W', 'C->W')
    ops = [(f - 3561, k, a) for f, k, a in ops]               # the wipe belongs to the start of the loop
    wipe(732, 750, 'C', 'W->C')
    # logo flips: a 16-entry line map per frame (255 = blank)
    L0 = logo_lines(SC[st(265)]); P.L0 = L0
    srcl = [L0[y].tobytes() for y in range(16)]
    def lmap(s):
        q = logo_lines(SC[s]); m = []
        for y in range(16):
            if not q[y].any(): m.append(255)
            elif q[y].tobytes() in srcl: m.append(srcl.index(q[y].tobytes()))
            else: m.append(-1)
        return m
    P.logo_bad = 0; prevm = None
    for ff, s in F:
        if 22 <= ff <= 264:
            m = lmap(s)
            if -1 in m:
                P.logo_bad += 1; m = [prevm[y] if x == -1 and prevm else (x if x != -1 else 255) for y, x in enumerate(m)]
            ops.append((ff, 'logo', tuple(m))); prevm = m
    ops.append((265, 'logo', tuple(range(16))))
    ops.append((265, 'clear', ()))
    cr = txt[0]
    ops.append((265, 'list', tuple((i, t, mono) for i, (t, mono) in sorted(cr.items()))))
    # everything after the white -> colour wipe: cell differences between consecutive states
    pi = max(n for n, (ff, s) in enumerate(F) if ff < 751)
    for n, (ff, s) in enumerate(F):
        if 751 <= ff < PERIOD:
            ents = [(i,) + cell(n, i) for i in range(1000) if cell(pi, i) != cell(n, i) and i // 40 != 3]
            if ents: ops.append((ff, 'list', tuple(ents)))
            pi = n
    P.ops = sorted(ops, key=lambda o: o[0])
    return P

# --- the model: what the 6502 must do -----------------------------------------------------------------
def apply(scr, op, P):
    k, a = op
    if k == 'wipe':
        src, par, x0, x1 = a; S = P.W if src == 'W' else P.C
        for r in PIC_ROWS:
            for x in range(x0, x1 + 1):
                i = r * 40 + x
                for y in range(par, 8, 2): scr[i][y] = S[i][y]; scr[i][8 + y] = S[i][8 + y]
    elif k == 'logo':
        for y in range(16):
            for kx in range(LOGO_W):
                v = 0 if a[y] == 255 else P.L0[a[y]][kx]; i = (y >> 3) * 40 + LOGO_X0 + kx
                scr[i][y & 7] = PIXF[v >> 4]; scr[i][8 + (y & 7)] = PIXF[v & 15]
    elif k == 'clear':
        for r in TEXT_ROWS:
            for x in range(40): scr[r * 40 + x][:] = 0
    elif k == 'list':
        for i, t, mono in a: scr[i][:] = np.frombuffer(exp16(t, mono), np.uint8)

def model_check(P, verbose=True):
    """run the ops over two loops from the loader's screen and compare with the captured states (cell rows 0-24 except the text rows 3 and 22-24, drawn in the game's font here)"""
    cap = {ff: P.SC[s] for ff, s in P.F}
    st = lambda f: P.SC[[s for ff, s in P.F if ff <= f][-1]]
    scr = P.base.copy(); res = collections.Counter(); ops = P.ops; k = 0
    def cmp(model, ref, f, tag):
        for i in range(1000):
            if i // 40 == 3 or i // 40 >= 22: continue
            if not np.array_equal(model[i], np.frombuffer(exp16(ref[i].tobytes()), np.uint8)): res[tag] += 1
        res[tag + ' checked'] += 1
    for loop in (0, 1):
        for f in sorted({o[0] for o in ops}):
            while k < len(ops) and ops[k][0] <= f: apply(scr, (ops[k][1], ops[k][2]), P); k += 1
            if loop == 0 and 22 <= f < PERIOD and f in cap: cmp(scr, cap[f], f, 'loop1')
            if loop == 1 and f < 22: cmp(scr, st(PERIOD + f), PERIOD + f, 'wipe2')
            if loop == 1 and f >= 22: break
        if loop == 0: cmp(scr, st(PERIOD - 1), PERIOD - 1, 'end')
        k = 0
    if verbose: print(dict(res))
    return res

# ======================================================================================================================================
# Encoding (what source/intro.s reads)
# ======================================================================================================================================
import music_conv

def sn_stream(P):
    """the jingle: the captured SID writes -> SN76489 bytes per 60 Hz frame through the game's converter model.  The unison of voices 1 and 2 goes on tone channels 0 and 1 and
    is doubled onto channel 2 (louder).  The three channels must be PHASE LOCKED or they interfere (tools: the chip model in NOTES.md showed the loudness swinging by a factor of 2
    with the random phase, a pair sometimes no louder than one): a tone channel's counter keeps running when its period is written, so a silent channel is parked on period 1
    (all counters then run in lockstep) and the real period is written to the three channels back to back when the note starts.  The converter's own channel 3 is silent."""
    d = capture(); regs = [0] * 25; w = collections.defaultdict(list)
    for f, r, v in d['sid']: w[f].append((r, v))
    f0 = min(w); f1 = max(w)
    conv = music_conv.Conv(fmute=True, noise=False); ev = []
    per = [1, 1, 1]; att = [15, 15, 15]
    tone = lambda ch, p: [0x80 | ch << 5 | (p & 15), p >> 4]
    for f in range(f0, f1 + 400):
        for r, v in w.get(f, []): regs[r] = v
        out = conv.frame(regs); items = []; i = 0
        while i < len(out):                                    # -> ('t', ch, period) / ('a', ch, level) for channels 0 and 1
            b = out[i]; ch = (b >> 5) & 3
            if b & 0x10: it = ('a', ch, b & 15); i += 1
            else: it = ('t', ch, (b & 15) | (out[i + 1] & 63) << 4); i += 2
            if ch < 2: items.append(it)
        res = []; written = set()
        def put(ch, p, real=True):                             # (channel 0's bytes are repeated for channel 2)
            res.extend(tone(ch, p))
            if real: per[ch] = p
            if ch == 0: res.extend(tone(2, p))
        for kind, ch, v in items:
            if kind == 't': put(ch, v); written.add(ch)
            else:
                if att[ch] == 15 and v < 15 and ch not in written: put(ch, per[ch]); written.add(ch)       # a note starts: the real period, just before the loudness
                res.append(0x90 | ch << 5 | v)
                if ch == 0: res.append(0x90 | 2 << 5 | v)
                if v == 15 and att[ch] < 15: put(ch, 1, False)                                             # silent: parked on period 1
                att[ch] = v
        if res: ev.append((f, bytes(res)))
    return ev

def encode(P):
    E = Program()
    need = {}                                                  # (8 bytes, mono) -> index, filled in a second pass (normal tiles first, text tiles after: the 6502 tells them apart by the index)
    pic = [r * 40 + x for r in PIC_ROWS for x in PIC_COLS]
    for i in pic: need[(P.Wt[i].tobytes(), False)] = 0; need[(P.Ct[i].tobytes(), False)] = 0
    for o in P.ops:
        if o[1] == 'list':
            for i, t, mono in o[2]: need[(t, mono)] = 0
    need.pop((BLANK, False), None); need.pop((BLANK, True), None)
    normal = sorted(k for k in need if not k[1]); mono = sorted(k for k in need if k[1])
    tl = [BLANK] + [k[0] for k in normal]                      # bank 7 (the pictures' tiles); the text tiles (1 bit per pixel) are a second table in the data image
    tid = {(BLANK, False): (0, 0), (BLANK, True): (0, 0)}
    for n, k in enumerate(normal): tid[k] = (0, 1 + n)
    for n, k in enumerate(mono): tid[k] = (1, n)
    E.mtiles = [k[0] for k in mono]; E.tmono = len(E.mtiles)
    E.picw = [tid[(P.Wt[i].tobytes(), False)][1] for i in pic]; E.picc = [tid[(P.Ct[i].tobytes(), False)][1] for i in pic]
    var = {}
    for o in P.ops:
        if o[1] == 'list':
            for i, t, m in o[2]: var.setdefault((i, tid[(t, m)]), 0)
    E.var = []                                                 # numbered in order of first use (time, then cell): the id deltas of a list are then mostly 1 and the lists pack 3x smaller
    seen = set()
    for o in P.ops:
        if o[1] == 'list':
            for i, t, m in sorted(o[2]):
                v = (i, tid[(t, m)])
                if v not in seen: seen.add(v); E.var.append(v)
    vid = {v: n for n, v in enumerate(E.var)}
    lists = {}; ops = []; lmaps = {}
    for f, k, a in P.ops:
        if k == 'list':
            key = tuple(sorted(vid[(i, tid[(t, m)])] for i, t, m in a))
            lists.setdefault(key, len(lists)); ops.append((cs_anim(f), 'list', lists[key]))
        elif k == 'logo':
            lmaps.setdefault(a, len(lmaps)); ops.append((cs_anim(f), 'logo', lmaps[a]))
        else: ops.append((cs_anim(f), k, a))
    t265 = cs_anim(265)                                        # the jingle keeps its own tempo, starting with the credits
    for f, b in sn_stream(P): ops.append((t265 + int(round((f - 265) * 100 / 60)), 'mus', b))
    ops.append((cs_anim(PERIOD), 'end', ()))
    E.tiles = tl; E.lists = list(lists); E.lmaps = list(lmaps); E.tid = tid
    lb = bytearray(); lptr = []
    for key in E.lists:
        lptr.append(len(lb)); last = -1
        for v in key:
            g = v - last
            while g > 254: lb.append(255); g -= 254
            lb.append(g); last = v
        lb.append(0)
    E.listbytes = bytes(lb); E.listptr = lptr
    KIND = {'end': 0, 'wipe': 1, 'logo': 2, 'clear': 3, 'list': 4, 'mus': 5}
    ob = bytearray(); t = 0; E.final = []
    for cs, k, a in sorted(ops, key=lambda o: (o[0], 0 if o[1] == 'end' else 1)):
        E.final.append((cs, k, a))
        dt = cs - t; t = cs; ob += bytes([dt & 255, dt >> 8, KIND[k]])
        if k == 'wipe': src, par, x0, x1 = a; ob += bytes([0 if src == 'W' else 1, par, x0, x1])
        elif k in ('logo', 'list'): ob += bytes([a])
        elif k == 'mus': ob += bytes([len(a)]) + a
    E.opbytes = bytes(ob); E.nops = len(ops)
    return E

def sizes(E):
    tb = b''.join(E.tiles)
    print('tiles', len(E.tiles), '+ text tiles', len(E.mtiles), len(tb), 'packed', len(btlz.pack(tb)))
    print('pic maps', 2 * len(E.picw) * 2, 'variants', len(E.var), len(E.var) * 3, 'lists', len(E.lists), len(E.listbytes),
          'logo maps', len(E.lmaps) * 16, 'ops', len(E.opbytes), 'nops', E.nops)

def emit(E, out):
    """build/data/intro/: tiles.bin (bank 7 image) and the pieces source/intro.s includes"""
    os.makedirs(out, exist_ok=True)
    w = lambda n, b: open(os.path.join(out, n), 'wb').write(bytes(b))
    w('tiles.bin', b''.join(E.tiles)); w('mtiles.bin', b''.join(E.mtiles))
    w('picw_lo.bin', [t & 255 for t in E.picw]); w('picw_hi.bin', [t >> 8 for t in E.picw])
    w('picc_lo.bin', [t & 255 for t in E.picc]); w('picc_hi.bin', [t >> 8 for t in E.picc])
    v0, v1, v2 = bytearray(), bytearray(), bytearray()
    for cell, (mono, t) in E.var:
        cy, cx = divmod(cell, 40)
        v0.append(t & 255); v1.append(cx | (t >> 8 & 3) << 6); v2.append(cy | (t >> 10 & 1) << 5 | mono << 7)
        assert t >> 8 <= 7 and cx < 64 and cy < 32 and (not mono or t < 256)
    w('var0.bin', v0); w('var1.bin', v1); w('var2.bin', v2)
    w('lists.bin', E.listbytes); w('ops.bin', E.opbytes)
    w('lmaps.bin', [b for m in E.lmaps for b in m])
    w('logo0.bin', b''.join(bytes(r) for r in E.L0))
    inc = ['; generated by tools/btanim.py - do not edit',
           'NVAR = %d' % len(E.var), 'NLISTS = %d' % len(E.lists), 'NLMAPS = %d' % len(E.lmaps), 'NTILES = %d' % len(E.tiles),
           'IDLMAP = %d' % E.lmaps.index(tuple(range(16))),
           'LISTPTR: .word ' + ','.join('LISTS+%d' % o for o in E.listptr)]
    open(os.path.join(out, 'intro.inc'), 'w').write('\n'.join(inc) + '\n')

if __name__ == '__main__':
    if '-m' in sys.argv: P = build_program(); model_check(P); print('logo lines unmatched frames', P.logo_bad)
    if '-e' in sys.argv: P = build_program(); E = encode(P); sizes(E)
    if '-o' in sys.argv:
        P = build_program(); E = encode(P); E.L0 = P.L0
        emit(E, os.path.join(R, 'build', 'data', 'intro')); sizes(E)
