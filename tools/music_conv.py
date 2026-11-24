#!/usr/bin/env python3
"""Reference model of the SID -> SN76489 conversion source/musconv.s does every tick (tools/music_test.py checks the 6502 against it,
write for write).  Taken from the PETSCII Robots BBC port's converter (tools/music_conv.py there, tuned by ear on that port), changed for
this game: 60 Hz ticks (the C64 game runs its player from the KERNAL's 60 Hz timer interrupt, on NTSC and PAL alike), the NTSC clock by
default (the user's C64s are NTSC; a PAL table is there to compare: the same note register sounds 61 cents lower on PAL), no song gain,
no sound effects sharing the channels.

Input: the 25 SID registers the translated C64 player (source/music.s) leaves in SIDSH.  Output: the SN76489 register bytes.
  * notes: SN period N = K / F (F = the SID frequency register); below 122 Hz (N > 1023) a note is folded up an octave (the songs reach
    two such notes, 112 and 119 Hz on NTSC).  The C64's note table is equal-tempered but not A = 440: +38 cents on NTSC, -27 on PAL.
  * loudness: the SID envelope (ADSR, gate) followed with a linear 16-bit level, 16 SN attenuation steps of 2 dB; the datasheet's
    attack / decay / release times.  The real chip's decay is not linear: by ear.
  * waveform: all square waves (the C64 songs use triangle, sawtooth, pulse and pulse+triangle); noise -> the noise channel.
  * filter: not modelled.  FMUTE: the C64 player routes voice 1 (and 3) through the filter for four of the six tunes but then writes
    $D418 = 8 (volume 8, no filter mode); on a SID that leaves the routed voice silent.  Not verified on a real C64 or reSID here:
    with fmute set a voice routed to the filter with no filter mode bits is silent, without it it plays.
  * master volume ($D418 low nibble) 0 = silence (the C64's V key); otherwise not modelled.
Also writes build/data/music_conv.inc.  usage: music_conv.py [out dir]"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NTSC, PAL = 1022727, 985248
TICK_MS = 1000 / 60
def kconst(clock): return round(125000 * 2**24 / clock)      # N = K / F
ATK_MS = [2, 8, 16, 24, 38, 56, 68, 80, 100, 250, 500, 800, 1000, 3000, 5000, 8000]
DR_MS = [6, 24, 48, 72, 114, 168, 204, 240, 300, 750, 1500, 2400, 3000, 9000, 15000, 24000]
def step(ms): return min(65535, round(65535 * TICK_MS / ms))
ATK = [step(t) for t in ATK_MS]
DR = [step(t) for t in DR_MS]
THR = [math.ceil(255 * 10 ** (-(a + 0.5) * 0.1)) for a in range(15)]       # level (high byte) >= THR[a]  ->  attenuation a
def qtable(clock): k = kconst(clock); return [round(k / (128 + i)) for i in range(129)]   # Q(m) = K * 256 / m, m = (128 + i) * 256

def period(f, qt):
    """SN period for SID frequency f (1..65535)"""
    s = 0
    while not f << s & 0x8000: s += 1
    m = f << s & 0xFFFF
    h = (m >> 8) - 128; lo = m & 255
    d = (qt[h] - qt[h + 1]) & 255
    q = qt[h] - ((d * (lo >> 5)) >> 3)
    r = max(4, 8 - s)
    n = (q + (1 << (r - 1))) >> r
    return n if n < 1024 else (q + (1 << r)) >> (r + 1)       # just over the SN's range: one more octave up

def attenuation(level):
    hi = level >> 8
    for a in range(15):
        if hi >= THR[a]: return a
    return 15

class Conv:
    def __init__(self, clock=NTSC, fmute=True, noise=True):
        self.qt = qtable(clock); self.fmute = fmute; self.noise = noise      # (noise=False: the game's converter - no song uses noise)
        self.lvl = [0] * 3; self.phase = [3] * 3; self.gate = [0] * 3
        self.ln = [-1] * 3; self.la = [-1] * 3; self.lr = -1; self.lna = -1
    def frame(self, regs):
        """regs: the 25 SID registers -> list of SN bytes written this tick"""
        out = []; natt = 15; rate = None
        for v in range(3):
            fl, fh, ctrl, ad, sr = regs[7 * v], regs[7 * v + 1], regs[7 * v + 4], regs[7 * v + 5], regs[7 * v + 6]
            g = ctrl & 1
            if g and not self.gate[v]: self.phase[v] = 0
            elif not g and self.gate[v]: self.phase[v] = 3
            self.gate[v] = g
            lvl = self.lvl[v]; ph = self.phase[v]; tgt = (sr >> 4) * 0x1100
            if ph == 0:
                lvl += ATK[ad >> 4]
                if lvl > 65535: lvl = 65535; ph = 1
            elif ph == 1:
                lvl -= DR[ad & 15]
                if lvl <= tgt: lvl = tgt; ph = 2
            elif ph == 2:
                if lvl > tgt: lvl = tgt
            else:
                lvl -= DR[sr & 15]
                if lvl < 0: lvl = 0
            self.lvl[v] = lvl; self.phase[v] = ph
            att = attenuation(lvl) if ctrl & 0xF0 else 15
            f = fl | fh << 8
            if f == 0 or regs[24] & 15 == 0: att = 15
            if self.fmute and regs[23] >> v & 1 and regs[24] & 0x70 == 0: att = 15
            if ctrl & 0x80 and self.noise:                        # noise waveform: the noise channel
                if att < natt: natt = att; rate = 0 if fh >= 0x80 else 1 if fh >= 0x40 else 2
                att = 15
            if att < 15:
                n = period(f, self.qt)
                if n != self.ln[v]:
                    out += [0x80 | v << 5 | n & 15, n >> 4]; self.ln[v] = n
            if att != self.la[v]:
                out.append(0x90 | v << 5 | att); self.la[v] = att
        if not self.noise: return out
        if natt < 15 and rate != self.lr:
            out.append(0xE4 | rate); self.lr = rate
        if natt != self.lna:
            out.append(0xF0 | natt); self.lna = natt
        return out

def write_tables(o):
    os.makedirs(o, exist_ok=True)
    qn, qp = qtable(NTSC), qtable(PAL)
    L = ['; generated by tools/music_conv.py', 'MCQN_LO:\t.byte ' + ','.join(str(q & 255) for q in qn), 'MCQN_HI:\t.byte ' + ','.join(str(q >> 8) for q in qn),
         'MCQP_LO:\t.byte ' + ','.join(str(q & 255) for q in qp), 'MCQP_HI:\t.byte ' + ','.join(str(q >> 8) for q in qp),
         'MCATK_LO:\t.byte ' + ','.join(str(a & 255) for a in ATK), 'MCATK_HI:\t.byte ' + ','.join(str(a >> 8) for a in ATK),
         'MCDR_LO:\t.byte ' + ','.join(str(a & 255) for a in DR), 'MCDR_HI:\t.byte ' + ','.join(str(a >> 8) for a in DR),
         'MCTHR:\t.byte ' + ','.join(str(t) for t in THR)]
    open(os.path.join(o, 'music_conv.inc'), 'w').write('\n'.join(L) + '\n')
    # the game's converter (MUSGAME): no division, the SN period of each note of the C64's table (NTSC) - period() of the note's frequency, so the same numbers
    import make_music
    m = make_music.memory(); qt = qtable(NTSC); make_music.build(m)                  # (build() checks every note the songs reach, with any interval: NREACH)
    sn = [period(m[0x757D + i] | m[0x75DC + i] << 8, qt) if i and (m[0x757D + i] | m[0x75DC + i] << 8) else 0 for i in range(make_music.NREACH)]
    G = ['; generated by tools/music_conv.py (the game converter)'] + L[5:] + ['SNPL:\t.byte ' + ','.join(str(v & 255) for v in sn), 'SNPH:\t.byte ' + ','.join(str(v >> 8) for v in sn)]
    open(os.path.join(o, 'music_convg.inc'), 'w').write('\n'.join(G) + '\n')

if __name__ == '__main__':
    write_tables(sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, 'build', 'data'))
    print('music_conv.inc: K NTSC %d PAL %d' % (kconst(NTSC), kconst(PAL)))
