#!/usr/bin/env python3
"""Read the DATA blocks of a Bard's Tale level overlay straight from the upstream source tree (no assembler needed).
The level source (levels/level_NN/level_NN.asm) includes files named STARTHEX-ENDHEX__name.asm; code files are skipped, data files
(DB / DW / DS lists) are turned into bytes at their start address and checked against the size the file name promises.
Level images are 14789 bytes at $C18C; bytes of code regions stay 0xFF-marked in `known`."""
import os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'upstream')
BASE, SIZE = 0xC18C, 14789

def num(tok, syms):
    t = tok.strip()
    if not t: raise ValueError('empty')
    m = re.fullmatch(r"'(.)'", t)
    if m: return ord(m.group(1))
    if re.fullmatch(r'\$[0-9A-Fa-f]+', t): return int(t[1:], 16)
    if re.fullmatch(r'0[xX][0-9A-Fa-f]+', t): return int(t, 16)
    if re.fullmatch(r'[0-9A-Fa-f]+[hH]', t): return int(t[:-1], 16)
    if re.fullmatch(r'%[01]+', t): return int(t[1:], 2)
    if re.fullmatch(r'\d+', t): return int(t)
    m = re.fullmatch(r'([A-Za-z_][\w.]*)\s*([+-])\s*(\S+)', t)
    if m: v = num(m.group(1), syms); d = num(m.group(3), syms); return v + d if m.group(2) == '+' else v - d
    if t in syms: return syms[t]
    raise KeyError(t)

def split_args(s):
    out = []; cur = ''; q = False
    for ch in s:
        if ch == "'": q = not q
        if ch == ',' and not q: out.append(cur); cur = ''
        else: cur += ch
    out.append(cur); return out

class Level:
    def __init__(self, nn, pool=None, prefer_binary=True):
        self.nn = nn; self.dir = os.path.join(ROOT, 'levels', 'level_%02d' % nn)
        self.mem = bytearray(SIZE); self.known = bytearray(SIZE); self.syms = {}; self.blocks = []; self.problems = []
        # exact data: the level image assembled by SjASMPlus (upstream/recompile/level_NN.bin + .sym, see tools/build_levels.sh); the source parser below is the fallback
        b = os.path.join(ROOT, 'recompile', 'level_%02d.bin' % nn); sy = os.path.join(ROOT, 'recompile', 'level_%02d.sym' % nn)
        if prefer_binary and os.path.exists(b) and os.path.exists(sy):
            self.mem[:] = open(b, 'rb').read(); self.known[:] = b'\x01' * SIZE; self.from_binary = True
            for line in open(sy):
                m = re.match(r'^(\S+):\s+EQU\s+0x([0-9A-Fa-f]+)', line)
                if m: self.syms[m.group(1)] = int(m.group(2), 16)
            return
        self.from_binary = False
        main = os.path.join(self.dir, 'level_%02d.asm' % nn)
        self.lines = []
        self._expand(main)
        self._pass()
    def _expand(self, path):
        """flatten include directives (relative to the upstream root); keep the file each line came from"""
        for line in open(path, errors='replace'):
            m = re.match(r'\s*include\s+"([^"]+)"', line)
            if m:
                p = os.path.join(ROOT, m.group(1))
                if os.path.exists(p): self.lines.append(('@FILE', m.group(1))); self._expand(p); self.lines.append(('@END', m.group(1)))
                continue
            self.lines.append(('L', line.rstrip('\n')))
    def _pass(self):
        addr = BASE; file_start = None; stack = []; self.cur_file = None
        pending = []     # (offset, expr) to resolve in a second pass
        for kind, line in self.lines:
            if kind == '@FILE':
                stack.append((addr, self.cur_file))
                m = re.match(r'.*?/([0-9A-F]{4})-([0-9A-F]{4})__(.+)\.asm$', line)
                self.cur_file = line
                if m:
                    s = int(m.group(1), 16); e = int(m.group(2), 16)
                    addr = s; self.file_range = (s, e)
                    self.blocks.append([line, s, e, 0])
                else: self.file_range = None
                continue
            if kind == '@END':
                if self.blocks and self.blocks[-1][0] == line:
                    b = self.blocks[-1]
                    if b[3] and b[3] != b[2] - b[1] + 1: self.problems.append('%s: parsed %d bytes, name says %d' % (line, b[3], b[2] - b[1] + 1))
                prev_addr, self.cur_file = stack.pop() if stack else (addr, None)
                addr = self.blocks[-1][2] + 1 if (self.blocks and self.blocks[-1][0] == line) else prev_addr
                continue
            s0 = line.split(';', 1)[0].rstrip()
            if not s0.strip(): continue
            parts = re.split(r'\s:\s', s0)            # "DB a : DW b : DW c" = three statements
            for si, s in enumerate(parts):
                if si: s = '\t' + s
                addr = self._stmt(s, addr, pending)
            if self.blocks and self.cur_file == self.blocks[-1][0]: self.blocks[-1][3] = addr - self.blocks[-1][1]
        for a, n, expr in pending:
            try: v = num(expr, self.syms)
            except KeyError as e: self.problems.append('unresolved %s at $%04X' % (e, a)); continue
            for k in range(n): self._put(a + k, (v >> (8 * k)) & 255)
    def _stmt(self, s, addr, pending):
        if True:
            m = re.match(r'^([A-Za-z_][\w.]*):?\s*(.*)$', s) if not s[0].isspace() else None
            rest = s.strip()
            if m and (s.endswith(':') or re.match(r'^[A-Za-z_][\w.]*:', s)):
                lab = m.group(1); self.syms[lab] = addr; rest = s.split(':', 1)[1].strip() if ':' in s else ''
            elif m and re.match(r'^[A-Za-z_][\w.]*\s+(DB|DW|DS|EQU)\b', s, re.I):
                lab = m.group(1); self.syms[lab] = addr; rest = m.group(2)
            if not rest: return addr
            mm = re.match(r'(?i)(DB|DEFB|DW|DEFW|DS|DEFS|EQU|ORG)\b\s*(.*)', rest)
            if not mm: return addr
            op, args = mm.group(1).upper(), mm.group(2)
            if op in ('EQU', 'ORG'): return addr
            if op in ('DB', 'DEFB'):
                for a in split_args(args):
                    a = a.strip()
                    if a.startswith('"') or (a.startswith("'") and len(a) > 3):
                        for ch in a.strip('"\''): self._put(addr, ord(ch)); addr += 1
                    else: pending.append((addr, 1, a)); addr += 1
            elif op in ('DW', 'DEFW'):
                for a in split_args(args): pending.append((addr, 2, a.strip())); addr += 2
            elif op in ('DS', 'DEFS'):
                p = split_args(args); n = num(p[0], self.syms); v = num(p[1], self.syms) if len(p) > 1 else 0
                for _ in range(n): self._put(addr, v); addr += 1
            return addr
    def _put(self, a, v):
        i = a - BASE
        if 0 <= i < SIZE: self.mem[i] = v & 255; self.known[i] = 1
    def rd(self, a): return self.mem[a - BASE]
    def rdw(self, a): return self.mem[a - BASE] | self.mem[a - BASE + 1] << 8

if __name__ == '__main__':
    nn = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    L = Level(nn)
    print('level %d: %d bytes known of %d, %d symbols, %d problems' % (nn, sum(L.known), SIZE, len(L.syms), len(L.problems)))
    for p in L.problems[:20]: print('  ', p)
    for k in ('MAZE_WALLS', 'wall_element_table', 'sprite_00', 'pixel_shift_table', 'MAZE_FEATURES'):
        print(' ', k, hex(L.syms.get(k, 0)))
