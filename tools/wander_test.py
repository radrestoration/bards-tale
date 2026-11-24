#!/usr/bin/env python3
"""The wandering creature (source/wander.s, the level's hook_gamecycle): the idle roll (underground only, 1 in 8192 per tick), the creature by daypart, (F)ight / (L)eave."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt
bad = 0; n = 0
def check(c, msg):
    global bad, n
    n += 1
    if not c: bad += 1; print('FAIL', msg)

def machine(part=0, rolls=()):
    t = sim_bt.BT(fov=True); q = list(rolls)
    def rnd(c): c.a = q.pop(0) if q else 1
    t.cpu.traps[t.L['RND']] = rnd; t.cpu.m[t.L['RND']] = 0x60
    t.poke('c_copy', part)
    log = {'fights': [], 'shown': []}
    def fight(c): log['fights'].append(t.peek('fforce')); c.c = 0
    t.cpu.traps[t.L['FIGHT_O']] = fight; t.cpu.m[t.L['FIGHT_O']] = 0x60
    def enc(c): log['shown'].append((t.peek('GMON'), t.peek('GCNT')))
    t.cpu.traps[t.L['ENCSCREEN']] = enc; t.cpu.m[t.L['ENCSCREEN']] = 0x60
    return t, log

DPMASK = lambda t, p: t.cpu.m[t.L['B4_DPMASK'] if 'B4_DPMASK' in t.L else 0xB8A9 + p]
# the creature: (rnd & mask[daypart]) + add[daypart], never 0
for part in range(6):
    t, log = machine(part, [0xFF]); mask = t.cpu.m[t.L['B4_DPMASK'] + part]; add = t.cpu.m[t.L['B4_DPADD'] + part]
    v = sim_bt.run_program(t, ['L'], start=t.L['WANDER_O'])
    want = (0xFF & mask) + (add + 1 if add == 0x50 else add)
    check(log['shown'] == [(want or 1, 1)], 'daypart %d: the creature is %d: %r' % (part, want, log['shown']))
    check('wandering creature' in v.transcript() and not log['fights'], 'daypart %d: the offer is shown, leaving fights nothing' % part)
t, log = machine(2, [0xFF]); mask = t.cpu.m[t.L['B4_DPMASK'] + 2]; add = t.cpu.m[t.L['B4_DPADD'] + 2]
v = sim_bt.run_program(t, ['x', 'F'], start=t.L['WANDER_O']); check(log['fights'] == [(0xFF & mask) + add], '(F)ight: a fight against that one kind: %r' % log['fights'])
check(t.peek('GCNT') == 1, 'the picture group is on screen')

t, log = machine(2, [0xFF, 1]); mask = t.cpu.m[t.L['B4_DPMASK'] + 2]; add = t.cpu.m[t.L['B4_DPADD'] + 2]
v = sim_bt.run_program(t, ['A', ' '], start=t.L['WANDER_O']); r = t.cpu.m[t.L['HEROES']:t.L['HEROES'] + 0x65]
check(r[0x16] == (0xFF & mask) + add and r[0x38] == 0x0A and 'joins your party' in v.transcript() and not log['fights'], '(A)llow: the creature becomes the ally (slot 0): %r' % v.transcript()[-40:])
_nm = bytes(r[0:14]).split(b'\0')[0].decode('latin1').strip()
check(len(_nm) > 1 and (_nm + ' joins your party').upper() in v.transcript().upper(), '(A)llow: the message names the creature (%r): %r' % (_nm, v.transcript()[-60:]))

# the idle roll: only underground, only with fights on, 1 in 8192 per tick (a ambush may come first: 1 in 2730)
def idle(seed, under=1, limit=60000):
    t = sim_bt.BT(); t.poke('idleamb', 1); t.poke('encon', 1); t.poke('dunder', under); t.poke('rnd0', seed & 255); t.poke('rnd1', (seed >> 8) | 1)
    v = sim_bt.run_program(t, [('tick', limit), 'x'], start=t.L['GETKEY'], maxsteps=400_000_000)
    return v.ticks, t.cpu.a
res = [idle(s) for s in range(1, 101)]
wand = [tk for tk, a in res if a == 1]; amb = [tk for tk, a in res if a == 0]
print('idle: %d wandering, %d ambushes in 100 waits (expect about 25 / 75)' % (len(wand), len(amb)))
check(10 <= len(wand) <= 45, 'the wandering roll fires: %d of 100' % len(wand))
res0 = [idle(s, under=0, limit=20000) for s in range(1, 41)]
check(all(a != 1 for tk, a in res0), 'no wandering creature in the city')
print('wandering creature: %d checks' % n); print('FAILURES: %d' % bad)
sys.exit(1 if bad else 0)
