#!/usr/bin/env python3
"""Bard's Tale (ZX) picture decoder + Mode 1 preview.  Own implementation of show_pic_by_A
(upstream/code/8923-89AD__show_name_and_pic.asm); cross-checked against upstream's emulation (--check).
Picture = 860 bytes -> 80x86 1bpp.  Stream: byte0 = run marker; marker,len,val = (len+3) x val; every byte CPL'd.
Layout: pass 0 -> even rows, pass 1 -> odd rows; per pass 10 columns of 43 bytes, top to bottom."""
import sys, os, struct
import numpy as np
from PIL import Image

PIC_TABLE = 0xC288          # ___table_58, 16-bit LE pointers, ids 0..$1B (per upstream docs)
BASE = 0x5B00

def load_mem(path):
    d = open(path, 'rb').read()
    assert len(d) == 0x10000 - BASE, len(d)
    m = bytearray(0x10000); m[BASE:] = d
    return m

def unpack(stream, n=860):
    marker = stream[0]; out = bytearray(); i = 1
    while len(out) < n:
        b = stream[i]; i += 1
        if b == marker:
            ln, v = stream[i], stream[i + 1]; i += 2
            out += bytes([v ^ 0xFF]) * (ln + 3)
        else:
            out.append(b ^ 0xFF)
    return bytes(out[:n]), i

def to_bitmap(raw):
    img = np.zeros((86, 80), np.uint8)
    a = np.frombuffer(raw, np.uint8)
    for p in range(2):
        for c in range(10):
            for k in range(43):
                img[2 * k + p, c * 8:c * 8 + 8] = np.unpackbits(a[p * 430 + c * 43 + k:p * 430 + c * 43 + k + 1])
    return img            # 1 = ink (set bit)

def pictures(mem):
    seen = {}
    for pid in range(0x1C):
        a = mem[PIC_TABLE + 2 * pid] | mem[PIC_TABLE + 2 * pid + 1] << 8
        if BASE <= a < 0xFFFF and a not in seen: seen[a] = pid
    return {pid: a for a, pid in seen.items()}

# BBC Mode 1 physical colours we may pick for the 4 logical colours
RGB = {'K': (0, 0, 0), 'R': (255, 0, 0), 'G': (0, 255, 0), 'Y': (255, 255, 0), 'B': (0, 0, 255),
       'M': (255, 0, 255), 'C': (0, 255, 255), 'W': (255, 255, 255)}
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])

def tone(img, bw=4, bh=2):
    """Grey 0..1 per pixel: mean of ink over a bw x bh box (nibble wide) = the tone the dither encodes."""
    h, w = img.shape
    t = img.reshape(h // bh, bh, w // bw, bw).mean(axis=(1, 3))
    return t                                  # (43, 20)

def mode1_preview(img, ramp='KRYW', scheme='tone', scale=4):
    """Return RGB image. scheme 'literal' = 2 colours (ink=ramp[3], paper=ramp[0]); 'tone' = tone box-filter
    over each nibble x 2 rows, then 4-level ordered dither at 2x2 inside the box (kept at source resolution)."""
    cols = [RGB[c] for c in ramp]
    h, w = img.shape
    if scheme == 'literal':
        idx = img * 3
    else:
        t = tone(img)                                        # 0..1 per 4x2 block
        tt = np.kron(t, np.ones((2, 4)))                     # back to 86x80
        lev = tt * 3                                         # 0..3 continuous
        base = np.floor(lev).astype(int); frac = lev - base
        thr = (BAYER4[np.arange(h)[:, None] % 4, np.arange(w)[None, :] % 4] + 0.5) / 16
        idx = np.clip(base + (frac > thr), 0, 3)
    rgb = np.array(cols, np.uint8)[idx]
    return Image.fromarray(rgb).resize((w * scale, h * scale), Image.NEAREST)

def main():
    mem = load_mem(os.path.join(os.path.dirname(__file__), '..', 'upstream', 'original', 'game_5B00-FFFF.mem'))
    pics = pictures(mem)
    if '--check' in sys.argv:       # compare with upstream's emulation of the Z80
        import importlib.util
        sp = importlib.util.spec_from_file_location('ic', os.path.join(os.path.dirname(__file__), '..', 'upstream', 'docs', 'bardstale_imagecodec.py'))
        ic = importlib.util.module_from_spec(sp); sp.loader.exec_module(ic)
        bad = 0
        for pid, a in sorted(pics.items()):
            ref, _ = ic._decompress_to_screen(bytes(mem[a:a + 1024]))
            mine = to_bitmap(unpack(bytes(mem[a:a + 1024]))[0])
            for addr, v in ref.items():
                xy = ic.addr_to_xy(addr)
                if not xy: continue
                bx, y = xy; ix, iy = (bx - 1) * 8, y - 8
                if 0 <= ix < 80 and 0 <= iy < 86 and not np.array_equal(np.unpackbits(np.array([v], np.uint8)), mine[iy, ix:ix + 8]):
                    bad += 1
        print('pictures', len(pics), 'mismatching bytes vs upstream emulation:', bad); return
    out = sys.argv[1] if len(sys.argv) > 1 else 'build/mode1_preview'
    os.makedirs(out, exist_ok=True)
    ids = sorted(pics)
    ramps = ['KRYW', 'KBCW', 'KBYW', 'KMYW']
    for pid in ids:
        img = to_bitmap(unpack(bytes(mem[pics[pid]:pics[pid] + 1024]))[0])
        tiles = [mode1_preview(img, 'KRYW', 'literal')] + [mode1_preview(img, r, 'tone') for r in ramps]
        W = tiles[0].width; H = tiles[0].height
        sheet = Image.new('RGB', (W * len(tiles) + 8 * (len(tiles) - 1), H), (60, 60, 60))
        for i, t in enumerate(tiles): sheet.paste(t, (i * (W + 8), 0))
        sheet.save(os.path.join(out, 'pic_%02X.png' % pid))
    print('wrote', len(ids), 'sheets to', out, '(literal KRYW | tone', ramps, ')')
if __name__ == '__main__': main()
