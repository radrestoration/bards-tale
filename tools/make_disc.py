#!/usr/bin/env python3
"""Package the BBC build as a bootable DFS .ssd: !BOOT (the title stream at $1000 + the loader at $2C00), LOW, MID, ...  usage: make_disc.py out.ssd"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bbc_ssd import build_ssd
B = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')
rd = lambda p: open(os.path.join(B, p), 'rb').read()
low, mid, city = rd('bt-low.bin'), rd('bt-mid.bin'), rd('bt-city.bin')
assert 0x0E00 + len(low) <= 0x2C00, 'LOW overflows into PICBUF/loader'
assert 0x3000 + len(mid) <= 0x6000, 'MID overflows into the city overlay / level heads at $6000'
assert 0x6000 + len(city) <= 0x8000, 'the city overlay overflows into the sideways window'
# the files the loader reads at boot are packed (tools/btlz.py, build/z/*.z; the loader unpacks them, source/unpack.s); CITY stays plain because the game reloads it
import introlayout
IL = introlayout.layout()                         # BANK4 / BANK6 carry the intro's packed parts (tools/introlayout.py)
files = [('!BOOT', 0x1000, 0x2C00, rd('loader.bin')), ('LOW', 0, 0, rd('z/low.z')), ('MID', 0, 0, rd('z/mid.z')),
         ('CITY', 0, 0, city), ('BANK4', 0, 0, IL['bank4']), ('BANK5', 0, 0, rd('z/bank5.z')), ('BANK6', 0, 0, IL['bank6'])]
for z in ('bank5', 'low'): assert len(rd('z/%s.z' % z)) <= 0x3000, 'a packed file must fit the staging area &3000..&5FFF'
assert 0x3000 + len(rd('z/mid.z')) <= 0x8000
files += [('DUN%02d' % n, 0, 0, rd('data/dun%02d.bin' % n)) for n in range(2, 18)]
import glob
files += [('MON%d' % k, 0, 0, rd('data/mon%d.bin' % k)) for k in range(len(glob.glob(os.path.join(B, 'data', 'mon[0-9].bin'))))]
files += [('SPR%d' % k, 0, 0, rd('data/spr%d.bin' % k)) for k in range(4)]
open(sys.argv[1], 'wb').write(build_ssd(files, title='BARDTALE', boot_option=2))
print('wrote %s: %s' % (sys.argv[1], ', '.join('%s %d' % (n, len(d)) for n, _, _, d in files)))
