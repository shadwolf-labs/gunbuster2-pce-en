"""Vol. 2 title logo captions in English (user 2026-12-20: "translate the logo items too").
The title screen (red texture + robot + logo) is built from the picture archive at data sector 608 (96 sectors,
read whole into Super RAM; table of 4-byte entries as in tools/pic2.py). Record 4 = palette + one sprite-pattern
entry (flag 2, 8 KB): its raw data holds, as 32x16 sprites (two 16x16 cells each, 128 bytes per cell):
  空想科学電子動画 at raw $400 / $C00 / $1400 / $1C00 (sprites at the top left, x 16-143, y 16)
  【カラー作品】  at raw $600 / $E00 (lower right under the logo, x 144-207, y 176)
English: "Sci-Fi Digital Anime" / "[In Color]" in the game's 6x12 English font, white (colour 15) like the
original, centred in the same sprites. The entry is re-packed in place at its old length.
build(data) -> [(data offset, bytes)];  python tools/v2title.py -> captures/v2title/preview.png"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2, font6x12

ARC, NSEC, REC = 608, 96, 4
CAPS = [([0x400, 0xC00, 0x1400, 0x1C00], 'Sci-Fi Digital Anime', 2),     # (raw offsets of the sprites, text, top row)
        ([0x600, 0xE00], '[In Color]', 0)]
FG = 15

def cells_get(raw, off):
    w = [int.from_bytes(raw[off + 2 * i:off + 2 * i + 2], 'little') for i in range(64)]
    return [[sum(((w[p * 16 + y] >> (15 - x)) & 1) << p for p in range(4)) for x in range(16)] for y in range(16)]

def cell_put(raw, off, px):
    for p in range(4):
        for y in range(16):
            v = sum(((px[y][x] >> p) & 1) << (15 - x) for x in range(16))
            raw[off + 2 * (p * 16 + y):off + 2 * (p * 16 + y) + 2] = v.to_bytes(2, 'little')

def build(data, views=None):
    arc = data[ARC * 2048:(ARC + NSEC) * 2048]
    r = pic2.table(arc)[REC]; e = pic2.decode(arc, r + 34)
    assert e['flag'] == 2 and len(e['raw']) == 8192
    raw = bytearray(e['raw']); g = font6x12.render('lucon')
    for offs, txt, top in CAPS:
        W = 32 * len(offs); assert 6 * len(txt) <= W, txt
        img = [[0] * W for _ in range(16)]; x0 = (W - 6 * len(txt)) // 2
        for i, ch in enumerate(txt):
            for y, bits in enumerate(g[ch]):
                for x in range(6):
                    if bits >> (5 - x) & 1 and top + y < 16: img[top + y][x0 + 6 * i + x] = FG
        for k, o in enumerate(offs):
            for c in range(2):
                cell_put(raw, o + 0x80 * c, [row[32 * k + 16 * c:32 * k + 16 * c + 16] for row in img])
    old_len = e['end'] - (r + 34)
    enc = pic2.encode(bytes(raw), e['flag'], e['b4'], e['size'], e['dist'], e['hdr2'], length=old_len)
    assert len(enc) == old_len and pic2.decode(enc, 0)['raw'] == bytes(raw)
    if views is not None: views.update(old=e['raw'], new=bytes(raw))
    return [(ARC * 2048 + r + 34, enc)]

def preview():
    from PIL import Image
    data = open(os.path.join(os.path.dirname(__file__), '..', 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    v = {}; build(data, v); im = Image.new('L', (128, 64)); P = im.load()
    for n, raw in enumerate((v['old'], v['new'])):
        for j, (offs, _, _) in enumerate(CAPS):
            for k, o in enumerate(offs):
                for c in range(2):
                    px = cells_get(raw, o + 0x80 * c)
                    for y in range(16):
                        for x in range(16): P[32 * k + 16 * c + x, n * 32 + j * 16 + y] = px[y][x] * 16
    os.makedirs('captures/v2title', exist_ok=True)
    im.resize((512, 256), Image.NEAREST).save('captures/v2title/preview.png'); print('captures/v2title/preview.png')

if __name__ == '__main__':
    preview()
