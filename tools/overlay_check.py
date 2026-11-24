#!/usr/bin/env python3
"""The city overlay (shop.s, city.s, party2.s at $6000) is only in memory while the party is in the city: a level head replaces it.
Check that code which also runs in a dungeon or a fight (dungeon, fight, combat, spells, clock, low, party and the shared
parts of mid) does not reference an overlay label; mid.s may reference only the city entry points listed here."""
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OVL = ['shop', 'city', 'party2', 'sheet']
RES = ['low', 'dungeon', 'fight', 'combat', 'spells', 'clock', 'party', 'walk', 'chest', 'events', 'song', 'impostor', 'ally', 'foespell', 'wander', 'ovl', 'snd', 'text']
MID_ENTRIES = {'SHOPMENU', 'TEMPLEHERO', 'ROSCOEHERO', 'GSAVE', 'GLOAD', 'GQUIT', 'HASEFFECT', 'IRONGATE', 'KEYTOWER', 'KEYMAD', 'REVIEWKEY',
               'SEWERS', 'TAVERNKEY', 'CREATE', 'REMOVE', 'COUNTHEROES', 'CITYQ', 'GUARDIAN', 'CREDITS', 'RUNLOC'}       # the city's key handlers / Guild: city only
strip = lambda s: '\n'.join(l.split(';')[0] for l in s.split('\n'))
# by segment, not by file (2026-11-21: parts of city.s / shop.s are resident, CREDITS in mid.s is in the overlay): the .segment / .pushseg / .popseg
# state is followed through main.s's include order; ovl[f] = the text of f assembled into segment OVL, res[f] = the rest
ovl, res = {}, {}
seg, stack = 'CODE', []
for f in [l.split('"')[1][:-2] for l in open(os.path.join(R, 'source', 'main.s')) if l.startswith('.include') and l.split('"')[1].endswith('.s')]:
    o, r = [], []
    for l in strip(open(os.path.join(R, 'source', f + '.s')).read()).split('\n'):
        m = re.match(r'\s*\.segment\s+"(\w+)"', l)
        if m: seg = m.group(1); continue
        if re.match(r'\s*\.pushseg', l): stack.append(seg); continue
        if re.match(r'\s*\.popseg', l): seg = stack.pop(); continue
        (o if seg == 'OVL' else r).append(l)
    ovl[f], res[f] = '\n'.join(o), '\n'.join(r)
labs = set()
for f in ovl: labs |= set(re.findall(r'^([A-Za-z_]\w*)\s*:', ovl[f], re.M))
bad = []
for f in RES + ['mid'] + OVL:
    toks = set(re.findall(r'[A-Za-z_]\w*', res.get(f, '')))
    for l in sorted(labs & toks):
        if f == 'mid' and l in MID_ENTRIES: continue
        if f == 'walk' and l == 'SHEET': continue          # (only through OVCALL, which loads the overlay underground)
        bad.append((f, l))
# zero page: no two names of the game on the same byte (2026-11-19: the music's stream pointer had been put on events.s's pV, $40)
SIZE2 = {'pD', 'pS', 'pQ', 'inkp', 'opqp', 'colo', 'cnt', 'pT', 'pdesc', 'tp', 'gp', 'pH', 'pH2', 'pV', 'MZP'}     # the two-byte ones (pointers, counters)
used = {}
inc = [l.split('"')[1] for l in open(os.path.join(R, 'source', 'main.s')) if l.startswith('.include') and l.split('"')[1].endswith('.s')]
for f in inc:
    for m in re.finditer(r'^\s*(\w+)\s*=\s*\$([0-9A-Fa-f]{1,2})\b', strip(open(os.path.join(R, 'source', f)).read()), re.M):
        n, a = m.group(1), int(m.group(2), 16)
        if n.startswith('CH_') or n in ('ROMSEL_SH', 'DATABANK', 'MUSBANK', 'CH_AHOST', 'CH_HOST'): continue
        for b in range(a, a + (2 if n in SIZE2 else 1)):
            if b in used and used[b] != n: bad.append(('zero page $%02X' % b, '%s and %s' % (used[b], n)))
            used[b] = n
for f, l in bad: print('%s.s uses the overlay label %s' % (f, l)) if not f.startswith('zero') else print('%s: %s' % (f, l))
print('overlay check: %d problem(s)' % len(bad)); sys.exit(1 if bad else 0)
