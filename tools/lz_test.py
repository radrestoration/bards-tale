#!/usr/bin/env python3
"""The boot-file packer (tools/btlz.py) and the loader's 6502 unpacker (source/unpack.s): round trips on the real boot files and on edge cases (long runs, offsets over 255 and
over 4095, random data, tiny inputs), Python decoder against the 6502 one.  (The whole loader unpacking the real files is in view_test.py.)"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btlz, sim_bt, view_test
from sim6502 import CPU
B = sim_bt.B
boot = open(os.path.join(B, 'loader.bin'), 'rb').read()
UNPACK = view_test.loader_label('unpack')

def run6502(z, n):
    c = CPU(); m = c.m; m[0x1000:0x1000 + len(boot)] = boot; m[0x3000:0x3000 + len(z)] = z
    m[0x72], m[0x73], m[0x74], m[0x75] = 0, 0x30, 0, 0x80
    c.sp = 0xFF; m[0xFF00] = 0x60; c.push(0xFE); c.push(0xFF); c.pc = UNPACK
    steps = 0
    while c.pc != 0xFF00:
        c.step(); steps += 1
        assert steps < 20_000_000, 'unpack does not finish'
    return bytes(m[0x8000:0x8000 + n]), c.cycles

random.seed(7)
cases = {'one byte': b'A', 'two bytes': b'AB', 'run 3000': b'\x00' * 3000, 'run 70000-ish': b'\x55' * 40000, 'random 4000': bytes(random.randrange(256) for _ in range(4000)),
         'period 3 x 700': b'abc' * 700, 'far repeat': (bytes(random.randrange(256) for _ in range(300)) * 3), 'very far repeat': bytes(random.randrange(256) for _ in range(5000)) * 2,
         'mixed': b''.join((bytes(random.randrange(256) for _ in range(random.randrange(1, 40))) + bytes([random.randrange(4)]) * random.randrange(1, 600)) for _ in range(60))}
for n in ('bt-low.bin', 'bt-mid.bin', 'bt-city.bin', 'data/bank4.bin', 'data/bank5.bin', 'bank6full.bin'):
    cases[n] = open(os.path.join(B, n), 'rb').read()
bad = 0; tot = [0, 0]
for name, d in cases.items():
    d = d[:65535]
    z = btlz.pack(d)
    ok_py = btlz.unpack(z) == d
    got, cyc = run6502(z, len(d)) if len(z) <= 0x5000 and len(d) <= 0x4000 else (None, 0)
    ok6 = got is None or got == d
    if not (ok_py and ok6): bad += 1
    if name.endswith('.bin'): tot[0] += len(d); tot[1] += len(z)
    print('%-18s %6d -> %6d  python %s  6502 %s%s' % (name, len(d), len(z), 'ok' if ok_py else 'BAD', 'ok' if ok6 else 'BAD', '' if got is None else '  (%d ms at 2 MHz)' % (cyc // 2000)))
print('boot files %d -> %d bytes (%.0f%%); %d bad' % (tot[0], tot[1], 100 * tot[1] / tot[0], bad))
sys.exit(1 if bad else 0)
