#!/usr/bin/env python3
"""bank 6 as it goes to the disc and the simulator: the data (build/data/bank6.bin), then at once the fight overlay (<dir>/bt-fov.bin; its address in bank 6 is
FOV_SRC in build/data/font.inc).   usage: join_bank6.py [dir]   (dir = build or build/legacy)"""
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, 'build')
core = open(os.path.join(R, 'build', 'data', 'bank6.bin'), 'rb').read()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btlz
raw = open(os.path.join(d, 'bt-fov.bin'), 'rb').read()
fov = btlz.pack(raw)                      # the overlay is stored packed (ovl.s unpacks it to &6000: about 0.2 s per fight start, but bank 6 stays free for data)
assert btlz.unpack(fov) == raw
assert len(raw) <= 0x2900, 'the fight overlay must fit the save area in bank 7 (&9900..&BFFF)'
src = int(re.search(r'FOV_SRC = \$([0-9A-Fa-f]+)', open(os.path.join(R, 'build', 'data', 'font.inc')).read()).group(1), 16)
assert src - 0x8000 >= len(core)
out = core.ljust(src - 0x8000, b'\0') + fov
s6 = re.search(r'STR6: file = "%O-str6.bin", start = \$([0-9A-Fa-f]+)', open(os.path.join(R, 'source', 'bt.cfg')).read())
s6 = int(s6.group(1), 16) - 0x8000 if s6 else 0x4000   # the text in bank 6 (segment STR6, printed through COPY6) at its linked address, the top of the bank - none since 2026-11-21 (all in ANDY)
assert len(out) <= s6, 'bank 6 + the fight overlay run into the text at $%04X: %d bytes' % (0x8000 + s6, len(out))
fovend = len(out)
s6f = os.path.join(d, 'bt-str6.bin')
if s6 < 0x4000: out = out.ljust(s6, b'\0') + open(s6f, 'rb').read()
assert len(out) <= 0x4000, 'bank 6 + the fight overlay do not fit: %d bytes' % len(out)
open(os.path.join(d, 'bank6full.bin'), 'wb').write(out)
# the strings printed through COPY6 go through S6BUF (mid.s: ENCBUF + 160 = &04A0-&04FF, 96 bytes)
for f in ('bt-andy.bin', 'bt-andy2.bin'):
    longest = max(len(t) for t in open(os.path.join(d, f), 'rb').read().split(b'\0') if all(c < 0x80 for c in t)) + 1   # (text only: the monster table MVG is data)
    assert longest <= 96, '%s: a string of %d bytes (with its zero) does not fit S6BUF (96)' % (f, longest)
# nothing may be linked into &C000-&DFFF: HAZEL is paged in only while ACCCON.Y is set, and while the game runs it is clear (the MOS's VDU code is there:
# Master Reference Manual F.2-3) - reads see the MOS ROM, writes are lost (2026-11-20: the variables put there broke the game on a real machine / b-em)
for m in re.finditer(r'^(\w+)\s+([0-9A-F]{6})\s+([0-9A-F]{6})\s+([0-9A-F]{6})', open(os.path.join(d, 'bt.map')).read(), re.M):
    a, b = int(m.group(2), 16), int(m.group(3), 16)
    assert int(m.group(4), 16) == 0 or b < 0xC000 or a >= 0xE000, 'segment %s at $%04X-$%04X is in HAZEL (&C000-&DFFF): not paged in while the game runs' % (m.group(1), a, b)
print('bank 6: %d bytes of data + %d of fight overlay (%d unpacked) = %d, %d free before the text at $%04X; %d / 16384 in all (overlay at $%04X)' % (len(core), len(fov), len(raw), fovend, s6 - fovend, 0x8000 + s6, len(out), src))
