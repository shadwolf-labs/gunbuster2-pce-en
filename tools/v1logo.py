"""Vol. 1 title logo トップをねらえ！ -> "Aim for the / Top!" (user 2026-12-21: title screens too).
The logo over Noriko's close-up on the title screen is 12 sprites of 32x64 (SAT seen at the title,
captures/titles/v1/sat_38.bin): x 16-208, y 128-255 (rows 232+ = a black bar, off screen - left alone), sprite
palette 0. Their patterns ($2C0-$3BF) come from two picture records (tools/pic2.py packing: 34-byte palette + one
8 KB sprite entry), each on the disc twice (the title in the opening and in the second copy of the program data):
  patterns $2C0-$33F: sectors 2311 + $62B and 16652 + $692;  $340-$3BF: 2313 + $687 and 16654 + $6EE.
Kept: "GunBuster" (orange 12 / 11, x < 105, y 209-228). New letters: red 7 with an orange 12 edge as the original,
Comic Sans Bold (same as the 目次 card, tools/xpics1.py). Entries re-packed in place at their old length.
build(data) -> [(offset, bytes)];  python tools/v1logo.py -> captures/titles/v1logo_preview.png"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2
from v2title import cells_get, cell_put
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECS = [(0x2C0, [2311 * 2048 + 0x62B, 16652 * 2048 + 0x692]), (0x340, [2313 * 2048 + 0x687, 16654 * 2048 + 0x6EE])]
SPRITES = [(16, 128, 0x2C0), (48, 128, 0x2E0), (80, 128, 0x300), (112, 128, 0x320), (144, 128, 0x340), (176, 128, 0x360),
           (16, 192, 0x2D0), (48, 192, 0x2F0), (80, 192, 0x310), (112, 192, 0x330), (144, 192, 0x350), (176, 192, 0x370)]
FONT = 'C:/Windows/Fonts/comicbd.ttf'
FILL, EDGE = 7, 12
LINES = [('Aim for the', 30, 132, (16, 208)), ('Top!', 58, 158, (88, 208))]   # text, size, top y, x range

def where(pat):
    for base, offs in RECS:
        if base <= pat < base + 0x80: return base, (pat - base) << 6
    raise ValueError(hex(pat))

def cells(sp):
    x0, y0, pat = sp
    for cy in range(4):
        for cx in range(2):
            yield x0 + 16 * cx, y0 + 16 * cy, pat + 2 * (cx + 2 * cy)

def canvas(raws):
    cv = {}
    for sp in SPRITES:
        for X, Y, p in cells(sp):
            b, o = where(p); px = cells_get(raws[b], o)
            for y in range(16):
                for x in range(16): cv[(X + x, Y + y)] = px[y][x]
    return cv

def text_px(s, size, top, xr):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(FONT, size); im = Image.new('1', (xr[1] - xr[0], 120), 0); dr = ImageDraw.Draw(im)
    dr.fontmode = '1'; w = dr.textlength(s, font=f); assert w <= xr[1] - xr[0] - 2, (s, w); dr.text(((xr[1] - xr[0] - w) / 2, 0), s, font=f, fill=1)
    bb = im.getbbox(); P = im.load()
    return {(xr[0] + x, top + y - bb[1]) for x in range(im.width) for y in range(im.height) if P[x, y]}

def draw(cv):
    for (x, y), c in list(cv.items()):
        gun = x < 105 and 209 <= y < 229 and c in (11, 12)
        if y < 232 and not gun: cv[(x, y)] = 0
    for s, size, top, xr in LINES:
        on = text_px(s, size, top, xr)
        ring = {(x + dx, y + dy) for (x, y) in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - on
        for q in ring:
            if q in cv and q[1] < 232 and cv[q] == 0: cv[q] = EDGE
        for q in on:
            assert q in cv and q[1] < 232, ('letter outside the sprites', q)
            cv[q] = FILL
    return cv

def pack(e, raw, n):
    for dd in [e['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512]:
        try:
            enc = pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'], length=n)
        except AssertionError: continue
        if pic2.decode(enc, 0)['raw'] == raw and len(enc) == n: return enc
    raise AssertionError('logo entry does not fit')

def build(data):
    ents = {}; raws = {}
    for base, offs in RECS:
        es = [pic2.decode(data, r + 34) for r in offs]
        assert all(x['raw'] == es[0]['raw'] for x in es), 'copies differ'
        ents[base] = es; raws[base] = bytearray(es[0]['raw'])
    cv = draw(canvas(raws))
    for sp in SPRITES:
        for X, Y, p in cells(sp):
            b, o = where(p)
            cell_put(raws[b], o, [[cv[(X + x, Y + y)] for x in range(16)] for y in range(16)])
    out = []
    for base, offs in RECS:
        for r, e in zip(offs, ents[base]):
            n = e['end'] - (r + 34); out.append((r + 34, pack(e, bytes(raws[base]), n)))
    return out

def preview(data, shot=None):
    from PIL import Image
    raws = {}
    for base, offs in RECS: raws[base] = bytearray(pic2.decode(data, offs[0] + 34)['raw'])
    cv = draw(canvas(raws))
    pal = data[RECS[0][1][0]:RECS[0][1][0] + 34]
    rgb = [(((c >> 3) & 7) * 36, ((c >> 6) & 7) * 36, (c & 7) * 36) for c in
           [int.from_bytes(pal[2 + 2 * i:4 + 2 * i], 'little') for i in range(16)]]
    im = Image.open(shot).convert('RGB') if shot else Image.new('RGB', (256, 242), (40, 40, 80))
    for (x, y), c in cv.items():
        if c and y < im.height: im.putpixel((x, y), rgb[c])
    return im

if __name__ == '__main__':
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read()
    p = build(d); print([(hex(a), len(b)) for a, b in p])
    preview(d, os.path.join(ROOT, 'captures', 'titles', 'v1', 't038.png')).resize((512, 484)).save(
        os.path.join(ROOT, 'captures', 'titles', 'v1logo_preview.png'))
