#!/usr/bin/env python3
"""A lost fight as the C64's (EA4 L6231): the picture of adventurer heaven (C64 47), "Sorry, bud", "Alas, your party has expired, but gone to adventurer heaven.",
the dead stay dead (the Spectrum revived them), the party on the Guild's square (C64 $28 = $0F, $29 = $18) with its facing kept, out of the dungeon, the city loop."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def lose(t, start, keys):
    m = t.cpu.m; H = t.L['HEROES']
    for s in range(1, 7):
        if m[H + s * CH]: m[H + s * CH + 0x3E] = 3; m[H + s * CH + 0x32] = 0; m[H + s * CH + 0x33] = 0     # every hero dead: the first round loses
    t.poke('encon', 1)
    pics = []
    def mp(c): pics.append(c.a)
    t.cpu.traps[t.L['MONPIC2']] = mp; m[t.L['MONPIC2']] = 0x60
    v = sim_bt.run_program(t, keys, start=start)
    return v, pics
keys = ['F', 'Y', 'Y', ' ', ' ', ' ']
# underground (the Cellars): back in the city on the Guild's square
t = sim_bt.BT(); t.keyfilter = sim_bt.no_stairs
sim_bt.run_program(t, dt.tavern_wine_keys(['N'])[0])
check(t.peek('dunder') == 1, 'in the Cellars before the fight')
t.poke('dface', 2); face0 = t.peek('face')
v, pics = lose(t, t.L['DFIGHT'], keys)
tx = v.transcript()
check('Alas, your party has expired, but gone to adventurer heaven.' in tx and '(Press a key)' in tx, 'the C64 text')
check('Sorry, bud' in tx, 'the caption "Sorry, bud"')
check(47 in pics, 'the picture of adventurer heaven (C64 47): %s' % pics)
check('Oh dear' not in tx, 'not the Spectrum text')
check(t.peek('dunder') == 0, 'out of the dungeon')
check((t.peek('posx'), t.peek('posy')) == (24, 15), "on the Guild's square: (%d, %d)" % (t.peek('posx'), t.peek('posy')))
check(t.peek('face') == face0, 'the facing is kept (C64 $24 untouched)')
m = t.cpu.m; H = t.L['HEROES']
check(all(m[H + s * CH + 0x3E] == 3 for s in range(1, 7) if m[H + s * CH]), 'the dead stay dead')
# the city: a fight lost on the street
t = sim_bt.BT(); t.poke('posx', 10); t.poke('posy', 10); t.poke('face', 1)
v, pics = lose(t, t.L['ENCGO'], keys)
check('adventurer heaven' in v.transcript() and (t.peek('posx'), t.peek('posy'), t.peek('face')) == (24, 15, 1), 'the city: the same, on the Guild square, facing kept (%d %d %d)'
      % (t.peek('posx'), t.peek('posy'), t.peek('face')))
print('defeat: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
