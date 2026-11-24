#!/usr/bin/env python3
"""The music: (1) the translated player (source/music.s, in build/musplay.bin) against the ORIGINAL C64 player (EA4 $7330-$752B from
the C64 disc) - both run in the simulator, every tick, all twelve tunes: the 25 SID registers, mus_on, and the "last pass over" call
(L4959 / MUS_SONGEND) must be the same;  (2) the 6502 converter (source/musconv.s) against its model (tools/music_conv.py): the SN76489
bytes of every tick, NTSC and PAL tables, filter-routed voice muted and heard.   usage: music_test.py (after make music)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim6502 import CPU
import make_music, music_conv
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

L = {}
for line in open(os.path.join(R, 'build', 'musplay.lbl')):
    _, a, name = line.split(); L[name.lstrip('.')] = int(a, 16)
BIN = open(os.path.join(R, 'build', 'musplay.bin'), 'rb').read()
C64 = make_music.memory()

def call(c, pc, a=0):
    c.a = a; c.sp = 0xFF; c.push(0xFF); c.push(0xFE); c.pc = pc; k = 0
    while c.pc != 0xFFFF:
        c.step(); k += 1
        if k > 200000: raise RuntimeError('no return from $%04X' % pc)

class Orig:
    """the C64 code: EA4 at $4000, SID writes caught; L4959 (the game's end of the song's effect) is a trap"""
    def __init__(s):
        s.c = CPU(); s.c.m[:] = C64; s.sid = [0] * 25; s.ended = 0
        s.c.write_hooks.append(lambda a, v: s.sid.__setitem__(a - 0xD400, v) if 0xD400 <= a <= 0xD418 else None)
        s.c.traps[0x4959] = lambda c: s.__setattr__('ended', s.ended + 1)
    def start(s, kind, k, rep):
        s.c.m[0xE9] = k; call(s.c, 0x74AA if kind == 'travel' else 0x74C0, k)
        if kind == 'travel': s.c.m[0xE7] = rep
    def tick(s): call(s.c, 0x7330)
    def on(s): return s.c.m[0xF6]

class Port:
    """the BBC translation (and the converter): build/musplay.bin at $1100; SN bytes caught at $FE41"""
    def __init__(s, pitch=0, fmute=1):
        s.c = CPU(); s.c.m[0x1100:0x1100 + len(BIN)] = BIN; s.sn = []; s.ended = 0
        s.c.write_hooks.append(lambda a, v: s.sn.append(v) if a == 0xFE41 else None)
        s.c.traps[L['MUS_SONGEND']] = lambda c: s.__setattr__('ended', s.ended + 1)
        s.c.m[L['MUS_PITCH']] = pitch; s.c.m[L['MUS_FMUTE']] = fmute
        call(s.c, L['MUS_SETPITCH'])
    def start(s, kind, k, rep):
        s.c.m[L['mcur']] = k; call(s.c, L['MUSTRAV' if kind == 'travel' else 'MUSCOMB'], k)
        if kind == 'travel': s.c.m[L['mrep']] = rep
    def tick(s): call(s.c, L['MUSFRAME'])
    def convert(s): s.sn = []; call(s.c, L['MUS_CONVERT']); return s.sn
    def sid(s): return list(s.c.m[L['SIDSH']:L['SIDSH'] + 25])
    def on(s): return s.c.m[L['mus_on']]

# (1) the player, tick for tick.  Travel songs: one pass (and song 1 with two, to go through the restart); combat songs: to the end.
for kind, k, rep in [('travel', k, 1) for k in range(6)] + [('travel', 0, 2)] + [('combat', k, 0) for k in range(6)]:
    o, p = Orig(), Port(); o.start(kind, k, rep); p.start(kind, k, rep)
    same = o.sid == p.sid(); t = 0
    while same and (o.on() or p.on()) and t < 40000:
        o.tick(); p.tick(); t += 1
        same = o.sid == p.sid() and o.on() == p.on() and o.ended == p.ended
    print('  %s %d x%d: %d ticks' % (kind, k + 1, rep, t)); check(same and not o.on() and t > 50, '%s song %d (x%d): the translation follows the C64 player (%d ticks, same=%s)' % (kind, k + 1, rep, t, same))
    if kind == 'travel': check(o.ended == p.ended == 1, '%s song %d: the last pass ends the song (%d, %d)' % (kind, k + 1, o.ended, p.ended))

# (2) the converter against its model: every tick's SN bytes
for pitch, fmute, tunes in [(0, 1, range(6)), (0, 0, (1, 3)), (1, 1, (4,))]:
    for kind in ('travel', 'combat'):
        for k in tunes:
            p = Port(pitch, fmute); p.start(kind, k, 1)
            mod = music_conv.Conv(music_conv.PAL if pitch else music_conv.NTSC, bool(fmute))
            same = True; t = 0; wrote = 0
            while p.on() and t < 40000:
                p.tick(); t += 1
                a = p.convert(); b = mod.frame(p.sid()); wrote += len(a)
                if a != b: same = False; print('  tick %d: 6502 %s model %s' % (t, [hex(x) for x in a], [hex(x) for x in b])); break
            check(same and wrote > 20, 'converter = model: %s song %d, %s, filter-routed voice %s (%d ticks, %d bytes)' % (
                kind, k + 1, 'PAL' if pitch else 'NTSC', 'muted' if fmute else 'heard', t, wrote))

# the switches do something: muted vs heard differ on a filter-routed tune (2), not on an unfiltered one (1)
def bytes_of(fmute, k):
    p = Port(0, fmute); p.start('combat', k, 0); out = []
    while p.on(): p.tick(); out += p.convert()
    return out
check(bytes_of(1, 1) != bytes_of(0, 1), 'combat song 2 routes voice 1 to the filter: muting it changes the output')
check(bytes_of(1, 0) == bytes_of(0, 0), 'combat song 1 has no filter routing: the switch changes nothing')
# (3) the GAME's music (bank 7, build/bt-mus.bin from snd.s: music.s and musconv.s with MUSGAME): its player leaves the note number in the frequency register
# (low byte; high byte 1, 0 for a rest) - mapped back through the C64's note table it must equal the original's registers, every tick; its converter (period by
# table, no noise) must give the model's SN bytes (noise off) for the real frequencies
import sim_bt
GL = sim_bt.labels(sim_bt.B); GBIN = open(os.path.join(sim_bt.B, 'bt-mus.bin'), 'rb').read()
NT = lambda nt: C64[0x757D + nt] | C64[0x75DC + nt] << 8
class Game:
    def __init__(s):
        s.c = CPU(); s.c.m[0xB800:0xB800 + len(GBIN)] = GBIN; s.sn = []
        s.c.traps[GL['SN_OUT']] = lambda c: s.sn.append(c.a); s.c.traps[GL['SN_BEGIN']] = lambda c: None; s.c.traps[GL['SN_END']] = lambda c: None
        call(s.c, GL['MUS_RESET'])
    def start(s, kind, k, rep):
        s.c.m[GL['mcur']] = k; call(s.c, GL['MUSTRAV' if kind == 'travel' else 'MUSCOMB'], k)
        if kind == 'travel': s.c.m[GL['mrep']] = rep
    def tick(s): call(s.c, GL['MUSFRAME'])
    def sid(s):
        r = list(s.c.m[GL['SIDSH']:GL['SIDSH'] + 25])
        for v in (0, 7):                                  # note number -> the C64 frequency
            if r[v + 1]: f = NT(r[v]); r[v], r[v + 1] = f & 255, f >> 8
        return r
    def on(s): return s.c.m[GL['mus_on']]
    def ended(s): return s.c.m[GL['tsend']]
for kind, k, rep in [('travel', k, 1) for k in range(6)] + [('travel', 2, 2)] + [('combat', k, 0) for k in range(6)]:
    o, g = Orig(), Game(); o.start(kind, k, rep); g.start(kind, k, rep)
    mod = music_conv.Conv(music_conv.NTSC, True, noise=False)
    same = o.sid == g.sid(); conv = True; t = 0
    while same and (o.on() or g.on()) and t < 40000:
        o.tick(); g.tick(); t += 1
        same = o.sid == g.sid() and o.on() == g.on()
        g.sn = []; call(g.c, GL['MUS_CONVERT'])
        if conv and g.sn != mod.frame(g.sid()): conv = False; print('  game converter differs at tick', t)
    check(same and not o.on() and t > 50, 'the GAME player = the C64 player: %s song %d (%d ticks)' % (kind, k + 1, t))
    check(conv, 'the GAME converter = the model: %s song %d' % (kind, k + 1))
    if kind == 'travel': check(g.ended() == 1, 'the game player: the last pass sets tsend (%s %d)' % (kind, k + 1))
print('music: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
