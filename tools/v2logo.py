"""Vol. 2 title logo トップをねらえ！ -> "Aim for the / Top!" (user 2026-12-21: title screens too).
On the red title screen the logo is 8 sprites of 32x64 (SAT at the title, captures/titles/v2card/sat_t.bin:
x 16-240 step 32, y 112, patterns $340-$3BF), all from record 8 of the title picture archive (data sector 608,
tools/v2title.py; palette + one 8 KB sprite entry). Colours (sprite palette 0): letters 15 (white) with 5 / 3
edge tones; 1 = the robot silhouette where it runs behind the logo (part of the same sprites - kept, holes where
letters were are filled from the neighbouring pixels of the row). Kept: "GunBuster" (x 28-120, y 158-176).
New letters: white 15 with a dark 1 edge, Comic Sans Bold (as the other logos, tools/v1logo.py). Re-packed in
place at its old length. build(data) -> [(offset, bytes)]"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2, v1logo
from v2title import cells_get, cell_put
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC, REC, PAT0 = 608, 8, 0x340
SPRITES = [(16 + 32 * k, 112, p) for k, p in enumerate([0x340, 0x360, 0x380, 0x3A0, 0x350, 0x370, 0x390, 0x3B0])]
LETTER = (15, 5, 3)
FILL, EDGE, ROBOT = 15, 1, 1
# cells of the robot sprites (records 3 and 4) above the logo that hold the tops of ト / プ / ° (record, raw offset, x, y)
EXTRA = [(3, 1920, 32, 80), (3, 3840, 48, 80), (3, 3968, 96, 80), (3, 5888, 112, 80), (3, 6016, 128, 80),
         (3, 8064, 32, 96), (4, 0, 48, 96), (4, 128, 64, 96), (4, 2048, 80, 96), (4, 2176, 96, 96), (4, 4096, 112, 96),
         (4, 4224, 128, 96), (3, 7936, 144, 80)]
LINES = [('Aim for the', 26, 114, (16, 240)), ('Top!', 38, 135, (122, 246))]

def cells():
    for x0, y0, pat in SPRITES:
        for cy in range(4):
            for cx in range(2):
                yield x0 + 16 * cx, y0 + 16 * cy, ((pat - PAT0) + 2 * (cx + 2 * cy)) << 6

def build(data, want_canvas=False):
    """data = the data track WITH tools/v2title.py already applied (record 4 holds its captions too)."""
    a0 = ARC * 2048; arc = data[a0:a0 + 96 * 2048]; T = pic2.table(arc)
    ents = {k: pic2.decode(arc, T[k] + 34) for k in (REC, 3, 4)}; raws = {k: bytearray(e['raw']) for k, e in ents.items()}
    where = [(REC, o, X, Y) for X, Y, o in cells()] + EXTRA
    cv = {}
    for k, o, X, Y in where:
        px = cells_get(raws[k], o)
        for y in range(16):
            for x in range(16): cv[(X + x, Y + y)] = px[y][x]
    gun = lambda x, y: 28 <= x < 120 and 158 <= y < 176
    hole = {q for q, c in cv.items() if c in LETTER and not gun(*q)}
    for (x, y) in sorted(hole):
        near = [(x + s, y) for k in range(1, 12) for s in (-k, k) if (x + s, y) in cv and (x + s, y) not in hole]
        cv[(x, y)] = ROBOT if near and cv[near[0]] == ROBOT and sum(cv[q] == ROBOT for q in near[:4]) >= 2 else 0
    v1logo.FONT = 'C:/Windows/Fonts/comicbd.ttf'
    for s, size, top, xr in LINES:
        on = v1logo.text_px(s, size, top, xr)
        ring = {(x + dx, y + dy) for (x, y) in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - on
        for q in ring:
            if q in cv and q[1] >= 112: cv[q] = EDGE
        for q in on:
            assert q in cv and q[1] >= 112, ('letter outside the logo sprites', q)
            cv[q] = FILL
    if want_canvas: return cv
    for k, o, X, Y in where:
        cell_put(raws[k], o, [[cv[(X + x, Y + y)] for x in range(16)] for y in range(16)])
    out = []
    for k, e in ents.items():
        if bytes(raws[k]) == e['raw']: continue
        n = e['end'] - (T[k] + 34); out.append((a0 + T[k] + 34, v1logo.pack(e, bytes(raws[k]), n)))
    return out

def preview(data, shot):
    from PIL import Image
    pal = open(os.path.join(ROOT, 'captures', 'titles', 'v2card', 'pal_t.bin'), 'rb').read()
    rgb = lambda n: tuple(((int.from_bytes(pal[2 * n:2 * n + 2], 'little') >> s) & 7) * 36 for s in (3, 6, 0))
    im = Image.open(shot).convert('RGB')
    for (x, y), c in build(data, True).items():
        if c and x < im.width and y < im.height: im.putpixel((x, y), rgb(256 + c))
    return im

if __name__ == '__main__':
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    import v2title
    d = bytearray(d)
    for o, b in v2title.build(bytes(d)): d[o:o + len(b)] = b
    print([(hex(a), len(b)) for a, b in build(bytes(d))])
