#!/usr/bin/env python3
"""Convert the Bard's Tale data for the BBC Master port.  Writes build/data/:
  bank4.bin  (sideways bank 4 @ $8000)  the street's view pieces (the C64's own art, record table + data + near-piece masks), city map, tables, text
  bank5.bin  (sideways bank 5 @ $8000)  picture directory + the game's own compressed location-picture streams
  mon0..3.bin                           monster pictures (by group), loaded from disc on demand
  (bank6.bin: monster names, spell tables, scripts, font, frames; title.bin: the title stream, drawn by the loader)
  bank4.inc / bank5.inc / mon.inc / tables.inc   address equates + generated tables for the assembler
City logic and text come from upstream/original/game_5B00-FFFF.mem (btmap/btview/btpic/bttext); the pictures, street pieces and title from the C64 disc (btc64/btintro)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re
import btmap, btpic, btview, bttext

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'data')
os.makedirs(OUT, exist_ok=True)
M = btmap.load()

# ---- screen layout (Mode 1, 320x256) ----
VIEW_CX, VIEW_CY = 1, 2            # view window top-left, in character cells (8 px, 16 px); 22 x 22 cells
CELLROW = 640                      # bytes per cell row (40 cells * 16)

# ---- bank 4: the city's view pieces (the C64's own art: NM04, four sets of five blocks, one set per building style) ----
# record table first: 4 styles x 8 slots x 8 bytes [strips | $80 if mirrored, lines, leftmost view column, first view line, data ptr (2), mask ptr (2)]
# (mask ptr 0 = opaque only where the pixels are non-zero, else a plane of 2-bit pixels 0 / 3: the near pieces' extent).  Mirroring is done at draw time.
import btc64 as _c64
_disc = _c64.Disc(); _blocks = _c64.city_blocks(_disc)
b4 = bytearray(); inc4 = []
HDR = 4 * 8 * 8
recs = bytearray(); body = bytearray(); slotinfo = []
_dat = {}; _msk = {}
for t in range(4):
    for k in range(5):
        w, h, row, data = _blocks[t * 5 + k]
        _dat[(t, k)] = 0x8000 + HDR + len(body); body += data
    for k in _c64.SLOT_K[6:7]:                          # the near piece (k = 0) gets a mask plane
        w, h, row, data = _blocks[t * 5 + k]
        px, op = _c64.extent_mask(data, w, h)
        plane = bytearray()
        for c in range(w):
            for r in range(h):
                v = 0
                for i in range(4): v = v << 2 | (3 if op[r, c * 4 + i] else 0)
                plane.append(v)
        _msk[(t, k)] = 0x8000 + HDR + len(body); body += plane
    for sl in range(8):
        k = _c64.SLOT_K[sl]; w, h, row, data = _blocks[t * 5 + k]
        mir = _c64.SLOT_MIRROR[sl]; col = _c64.SLOT_COL[sl] - 2
        x0 = col - (w - 1) if mir else col
        assert 0 <= x0 and x0 + w <= 11 and row + h <= 89, (t, sl)      # (a block may be one line too tall: the last line is clipped)
        d = _dat[(t, k)]; m = _msk.get((t, k), 0) if sl in _c64.NEAR_SLOTS else 0
        recs += bytes([w | (0x80 if mir else 0), h, x0, row, d & 255, d >> 8, m & 255, m >> 8])
        if t == 0: slotinfo.append('%dx%d' % (w, h))
b4 += recs + body
def add(name, data):
    global b4
    off = 0x8000 + len(b4); b4 += bytes(data); inc4.append('%s = $%04X' % (name, off)); return off
add('B4_MAP', _c64.city_map(_disc))                  # the C64's street map (building styles in the low three bits)
add('B4_PICMAP', btview.PICMAP)
row30 = [(29 - y) * 30 for y in range(30)]
add('B4_ROW30LO', [v & 255 for v in row30]); add('B4_ROW30HI', [v >> 8 for v in row30])
# view sampling offsets per facing: sample order = VIEW_CELL_0,1,FAR(2),3,4,MID(5),6,7,NEAR(8); (ahead, side) from render_3d_view
AS = [(2, -1), (2, 1), (3, 0), (1, -1), (1, 1), (2, 0), (0, -1), (0, 1), (1, 0)]
dx = []; dy = []
for f in range(4):
    fx, fy = [(0, 1), (1, 0), (0, -1), (-1, 0)][f]; rx, ry = fy, -fx
    for a, s in AS:
        dx.append((fx * a + rx * s) & 255); dy.append((fy * a + ry * s) & 255)
add('B4_DX', dx); add('B4_DY', dy)
inc4.append('B4_SLOTS = $8000')
START = (M[0x5FAD], M[0x5FAC], M[0x5FAE])      # WE_EA(x), SO_NO(y), FACE from the image's initial game-variable block
add('B4_START', START)
# ---- text pools (decoded at build time; the game's 5-bit packing is not needed at run time) ----
def add_pool(name, strings):
    """table of 16-bit absolute addresses, then the strings (CR = newline, 0 terminated)"""
    global b4
    tab = 0x8000 + len(b4); n = len(strings)
    body_start = tab + 2 * n
    addrs = []; body = bytearray()
    for st in strings:
        addrs.append(body_start + len(body)); body += st.encode('ascii') + b'\0'
    b4 += b''.join(bytes([a & 255, a >> 8]) for a in addrs) + body
    inc4.append('%s = $%04X' % (name, tab))
city = bttext.pool(M, 'city'); main = bttext.pool(M, 'main')
assert not any('\\' in t for t in city), 'inflection marker in the city pool'   # main pool ids 90/96/110/113 carry \\s plural markers: handled when those messages are used
assert city[0x5B].endswith('(Q)uit game')
city[0x5B] += '\r(N)ew order\r(1-6) View member'
for _i, _t in enumerate(city):                                                             # the shop menu: the C64 spells it right (nm0d $BBD0 "(I)dentify item")
    if '(I)denitify item' in _t: city[_i] = _t.replace('(I)denitify item', '(I)dentify item')
assert not any('denitify' in _t for _t in city + main)          # the C64 Guild's two walking-key entries (nm1b), which the BBC Guild accepts (walk.s GUILDK) - 2026-11-20
add_pool('B4_T_CITY', city)
add_pool('B4_T_MAIN', main)
add_pool('B4_T_COMPS', [bttext.decode(M, 0x9C20, 0xA5EC, i).rstrip(', ') + '.' for i in range(185, 189)])   # the Z80 compass words "north, " ... "west, " (print_word ids $BA..$BD) ending "." for the street's "You face north." (user 2026-11-21: no dangling comma)

# ---- inns (levels/city/data/E8DE-E8F5__inns_data.asm): {so_no, we_ea, id} x7 ----
inns = bytes(M[0xE8DE:0xE8DE + 21]) + bytes([0xFF])
add('B4_INNS', inns)

# ---- party data ----
# 7 hero records of $65 bytes: slot 0 = the ally slot (the ENEMY placeholder, empty), slots 1..6 = the party (BRIAN THE FIST ... OMAR), as in the image
# (find_hero_by_B: ix = HEROES + (b+1)*$65 with HEROES the blank template; code/61D8-61F4__find_hero.asm).  A record whose first byte is 0 is an empty slot.
HEROES = 0x5C83
heroes = b''.join(bytes(M[HEROES + (i + 1) * 0x65:HEROES + (i + 2) * 0x65]) for i in range(7))
open(os.path.join(OUT, 'heroes.bin'), 'wb').write(heroes)
race_base = bytes(M[btmap.slot_ptr(M, 4):btmap.slot_ptr(M, 4) + 35])        # RACE_STAT_BASE: 7 races x 5 (St IQ Dx Cn Lk)
add('B4_RACEBASE', race_base)
elig, _ = btmap.expand(M, btmap.slot_ptr(M, 0x6F), 70)                       # CLASS_ELIGIBILITY: 10 x race + class, RLE expanded
add('B4_ELIG', elig)
add('B4_STATUSES', bytes(M[btmap.slot_ptr(M, 0x66):btmap.slot_ptr(M, 0x66) + 0x62]))   # 2-char pairs: AC readouts +0, class codes +$2A, conditions +$42
# race and class names: monster-pool words $80-$86 and $87-$90 (print_word uses id - 1)
add_pool('B4_T_RACE', [bttext.decode(M, 0x9C20, 0xA5EC, i) for i in range(127, 134)])
add_pool('B4_T_CLASS', [bttext.decode(M, 0x9C20, 0xA5EC, i) for i in range(134, 144)])

# ---- items (shop and inventory) ----
# Table conventions of lookup_addr_table (checked on the real heroes: calc_armor_class reproduces all six stored AC values):
#   entry = label+1; slots < $67 flat (table[i] = byte at label+i); slots >= $67 are $FC,count,value run-length encoded; slots >= $72 are indexed one higher.
# item id 0 = empty slot; item names are items-pool ids 0..126 for item ids 1..127 (always printed capitalised).
add_pool('B4_T_ITEM', [bttext.decode(M, 0x9B95, 0xA23F, i, upper=True) for i in range(127)])
def flat(slot, n=128, shift=0):
    p = btmap.slot_ptr(M, slot)
    if slot >= 0x67:
        e, _ = btmap.expand(M, p, n + 1 + shift); return bytes(e[shift:shift + n])
    return bytes(M[p:p + n])
add('B4_PRICE', flat(0x13))                      # packed price: bits 0-2 = decimal place (0 = units), bits 3-7 = amount: price = amount * 10^place
add('B4_EQUIP', flat(0x47))                      # ITEM_EQUIP: which classes can use the item (and with CLASS_EQUIP_MASK)
add('B4_CLASSMASK', flat(0x46, 11))
add('B4_WBONUS', flat(0x73, 128, 1))             # WEAPON_BONUS (RLE, slot >= $72 so item id + 1): low nibble = armour class bonus when equipped
add('B4_STOCK', flat(0x16))                       # PARTY_FILE: shop stock per item id (255 = unlimited, 0 = not sold); bank 4 is RAM loaded once at boot, so the stock
                                                 # survives the city overlay being reloaded after a dungeon (it lived in the overlay until 2026-11-20 and was reset by every return)

# ---- monsters: tables in bank 4, names (singular + plural, inflection resolved at build time) in bank 6 ----
MONST = 127                                                       # monster ids 0..126 (127.. are races, classes, verbs)
def inflect(n):
    """'Dwar\\f\\ves' -> ('Dwarf', 'Dwarves'): the two backslashes split root / singular ending / plural ending ('Kobold\\\\s' has an empty singular ending)"""
    p = n.split('\\')
    if len(p) == 1: return n, n
    assert len(p) == 3, n
    return p[0] + p[1], p[0] + p[2]
mnames = [inflect(bttext.decode(M, 0x9C20, 0xA5EC, i)) for i in range(MONST)]
# The Z80 text pool has EMPTY names for the repeated caster tiers (ids 7 8 | 35-38 | 52-55 | 67-70 | 80-83, found in b-em 2026-11-17: "slays the ."); the C64's name table
# (EA4 $8D0D) gives them the names of ids 21-24: Conjuror, Magician, Sorcerer, Wizard (ids 7, 8 = Conjuror, Magician; the four-tier families repeat the four names)
for _i, _ref in [(7, 21), (8, 22)] + [(b + k, 21 + k) for b in (35, 52, 67, 80) for k in range(4)]:
    assert mnames[_i - 1] == ('', ''), (_i, mnames[_i - 1]); mnames[_i - 1] = mnames[_ref - 1]
add('B4_MHPAC', flat(0x44, 128))                                  # MONST_HP_AC: high nibble = flat hit-point base, low nibble = armour class
add('B4_MENC', flat(0x71, 128))                                   # MONST_HP_ENC (rides slot $71 = OPTION_KEYS): high nibble = hp spread tier, low 3 bits = group size tier
add('B4_RNGMASK', flat(0x64, 8))                                  # RND_RANGE_MASKS: 1, 3, 7, 15, 31, 63, 127, 255
add('B4_DPMASK', bytes(M[0x5C55:0x5C5D]))                         # DAYPART_ROLL_MASK / _ADD: monster id = (rnd & mask[daypart]) + add[daypart]
add('B4_DPADD', bytes(M[0x5C5D:0x5C65]))
b6 = bytearray(); tab = bytearray(); body = bytearray(); base = 0x8000 + 4 * MONST
for sg, pl in mnames:
    a = base + len(body); tab += bytes([a & 255, a >> 8]); body += sg.encode('ascii') + b'\0'
    a = base + len(body); tab += bytes([a & 255, a >> 8]); body += pl.encode('ascii') + b'\0'
b6 = bytes(tab) + bytes(body)
assert len(b6) <= 0x4000

# ---- Temple / Roscoe / tavern / Review Board tables ----
add('B4_XP', flat(0x49, 130))                                   # XP_CLASS_THRESHOLDS: 13 packed amounts per class (code = amount * 10^place); entry L = XP needed to leave level L
add('B4_TEMPLE', bytes(M[btmap.slot_ptr(M, 0x12):btmap.slot_ptr(M, 0x12) + 18]))   # TEMPLE_HEAL_COST: 9 little-endian words indexed by status (8 = level drain)
add('B4_HPMASK', flat(0x0E, 10))                                # CLASS_HP_GAIN_MASK
add('B4_RUMOR', flat(0x0B, 20))                                 # BARKEEP_RUMORS: city message ids
add('B4_SWAPTPL', bytes(M[0x7DB4:0x7DB8]))
add('B4_EFFECT', flat(0x67))                                   # ITEM_EFFECTS: effect id per item id (Onyx Key $0E, Master Key $0F)
add('B4_SPCOST', flat(0x0C, 8))                                 # SPELL_LEVEL_COST: price code of the next spell level, indexed by the current level (0 = free)                      # SWAP_STAT_TEMPLATE: the "drained stats" parameter signature

# ---- city location screens, one per LOCATION_HANDLERS index.  DEMO v0: the entry screen only (name, picture, text, wait for the exit key);
# each entry is checked against the handler source it was transcribed from. ----
SRC = os.path.join(ROOT, 'upstream', 'levels', 'city', 'code')
PIC = dict(re.findall(r'^(PIC_\w+)\s+EQU \$([0-9A-F]+)', open(os.path.join(ROOT, 'upstream', 'constants.asm')).read(), re.M))
PIC = {k: int(v, 16) for k, v in PIC.items()}
def tok(t): t = t.strip(); return int(t[1:], 16) if t.startswith('$') else int(t)
def check_src(fn, obj, pic, msgs):
    txt = open(os.path.join(SRC, fn)).read()
    if pic is not None:
        mm = re.findall(r'SHOW_NAME_AND_PICTURE\s+(\S+),(PIC_\w+)', txt)
        assert any(tok(o) == obj and PIC[p] == pic for o, p in mm), (fn, 'name/picture', mm)
    else:
        mm = re.findall(r'FIND_INN\s+(\S+)', txt); assert any(tok(o) == obj for o in mm), (fn, 'find_inn', mm)
    lists = [[tok(x) for x in l.split(';')[0].split(',')] for l in re.findall(r'PRINT2_IN_LOOP\s*\n\s*DB ([^\n]+)', txt)]
    flat = [m for l in lists for m in l]
    if msgs[-1] == 0xFF: assert msgs in lists, (fn, 'message list', msgs, lists)
    else: assert all(x in flat or re.search(r'PRINT_MESSAGE2\s+\$%02X\b' % x, txt) for x in msgs), (fn, msgs)
# idx: (source file, name_obj, picture or None, messages, any-key-exits)
LOC = {
    0:  ('ED0D-ED2C__proc_empty_building.asm', 5, PIC['PIC_BUILDING'], [0x20, 8, 0x55, 0xFF], 0),
    1:  ('E747-E7A8__proc_guild.asm', 0x0F, PIC['PIC_GUILD'], [0x14, 0x5B, 8, 0, 0xFF], 2),   # flags 2 = the Guild menu (C/R/E)
    2:  ('EBD8-EBF5__proc_tavern.asm', 1, PIC['PIC_TAVERN'], [0x19, 8, 0x75, 0xFF], 6),     # flags 6 = tavern (O / T / E)
    3:  ('E370-E3CD__proc_shoppe.asm', 3, PIC['PIC_SHOPPE'], [1, 0x57, 8, 0x58, 0xFF], 3),   # flags 3 = Garth's shop (hero number or E)          # (day-time branch; the night branch needs the clock)
    4:  ('E600-E746__proc_temple.asm', 0, PIC['PIC_TEMPLE'], [1, 9, 8, 0x5C, 0xFF], 4),     # flags 4 = Temple (hero number or E)
    5:  ('E91D-E94F__proc_reviewbord.asm', 2, PIC['PIC_REVIEWBOARD'], [0x0D, 8, 0x0E, 0xFF], 7),   # flags 7 = Review Board (A / S / C / E)   # (day-time branch)
    7:  ('ED0D-ED2C__proc_empty_building.asm', 5, PIC['PIC_BUILDING'], [0x20, 8, 0x55, 0xFF], 0),
    14: ('EDBA-EE0D__proc_mad_god.asm', 0, PIC['PIC_TEMPLE'], [0x25, 8, 0x7B, 0xFF], 9),   # flags 9 = Mad God (S)peak / E
    17: ('ED2D-EDB9__proc_roscoe.asm', 9, PIC['PIC_ROSCOES'], [0x29, 8, 0xFF], 5),         # flags 5 = Roscoe's
    18: ('EE58-EEB3__enter_new_location.asm', 0x0A, PIC['PIC_TOWER'], [0x27, 0x4E, 0x28, 8, 0x54, 0xFF], 8),   # proc_amber: flags 8 = tower entrance (T takes the stairs, E leaves)
    19: ('EE58-EEB3__enter_new_location.asm', 0x0B, PIC['PIC_TOWER'], [0x27, 0x4D, 0x28, 8, 0x56, 0xFF], 8),   # proc_castle
    20: ('EE58-EEB3__enter_new_location.asm', 0x0D, None, [0x2B, 0x4C], 1),                                      # proc_mangar_saved, party without the item
    21: ('EEB4-EED2__proc_gate_closed.asm', 0x0E, None, [0x21, 0x50, 0x51, 0xFF], 1),
    23: ('E370-E3CD__proc_shoppe.asm', 3, PIC['PIC_SHOPPE'], [2, 0x4C, 0xFF], 1),              # the shop at night: closed, any key leaves
    24: ('E91D-E94F__proc_reviewbord.asm', 2, PIC['PIC_REVIEWBOARD'], [0x0C, 0x0B, 0x6A, 0x4C, 0xFF], 1),   # the Review Board at night
    22: ('EE58-EEB3__enter_new_location.asm', 0x0C, PIC['PIC_TOWER'], [0x27, 0x4F, 0x28, 8, 0x54, 0xFF], 8),   # proc_mangar_saved: the party holds the Onyx Key
}
desc = bytearray(); dptr = {}
base_desc = 0x8000 + len(b4) + 25 * 2
for idx, (fn, obj, pic, msgs, anykey) in LOC.items():
    check_src(fn, obj, pic, msgs)
    dptr[idx] = base_desc + len(desc)
    desc += bytes([anykey, obj, 0xFF if pic is None else pic] + [x for x in msgs if x != 0xFF] + [0xFF])
tab = b''.join(bytes([dptr.get(i, 0) & 255, dptr.get(i, 0) >> 8]) for i in range(25))
add('B4_LOCDESC', tab + desc)

# ---- monster pictures: loaded on demand from disc into bank 5's spare space (DFS holds only 31 files, so a few group files) ----
# each MONn file = 64 x u16 directory (absolute address by picture id, 0 = not in this file) + the streams; B4_MONPIC[monster id] = picture id
import btc64 as _c
_d = _c.Disc(); _mp = _d.monster_pictures()
B4MON = [min(_mp[m], 0xFF) if m < 128 else 0xFF for m in range(128)]
_ids = []
import make_events as _mev                    # the C64 pictures the event scripts show that bank 5 does not hold (make_events.P), the chest's (35: chest.s, nm1c) and
EVPIC = sorted(_mev.MONPICS | {35, 47, 42})    # 42: Michael Cranford, the credits (nm16: ldx #$2A / jsr $0803)       # adventurer heaven's (47: fight.s DEFEAT, EA4 L6231): in the MON files too
for m in range(1, 128):
    if B4MON[m] != 0xFF and B4MON[m] not in _ids: _ids.append(B4MON[m])
for i in EVPIC + [0x3F]:                     # (+ the city guardian's night picture, NM8F: shown through the same loader)
    if i not in _ids: _ids.append(i)
_strm = {i: _c.encode(_d.picture(i), _c.palette(_d.colour(i))) for i in _ids}
MPCAP = 0xC000 - 0xAA80                       # bank 5 holds < $2A80 bytes (asserted below); the group files load at MPBUF = $AA80
groups = [[]]; _used = 128
for i in sorted(_ids):                        # ascending picture id keeps related monsters together
    if _used + len(_strm[i]) > MPCAP: groups.append([]); _used = 128
    groups[-1].append(i); _used += len(_strm[i])
MPBUF = 0xAA80
mpgrp = [0xFF] * 64
for g, ids in enumerate(groups):
    dirb = bytearray(128); body = bytearray()
    for i in ids:
        a = MPBUF + 128 + len(body); dirb[2 * i] = a & 255; dirb[2 * i + 1] = a >> 8; body += _strm[i]; mpgrp[i] = g
    assert len(dirb) + len(body) <= MPCAP
    open(os.path.join(OUT, 'mon%d.bin' % g), 'wb').write(bytes(dirb + body))
add('B4_WDAM', flat(0x68))                                          # WEAPON_DAMAGE per item id: bits 5-7 die size index, bits 0-4 dice count - 1
add('B4_SPEC', flat(0x6B))                                          # ITEM_SPECATT: low nibble = item type (1 = weapon), high nibble = special attack code
add('B4_CLASSAC', flat(0x3E, 11))                                  # CLASS_AC_BONUS per class (the saving throw's defence rating)
add('B4_PALAC', flat(0x3D, 16))                                    # PALADIN_AC_BY_LEVEL
add('B4_CHIT', flat(0x4C, 11))                                      # CLASS_TO_HIT_BONUS per class
add('B4_DICE', flat(0x4D, 8))                                       # DAMAGE_DICE_MASK: 3,7,15,31,63,127,255,1
add('B4_MSPEC', flat(0x70))                                         # MONST_SPEC: bits 0-4 attack strength, bits 5-7 damage type
add('B4_XPM', flat(0x6D))                                           # per monster type experience value (x256 for ids >= $10)
add('B4_GOLDHI', flat(0x28, 8)); add('B4_GOLDLO', flat(0x29, 8))    # purse masks by daypart: gold = (rnd & GOLDHI) * 256 + (rnd & GOLDLO)
add('B4_MONPIC', B4MON)
add('B4_MPGRP', mpgrp)
open(os.path.join(OUT, 'mon.inc'), 'w').write('MPBUF = $%04X\n' % MPBUF)
MONFILES = len(groups)

assert len(b4) <= 0x4000, len(b4)
import btintro
_ts, _traw = btintro.title_stream()
open(os.path.join(OUT, 'title.bin'), 'wb').write(_ts)      # the title picture stream travels in !BOOT (the loader draws it before anything else loads)
# bank 6 = the monster names, then the title stream at $8C00 (one disc file: the catalogue holds 31)
assert len(b6) <= 0xC00 and len(_ts) <= 0x1C00, 'title stream too big for the boot file'

# ---- spells (exact tables of the original, upstream/tables + data): names, class / level, cost, type, handler parameter, and the family this port implements ----
import re as _re
def _nums(path, label):
    t = open(os.path.join(ROOT, 'upstream', path)).read(); t = t[t.index(label + ':'):]; out = []
    for l in t.split('\n')[1:]:
        l = l.split(';')[0]; m = _re.match(r'\s*DB\s+(.*)', l)
        if m:
            for tok in m.group(1).split(','):
                tok = tok.strip()
                if tok.startswith('$'): out.append(int(tok[1:], 16))
                elif tok.isdigit(): out.append(int(tok))
        elif _re.match(r'\s*[A-Za-z_]+:', l) and out: break
    return out
_H = _nums('data/881B-886C__spell_handler_index.asm', 'SPELL_HANDLER_INDEX'); _P = _nums('data/945E-94C6__spell_handler_param.asm', 'SPELL_HANDLER_PARAM')
_T = _nums('tables/93FF-945D__spell_types.asm', 'SPELL_TYPES'); _C = _nums('tables/93B0-93FE__spell_costs.asm', 'SPELL_COST')
_hn = [l.split()[1] for l in open(os.path.join(ROOT, 'upstream/tables/87E1-881A__spell_handler_addrs.asm')) if l.strip().startswith('DW')]
_names = []; _cls = 0; _lvl = 1
for l in open(os.path.join(ROOT, 'upstream/tables/8DB5-8F0C__spell_names.asm')):
    m = _re.match(r"\s*DB\s+'(\w{4})'", l)
    if m: _names.append((m.group(1), _cls, _lvl))
    m = _re.match(r'\s*DB\s+\$F([0-6])', l)
    if m:
        if int(m.group(1)) == 0: _cls += 1; _lvl = 1
        else: _lvl = int(m.group(1)) + 1
SPN = len(_names); assert SPN == len(_C) == 79
# family: 1 = damage to one foe (dice = parameter, once per caster level), 2 = damage to every member of a group (parameter dice each),
# 3 = heal / cure one hero, 4 = heal / cure the party, 5 = light, 6 = compass, 7 = levitation, 8 = shield, 9 = eye; 0 = not implemented yet
# 10 = a foe group loses its next turn (spell_stat_modifiers: MAST, HYIM), 11 = a foe group is easier to hit (mod_stat_22: FRFO), 12 = a foe group hits less often (spell_flee_effect -> spell_ac_modifier: FEAR, CURS)
# 13 = SPBI (summon_creature: a creature of a foe group joins the party as its ally)
# 14 = party armour class for the fight (mod_stat_5D: PHBL, INVI, MIMI), 15 = the caster's own armour class for the fight (mod_stat_21: SOSH, VANI, AIAR)
# 16 = the summon-monster spells (spell_summon_monster: a canned ally, a monster or an illusion becomes the ally)
# 17 = a hero's attack bonus for the fight (spell_attack_bonus: BASK +4, WROV +10, OGST +7), 18 = extra damage dice for the fight (VOPL +1, MAGA +2)
FAMILY = {'spell_attack_bonus': 17, 'compass_speed_lookup': 18, 'spell_summon_monster': 16, 'mod_stat_5D': 14, 'mod_stat_21': 15, 'summon_creature': 13, 'spell_stat_modifiers': 10, 'mod_stat_22': 11, 'spell_flee_effect': 12, 'compass_setup': 6, 'carpet_setup': 7, 'shield_setup': 8, 'eye_setup': 9, 'light_the_light': 5, 'resolve_spell_effect': 1, 'breath_attack_run': 2, 'spell_breath_attack': 2}
fam = []
for i in range(SPN):
    h = _hn[_H[i] // 2]; f = FAMILY.get(h, 0)
    if h == 'heal_or_cure': f = 4 if _T[i] & 4 else 3
    if h in ('spell_state_0', 'spell_state_1', 'spell_state_4'): f = 21 if _P[i] >= 6 else 22           # an effect of type >= 6 (STTO petrify, DEST kill) removes a foe outright; types 1-5 (POST, MIWP, WIST, ANDE) do nothing to a foe
    if h == 'clamp_defense_bonus': f = 23          # ANMA: the defence bonus (the saving throw's), +2 per cast up to 6
    if h == 'spell_roll_damage': f = 24            # SPTO: parameter d4 to one foe
    if h == 'proc_teleport': f = 28                # APAR (C64 EA4 $6F97): teleport chooser, dungeon only (spells.s SPAPAR)
    if h == 'show_location_info': f = 27          # SCSI (C64 EA4 $6E10): where the party is (spells.s SPSCSI)
    if h == 'spell_reveal_secret': f = 26         # PHDO (C64 EA4 $6DC0): Phase Door, the wall ahead opens until the next turn / step (dungeon.s dphase)
    if h == 'apply_anti_magic': f = 25            # DISB / DIIL (C64 EA4 $61BC): anti-illusion; DIIL ($FF) renames impostors (CH_NEG) "Doppleganger"
    if h == 'check_spell_valid': f = 19 if _names[i][0] in ('HOWA', 'DEBA') else 20      # anti-undead / anti-demon: HOWA, DEBA hit one foe, REDE, DMST a whole group; only listed monsters are hurt (19 / 20)
    fam.append(f)
SPBASE = 0x8C00                                # (the title used to sit here: bank 6 now holds names, spell tables, scripts, font, frames)
sp = bytearray()
for nm, c, l in _names: sp += nm.encode('ascii')
for tbl in (_C[:SPN], _T[:SPN], _P[:SPN], [c << 4 | l for nm, c, l in _names], fam): sp += bytes(tbl)
sp += bytes(flat(0x6A))                     # ITEM_SPELL_CODES: item effect & $7F -> spell code (index of the spell; 90 / 91 = the torch's / lamp's light)
import make_events
_scr, _starts = make_events.build()                         # the scripted dungeon events (source/events.s): directory of 17 words, then the images
SCRBASE = SPBASE + len(sp)
sp += b''.join(bytes([(SCRBASE + 34 + o) & 255, (SCRBASE + 34 + o) >> 8]) for o in _starts) + _scr
TRAPNM = SPBASE + len(sp)                    # chest trap names by kind 0..7, 14 bytes each, zero padded
for _n in ('POISON NEEDLE', 'POISON NEEDLE', 'BLADES', 'DARTS', 'GAS CLOUD', 'SHOCKER', 'CRAZYCLOUD', 'MINDTRAP'): sp += _n.encode('ascii').ljust(14, b'\0')     # the C64's (nm1c $BE94 -> $BEA4..; the Z80 has BLADE, DART, BLADE)
# SUMMON_CREAT (EA4 $9974 of the C64 game; the Z80 listing does not contain it): summon count -> creature (< 5 = a canned template number x 2: 0 Dummy, 2 Joe the Sword, 4 Thor; else a monster id)
SUMMON_CREAT = bytes.fromhex('101d000f6579020a144e333c5f7c6b6f7e3b551d624f7f6b04707c1966 5d'.replace(' ', ''))
# the three canned allies (EA4 $9926 / $9940 / $995A = the Z80's SUMMON_DATA): 15 name bytes (ASCII, space padded here), $FF, AI bytes at +17..+20, attack spec +21, monster id +22, AC +23, HP mask +24, HP base +25
_T = []
for _nm, _tail in (('Dummy', 'ff00ffffffff0100 0b0301'), ('Joe the Sword', 'ff0000000000 0500 0d0014'), ('Thor', 'ff0000000000ff00153f80')):
    _t = _nm.ljust(15).encode('ascii') + bytes.fromhex(_tail.replace(' ', ''))
    assert len(_t) == 26, (_nm, len(_t)); _T.append(_t)
SUMMONB = SPBASE + len(sp)
sp += SUMMON_CREAT + b''.join(_T)
MMAGIC = SPBASE + len(sp)                    # MONST_MAGIC: four AI bytes per monster (0 = melee, $FF = nothing, else a spell code / index): what an ally does on its turn (ally.s)
sp += bytes(flat(0x72, 4 * 128 + 8))     # (the C64 reads a monster's AI bytes at table + 4 * id + 2 .. + 5: see NOTES.md, EA4 $6135)
assert len(sp) < 0x3000
spinc = ['SP_N = %d' % SPN, 'SP_NAMES = $%04X' % SPBASE, 'SP_COST = $%04X' % (SPBASE + 4 * SPN), 'SP_TYPE = $%04X' % (SPBASE + 5 * SPN), 'SP_PARAM = $%04X' % (SPBASE + 6 * SPN),
         'SP_CL = $%04X' % (SPBASE + 7 * SPN), 'SP_FAM = $%04X' % (SPBASE + 8 * SPN), 'SP_ISC = $%04X' % (SPBASE + 9 * SPN), 'SCR_DIR = $%04X' % SCRBASE, 'TRAPNM = $%04X' % TRAPNM, 'MMAGIC = $%04X' % MMAGIC, 'SUMMON_CREAT = $%04X' % SUMMONB, 'SUMMON_T = $%04X' % (SUMMONB + len(SUMMON_CREAT))]
open(os.path.join(OUT, 'spell.inc'), 'w').write('\n'.join(spinc) + '\n')
_b6 = b6.ljust(0xC00, b'\0') + bytes(sp)
import btfont                                  # the port's own text face (tools/btfont.py): appended to bank 6, symbols in font.inc
_fb, _fi = btfont.blob(0x8000 + len(_b6))
import btchrome                                 # the play-area frames (panel layout / wide layout), compressed screen rows 1..24
_c0, _c1 = btchrome.streams()
_cb = 0x8000 + len(_b6) + len(_fb)
_fi += 'CHR_PANEL = $%04X\nCHR_WIDE = $%04X\n' % (_cb, _cb + len(_c0))
import btlz as _lz
open(os.path.join(OUT, 'heroes.z'), 'wb').write(_lz.pack(heroes))     # the initial party (7 records, packed): in !BOOT, the loader unpacks it to HEROES ($0500)
_icb = bytes(_disc.ea4[0x9B56 - 0x4000 + 2:0x9D07 - 0x4000 + 2])     # the C64's active-spell icons, part 2: compass ($9B56, 4 x 48 by facing), shield ($9C16), eye ($9C46, 6 frames 32 apart) - EA4 $7144 / $71AB / $7173
_fi += 'ICONB = $%04X\n' % (0x8000 + len(_b6) + len(_fb) + len(_c0) + len(_c1))
_core = len(_b6) + len(_fb) + len(_c0) + len(_c1) + len(_icb)
assert _core <= 0x4000, 'bank 6 full'
_fi += 'FOV_SRC = $%04X\n' % (0x8000 + _core)      # the fight overlay follows the data in bank 6 at once (tools/join_bank6.py appends it; the unpacker takes any address - no page padding since 2026-11-19)
open(os.path.join(OUT, 'font.inc'), 'w').write(_fi)
open(os.path.join(OUT, 'bank6.bin'), 'wb').write(_b6 + _fb + _c0 + _c1 + _icb)
open(os.path.join(OUT, 'bank4.bin'), 'wb').write(b4)
# the free tail of bank 4 (permanently paged in, RAM) holds the fight's hit point buffer: 4 groups x 100 bytes (combat.s), cleared at the start of every fight
GHP_ADDR = 0x8000 + len(b4); assert GHP_ADDR + 400 <= 0xC000, 'bank 4 has no room for the hit point buffer'
inc4.append('GHP = $%04X' % GHP_ADDR)
open(os.path.join(OUT, 'bank4.inc'), 'w').write('\n'.join(inc4) + '\n')

# ---- bank 5: pictures (the C64 version's art: 40x86 four-colour pixels, per-picture palette; see btc64.py) ----
# Spectrum picture id -> C64 picture id.  Ids 0-12 and 15-27 are byte-identical to the Spectrum art (asserted below);
# 13 (Guild) and 14 (Garth's shop) were redrawn on the C64 (ids 0 and 1: NM50, NM51 - located via ea3 $0D26 callers' X in the C64 shop module).
import btc64
S2C = btc64.SPEC_TO_C64
disc = btc64.Disc()
ptrs = [M[btpic.PIC_TABLE + 2 * i] | M[btpic.PIC_TABLE + 2 * i + 1] << 8 for i in range(0x1C)]
streams = bytearray(); at = {}
dirsize = 0x1C * 2
for pid in range(0x1C):
    c = S2C[pid]
    if c not in at:
        raw = disc.picture(c)
        if pid not in (13, 14):    # the identical ones: C64 raw bytes == Spectrum stream bytes (the Spectrum decoder complements them)
            assert bytes(b ^ 0xFF for b in btpic.unpack(bytes(M[ptrs[pid]:ptrs[pid] + 1024]))[0]) == raw, pid
        at[c] = 0x8000 + dirsize + len(streams)
        streams += btc64.encode(raw, btc64.palette(disc.colour(c)))
dirb = bytearray()
for pid in range(0x1C):
    o = at[S2C[pid]]; dirb += bytes([o & 255, o >> 8])
b5 = dirb + streams
assert len(b5) <= 0x4000 and 0x8000 + len(b5) <= MPBUF, len(b5)
open(os.path.join(OUT, 'bank5.bin'), 'wb').write(b5)
open(os.path.join(OUT, 'bank5.inc'), 'w').write('B5_DIR = $8000\n')
pics = at

# ---- the city '?' (C64 NM10): street ids by square as (count, id) runs over [posy * 30 + posx]; 20 = the Gran Plaz (bit 7 on the C64).
# Squares the party never stands on (buildings; location squares whose C64 value is no street id) take the neighbouring run.
def _qstr(t):
    parts = []
    for part in re.split('(\r)', t):
        if part == '\r': parts.append('13')
        elif part: parts.append('"%s"' % part)
    return ','.join(parts + ['0'])
_sm = _c64.street_map(_disc); _cm = _c64.city_map(_disc); _runs = []; _cur = None; _n = 0
for i in range(900):                          # one byte per run: id * 8 + (count - 1), count 1..8 (2026-11-20: was two bytes, count up to 255 - 418 bytes -> 244)
    v = _cm[(29 - i // 30) * 30 + i % 30]; sid = _sm[i]
    sid = (20 if sid & 0x80 else sid) if (v == 0 or v >> 3) and (sid < 20 or sid & 0x80) else None
    if _n and (sid is None or sid == _cur) and _n < 8:
        _n += 1
    else:
        if _n: _runs.append((_n, _cur))
        if sid is not None: _cur = sid
        _n = 1
_runs.append((_n, _cur)); _runs = [(n, c or 0) for n, c in _runs]
assert sum(n for n, _ in _runs) == 900 and len(_runs) < 256 and all(c < 32 for _, c in _runs)
for i in range(900):                          # every square the party can stand on reads its own street
    v = _cm[(29 - i // 30) * 30 + i % 30]; sid = _sm[i]
    if (v == 0 or v >> 3) and (sid < 20 or sid & 0x80):
        k = i
        for n, c in _runs:
            if k < n: break
            k -= n
        assert c == (20 if sid & 0x80 else sid), i
sl = ['; generated by tools/make_data.py: the city \'?\' (C64 module NM10)', 'STRUNS: ; runs over posy * 30 + posx: street id * 8 + (count - 1)']
sl += ['        .byte ' + ','.join(str(c * 8 + n - 1) for n, c in _runs[k:k + 16]) for k in range(0, len(_runs), 16)]
_names = _c64.street_names(_disc)
for i in range(1, 20):
    sl.append('STN%d: .byte %s' % (i, _qstr(_names[i])))
sl.append('STNLO: .byte 0,' + ','.join('<STN%d' % i for i in range(1, 20)))
sl.append('STNHI: .byte 0,' + ','.join('>STN%d' % i for i in range(1, 20)))
for i, t in enumerate(_c64.time_words(_disc)):
    sl.append('STT%d: .byte %s' % (i, _qstr(t)))
sl.append('STTLO: .byte ' + ','.join('<STT%d' % i for i in range(8)))
sl.append('STTHI: .byte ' + ','.join('>STT%d' % i for i in range(8)))
for lab, a in (('STQON', 0xB6DC), ('STQST', 0xB6E8), ('STQAL', 0xB6F0), ('STQPL', 0xB707), ('STQNOW', 0xB7F8)):
    sl.append('%s: .byte %s' % (lab, _qstr(_c64.nm10_string(_disc, a))))
open(os.path.join(OUT, 'streets.inc'), 'w').write('\n'.join(sl) + '\n')

# ---- the dungeon's "OUCH!" (C64 nm02 LB744, drawn on the first wall bump since a step / turn): three pictures, column-major multicolour bytes,
# from the table at $B788 (pointers), $B78E (byte column * 8), $B791 (columns), $B794 (lines), $B797 (screen line); the view starts at byte column 2, line 8
_n2 = _disc.files['NM02'][0][2:]
def _b(a): return _n2[a - 0xAE00]
ol = ['; generated by tools/make_data.py: "OUCH!" (C64 nm02 LB744), drawn smallest first (OUCH2, OUCH1, OUCH0: it grows)']
for k in (2, 1, 0):
    src = _b(0xB788 + 2 * k) | _b(0xB789 + 2 * k) << 8
    w, h = _b(0xB791 + k), _b(0xB794 + k)
    col, line = _b(0xB78E + k) // 8 - 2, _b(0xB797 + k) - 8
    assert 0 <= col and col + w <= 11 and 0 <= line and line + h <= 88
    ol.append('OUCH%d: .byte %s' % (k, ','.join('$%02X' % _b(src + i) for i in range(w * h))))
    ol.append('OUCH%d_W = %d\nOUCH%d_H = %d\nOUCH%d_X = %d\nOUCH%d_Y = %d' % (k, w, k, h, k, col, k, line))
_fr = lambda u: round((u or 256) * 256 * 5 / 1022727 * 50)     # C64 units of 256 x 5 cycles (0 = 256) -> 50 Hz frames
ol.append('OUCHD: .byte %d, %d    ; vsyncs to wait before picture x (indexed as the C64 $B785,x = %d, %d units): 1 after the small one, 0 after the middle one' % (_fr(_b(0xB785)), _fr(_b(0xB786)), _b(0xB785), _b(0xB786)))
open(os.path.join(OUT, 'ouch.inc'), 'w').write('\n'.join(ol) + '\n')

# ---- the city's guardians (C64 module NM11, run at $B600): squares (y, x) at $B6D2, monster ids $B736, the facing that passes $B740, texts $B6E6
_n11 = _disc.files['NM11'][0][2:]
def _g(a): return _n11[a - 0xB600]
def _gs(a):
    r = ''
    while _g(a) != 0xDC: r += '\r' if _g(a) == 0 else chr(_g(a) & 0x7F); a += 1
    return r
gl = ['; generated by tools/make_data.py: the city guardians (C64 module NM11)']
gl.append('GDY: .byte ' + ','.join('%d' % _g(0xB6D2 + 2 * i) for i in range(10)))
gl.append('GDX: .byte ' + ','.join('%d' % _g(0xB6D3 + 2 * i) for i in range(10)))
gl.append('GDMON: .byte ' + ','.join('$%02X' % _g(0xB736 + i) for i in range(10)))
gl.append('GDDIR: .byte ' + ','.join('%d' % _g(0xB740 + i) for i in range(10)))
_gp = [_g(0xB6E6 + 2 * i) | _g(0xB6E7 + 2 * i) << 8 for i in range(10)]
_gu = sorted(set(_gp))
_GPRE, _GSUF = 'You stand before a gate, which is guarded by ', '. You can:'   # (printed as the city pool's $21 + $52 and GDMENU's start: 2026-11-20, room for the hero sheet)
_cp = bttext.pool(M, 'city'); assert _cp[0x21] + _cp[0x52] == _GPRE
for a in _gu:
    t = _gs(a).replace('Golem.You', 'Golem. You')     # (the original's missing space fixed)
    assert t.startswith(_GPRE) and t.endswith(_GSUF), t
    gl.append('GDT%04X: .byte %s' % (a, _qstr(t[len(_GPRE):-len(_GSUF)])))
gl.append('GDTLO: .byte ' + ','.join('<GDT%04X' % a for a in _gp))
gl.append('GDTHI: .byte ' + ','.join('>GDT%04X' % a for a in _gp))
gl.append('GDMENU: .byte %s' % _qstr(_GSUF + _gs(0xB8DD)))
gl.append('GDNAME: .byte %s' % _qstr(_gs(0xB6C9)))
gl.append('GDPICD = $%02X    ; the statue by day (C64 picture id, NM11 $B622: ldx #)' % _g(0xB623))
gl.append('GDPICN = $%02X    ; by night ($EB = 1, NM11 $B61A)' % _g(0xB61B))
_gps = [k for k, v in S2C.items() if v == _g(0xB623)]; assert PIC['PIC_GUARDIAN'] in _gps, _gps
gl.append('GDPICS = %d    ; the day picture as the Spectrum id SHOW_PIC takes (PIC_GUARDIAN, bank 5)' % PIC['PIC_GUARDIAN'])
open(os.path.join(OUT, 'guard.inc'), 'w').write('\n'.join(gl) + '\n')

# ---- tables for LOW ----
lines = ['; generated by tools/make_data.py', 'PIXB:   ; Mode 1 byte for four pixels of logical colour 0..3', '        .byte $00,$0F,$F0,$FF']
lines.append('MIRT:   ; a byte of four 2-bit pixels mirrored'); [lines.append('        .byte ' + ','.join('$%02X' % _c64.mirror_byte(v) for v in range(i, i + 16))) for i in range(0, 256, 16)]
# Mode 1 address of the first of the two rows that spectrum row sy of the view window occupies (cell col VIEW_CX)
rows = []
for sy in range(96):
    py = 8 * VIEW_CY + 2 * sy                 # a cell is 8 px tall
    rows.append(0x3000 + (py // 8) * CELLROW + (py & 7) + VIEW_CX * 16)
lines.append('VROWLO:'); lines += ['        .byte $%02X' % (r & 255) for r in rows]
lines.append('VROWHI:'); lines += ['        .byte $%02X' % (r >> 8) for r in rows]
open(os.path.join(OUT, 'tables.inc'), 'w').write('\n'.join(lines) + '\n')
print('monster pictures: %d in %d group files' % (len(_ids), MONFILES))
print('bank4 %d bytes (slots: %s), bank5 %d bytes (%d unique pictures), start x=%d y=%d face=%d' % (
    len(b4), ', '.join(slotinfo), len(b5), len(pics), *START))

# ---- the C64's combat sentences (EA4 L4B88 the party's blows, L4DEF the foes', L65C6 a spell at one target, L669B at a group), copied from the disc - build/data/c64text.inc,
# assembled into ANDY (segment STRA) and printed through COPYI (mid.s).  One blob of zero-terminated strings walked by index (CT_* below), and per monster one nibble:
# bits 0-2 = its blow verb pair (EA4 L8817; the pair L8897[2 v], [2 v + 1] picked by a random bit, $4E10), bit 3 = "him" (EA4 L7F28[L7EA8[id]] non-zero) else "it".
_e4 = _disc.ea4
def _r4(a): return _e4[a - 0x4000 + 2]
def _c64s(a):
    out = ''
    while _r4(a) not in (0xFF, 0xDC, 0x00):
        out += chr(_r4(a) & 0x7F); a += 1
    return out
def _ptr(t, i): return _r4(t + 2 * i) | _r4(t + 2 * i + 1) << 8
_verbs = [_c64s(_ptr(0x8897, i)) for i in range(16)]
assert _verbs[0] == ' swings at ' and _verbs[13] == ' reaches toward ' and _verbs[15] == ' stares at ', _verbs
_eff = [_c64s(_ptr(0x8974, i)) for i in range(8)]
assert _eff[0] == ', killing ' and _eff[7] == ' and critically hits ', _eff
_sv1 = [_c64s(_ptr(0x93CA, i)) for i in range(7)]                   # " and fries it for " ...: split round "it" (the "him" table L93D8 is the same with "him")
_sv2 = [_c64s(_ptr(0x93D8, i)) for i in range(7)]
assert all(a.endswith(' it for ') and b == a[:-8] + ' him for ' for a, b in zip(_sv1, _sv2)), (_sv1, _sv2)
_svg = [_c64s(_ptr(0x93E6, i)) for i in range(7)]                   # the group's lines: "is fried for " ...
CTEXT = (_verbs + [_c64s(0x86BF), _c64s(0x86D6), ', and hits ', ' times ', 'for '] + _eff + ['him', 'it', 'A ', 'a ', _c64s(0x915F), _c64s(0x92BB)]
         + [s[:-7] for s in _sv1] + [' for ', ' but it had no effect!', _c64s(0x9313), _c64s(0x9319), _c64s(0x92FD), _c64s(0x92BF).rstrip()] + _svg + ['...'])
assert _c64s(0x86BF) == ' chops at ' and _c64s(0x86D6) == ', but misses!' and _c64s(0x8687) == ', and hits for ' and _c64s(0x92D1).strip() == 'but it had no effect!'
assert _c64s(0x915F) == ' casts a spell ' and _c64s(0x92BB) == 'at ' and _c64s(0x9313) == 'some ' and _c64s(0x9319) == 'One ' and _c64s(0x92FD) == 'repelled the spell!'
_ctn = ['VERB0'] + [None] * 15 + ['CHOPS', 'MISSES', 'ANDHITS', 'TIMES', 'FOR', 'EFF0'] + [None] * 7 + ['HIM', 'IT', 'CAP_A', 'A', 'CASTS', 'AT', 'SV0'] + [None] * 6 + \
       ['SFOR', 'NOEFF', 'SOME', 'ONE', 'REPEL', 'ATPARTY', 'GV0'] + [None] * 6 + ['DOTS']
assert len(_ctn) == len(CTEXT)
_gen = [1 if _r4(0x7F28 + _r4(0x7EA8 + i)) else 0 for i in range(128)]
_nib = [(_r4(0x8817 + i) & 7) | (8 if _gen[i] else 0) for i in range(128)]
_lines = ['; generated by tools/make_data.py from the C64 disc (EA4): the combat sentences, see the comment there']
_lines += ['CT_%s = %d' % (n, i) for i, n in enumerate(_ctn) if n]
_lines += ['CTEXT:'] + ['        .byte "%s",0' % s.replace('"', '",34,"') for s in CTEXT]
open(os.path.join(OUT, 'c64text.inc'), 'w').write('\n'.join(_lines) + '\n')
_lines = ['; generated by tools/make_data.py (EA4 L8817, L7F28 / L7EA8): per monster (by id) one nibble, the even id low: bits 0-2 its blow verb pair, bit 3 "him"', 'MVG:']
_lines += ['        .byte ' + ','.join('$%02X' % (_nib[2 * k] | _nib[2 * k + 1] << 4) for k in range(j, j + 16)) for j in range(0, 64, 16)]
open(os.path.join(OUT, 'mvg.inc'), 'w').write('\n'.join(_lines) + '\n')
print('c64 combat text: %d strings, %d bytes + 64' % (len(CTEXT), sum(len(s) + 1 for s in CTEXT)))

# ---- the active-spell icons, part 1 (EA4 $99A6..$9B55): the torch's flame (3 frames 64 apart, 21 lines: $70DB) and levitation (5 frames 48 apart, 14 lines: $710D),
# three multicolour bytes a line; build/data/icona.inc goes to ANDY (segment STRK), part 2 to bank 6 (ICONB above)
_ica = bytes(_disc.ea4[0x99A6 - 0x4000 + 2:0x9B56 - 0x4000 + 2])
open(os.path.join(OUT, 'icona.inc'), 'w').write('; generated by tools/make_data.py: EA4 $99A6..$9B55 (torch, levitation icons)\nICONA:\n' +
    '\n'.join('        .byte ' + ','.join('$%02X' % b for b in _ica[i:i + 16]) for i in range(0, len(_ica), 16)) + '\n')
