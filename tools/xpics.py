"""Vol. 2 extras pictures: Japanese text drawn into the background pictures of the Characters program screens
(menu archive, sector 736 - tools/menu2.py / pic2.py), redrawn in English and re-packed to the exact old length.

Outtake Lines screen = archive record 62: button help  Ⅰボタンで実行します / Ⅱボタンで終了します
("Press I to play" / "Press II to quit") - light letters (colour 14) with a dark drop shadow (colour 12, one
pixel down-left) on flat stone (colour 13).

build(data) -> list of (disc offset, bytes); preview() writes captures/v2x/xpics_*.png."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2, menu2, font6x12
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# record (+ record holding tiles $100+), box to clear (x0, y0, x1, y1) on the 256x256 picture, lines (left x,
# top y), colours (fill, shadow, ground). Map tiles $100+ of record 62 come from record 63 (palette + tiles only,
# loaded next). Columns 20-24 of the help are the same tiles on both lines (both end in します) - they only get
# cleared; the English fits in columns 9-19 where every tile is used once.
JOBS = [dict(rec=62, rec2=63, box=(60, 152, 210, 182), lines=[('I: Play', 76, 154), ('II: Quit', 76, 169)], bold=1,
             fg=14, sh=12, bg=13),
        # title 没セリフ集 (big embossed letters: fill 15, edge 13 / 12 on the left, stone 14)
        dict(rec=62, rec2=63, box=(58, 16, 202, 40), title=('Outtake Lines', 'C:/Windows/Fonts/arialbd.ttf', 16, 21), ledge=[(74, 187, 37, 11), (74, 187, 38, 12), (74, 187, 39, 13)],
             fg=15, sh=12, ed=13, bg=14),
        # Radio Drama: labels 始める / やめる ("start" / "stop") under buttons I and II, flat light grey on grey.
        # The game turns this picture into the radio's sprites (drawn 3 lines lower than here).
        dict(rec=66, box=(164, 113, 244, 128), lines=[('Play', 168, 115), ('Stop', 208, 115)],
             fg=14, sh=None, bg=13)]

# Characters profile cards: sprite pictures (6 sprites of 32x64 = a 96x128 card, VRAM $4800, palette 15), one
# archive record per person (palette + one sprite entry). White letters (colour 15), no shadow, on a green
# texture that repeats every 16 pixels: erased letters get the texture pixel back. Labels 身長 / 体重 / 血液型 /
# ひとこと -> Height / Weight / Blood type / Comment ("BustWaistHip" is already English); katakana names -> names
# in English order (docs/GLOSSARY.md).
CARDS = {18: 'Noriko Takaya', 23: 'Kazumi Amano', 28: 'Jung Freud', 33: 'Koichiro Ohta', 38: 'Tatsumi Tashiro',
         43: 'Smith Toren'}
CARD_LABELS = [(40, 'Height'), (56, 'Weight'), (72, 'Blood type'), (104, 'Comment')]   # (top y of old label, text)
CARD_FONT = ('C:/Windows/Fonts/tahoma.ttf', 11)
SPR_ORDER = [(0, 0), (0, 64), (32, 0), (32, 64), (64, 0), (64, 64)]   # sprite pattern blocks in data order

def spr_img(raw, order=SPR_ORDER, w=96, h=128):
    W = [raw[2 * i] | raw[2 * i + 1] << 8 for i in range(len(raw) // 2)]
    img = [[0] * w for _ in range(h)]
    for s, (sx, sy) in enumerate(order):
        for c in range(8):
            cx, cy = (c % 2) * 16, (c // 2) * 16; base = (s * 8 + c) * 64
            for y in range(16):
                for x in range(16):
                    img[sy + cy + y][sx + cx + x] = sum(((W[base + p * 16 + y] >> (15 - x)) & 1) << p for p in range(4))
    return img

def spr_raw(img, n, order=SPR_ORDER):
    W = [0] * (n // 2)
    for s, (sx, sy) in enumerate(order):
        for c in range(8):
            cx, cy = (c % 2) * 16, (c // 2) * 16; base = (s * 8 + c) * 64
            for y in range(16):
                for x in range(16):
                    v = img[sy + cy + y][sx + cx + x]
                    for p in range(4):
                        if v >> p & 1: W[base + p * 16 + y] |= 0x8000 >> x
    return b''.join(x.to_bytes(2, 'little') for x in W)

def _text(text, font, size):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(font, size); im = Image.new('1', (200, 30), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'
    dr.text((0, 0), text, font=f, fill=1); bb = im.getbbox(); P = im.load()
    return {(x - bb[0], y - bb[1]) for x in range(bb[0], bb[2]) for y in range(bb[1], bb[3]) if P[x, y]}, bb[2] - bb[0]

def card(data, rec, name):
    arc = data[menu2.ARC * 2048:(menu2.ARC + menu2.NSEC) * 2048]; t = pic2.table(arc); st = t[rec] + 34
    e = pic2.decode(arc, st); assert e['flag'] == 2
    img = spr_img(e['raw']); FG = 15
    from collections import Counter
    ph = {}
    for y in range(4, 124):
        for x in range(4, 92):
            if img[y][x] != FG: ph.setdefault(((x - 4) % 16, (y - 4) % 16), Counter())[img[y][x]] += 1
    tex = {k: c.most_common(1)[0][0] for k, c in ph.items()}
    def clear(y0, y1, x0=4, x1=92):
        for y in range(y0, y1):
            for x in range(x0, x1):
                if img[y][x] == FG: img[y][x] = tex[((x - 4) % 16, (y - 4) % 16)]
    clear(12, 36)                                   # name
    for ly, _ in CARD_LABELS: clear(ly, ly + 16)
    on, w = _text(name, *CARD_FONT); assert w <= 84, (name, w)
    for (x, y) in on: img[19 + y][4 + (88 - w) // 2 + x] = FG
    for ly, lab in CARD_LABELS:
        on, w = _text(lab, *CARD_FONT)
        for (x, y) in on: img[ly + 3 + y][19 + x] = FG
    raw = spr_raw(img, len(e['raw']))
    enc = pic2.encode(raw, e['flag'], e['b4'], e['size'], e['dist'], hdr2=e['hdr2'], length=e['end'] - st)
    assert pic2.decode(enc, 0)['raw'] == raw and len(enc) == e['end'] - st
    return (menu2.ARC * 2048 + menu2.ARC * 0 + st, enc), img, arc[t[rec]:t[rec] + 34]

def cards(data):
    return [card(data, r, n)[0] for r, n in CARDS.items()]

def _tiles(arc, t, rec):
    e = pic2.decode(arc, t[rec] + 34); assert e['flag'] == 1; return e

def redraw(d, job):
    arc, t, r, pal, bat, til = menu2.load(d, job['rec'])
    t2 = _tiles(arc, t, job['rec2']) if job.get('rec2') else None
    bw = menu2.words(bat['raw'])
    banks = [bytearray(til['raw'])] + ([bytearray(t2['raw'])] if t2 else [])
    def get(k): return menu2.tile_px(banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32])
    def put(k, px): banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32] = menu2.px_tile(px)
    x0, y0, x1, y1 = job['box']
    cells = sorted({(y // 8, x // 8) for y in range(y0, y1) for x in range(x0, x1)})
    inside = {}
    for (rr, cc) in cells: inside.setdefault(bw[rr * 32 + cc] & 0x7FF, []).append((rr, cc))
    use = {}
    for w in bw: use[w & 0x7FF] = use.get(w & 0x7FF, 0) + 1
    fg, sh, bg = job['fg'], job['sh'], job['bg']
    px = {}
    for (rr, cc) in cells:
        tp = get(bw[rr * 32 + cc] & 0x7FF)
        for y in range(8):
            for x in range(8): px[(cc * 8 + x, rr * 8 + y)] = tp[y][x]
    if 'title' in job: return _title(job, px, bw, inside, use, get, put, banks, arc, t, bat, til, t2, pal)
    for (x, y), v in list(px.items()):                # erase the old letters
        if x0 <= x < x1 and y0 <= y < y1 and v in (fg, sh) and v is not None: px[(x, y)] = bg
    g = font6x12.render('lucon'); drawn = set()
    for line, lx, ly in job['lines']:
        on = set()
        for i, ch in enumerate(line):
            for yy, bits in enumerate(g[ch]):
                for xx in range(6):
                    if bits >> (5 - xx) & 1:
                        for b in range(1 + job.get('bold', 0)): on.add((lx + i * (6 + job.get('bold', 0)) + xx + b, ly + yy))
        for (x, y) in on:
            if sh is not None and (x - 1, y + 1) not in on: px[(x - 1, y + 1)] = sh; drawn.add((x - 1, y + 1))
        for q in on: px[q] = fg; drawn.add(q)
    return _finish(job, px, bw, inside, use, get, put, banks, arc, t, bat, til, t2, pal)

def _title(job, px, bw, inside, use, get, put, banks, arc, t, bat, til, t2, pal):
    from PIL import Image, ImageDraw, ImageFont
    x0, y0, x1, y1 = job['box']; fg, sh, ed, bg = job['fg'], job['sh'], job['ed'], job['bg']
    old = {q for q, v in px.items() if v == fg and x0 <= q[0] < x1 and y0 <= q[1] < y1}
    for (x, y), v in list(px.items()):                # erase the letters and their edges (2 px round the fill)
        if not (x0 <= x < x1 and y0 <= y < y1): continue
        if v == fg or (v in (sh, ed) and any((x + dx, y + dy) in old for dx in range(-3, 3) for dy in range(-2, 3))):
            px[(x, y)] = bg
    for (lx0, lx1, ly, lc) in job.get('ledge', ()):   # the ledge line under the old letters, made whole again
        for x in range(lx0, lx1):
            if px.get((x, ly)) == bg: px[(x, ly)] = lc
    text, font, size, ty = job['title']
    f = ImageFont.truetype(font, size); im = Image.new('1', (x1 - x0, 40), 0); dr = ImageDraw.Draw(im)
    dr.fontmode = '1'; w = dr.textlength(text, font=f)
    dr.text(((x1 - x0 - w) / 2, 0), text, font=f, fill=1)
    bb = im.getbbox(); P = im.load()
    on = {(x0 + x, y0 + (ty - y0) + y - bb[1]) for x in range(im.width) for y in range(im.height) if P[x, y]}
    for (x, y) in on:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy)
                if q not in on and q in px: px[q] = ed
        if (x - 2, y) not in on and (x - 1, y) not in on and (x - 2, y) in px: px[(x - 2, y)] = ed
    for (x, y) in on:
        if (x - 1, y) not in on and (x - 1, y) in px: px[(x - 1, y)] = sh
    for q in on: px[q] = fg
    return _finish(job, px, bw, inside, use, get, put, banks, arc, t, bat, til, t2, pal)

def _finish(job, px, bw, inside, use, get, put, banks, arc, t, bat, til, t2, pal):
    """Give every cell of the box its new 8x8 image. Tiles used only inside the box form a pool of free slots;
    a cell whose image equals a tile kept elsewhere (e.g. plain stone) points at that tile; other images get a
    pool slot (identical images share one). The map is re-packed too when cells were re-pointed."""
    pool = sorted(k for k, where in inside.items() if use[k] == len(where))
    keep = {}
    for k in range(len(banks) * 256):
        if k in pool or (k >> 8) >= len(banks) or k not in use: continue
        keep.setdefault(tuple(tuple(r) for r in get(k)), k)
    bw = list(bw); given = {}; free = list(pool)
    cells = sorted(c for where in inside.values() for c in where)
    imgs = {(rr, cc): tuple(tuple(px[(cc * 8 + x, rr * 8 + y)] for x in range(8)) for y in range(8)) for rr, cc in cells}
    for (rr, cc) in cells:                             # cells that keep their own tile first (fewer map changes)
        k = bw[rr * 32 + cc] & 0x7FF; im = imgs[(rr, cc)]
        if k in pool and im not in keep and im not in given and k in free: given[im] = k; free.remove(k)
    for (rr, cc) in cells:
        im = imgs[(rr, cc)]
        if im in keep: k = keep[im]
        elif im in given: k = given[im]
        else:
            assert free, ('out of tiles', job.get('title') or job.get('lines'), 'pool', len(pool), 'needed', len({imgs[c] for c in cells if imgs[c] not in keep})); k = free.pop(0); given[im] = k
        bw[rr * 32 + cc] = (bw[rr * 32 + cc] & 0xF800) | k
    for im, k in given.items(): put(k, [list(r) for r in im])
    out = []
    braw = b''.join(w.to_bytes(2, 'little') for w in bw)
    if braw != bat['raw']:
        st = bat_start = t[job['rec']] + 34
        enc = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'], hdr2=bat['hdr2'], length=bat['end'] - st)
        assert pic2.decode(enc, 0)['raw'] == braw
        out.append((menu2.ARC * 2048 + st, enc))
    for e, raw in ((til, banks[0]), (t2, banks[1] if t2 else None)):
        if e is None: continue
        st = (bat['end'] if e is til else t[job['rec2']] + 34)
        enc = pic2.encode(bytes(raw), e['flag'], e['b4'], e['size'], e['dist'], hdr2=e['hdr2'], length=e['end'] - st)
        assert pic2.decode(enc, 0)['raw'] == bytes(raw) and len(enc) == e['end'] - st
        if bytes(raw) != e['raw']: out.append((menu2.ARC * 2048 + st, enc))
    return out, (bw, bytes(banks[0]) + (bytes(banks[1]) if t2 else b''), pal)

def _apply(data, jobs):
    d = bytearray(data); patches = []
    for j in jobs:
        out, view = redraw(bytes(d), j)
        for o, b in out: d[o:o + len(b)] = b; patches.append((o, b))
    return patches, view, bytes(d)

def build(data):
    return _apply(data, JOBS)[0] + cards(data)

def preview():
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    for rec in sorted({j['rec'] for j in JOBS}):
        _, (bw, tl, pal), d = _apply(d, [j for j in JOBS if j['rec'] == rec])
        menu2.render(bw, tl, pal).save(os.path.join(ROOT, 'captures', 'v2x', f"xpics_{rec}.png"))

def preview_cards():
    from PIL import Image
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    S = Image.new('RGB', (106 * 6, 128))
    for i, (r, n) in enumerate(CARDS.items()):
        _, img, pal = card(d, r, n)
        cols = [int.from_bytes(pal[2 + 2 * j:4 + 2 * j], 'little') for j in range(16)]
        rgb = [(((c >> 3) & 7) * 36, ((c >> 6) & 7) * 36, (c & 7) * 36) for c in cols]
        for y in range(128):
            for x in range(96): S.putpixel((i * 106 + x, y), rgb[img[y][x]])
    S.resize((S.width * 2, 256), Image.NEAREST).save(os.path.join(ROOT, 'captures', 'v2x', 'xpics_cards.png'))

if __name__ == '__main__':
    preview_cards()
    preview()
