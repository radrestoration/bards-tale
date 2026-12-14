#!/usr/bin/env python3
"""Take the files the port reads out of the user's C64 .d81 once, into a folder that tools/btc64.py's Disc() reads in its place.

    extract_c64.py [D81] [--all] [--out DIR]

D81: the disc image (default: env BT_C64_D81, else btc64.D81).  DIR: default env BT_C64_DIR, else c64-files/ in this repository,
which .gitignore keeps out of git (it is the original game's code and art).  Writes each file as it is on the disc (with its 2-byte
load address), named NNN-<name>.prg in directory order so duplicate names stay apart, and index.json ([name, file] pairs in
directory order).  Without --all only the files the build and the tests read (NEEDED); --all writes every file (e.g. for VICE)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc64

# EA2 the intro (btanim, btintro); EA3 the picture colours; EA4 the main program (picture decoder, monster tables, verbs, icons,
# music); NM02 the dungeon's OUCH; NM04 the city map and pieces; NM05-NM08 the dungeon walls; NM10 the streets; NM11 the guardians;
# NM50.. the pictures (NM50 + picture id)
NEEDED = {'EA2.PRG', 'EA3.PRG', 'EA4.PRG', 'NM02', 'NM04', 'NM05', 'NM06', 'NM07', 'NM08', 'NM10', 'NM11'} | \
         {'NM%02X' % (0x50 + i) for i in range(0x40)}

def main(argv):
    every = '--all' in argv; argv = [a for a in argv if a != '--all']
    out = btc64.C64_DIR
    if '--out' in argv:
        i = argv.index('--out'); out = argv[i + 1]; del argv[i:i + 2]
    d81 = argv[0] if argv else btc64.D81
    if not os.path.isfile(d81): sys.exit(f'no disc image at {d81}: give its path, or set BT_C64_D81')
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):                                  # a fresh copy each time (earlier files of a different set go)
        if f == 'index.json' or re.fullmatch(r'\d{3}-.*\.prg', f): os.remove(os.path.join(out, f))
    index = []
    for k, (name, data) in enumerate(btc64.directory(d81)):
        if not every and name not in NEEDED: continue
        fn = '%03d-%s.prg' % (k, re.sub(r'[^A-Za-z0-9.]', '_', name))
        open(os.path.join(out, fn), 'wb').write(data); index.append([name, fn])
    json.dump(index, open(os.path.join(out, 'index.json'), 'w'), indent=0)
    missing = sorted(n for n in NEEDED - {n for n, _ in index} if not n.startswith('NM') or int(n[2:], 16) < 0x50)
    print(f'wrote {len(index)} files to {out}' + (f'; not on the disc: {" ".join(missing)}' if missing else ''))
    if missing: sys.exit(1)

if __name__ == '__main__':
    main(sys.argv[1:])
