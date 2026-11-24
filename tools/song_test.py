#!/usr/bin/env python3
"""The Bard's travel songs (source/song.s; C64 EA4 $462F, L4915, L4959, L4EBC, L4D52, L724D) and Lucklaran in a fight:
who may play and the messages, a song spent before the tune is chosen, 0 = stop, the effects (light, armour class, a fight's damage / defence bonus,
the singer's regeneration), the timer (8 passes of the tune, paused by a fight and restarted at the pass), the song lights against the C64's tables,
and the combat songs lasting the whole fight (C64)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btc64
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)
CH = 0x65
def machine(fov=False, rolls=None):
    t = sim_bt.BT(fov=fov); t.cpu.traps[0xFFEE] = lambda c: None
    if rolls is not None:
        q = list(rolls)
        def rnd(c): c.a = q.pop(0) if q else 0
        t.cpu.traps[t.L['RND']] = rnd
    m = t.cpu.m; L = t.L
    for s in range(1, 7):
        b = L['HEROES'] + s * CH
        m[b] = ord('A') + s; m[b + 0x3E] = 0; m[b + 0x41] = 0
        for k in range(16): m[b + 0x50 + k] = 0
    b2 = L['HEROES'] + 2 * CH
    m[b2 + 0x41] = 6                             # hero 2: a Bard ...
    m[b2 + 0x50], m[b2 + 0x51] = 1, 20           # ... with an instrument (item 20, type 6) in his hands
    m[b2 + 0x49] = 3                             # three songs
    t.poke('c_copy', 0)
    return t
B2 = lambda t: t.L['HEROES'] + 2 * CH
def play(t, keys):
    return sim_bt.run_program(t, keys + [' '] * 3, start=t.L['FIELDSONG'], maxsteps=20_000_000).transcript()
w16 = lambda t, lo, hi: t.peek(lo) | t.peek(hi) << 8
def b7(t, name):                                  # a variable of the music in bank 7 (snd.s) - wherever bank 7 is at the moment
    a = t.L[name]; return t.cpu.m[a] if t.rom == 7 else t.banks[7][a - 0x8000]
def b7set(t, name, v):
    a = t.L[name]
    if t.rom == 7: t.cpu.m[a] = v
    else: t.banks[7][a - 0x8000] = v

# who may play
t = machine(); tx = play(t, ['1']); check('not a bard' in tx and t.peek('tsong') == 0xFF, 'hero 1 is no Bard: %r' % tx[-40:])
t = machine(); t.cpu.m[B2(t) + 0x50] = 0; tx = play(t, ['2']); check('not using an instrument' in tx, 'no instrument in his hands: %r' % tx[-50:])
t = machine(); t.cpu.m[B2(t) + 0x49] = 0; tx = play(t, ['2']); check('lost his voice' in tx and t.peek('tsong') == 0xFF, 'no songs left: %r' % tx[-50:])
t = machine(); t.cpu.m[B2(t) + 0x3E] = 3; tx = play(t, ['2', '1']); check(t.peek('tsong') == 0xFF and t.cpu.m[B2(t) + 0x49] == 3, 'a dead Bard does nothing')
# a song: spent, 8 passes of the tune, the singer kept
t = machine(); tx = play(t, ['2', '1'])
check((t.peek('tsong'), t.peek('tsing'), b7(t, 'mcur'), b7(t, 'mrep'), b7(t, 'mus_on'), t.cpu.m[B2(t) + 0x49]) == (0, 2, 0, 8, 1, 2) and 'Play tune' in tx,
      "Falkentyne's Fury: playing, singer 2, its music started (tune 1, 8 passes), one song spent: %r" % [t.peek('tsong'), b7(t, 'mcur'), b7(t, 'mrep'), b7(t, 'mus_on')])
t = machine(); tx = play(t, ['2', 'X']); check(t.peek('tsong') == 0xFF and t.cpu.m[B2(t) + 0x49] == 2, 'not a tune: nothing plays, the song is spent (as the original)')
t = machine(); t.cpu.m[B2(t) + 0x51] = 39; tx = play(t, ['2', '3']); check(t.peek('tsong') == 2 and t.cpu.m[B2(t) + 0x49] == 3, 'a magical instrument (effect 5) sings for free')
# The Seeker's Ballad: the song's own light (C64 light tables, entries 8-11 by strength)
e = btc64.Disc().ea4; c64 = bytearray(65536); c64[0x4000:0x4000 + len(e) - 2] = e[2:]
for cc, st in ((0, 1), (7, 4)):
    t = machine(rolls=[0] * 8); t.poke('c_copy', cc); tx = play(t, ['2', '2']); k = st + 7
    check((t.peek('dlight'), t.peek('eff1f')) == (c64[0x96D8 + k], c64[0x96E4 + k]) and t.peek('eff28') == (c64[0x96F0 + k] + 1 if c64[0x96F0 + k] else 0) and t.peek('tsong') == 1,
          'Seeker, strength %d: light entry %d = distance %d, duration %d, reveal %d (got %d %d %d)' % (st, k, c64[0x96D8 + k], c64[0x96E4 + k], c64[0x96F0 + k], t.peek('dlight'), t.peek('eff1f'), t.peek('eff28')))
L = sim_bt.BT().L; lr = bytes(sim_bt.BT().cpu.m[L['LRANGE']:L['LRANGE'] + 12])
check(lr == bytes(c64[0x96D8:0x96D8 + 12]), 'LRANGE = the C64 light distances, all 12 entries: %r' % lr.hex())
# The Traveller's Tune: armour class + strength while it plays; 0 stops the song (and ends its effect); a new song replaces the old
t = machine(); t.poke('c_copy', 5); tx = play(t, ['2', '5']); check((t.peek('tsong'), t.peek('tsac')) == (4, 3), "Traveller's Tune: + 3 armour class (%d)" % t.peek('tsac'))
tx = play(t, ['2', '0']); check((t.peek('tsong'), t.peek('tsac')) == (0xFF, 0), '0: the song stops, its armour class goes')
t = machine(); play(t, ['2', '2']); play(t, ['2', '6']); check((t.peek('tsong'), t.peek('dlight'), t.peek('eff1f')) == (5, 0, 0), "a new song: the Seeker's light ends with its song")
# the timer: 8 passes, then the song ends
t = machine(); t.poke('tsong', 4); t.poke('tsac', 2); t.poke('tsend', 0); t.call(t.L['TSTICK']); check(t.peek('tsong') == 4, 'the music still playing: the song goes on')
t.poke('tsend', 1); t.call(t.L['TSTICK']); check((t.peek('tsong'), t.peek('tsac'), t.peek('tsend')) == (0xFF, 0, 0), "the music's last pass over (MUS_SONGEND): the song ends")
t = machine(); t.call(t.L['TSTICK']); check(t.peek('tsong') == 0xFF, 'no song: nothing happens')
t = machine(); play(t, ['2', '1']); play(t, ['2', '0']); check((t.peek('tsong'), b7(t, 'mus_on')) == (0xFF, 0), '0: the song and its music stop')
# a fight: the song stops; Falkentyne -> this fight's damage, Lucklaran -> the defence bonus; afterwards it starts its pass again unless the singer fell
t = machine(fov=True); play(t, ['2', '1']); t.poke('c_copy', 7); b7set(t, 'mrep', 3); t.call(t.L['TSFIGHT'])
check((t.peek('tspau'), t.peek('tsdmg'), t.peek('defbon')) == (1, 4, 0), 'Falkentyne into a fight: + 4 damage for it (%d)' % t.peek('tsdmg'))
check(b7(t, 'mus_on') == 0, 'a fight stops the music')
t.call(t.L['TSAFTER']); check((t.peek('tspau'), t.peek('tsdmg'), b7(t, 'mus_on'), b7(t, 'mrep'), b7(t, 'mcur')) == (0, 0, 1, 3, 0), 'after the fight: the tune again, the passes left kept')
t = machine(fov=True); t.poke('tsong', 5); t.poke('tsing', 2); t.poke('c_copy', 3); t.call(t.L['TSFIGHT']); check(t.peek('defbon') == 2, 'Lucklaran into a fight: defence bonus 2 (%d)' % t.peek('defbon'))
t.cpu.m[B2(t) + 0x3E] = 3; t.call(t.L['TSAFTER']); check(t.peek('tsong') == 0xFF, 'the singer died in the fight: the song is over')
t = machine(fov=True); play(t, ['2', '2']); b7set(t, 'mus_on', 0); t.poke('tspau', 0); t.call(t.L['TSAFTER'])
check(b7(t, 'mus_on') == 0, 'no fight (a wandering creature that left): the music is left alone')
# Badh'r Kilnfest on the road: the singer regenerates like a wearer of an effect-1 item (REGENEQUIP), nobody else
def kiln(song):
    t = machine(); m = t.cpu.m
    for s in (1, 2):
        b = t.L['HEROES'] + s * CH; m[b + 0x30], m[b + 0x31], m[b + 0x32], m[b + 0x33] = 0, 20, 0, 10
    t.poke('tsong', song); t.poke('tsing', 2); t.poke('tspau', 0); t.call(t.L['REGENEQUIP'])
    return m[t.L['HEROES'] + CH + 0x33], m[B2(t) + 0x33]
check(kiln(3) == (10, 11), "Badh'r Kilnfest: the singer regenerates (%r)" % (kiln(3),))
check(kiln(2) == (10, 10), "another song: no regeneration (%r)" % (kiln(2),))
# the combat songs' bonuses last the fight (C64): a round does not clear them
t = sim_bt.BT(fov=True); t.cpu.traps[0xFFEE] = lambda c: None; m = t.cpu.m; L = t.L
t.poke('rnd0', 7); t.poke('rnd1', 1); t.poke('incombat', 1); m[L['GCNT']] = 1; m[L['GMON']] = 5; m[L['GHP']] = 200
for g in range(1, 4): m[L['GCNT'] + g] = 0
for k, v in (('songdmg', 3), ('songhit', 2), ('songac', 1), ('defbon', 4)): t.poke(k, v)
sim_bt.run_program(t, ['D'] * 6 + ['Y'] + [' '] * 6, start=L['ROUND'], maxsteps=80_000_000)
check([t.peek(k) for k in ('songdmg', 'songhit', 'songac', 'defbon')] == [3, 2, 1, 4], 'a round leaves the song bonuses alone: %r' % [t.peek(k) for k in ('songdmg', 'songhit', 'songac', 'defbon')])
# the pause after each action (fight.s PACE, EA4 L6408 / L1A6B): speed 5 = 8 waits of 0.2 s; I = faster, J = slower (0-9)
def pace(keys, speed=5):
    t = machine(fov=True); t.poke('cspeed', speed); waits = []
    seq = list(keys)
    def osb(c):
        if c.a == 0x81:
            waits.append(c.x)
            if seq: c.x = ord(seq.pop(0)); c.c = 0
            else: c.c = 1; c.y = 0xFF
    t.cpu.traps[0xFFF4] = osb; out = []
    t.cpu.traps[0xFFEE] = lambda c: out.append(chr(c.a) if 32 <= c.a < 127 else ' ')
    t.call(t.L['PACE'])
    return t, waits, bytes(t.cpu.m[0x0400:0x0400 + 40]).split(b'\0')[0].decode('latin1')      # (the last message line built: ENCBUF)
t, w, tx = pace([]); check(len(w) == 8 and set(w) == {20}, 'speed 5: 8 waits of 20 cs (%r)' % w)
t, w, tx = pace(['I']); check(t.peek('cspeed') == 6 and '<Faster>' in tx, 'I: faster (%d)' % t.peek('cspeed'))
t, w, tx = pace(['j']); check(t.peek('cspeed') == 4 and '<Slower>' in tx, 'J: slower')
t, w, tx = pace(['I'], speed=9); check(t.peek('cspeed') == 9 and len(w) == 1, 'no faster than 9 (the C64 table has ten entries)')
print('travel songs: %d checks' % n); print('FAILURES:', bad); sys.exit(1 if bad else 0)
