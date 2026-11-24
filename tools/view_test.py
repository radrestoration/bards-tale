#!/usr/bin/env python3
"""Check the 6502 view/picture code in the headless simulator against the independent Python models (btview, btpic)."""
import os, sys, time
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_bt, btview, btpic
INK, FILL, PIC_INK, PIC_PAPER = 2, 1, 1, 3
VX, VY = 8, 16          # view window origin: cells (1,2)

def run_views():
    """the street view: the C64's pieces by building style (NM04), against btc64.city_view (an independent numpy model of the same rules)"""
    import btc64
    blocks = btc64.city_blocks(btc64.Disc()); bad = 0; n = 0; cyc = []
    pts = [(24, 15, 3), (15, 2, 0), (15, 2, 3), (10, 28, 3), (5, 5, 1), (5, 5, 2), (12, 20, 0), (20, 12, 2), (7, 25, 1), (27, 3, 3), (4, 28, 1), (1, 7, 1)] + \
          [(x, y, f) for x in (3, 14, 22) for y in (4, 16, 26) for f in range(4)] + [(x, y, f) for x in range(0, 30, 3) for y in range(1, 30, 4) for f in range(4)]
    for (x, y, f) in pts:
        cv, c = btview.view(x, y, f)
        if cv is not None: continue              # picture ahead: separate test
        t = sim_bt.BT()
        t.cpu.traps[0xFFEE] = lambda cc: None; t.cpu.m[0xFFEE] = 0x60
        t.poke('posx', x); t.poke('posy', y); t.poke('face', f)
        cyc.append(t.call(t.L['DRAW_VIEW']))
        cells = list(t.cpu.m[t.L['CELL']:t.L['CELL'] + 9])
        want = btc64.city_view(cells, blocks).repeat(2, 0).repeat(4, 1)
        got = t.decode()[VY:VY + 176, VX:VX + 176]
        n += 1
        if cells != c or not np.array_equal(want, got):
            bad += 1; print('MISMATCH', (x, y, f), 'cells', cells == c, 'pixels differ', int((want != got).sum()))
    print('views: %d checked, %d mismatching; DRAW_VIEW cycles min/avg/max %d/%d/%d (2 MHz: %.0f ms avg)' % (n, bad, min(cyc), sum(cyc) // len(cyc), max(cyc), sum(cyc) / len(cyc) / 2000))
    return bad

def run_pics():
    import btc64
    disc = btc64.Disc(); bad = 0
    for pid in sorted(btc64.SPEC_TO_C64):
        cid = btc64.SPEC_TO_C64[pid]
        t = sim_bt.BT(); sent = []
        for a in (0xFFEE, t.L['WRCH']): t.cpu.traps[a] = lambda cc: sent.append(cc.a); t.cpu.m[a] = 0x60       # the OS and (the test build's stub of) the text engine
        cy = t.call(t.L['SHOW_PIC'], a=pid)
        raw = disc.picture(cid)
        a = np.frombuffer(raw, np.uint8); rows = np.zeros((86, 10), np.uint8)
        for p in range(2):
            for c in range(10):
                for k in range(43): rows[2 * k + p, c] = a[p * 430 + c * 43 + k]
        pix = np.zeros((86, 40), np.uint8)
        for i in range(4): pix[:, i::4] = (rows >> (6 - 2 * i)) & 3
        want = pix.repeat(2, 0).repeat(4, 1)
        got = t.decode()[VY:VY + 172, VX + 8:VX + 8 + 160]
        p1, p2 = btc64.palette(disc.colour(cid))
        if not np.array_equal(want, got): bad += 1; print('PIC MISMATCH id', hex(pid), int((want != got).sum()))
        if sent != [19, 1, p1, 0, 0, 0, 19, 2, p2, 0, 0, 0]: bad += 1; print('PALETTE MISMATCH id', hex(pid), sent)
    sent.clear(); t.call(t.L['WALLPAL']); first = list(sent); sent.clear(); t.call(t.L['WALLPAL'])
    if first != [19, 1, 1, 0, 0, 0, 19, 2, 4, 0, 0, 0] or sent: bad += 1; print('WALLPAL wrong', first, sent)
    print('pictures: %d checked, %d mismatching (last SHOW_PIC %d cycles = %.0f ms)' % (len(btc64.SPEC_TO_C64), bad, cy, cy / 2000))
    return bad

def run_monsters():
    """MONPIC: every monster id with a picture loads its MONn group file (*SRLOAD ... 5) and draws the C64 picture with its palette"""
    import btc64
    disc = btc64.Disc(); mp = disc.monster_pictures(); bad = 0; n = 0; loads = 0
    t = sim_bt.BT(fov=True); sent = []; cmds = []
    for a in (0xFFEE, t.L['WRCH']): t.cpu.traps[a] = lambda cc: sent.append(cc.a); t.cpu.m[a] = 0x60
    def oscli(cc):
        cmd = bytes(t.cpu.m[cc.x | cc.y << 8:][:60]).split(b'\r')[0].decode(); cmds.append(cmd); p = cmd.split()
        data = open(os.path.join(sim_bt.B, 'data', 'mon%s.bin' % p[1][3:]), 'rb').read(); addr = int(p[2], 16)
        assert p[0] == '*SRLOAD' and p[3] == '5' and addr + len(data) <= 0xC000 and addr >= 0x8000 + 10817
        t.banks[5][addr - 0x8000:addr - 0x8000 + len(data)] = data
    t.cpu.traps[0xFFF7] = oscli; t.cpu.m[0xFFF7] = 0x60
    for m in range(1, 129):
        sent.clear(); k = len(cmds)
        t.call(t.L['MONPIC'], a=m)
        cy = t.cpu.c; n += 1
        pid = mp[m]
        if pid == 0xFF:
            if not cy: bad += 1; print('monster', m, 'has no picture but carry clear')
            continue
        if cy: bad += 1; print('monster', m, 'carry set'); continue
        pix = btc64.pixels(disc.picture(pid)).repeat(2, 0).repeat(4, 1)
        got = t.decode()[VY:VY + 172, VX + 8:VX + 8 + 160]
        p1, p2 = btc64.palette(disc.colour(pid))
        if not np.array_equal(pix, got): bad += 1; print('MONSTER PIC MISMATCH', m, pid)
        if sent != [19, 1, p1, 0, 0, 0, 19, 2, p2, 0, 0, 0]: bad += 1; print('MONSTER PALETTE', m)
    import make_events; EVPIC_IDS = sorted(make_events.MONPICS | {35, 47})          # (make_data's EVPIC)
    for cid in EVPIC_IDS:                                        # the event / chest / defeat pictures from the MON files (C64 ids: make_data EVPIC)
        sent.clear(); t.call(t.L['MONPIC2'], a=cid); n += 1
        pix = btc64.pixels(disc.picture(cid)).repeat(2, 0).repeat(4, 1)
        got = t.decode()[VY:VY + 172, VX + 8:VX + 8 + 160]
        p1, p2 = btc64.palette(disc.colour(cid))
        if not np.array_equal(pix, got) or sent != [19, 1, p1, 0, 0, 0, 19, 2, p2, 0, 0, 0]: bad += 1; print('EVENT PIC MISMATCH', cid)
    print('monster pictures: %d ids, %d disc loads, %d bad' % (n, len(cmds), bad))
    return bad

def loader_label(name):
    import re
    for l in open(os.path.join(sim_bt.B, 'loader.dbg')):
        if l.startswith('sym\t') and ('name="%s"' % name) in l:
            m = re.search(r'val=0x([0-9A-Fa-f]+)', l)
            if m: return int(m.group(1), 16)
    raise KeyError(name)

def run_title():
    """the boot file's loader draws the title picture first (the stream at $1000 in !BOOT, decoded to the shadow screen) - compare with the quantised C64 intro slide;
    then the game's INIT only waits for a key: it draws nothing over the title and prints no text"""
    import btintro
    t = sim_bt.BT(real=True); m = t.cpu.m
    boot = open(os.path.join(sim_bt.B, 'loader.bin'), 'rb').read()[:0x2000]        # (the title + the loader; the music after them is copied away to bank 7 at once)
    m[0x1000:0x1000 + len(boot)] = boot                       # (the real boot loads LOW over the stream's place only afterwards)
    t.call(loader_label('drawtitle'))
    want = btintro.title_image()[24:224]
    got = t.decode()[24:224]
    bad = int((want != got).sum())
    t2 = sim_bt.BT(real=True); t2.cpu.m[0x1000:0x1000 + len(boot)] = boot; t2.call(loader_label('drawtitle'))
    low = open(os.path.join(sim_bt.B, 'bt-low.bin'), 'rb').read(); t2.cpu.m[0x0E00:0x0E00 + len(low)] = low      # (the real boot loads LOW over the stream afterwards)
    v = sim_bt.run_program(t2, [])                            # INIT runs straight on (no key wait at the title) to the game's first key wait
    ink = want != 0; left = int(((t2.decode()[24:224] == want) & ink).sum()) / int(ink.sum())      # (of the title's non-black pixels)
    bad2 = int(left > 0.5 or v.oscli != [])                   # the title picture is gone (the game screen replaced it), nothing more was loaded
    print('title: %d of %d pixels differ from the title image; INIT goes straight to the game (%.0f%% of the title pixels left on screen); disc loads %s' % (bad, want.size, 100 * left, v.oscli))
    return 1 if (bad or bad2) else 0

def run_loader():
    """the whole boot loader in the simulator: it draws the title (with the credit line) before its first disc command and fills the loading bar in the planned steps"""
    import re, btintro
    from sim6502 import CPU
    t = sim_bt.BT(real=True); c = t.cpu; m = c.m
    boot = open(os.path.join(sim_bt.B, 'loader.bin'), 'rb').read(); m[0x1000:0x1000 + len(boot)] = boot
    steps = [int(x) for x in re.search(r'\.byte (.*)', open(os.path.join(sim_bt.B, 'loadsteps.inc')).read()).group(1).split(',')]
    bad_unpack = False
    cmds = []; snaps = []; first = {}
    B = sim_bt.B; rdb = lambda n: open(os.path.join(B, n), 'rb').read()
    import introlayout
    IL = introlayout.layout()                                   # BANK4 / BANK6 carry the intro's packed parts
    files = {'LOW': rdb('z/low.z'), 'MID': rdb('z/mid.z'), 'CITY': rdb('bt-city.bin'), 'BANK4': IL['bank4'], 'BANK5': rdb('z/bank5.z'), 'BANK6': IL['bank6']}
    clk = [0]; intro_ran = [0]; after_intro = {}
    t.select_bank(0); m[0xF4] = 0                                                  # (the simulator's own sideways RAM banks: empty them, the loader has to fill them)
    for k in range(16): t.banks[k][:] = bytes(0x4000)
    m[0x0400:0x0800] = bytes(0x400)                                                # (page 4 and the hero records: the loader has to fill them)
    t.andy[:] = bytes(0x1000)                                                      # (ANDY too: the loader unpacks the text of segment STRA there)
    m[0x8000:0xC000] = t.banks[0]
    def bar_cols(): return int((t.decode()[251, 40:280] == 1).sum()) // 4
    def oscli(cc):
        cmds.append(bytes(m[cc.x | cc.y << 8:][:40]).split(b'\r')[0].decode())
        w = cmds[-1].split(); d = files[w[1]]; a = int(w[2], 16); m[a:a + len(d)] = d      # *LOAD name addr: the (packed) file image
        if not cmds[1:]: first['img'] = t.decode().copy()          # the screen as the first disc command starts
        snaps.append(bar_cols())
    def osbyte(cc):
        if cc.a == 0: cc.x = 3
        if cc.a == 129:                                       # the intro's key poll: a key after 6 s of intro time (the wipe, the logo flips, the jingle's start)
            intro_ran[0] = 1; cc.y = 0 if clk[0] > 600 else 0xFF; cc.x = 32
    def osword(cc):
        clk[0] += 1
        for k in range(5): m[(cc.x | cc.y << 8) + k] = (clk[0] >> 8 * k) & 255
    def stop(cc): raise sim_bt.Stop()
    for a, f in ((0xFFF7, oscli), (0xFFF4, osbyte), (0xFFF1, osword), (0xFFEE, lambda cc: None), (0xFFE3, lambda cc: None), (0x3000, stop)):
        c.traps[a] = f
        if a != 0x3000: m[a] = 0x60                 # (&3000 holds the music that came with !BOOT until the loader copies it: the trap alone stops there)
    c.sp = 0xFF; c.pc = 0x2C00; c.i = 0
    try:
        while True: c.step()
    except sim_bt.Stop: pass
    final = bar_cols()
    t.banks[t.rom][:] = m[0x8000:0xC000]; banks = t.banks
    tiles = rdb('data/intro/tiles.bin')
    if bytes(banks[7][:len(tiles)]) != tiles: print('LOADER: bank 7 does not hold the intro tiles'); bad_unpack = True
    if not intro_ran[0]: print('LOADER: the intro did not run'); bad_unpack = True
    for name, addr, ref in (('LOW', 0x0E00, rdb('bt-low.bin')), ('MID', 0x3000, rdb('bt-mid.bin')), ('CITY', 0x6000, rdb('bt-city.bin'))):
        if bytes(m[addr:addr + len(ref)]) != ref: print('LOADER: %s is not what the packed file unpacks to' % name); bad_unpack = True
    for k in (4, 5, 6):
        ref = rdb('data/bank%d.bin' % k) if k != 6 else rdb('bank6full.bin')
        if bytes(banks[k][:len(ref)]) != ref: print('LOADER: bank %d is not what the packed file unpacks to' % k, bytes(banks[k][:8]).hex(), ref[:8].hex()); bad_unpack = True
    mus = rdb('bt-mus.bin')                                              # the music came in with !BOOT and was copied to bank 7 at &B800
    if bytes(banks[7][0x3800:0x3800 + len(mus)]) != mus: print('LOADER: bank 7 does not hold the music'); bad_unpack = True
    p9 = rdb('bt-p9.bin')
    if bytes(m[0x0900:0x0900 + len(p9)]) != p9: print('LOADER: &0900 does not hold the page-9 code'); bad_unpack = True
    ini = rdb('bt-init.bin')                                             # INIT's one-shot part -> page 4; the initial party unpacked -> HEROES
    if bytes(m[0x0400:0x0400 + len(ini)]) != ini: print('LOADER: page 4 does not hold INIT'); bad_unpack = True
    if t.andy_in: t.andy[:] = m[0x8000:0x9000]
    an = rdb('bt-andy.bin')
    if bytes(t.andy[0:len(an)]) != an or t.andy_in: print('LOADER: ANDY (&8000) does not hold the text of STRA, or is left paged in'); bad_unpack = True
    an = rdb('bt-andy2.bin')
    if bytes(t.andy[0x900:0x900 + len(an)]) != an: print('LOADER: ANDY (&8900) does not hold the text of STRK'); bad_unpack = True
    heroes = rdb('data/heroes.bin')
    if bytes(m[0x0500:0x0500 + len(heroes)]) != heroes: print('LOADER: HEROES does not hold the initial party'); bad_unpack = True
    want = btintro.title_image()[24:224]; pic = first['img'][24:224]
    end = t.decode()[24:224]; ndiff = int((end != want).sum())
    bad = 0
    print('loader: after the intro the title picture differs from the loader\'s in %d of %d pixels' % (ndiff, want.size))
    bad += int(ndiff > 5000)                                                 # (the intro puts the coloured picture back: the bard may hold another strum pose: ~130 cells)
    bad += int((want != pic).sum() != 0)                                    # the picture was up before any disc command
    ex = btintro.title_extra()
    bad += int((first['img'][232:240] != ex[232:240]).sum() != 0)           # ... and so was the credit line
    bad += int(bad_unpack); bad += int(len(cmds) != 6); bad += int(snaps != [0] + steps[:-1]); bad += int(final != 60)
    print('loader: %d commands, bar columns before each %s (planned %s), final %d, picture and credit line up before the first load: %s' % (len(cmds), snaps, steps, final, 'yes' if not bad else 'NO'))
    return bad

if __name__ == '__main__':
    b = run_views() + run_pics() + run_monsters() + run_title() + run_loader()
    sys.exit(1 if b else 0)
