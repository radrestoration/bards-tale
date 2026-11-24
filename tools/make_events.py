#!/usr/bin/env python3
"""The scripted dungeon events (special squares of type 1) of all levels, written out in the bytecode of source/events.s.
Each script is a translation of the original's Z80 routine (upstream/levels/level_NN/code/*event_scripts.asm); `PRINT_MESSAGE2 $xx` becomes MSG 0xxx (the level's own text pool),
`call show_pic_and_caption` PIC + CAP, `call enter_text` ASK, `call match_typed_answer` CMP, the fights FIGHT with the groups the script filled into ACTIVE_GUARDIAN /
COMBAT_ACTIVE_FLAG (monster id, number of monsters), and so on.  The scripts of a level are in the order of their squares in special_loc_list.
Level image: word offset of every script, then the code; jump targets are offsets in that image.  Directory (SCR_DIR): 16 words, start of each level's image, + the end of the last."""
import struct

OPS = ['END', 'PIC', 'CLR', 'MSG', 'NL', 'WAIT', 'CAP', 'KEY', 'YN', 'ASK', 'CMP', 'WORDS', 'JMP', 'JZ', 'JNZ', 'JC', 'JNC', 'FIGHT', 'GIVE', 'HAS',
       'CLRCELL', 'SETY', 'SETX', 'LEVEL', 'HURT', 'PICK', 'SETWALL', 'SETFEAT', 'ZEROWALLS', 'PAY', 'NAT', 'MANGAR', 'TESTMANGAR', 'NIGHT', 'FACE2', 'BONUS',
       'GIVEX', 'PNAME', 'TELEPORT']
OPN = {n: i for i, n in enumerate(OPS)}
THRONE, BARRACKS, GIVEALL, HURT1, ONCE = 0, 1, 2, 3, 4

# PIC: the scripts name the picture the C64's own module shows (`ldx #id / jsr $0803`, module noted at each script).  The Z80 ids are not used: in a dungeon the
# Spectrum reads picture id k from its PICTURE_POINTERS entry k - 1, where the level's six own pictures replace entries 06 08 09 0B 17 1B and entries 0C..1A are one
# monster picture, and the C64 gives most events a picture of their own anyway.  A picture bank 5 holds (btc64.SPEC_TO_C64) is drawn by SHOW_PIC with its Spectrum id;
# any other comes from the MON files ($80 + the C64 id: combat.s MONPIC2), and MONPICS tells make_data to put it there.
import btc64 as _btc64
_BANK5 = {}
for _s, _c in sorted(_btc64.SPEC_TO_C64.items()): _BANK5.setdefault(_c, _s)
MONPICS = set()
def P(c):
    if c in _BANK5: return _BANK5[c]
    MONPICS.add(c); return 0x80 | c

class Script:
    """a list of ('label', name) / (opcode, args...) items; args are ints, strings (text) or ('L', label)"""
    def __init__(s): s.items = []
    def __getattr__(s, name):
        if name.upper() in OPN:
            def add(*a): s.items.append((name.upper(), a)); return s
            return add
        raise AttributeError(name)
    def label(s, n): s.items.append(('LABEL', (n,))); return s
    def assemble(s, base):
        """-> bytes, with jump targets relative to the level image at `base`"""
        out = bytearray(); lab = {}; fix = []
        for op, a in s.items:
            if op == 'LABEL': lab[a[0]] = base + len(out); continue
            out.append(OPN[op])
            if op == 'KEY':
                out.append(len(a) // 2)
                for k, t in zip(a[0::2], a[1::2]): out.append(ord(k)); fix.append((len(out), t)); out += b'\0\0'
            elif op in ('JMP', 'JZ', 'JNZ', 'JC', 'JNC'): fix.append((len(out), a[0])); out += b'\0\0'
            elif op == 'CMP': out.append(len(a[0])); out += a[0].encode()
            elif op == 'WORDS':
                out.append(len(a))
                for w in a: out.append(len(w)); out += w.encode()
            elif op == 'FIGHT':
                out.append(len(a))
                for mon, cnt in a: out += bytes([mon, cnt])
            else:
                for v in a: out.append(v)
        for at, t in fix:
            assert t in lab, t
            out[at:at + 2] = struct.pack('<H', lab[t])
        return bytes(out)

def S(): return Script()

def show(s, pic, cap): return s.pic(pic).cap(cap)          # show_pic_and_caption

LEVELS = {}
# ---- level 3 (Sewers 1): the spider statue ----
a = S().pic(P(26)).cap(0x2a).msg(0x2b).key('S', 'search', 'L', 'leave')
a.label('search').msg(0x2c).wait().fight((0x28, 1)).jnz('end').clrcell().label('end').end()
a.label('leave').clr().end()
LEVELS[3] = [a]
# ---- level 4 (Sewers 2): the burning ray, the Tarjan mouth ----
a = S().night().jnz('end').clr().msg(0x28).yn().jnc('no').hurt(30).end()
a.label('no').clr().face2().label('end').end()
b = S().clr().pic(P(45)).msg(0x1d).wait().msg(0x2a).wait().nl().msg(0x29).wait().clrcell().end()
LEVELS[4] = [a, b]
# ---- level 5 (Sewers 3): the long stairs up (one chance per visit) ----
a = S().nat(ONCE).jnz('end').clr().msg(0).msg(0x24).msg(1).yn().jnc('end').level(2).label('end').end()
LEVELS[5] = [a]
# ---- level 7 (Catacombs 2): Bashar Kavilor, the sphinx's dragon ----
a = S().pic(P(29)).clr().msg(0x25).wait().msg(0x13).wait().fight((0x69, 1)).jnz('fled').clrcell().end().label('fled').setx(11).end()
b = S().pic(P(20)).clr().msg(0x26).wait().fight((0x59, 1)).jnz('fled').clrcell().end().label('fled').setx(12).end()
LEVELS[7] = [a, b]
# ---- level 8 (Catacombs 3): King Aildrek ----
a = S().pic(P(40)).cap(0x23).msg(0x24).wait().fight((0x6b, 1)).jz('won').sety(0x12).end().label('won').clrcell().give(0x77, 0x25).end()
LEVELS[8] = [a]
# ---- level 9 (Harkyn's Castle 1): the throne, the guard captain, the robed men, the crystal sword ----
a = S().cap(0x29).label('ask').clr().msg(0x2a).pick(0x32).jc('leave').nat(THRONE).jc('leave').jz('open')
a.nat(HURT1).msg(0x2b).wait().jmp('ask')
a.label('open').msg(0x2c).wait().setwall(14, 9, 0x52).label('leave').clr().end()
b = S().pic(P(23)).cap(0x2d).msg(0x2e).wait().fight((0x54, 1)).jnz('fled').clrcell().end().label('fled').setx(0x11).end()
c = S().pic(P(14)).cap(0x15).msg(0x2f).wait().fight((0x42, 3), (0x42, 3)).jnz('fled').clrcell().nat(GIVEALL).clr().msg(0x30).wait().end()
c.label('fled').setx(11).end()
d = S().cap(0x31).clrcell().give(0x71, 0x33).end()
LEVELS[9] = [a, b, c, d]
# ---- level 10 (Harkyn's Castle 2): the wizened man (VAMPIRE), the silver square, the One God verse (SHIELDS) ----
a = S().pic(P(29)).label('ask').clr().msg(0x26).wait().msg(0x27).msg(0x2e).key('F', 'fight', 'G', 'leave', 'A', 'answer')
a.label('answer').msg(0x14).ask().jc('ask').cmp('VAMPIR').jnz('wrong').msg(0x28).wait().clrcell().end()
a.label('wrong').msg(0x29).wait().jmp('ask')
a.label('fight').fight((0x69, 1)).jnz('leave').clrcell().end()
a.label('leave').setx(8).end()
b = S().clrcell().has(11).jz('end').cap(0x1e).give(0x7a, 0x2a).label('end').end()
c = S().clrcell().pic(P(45)).cap(0x16).msg(0x1d).wait().msg(0x2b).wait().msg(0x2c).ask().jc('end').cmp('SHIELD').jnz('end').give(0x66, 0x2d).label('end').end()
LEVELS[10] = [a, b, c]
# ---- level 11 (Harkyn's Castle 3): the barracks, the old statue, the old man (SKULL) ----
a = S().nat(BARRACKS).jz('pass').pic(P(14)).cap(0x15).msg(0x24).wait().fight((0x42, 99), (0x42, 99), (0x42, 99), (0x42, 99)).jnz('lost')
a.label('pass').clrcell().end().label('lost').setx(11).end()
b = S().label('top').pic(P(46)).cap(0x25).msg(0x17).key('E', 'leave', 'A', 'near')
b.label('near').has(10).jz('eye').msg(0x26).wait().jmp('top')
b.label('eye').msg(0x27).pname().msg(0x28).wait().msg(0x29).wait().fight((0x71, 1)).jnz('leave').clr().msg(0x2a).wait().level(3)
b.label('leave').setx(0x14).end()
c = S().label('top').pic(P(25)).cap(0x19).msg(0x19).msg(0x2b).wait().msg(0x2c).msg(0x2f).key('F', 'fight', 'G', 'leave', 'A', 'answer')
c.label('answer').msg(0x14).ask().jc('top').cmp('SKUL').jnz('wrong').msg(0x2d).wait().jmp('pass')
c.label('wrong').msg(0x2e).wait().jmp('top')
c.label('fight').fight((0x7f, 1), (0x4e, 2), (0x4e, 2)).jnz('leave')
c.label('pass').clrcell().end()
c.label('leave').clr().sety(6).end()
LEVELS[11] = [a, b, c]
# ---- level 12 (Mangar's Tower 1... the Amber Tower): the golem riddle (STONE GOLEM), the sinister riddle, the silver triangle, the crystal golem, Kylearan ----
a = S().pic(P(45)).cap(0x16).msg(0x1d).msg(0x2c).ask().jc('end').cmp('STONE GOLE').jnz('end').sety(8).setx(9).label('end').end()
b = S().pic(P(45)).cap(0x16).msg(0x1d).msg(0x2d).ask().jc('end').cmp('SINISTE').jnz('wrong').setwall(6, 1, 0x58).clr().msg(0x25).clrcell().end()
b.label('wrong').clr().msg(0x18).label('end').end()
c = S().clrcell().has(13).jz('end').cap(0x1e).give(0x7c, 0x2e).label('end').end()
d = S().label('top').pic(P(34)).cap(0x26).msg(0x27).key('E', 'leave', 'F', 'fight')
d.label('fight').fight((0x77, 1)).jnz('leave').clr().has(9).jz('done').msg(0x28).wait().jmp('top')
d.label('done').clrcell().end().label('leave').sety(2).end()
e = S().has(14).jz('done').pic(P(43)).cap(0x1c).msg(0x2f).wait().msg(0x29).wait().msg(0x2a).wait().msg(0x2b).wait().givex(0x70, 0x3d).msg(0x1b).wait().clr()
e.label('done').clrcell().end()
LEVELS[12] = [a, b, c, d, e]
# ---- level 13 (the tower): the magic mouth that sends you on ----
a = S().pic(P(45)).cap(0x16).msg(0x1d).msg(0x25).wait().cap(0x26).teleport().end()
LEVELS[13] = [a]
# ---- level 14: the silver circle (CIRCLE) ----
a = S().clrcell().has(12).jz('end').pic(P(45)).cap(0x16).msg(0x1d).msg(0x24).ask().jc('end').clr().cmp('CIRCL').jnz('wrong').give(0x7b, 0x25).end()
a.label('wrong').msg(0x18).label('end').end()
LEVELS[14] = [a]
# ---- level 15: the keymaster (50,000 gold), the seven words ----
a = S().has(15).jz('done').pic(P(25)).label('ask').clr().msg(0x19).msg(0x2d).wait().msg(0x2a).key('F', 'fight', 'B', 'buy', 'E', 'leave')
a.label('leave').setx(0x14).end()
a.label('fight').msg(0x2b).wait().fight((0x3c, 3), (0x3c, 3), (0x7f, 1)).jnz('leave')
a.label('done').clrcell().end()
a.label('buy').clr().pick(0x2e).jc('ask').pay(5, 4).jz('pay').msg(0x1a).wait().jmp('ask')
a.label('pay').clrcell().givex(0x78, 0x3d).wait().end()
b = S().pic(P(45)).cap(0x16).msg(0x1d).msg(0x2f).words('LIE', 'WITH', 'PASSION', 'AND', 'BE', 'FOREVER', 'DAMNED').jnz('fin').msg(0x2c).setfeat(9, 3, 2)
b.label('fin').wait().clrcell().end()
LEVELS[15] = [a, b]
# ---- level 16: the vampire's coffin, the sleeping dragons, Odin's riddle (THOR), the walls that vanish ----
a = S().clr().msg(0x26).key('O', 'open', 'E', 'leave')
a.label('leave').setx(11).end()
a.label('open').msg(0x27).wait().fight((0x6e, 1)).jnz('leave').clrcell().end()
b = S().clr().msg(0x29).wait().fight((0x65, 1), (0x65, 1)).jnz('lost').clrcell().end().label('lost').sety(7).end()
c = S().clrcell().pic(P(45)).cap(0x16).msg(0x1d).msg(0x2a).ask().jc('end').cmp('THOR').jnz('end').give(0x7d, 0x2b).label('end').end()
d = S().zerowalls().clrcell().end()
LEVELS[16] = [a, b, c, d]
# ---- level 17 (Mangar's Tower): the three shapes, the Spectre Snare, the lich, the boiling pool, the treasure, the Mighty One, the trap, Mangar ----
a = S().clr().msg(0x23).wait().has(11).jnz('done').has(12).jnz('done').has(13).jnz('done').setwall(15, 10, 0x52).label('done').clrcell().end()
b = S().clrcell().has(0x28).jz('end').clr().msg(0x1d).msg(0x2c).ask().jc('end').cmp('SPECTRE SNAR').jnz('end').givex(0x7f, 0x2d).wait().label('end').end()
c = S().testmangar().jz('end').fight((0x7c, 2)).jnz('end').clrcell().label('end').end()
d = S().clr().msg(0x24).key('D', 'dive', 'E', 'exit')
d.label('exit').sety(9).end()
d.label('dive').hurt(5).clr().sety(6).setx(10).end()
e = S().clr().msg(0x25).msg(0x13).wait().fight((0x75, 1), (0x75, 1)).jz('clr').sety(0x12).end().label('clr').clrcell().end()
f = S().pic(P(45)).cap(0x16).msg(0x1d).msg(0x2e).hurt(15).wait().clrcell().end()
g = S().fight().clrcell().end()
h = S().testmangar().jnz('end').pic(P(44)).cap(0x26).msg(0x27).wait().msg(0x28).wait().fight((0x6f, 2), (0x6e, 3), (0x76, 1)).jnz('lost')
h.clrcell().setwall(1, 1, 8).setwall(2, 7, 0x48).mangar().pic(P(43)).cap(0x1c).msg(0x29).wait().msg(0x2a).wait().msg(0x2b).wait().msg(0x1b).wait().bonus()
h.label('lost').sety(0x13).label('end').end()
LEVELS[17] = [a, b, c, d, e, f, g, h]

def build():
    """-> (blob, directory offsets list): blob = the images of levels 2..17 back to back; directory: start of each level's image + the end (17 words)"""
    blob = bytearray(); starts = []
    for lv in range(2, 18):
        starts.append(len(blob))
        sc = LEVELS.get(lv, [])
        if not sc: continue
        base = 0; head = 2 * len(sc); parts = []; at = head
        for s in sc:
            code = s.assemble(at)
            parts.append((at, code)); at += len(code)
        img = b''.join(struct.pack('<H', o) for o, _ in parts) + b''.join(c for _, c in parts)
        # jump targets are relative to the image start: assemble() used offsets inside the image already
        assert len(img) <= 256, (lv, len(img))
        blob += img
    starts.append(len(blob))
    return bytes(blob), starts

if __name__ == '__main__':
    blob, starts = build()
    print('%d bytes; levels:' % len(blob), [(lv + 2, starts[lv + 1] - starts[lv]) for lv in range(16) if starts[lv + 1] > starts[lv]])
