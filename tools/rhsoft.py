"""Vol. 2 opening, the two Riverhill Soft screens at the end of the attract loop (user 2026-12-21: "a largely red
one, then a largely blue one"). Both come from the picture archive at data sector 704 (15 records, table as
tools/pic2.py; the game loads its first 20 sectors to Super RAM bank $68 and unpacks from there - so every record
is re-packed in place at its old length).
  Red screen: dark emblem sprites over the red texture; the white line 株式会社リバーヒルソフト (colour 15, shading
    2-6) is drawn inside the emblem sprites = record 12 (one 8 KB sprite entry, loaded at VRAM byte $1000; cell
    positions from the SAT at the screen, captures/v2rand/rh/red_sat.bin). The RIVERHILL icon left of the text is
    kept; the text becomes "Riverhill Soft Inc." (white, dark edge). Holes left by the old letters are filled from
    the row (emblem colour 9 where the emblem runs behind, else transparent = the red texture).
  Blue screen: record 14 = background picture (palette + BAT + tiles): 提供 -> "Presented by", 株式会社リバーヒル
    ソフト -> "Riverhill Soft Inc."; the RIVERHILL SOFT logo in the middle is kept.
build(data) -> [(offset, bytes)]"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2, v1logo, xpics1
from v2title import cells_get, cell_put

ARC, NSEC = 704, 32
FONT = 'C:/Windows/Fonts/arialbd.ttf'
# red screen: (x, y, raw offset in record 12) of every emblem cell on the text rows (SAT coordinates)
RED_CELLS = [(32, 80, 4736), (32, 96, 4992), (80, 80, 6656), (96, 80, 6784), (112, 80, 768), (16, 96, 4864),
             (48, 96, 6912), (64, 96, 7040), (80, 96, 1024), (96, 96, 1152), (112, 96, 3072), (16, 112, 3328),
             (32, 112, 3456), (48, 112, 5376), (64, 112, 5504), (80, 112, 7424), (96, 112, 7552), (112, 112, 1536),
             (128, 80, 896), (144, 80, 2816), (160, 80, 2944), (128, 96, 3200), (144, 96, 5120), (160, 96, 5248),
             (176, 96, 7168), (192, 96, 7296), (208, 96, 1280), (224, 96, 1408), (128, 112, 1664), (144, 112, 3584),
             (160, 112, 3712), (176, 112, 5632), (192, 112, 5760), (208, 112, 7680)]
LETTER = (15, 2, 3, 4, 5, 6)
EMBLEM = 9
TEXT_X0 = 52                               # the RIVERHILL icon (left of this) is kept
RED_LINE = ('Riverhill Soft Inc.', 15, 99, (TEXT_X0, 196))

def red(data):
    a0 = ARC * 2048; arc = data[a0:a0 + NSEC * 2048]; r = pic2.table(arc)[12]
    e = pic2.decode(arc, r + 34); raw = bytearray(e['raw'])
    cv = {}
    for X, Y, o in RED_CELLS:
        px = cells_get(raw, o)
        for y in range(16):
            for x in range(16): cv[(X + x, Y + y)] = px[y][x]
    hole = {q for q, c in cv.items() if c in LETTER and q[0] >= TEXT_X0}
    for (x, y) in sorted(hole):
        near = [(x + s, y) for k in range(1, 14) for s in (-k, k) if (x + s, y) in cv and (x + s, y) not in hole]
        vert = [q for q in ((x, y - 1), (x, y + 1)) if q in cv and q not in hole]
        cv[(x, y)] = EMBLEM if near and sum(cv[q] == EMBLEM for q in near[:4] + vert) >= 2 else 0
    v1logo.FONT = FONT
    s, size, top, xr = RED_LINE
    on = v1logo.text_px(s, size, top, xr)
    ring = {(x + dx, y + dy) for (x, y) in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - on
    for q in ring:
        if q in cv: cv[q] = 1
    for q in on:
        assert q in cv, ('letter outside the emblem sprites', q)
        cv[q] = 15
    for X, Y, o in RED_CELLS:
        cell_put(raw, o, [[cv[(X + x, Y + y)] for x in range(16)] for y in range(16)])
    return cv, [(a0 + r + 34, v1logo.pack(e, bytes(raw), e['end'] - (r + 34)))]

def blue_pic(data):
    a0 = ARC * 2048; arc = data[a0:a0 + NSEC * 2048]; r = pic2.table(arc)[14]
    p = xpics1.Pic(arc, r); p.spare = True                     # blank unused tile slots may hold new letters
    from collections import Counter
    white = Counter(p.px[(x, y)] for x in range(60, 200) for y in range(178, 196)).most_common(2)
    W = [c for c, _ in white if c != p.px[(4, 4)]][0]           # text colour (the other is the blue background)
    BG = p.px[(4, 4)]; other = tuple(c for c in range(16) if c != BG)   # letters + their light-blue shading
    p.erase((30, 14, 226, 72), other)
    p.erase((16, 166, 240, 206), other)
    p.ttf('Presented by', FONT, 20, (24, 0, 232, 0), 32, W)
    p.ttf('Riverhill Soft Inc.', FONT, 14, (24, 0, 232, 0), 180, W)
    return p, a0, r

def build(data):
    out = red(data)[1]
    p, a0, r = blue_pic(data)
    p.finish(pack=False)
    # record 14 is the archive's last record (ends $9EC3, zeros after); the game loads the archive's first 20
    # sectors (to $A000), so the record may grow into that tail - kept 64 bytes short of it.
    def enc(raw, e):
        best = min([e['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512],
                   key=lambda dd: len(pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'])))
        b = pic2.encode(raw, e['flag'], e['b4'], e['size'], best, hdr2=e['hdr2']); assert pic2.decode(b, 0)['raw'] == raw
        return b
    braw = b''.join(w.to_bytes(2, 'little') for w in p.bw)
    new = bytes(p.pal) + enc(braw, p.bat) + enc(bytes(p.banks[0]), p.til)
    assert p.t2 is None and r + len(new) <= 0xA000 - 64, ('record 14 too long', hex(r + len(new)))
    old_end = p.til['end']
    arc = data[a0:a0 + NSEC * 2048]
    assert not any(arc[old_end:0xA000]), 'data after record 14'
    out.append((a0 + r, new + bytes(max(0, old_end - r - len(new)))))
    return out

if __name__ == '__main__':
    from PIL import Image
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    print([(hex(a), len(b)) for a, b in build(d)])
    cv, _ = red(d)
    import logo_sprites as L
    pal = open(os.path.join(ROOT, 'captures', 'v2rand', 'rh', 'red_pal.bin'), 'rb').read()
    im = Image.new('RGB', (256, 64), (200, 20, 20))
    for (x, y), c in cv.items():
        if c and 0 <= x < 256: im.putpixel((x, y - 80), L.rgb(pal, 256 + c))
    im.resize((768, 192), Image.NEAREST).save(sys.argv[1] + '_red.png')
    bp = blue_pic(d)[0]; bp.finish(pack=False); bp.image().save(sys.argv[1] + '_blue.png')
