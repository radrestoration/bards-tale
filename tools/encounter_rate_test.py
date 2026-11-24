#!/usr/bin/env python3
"""The random encounter rule of the C64 version (city module NM09: after a step or a turn; dungeon module NM02: after a forward step only; `lda $5A / and #$3F / bne`
= 1 chance in 64): the roll routine's rate, and where it is made."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, dungeon_test as dt, loc_test
sim_bt.DEFAULT_KEYFILTER = sim_bt.no_stairs   # (the C64 asks about stairs on arrival and after every step / turn: answered N unless the script says Y / N)
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

# 1. the rate of ENCROLL: 1 in 64
t = sim_bt.BT(); hits = 0; N = 64000
for i in range(N):
    t.call(t.L['ENCROLL'])
    hits += t.cpu.c & 1
check(850 <= hits <= 1150, 'ENCROLL: %d hits in %d rolls (expect about %d)' % (hits, N, N // 64))
print('encounter roll: %d / %d = 1 in %.1f' % (hits, N, N / max(hits, 1)))

# 2. where it is made: count the calls of ENCROLL (forced to hit) and FIGHT
def machine(force):
    t = sim_bt.BT(); c = t.cpu; cnt = {'roll': 0, 'fight': 0}
    def roll(cc): cnt['roll'] += 1; cc.c = 1 if force else 0
    def fight(cc): cnt['fight'] += 1; cc.c = 0
    c.traps[t.L['ENCROLL']] = roll; c.m[t.L['ENCROLL']] = 0x60
    c.traps[t.L['FIGHT']] = fight; c.m[t.L['FIGHT']] = 0x60
    t.poke('encon', 1)
    return t, cnt
# the city: a turn rolls, and a hit starts a fight
t, cnt = machine(True); sim_bt.run_program(t, [' ', 'E', 'J'])
check(cnt['roll'] >= 1 and cnt['fight'] >= 1, 'city: a turn rolls and a hit fights: %r' % cnt)
t, cnt = machine(False); r0 = cnt['roll']; sim_bt.run_program(t, [' ', 'E', 'J', 'L', 'J'])
check(cnt['roll'] >= 3 and cnt['fight'] == 0, 'city: three turns roll three times, no fight on a miss: %r' % cnt)
# the dungeon (the Cellars): a turn does not roll, a forward step does
keys, _ = dt.tavern_wine_keys([])
t, cnt = machine(True)
def mark(tt): cnt['at_arrival'] = dict(cnt); return 'J'
sim_bt.run_program(t, keys + [mark, 'L', 'J'])
check(cnt['roll'] == cnt['at_arrival']['roll'], 'dungeon: turning does not roll: %r' % cnt)
t, cnt = machine(False)
def mark2(tt): cnt['at_arrival'] = dict(cnt); return 'I'
sim_bt.run_program(t, keys + [mark2, 'I', 'I'])
check(cnt['roll'] - cnt['at_arrival']['roll'] >= 1, 'dungeon: a forward step rolls: %r' % cnt)
# 3. the idle rule: the walking loops' key wait times out into an ambush now and then (C64: the timed wait $19C1 passes a 1 in 2048 test once per 27 ms = about once per 55 s)
def idle_ticks(seed, idleamb=1, encon=1, limit=20000):
    t = sim_bt.BT(); t.poke('idleamb', idleamb); t.poke('encon', encon); t.poke('rnd0', seed & 255); t.poke('rnd1', (seed >> 8) | 1)
    v = sim_bt.run_program(t, [('tick', limit), 'x'], start=t.L['GETKEY'], maxsteps=400_000_000)
    return v.ticks, t.cpu.a
ticks = [idle_ticks(s)[0] for s in range(1, 41)]
mean = sum(ticks) / len(ticks)
print('idle ambush: mean %d ticks of 20 ms = %.0f s (target about 2730 ticks = 55 s)' % (mean, mean * 0.02))
check(1900 <= mean <= 3800, 'idle ambush mean wait %d ticks' % mean)
check(idle_ticks(7, idleamb=0, limit=6000)[0] == 6000, 'no idle ambush while the flag is off (menus, shops)')
check(idle_ticks(7, encon=0, limit=6000)[0] == 6000, 'no idle ambush while fights are switched off')
tk, a = idle_ticks(3); check(a == 0 and tk < 20000, 'an ambush returns a = 0 (no key)')
print('encounter rule: %d checks' % n); print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
