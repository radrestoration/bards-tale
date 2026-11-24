#!/usr/bin/env python3
"""The C64 intro (source/intro.s) in the simulator: runs the real 6502 code over the shadow screen and checks, after chosen numbers of ops, that the screen equals the
Python model (tools/btanim.py: the program of one loop of the real EA2), and that the SN76489 bytes written are the converter model's.  usage: intro_test.py [-q]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import btanim, btintro
from sim_bt import BT
B = btanim.R + '/build'

def mode1_from_scr(scr):
    """the Mode 1 bytes of the 25 x 40 cells (16 bytes each) from the (1000, 16) cell array, placed as the loader's centred title has them (5 byte columns in)"""
    out = bytearray(25 * 640)
    for i in range(1000):
        cy, cx = divmod(i, 40); a = cy * 640 + 40 + cx * 16
        out[a:a + 16] = bytes(scr[i])
    return bytes(out)

def screen_cells(t):
    """the shadow screen's 1000 cells as (1000, 16) bytes (character rows 3..27)"""
    s = t.screen(); out = np.zeros((1000, 16), np.uint8)
    for i in range(1000):
        cy, cx = divmod(i, 40); a = (cy + 3) * 640 + 40 + cx * 16
        out[i] = np.frombuffer(s[a:a + 16], np.uint8)
    return out

def run(checkpoints, keyat=None, verbose=True):
    P = btanim.build_program(); E = btanim.encode(P); E.L0 = P.L0
    btanim.emit(E, B + '/data/intro')
    t = BT(); c = t.cpu; m = c.m
    code = open(B + '/intro-code.bin', 'rb').read(); data = open(B + '/intro-data.bin', 'rb').read()
    m[0x0E00:0x0E00 + len(code)] = code; m[0x3000:0x3000 + len(data)] = data
    tiles = b''.join(E.tiles); t.select_bank(7); m[0x8000:0x8000 + len(tiles)] = tiles; t.select_bank(4)
    # the screen the loader leaves: the title picture (the model's baseline) in the shadow RAM
    t.select_bank(4)
    main = bytes(m[0x3000:0x8000]); sh = bytearray(0x5000); b = mode1_from_scr(P.base); sh[3 * 640:3 * 640 + len(b)] = b
    t.shadow[:] = sh; t.x = 0
    labels = {}
    for l in open(B + '/intro.dbg'):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if f.get('type') == 'lab' and 'val' in f: labels[f['name'].strip('"')] = int(f['val'], 16)
    st = dict(polls=0, ops=0, sn=[], last41=0, keys=0)
    def osword(cc):
        st['polls'] += 1; clk = st['polls'] + cc.cycles // 20000
        for k in range(5): m[(cc.x | cc.y << 8) + k] = (clk >> 8 * k) & 255
    def osbyte(cc):
        if cc.a == 129:
            clk = st['polls'] + cc.cycles // 20000
            if keyat is not None and clk >= keyat: cc.y = 0; cc.x = 32
            else: cc.y = 0xFF
    c.traps[0xFFF1] = osword; m[0xFFF1] = 0x60
    c.traps[0xFFF4] = osbyte; m[0xFFF4] = 0x60
    def via(a, v):
        if a == 0xFE41: st['last41'] = v
        elif a == 0xFE40 and v == 0: st['sn'].append(st['last41'])
    c.write_hooks.append(via)
    handlers = {labels[n] for n in ('WIPE', 'LOGO', 'CLEAR', 'LIST', 'MUSOP')}
    seq = [o for o in E.final if o[1] != 'end']
    ri = [(o[1], o[2]) for o in sorted(P.ops, key=lambda o: o[0])]
    aligned = []; ni = 0
    for cs, kind, a in seq:                                   # (E.final and P.ops are in the same order for the non-music ops)
        if kind == 'mus': aligned.append(('mus', None))
        else: aligned.append(ri[ni]); ni += 1
    assert ni == len(ri)
    sentinel = 0xFFF0; c.a = c.x = c.y = 0
    c.push((sentinel - 1) >> 8); c.push((sentinel - 1) & 0xFF); c.pc = labels['INTRO']; c.i = 0
    model = P.base.copy(); n = 0; cps = list(checkpoints); bad = []
    last = max(cps)
    while c.pc != sentinel:
        c.step()
        if c.pc in handlers:
            if n in cps:
                got = screen_cells(t); diff = [i for i in range(1000) if not np.array_equal(got[i], model[i])]
                bad.append((n, len(diff), diff[:6]))
                if verbose and n in (419,): print('  rows', sorted({i // 40 for i in diff}), 'cols', sorted({i % 40 for i in diff}))
                if verbose: print('after %d ops: %d cells differ %s' % (n, len(diff), diff[:6]))
            kind, arg = aligned[n % len(aligned)]
            if kind not in (None, 'mus'): btanim.apply(model, (kind, arg), P)
            n += 1
            if n > last: break
        if c.cycles > 3_000_000_000: raise RuntimeError('runaway')
    exp = b''.join(b for f, b in btanim.sn_stream(P))
    got = bytes(st['sn'])
    return bad, st, exp, got

if __name__ == '__main__':
    quiet = '-q' in sys.argv
    n = 0
    bad, st, exp, got = run([1, 5, 18, 60, 150, 200, 300, 380, 405, 420, 430, 437], verbose=not quiet)
    fails = sum(1 for b in bad if b[1])
    head = bytes([0xFF, 0xDF, 0xBF, 0x9F, 0x81, 0x00, 0xA1, 0x00, 0xC1, 0x00])
    sn_ok = got[:len(head)] == head and got[len(head):len(head) + len(exp)] == exp
    print('checkpoints %d, with differences %d; SN bytes %d (expected %d + 4 silence): %s' % (len(bad), fails, len(got), len(exp), 'ok' if sn_ok else 'DIFFERENT'))
    sys.exit(1 if fails or not sn_ok else 0)
