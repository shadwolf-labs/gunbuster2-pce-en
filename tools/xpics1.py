"""Vol. 1 extras pictures: Japanese text drawn into the background pictures of the Characters screens, redrawn
in English and re-packed to the exact old length (the game reads the records by position).

Records (found by scanning the data track for the tools/pic2.py packing, work/v1pics_scan.py, and matching their
tiles against VRAM dumps work/v1samp/*_vram.bin): each = 34-byte palette + map entry + tile entry (tiles 0-255),
followed by a second record (palette + tile entry) holding tiles 256+ when the map needs them.
  Characters list  sector 16774 + $2FD (+ tiles 256+ right after)
  profile panels   16780 + $114 (Noriko), 16785 + $D6 (Kazumi), 16790 + $59A (Jung)
  目次 title card   16768 + 0 (+ tiles 256+)
Background = purple texture repeating on a 64 x 8 pixel strip shifted 40 pixels per 8-pixel row (pixel (x, y) ->
strip ((x + 40 * (y // 8)) % 64, y % 8)); it is rebuilt by majority vote over the picture and put back where letters
are erased. Elsewhere (red ellipse under the title, green button icons) erased pixels take the nearest kept pixel
of the same row. New text: the game's 6x12 English font (tools/font6x12.py) or a TrueType font for the titles.
Tiles: as tools/xpics.py _finish - tiles used only inside the boxes are the pool; cells equal to a tile kept
elsewhere point at it; the map is re-packed when cells were re-pointed.
build(data) -> list of (disc offset, bytes); preview() -> captures/v1x/new_*.png."""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
import pic2, menu2, font6x12
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LIST, CARD = 16774 * 2048 + 0x2FD, 16768 * 2048
PROFS = {16780 * 2048 + 0x114: ('Noriko Takaya', 'Sep 12, 2006', '162 cm', 'O'),
         16785 * 2048 + 0xD6: ('Kazumi Amano', 'Nov 15, 2004', '175 cm', 'B'),
         16790 * 2048 + 0x59A: ('Jung Freud', 'Sep 12, 2004', '170 cm', 'AB')}
TITLE_FONT = 'C:/Windows/Fonts/arialbd.ttf'

class Pic:
    def __init__(self, d, at, force2=False):
        self.at = at; self.pal = d[at:at + 34]
        self.bat = pic2.decode(d, at + 34); self.til = pic2.decode(d, self.bat['end'])
        self.t2 = None
        if force2 or d[self.til['end'] + 34 + 2] == 1 and d[self.til['end']:self.til['end'] + 2] == b'\x20\x00':
            self.t2at = self.til['end'] + 34; self.t2 = pic2.decode(d, self.t2at)
        self.bw = menu2.words(self.bat['raw'])
        self.banks = [bytearray(self.til['raw'])] + ([bytearray(self.t2['raw'])] if self.t2 else [])
        self.use = Counter(w & 0x7FF for w in self.bw)
        self.px = {}
        for r in range(32):
            for c in range(32):
                tp = self.get(self.bw[r * 32 + c] & 0x7FF)
                for y in range(8):
                    for x in range(8): self.px[(c * 8 + x, r * 8 + y)] = tp[y][x]
        self.orig = dict(self.px); self.cells = set(); self.own = False; self.spare = False
        vote = {}
        for (x, y), v in self.px.items(): vote.setdefault(((x + 40 * (y // 8)) % 64, y % 8), Counter())[v] += 1
        self.tex = {k: c.most_common(1)[0][0] for k, c in vote.items()}
    def get(self, k): return menu2.tile_px(self.banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32])
    def texat(self, x, y): return self.tex[((x + 40 * (y // 8)) % 64, y % 8)]
    def touch(self, box):
        x0, y0, x1, y1 = box
        self.cells |= {(y // 8, x // 8) for y in range(max(0, y0), min(256, y1)) for x in range(max(0, x0), min(256, x1))}
    def erase(self, box, cols, grow=0):
        """Pixels of colours cols inside box (and up to grow pixels round them) -> background."""
        x0, y0, x1, y1 = box; self.touch((x0 - grow, y0 - grow, x1 + grow, y1 + grow))
        hit = {(x, y) for x in range(x0, x1) for y in range(y0, y1) if self.px[(x, y)] in cols}
        for _ in range(grow):
            hit |= {(x + dx, y + dy) for (x, y) in hit for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    if (x + dx, y + dy) in self.px and self.px[(x + dx, y + dy)] != self.texat(x + dx, y + dy)}
        for (x, y) in sorted(hit):
            near = [(x + s, y) for k in range(1, 10) for s in (-k, k) if (x + s, y) in self.px and (x + s, y) not in hit]
            if all(self.px[q] == self.texat(*q) for q in near[:4]): self.px[(x, y)] = self.texat(x, y)
            else: self.px[(x, y)] = self.px[near[0]] if near else self.texat(x, y)
    def text(self, s, x, y, fg, sh=None, centre=False):
        g = font6x12.render('lucon')
        if centre: x = x - len(s) * 3
        on = {(x + i * 6 + xx, y + yy) for i, ch in enumerate(s) for yy, bits in enumerate(g[ch]) for xx in range(6)
              if bits >> (5 - xx) & 1}
        self.paint(on, fg, sh)
    def ttf(self, s, font, size, box, y, fg, sh=None, edge=None, shs=((1, 0), (0, 1), (1, 1))):
        from PIL import Image, ImageDraw, ImageFont
        x0, _, x1, _ = box
        f = ImageFont.truetype(font, size); im = Image.new('1', (x1 - x0, 112), 0); dr = ImageDraw.Draw(im)
        dr.fontmode = '1'; w = dr.textlength(s, font=f); dr.text(((x1 - x0 - w) / 2, 0), s, font=f, fill=1)
        bb = im.getbbox(); P = im.load()
        on = {(x0 + xx, y + yy - bb[1]) for xx in range(im.width) for yy in range(im.height) if P[xx, yy]}
        if edge is not None:
            ring = {(x + dx, y + dy) for (x, y) in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - on
            self.paint(ring, edge)
        self.paint(on, fg, sh, shs)
    def paint(self, on, fg, sh=None, shs=((1, 0), (0, 1), (1, 1))):
        for (x, y) in on: self.touch((x - 1, y - 1, x + 2, y + 2))
        if sh is not None:
            for (x, y) in on:
                for q in ((x + dx, y + dy) for dx, dy in shs):
                    if q not in on and q in self.px: self.px[q] = sh
        for q in on: self.px[q] = fg
    def finish(self, pack=True):
        """New tiles for the touched cells; -> list of (disc offset, bytes) (exact old lengths).
        pack=False: only allocate the tiles (self.bw / self.banks updated), the caller packs."""
        cells = sorted(self.cells)
        inside = Counter(self.bw[r * 32 + c] & 0x7FF for r, c in cells)
        pool = sorted(k for k, n in inside.items() if self.use[k] == n)
        keep = {}
        for k in self.use:
            if k in pool or (k >> 8) >= len(self.banks): continue
            keep.setdefault(tuple(tuple(r) for r in self.get(k)), k)
        imgs = {(r, c): tuple(tuple(self.px[(c * 8 + x, r * 8 + y)] for x in range(8)) for y in range(8)) for r, c in cells}
        spare = [k for k in range(len(self.banks) * 256) if k not in self.use and not any(self.banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32])]
        given = {}; free = (spare + list(pool)) if self.spare else list(pool); bw = list(self.bw)
        for (r, c) in cells:                             # a cell whose own tile is free keeps it (map unchanged)
            k = bw[r * 32 + c] & 0x7FF; im = imgs[(r, c)]
            if k in pool and im not in given and k in free and (self.own or im not in keep):
                given[im] = k; free.remove(k)
                if im in keep: del keep[im]
        for (r, c) in cells:
            im = imgs[(r, c)]
            if im in keep: k = keep[im]
            elif im in given: k = given[im]
            else:
                assert free, ('out of tiles at', hex(self.at), 'pool', len(pool), 'needed',
                              len({imgs[c] for c in cells if imgs[c] not in keep})); k = free.pop(0); given[im] = k
            bw[r * 32 + c] = (bw[r * 32 + c] & 0xF800) | k
        for im, k in given.items(): self.banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32] = menu2.px_tile([list(r) for r in im])
        still = {w & 0x7FF for w in bw}
        for k in pool:                                   # old letter tiles nothing points at any more: blank
            if k not in still: self.banks[k >> 8][(k & 0xFF) * 32:(k & 0xFF) * 32 + 32] = bytes(32)
        self.bw = bw; out = []
        if not pack: return None
        braw = b''.join(w.to_bytes(2, 'little') for w in bw)
        b, t = self.bat, self.til; st = self.at + 34
        def pack(raw, e, s0):                            # the XOR distance is in the entry header: use the one
            n = e['end'] - s0                            # that packs smallest (the old one first)
            best = min([e['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512],
                       key=lambda dd: len(pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'])))
            dd = e['dist'] if len(pic2.encode(raw, e['flag'], e['b4'], e['size'], e['dist'], hdr2=e['hdr2'])) <= n else best
            enc = pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'], length=n)
            assert pic2.decode(enc, 0)['raw'] == raw and len(enc) == n
            return (s0, enc)
        raw0 = bytes(self.banks[0])
        if braw != b['raw'] or raw0 != t['raw']:
            # map + tile entry are read one after the other: only their total length is fixed. The map is packed
            # as small as it goes; the tile entry gets the rest of the space.
            best = min([b['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512],
                       key=lambda dd: len(pic2.encode(braw, b['flag'], b['b4'], b['size'], dd, hdr2=b['hdr2'])))
            m = pic2.encode(braw, b['flag'], b['b4'], b['size'], best, hdr2=b['hdr2'])
            assert pic2.decode(m, 0)['raw'] == braw
            tt = dict(t, end=t['end'])
            out.append((st, m)); out.append(pack(raw0, tt, st + len(m)))
        if self.t2 and bytes(self.banks[1]) != self.t2['raw']: out.append(pack(bytes(self.banks[1]), self.t2, self.t2at))
        return out
    def image(self):
        tiles = b''.join(bytes(b) for b in self.banks)
        return menu2.render(self.bw, tiles, self.pal)

SOUND = [16808 * 2048 + 0x8B, 16809 * 2048 + 0x663, 16811 * 2048 + 0x32F, 16813 * 2048 + 0x372]

class SprPic(Pic):
    """Sound Gallery: the whole picture is 32 sprites of 32 x 64 from four sprite records (palette + flag-2 entry,
    8 KB each = one 128 x 128 quarter: left top, right top, left bottom, right bottom; VRAM $2800/$3800/$4800/$5800,
    work/v1samp/snd0_vram.bin). In a quarter, sprite column j / half h starts at pattern word j * $400 + h * $200;
    16 x 16 cells 2 across, 4 down; cell = 4 planes x 16 rows, bit 15 leftmost. Colour 0 = see-through."""
    def __init__(self, d, ats):
        self.ats = ats; self.ents = [pic2.decode(d, a + 34) for a in ats]
        self.pal = d[ats[0]:ats[0] + 34]; self.px = {}; self.cells = set()
        for q, e in enumerate(self.ents):
            w = [e['raw'][2 * i] | e['raw'][2 * i + 1] << 8 for i in range(len(e['raw']) // 2)]
            for (x, y) in self._coords(q):
                o, bit = self._where(x % 128, y % 128)
                self.px[(x, y)] = sum(((w[o + p * 16] >> bit) & 1) << p for p in range(4))
        self.orig = dict(self.px)
        vote = {}
        for (x, y), v in self.px.items(): vote.setdefault(((x + 40 * (y // 8)) % 64, y % 8), Counter())[v] += 1
        self.tex = {k: c.most_common(1)[0][0] for k, c in vote.items()}
    @staticmethod
    def _coords(q): return [(128 * (q & 1) + x, 128 * (q >> 1) + y) for y in range(128) for x in range(128)]
    @staticmethod
    def _where(x, y):
        j, h = x // 32, y // 64; cx, cy = (x % 32) // 16, (y % 64) // 16
        return j * 0x400 + h * 0x200 + (cy * 2 + cx) * 64 + (y % 16), 15 - (x % 16)
    def finish(self):
        out = []
        for q, (a, e) in enumerate(zip(self.ats, self.ents)):
            w = [0] * (len(e['raw']) // 2)
            for (x, y) in self._coords(q):
                o, bit = self._where(x % 128, y % 128); v = self.px[(x, y)]
                for p in range(4): w[o + p * 16] |= ((v >> p) & 1) << bit
            raw = b''.join(v.to_bytes(2, 'little') for v in w)
            if raw == e['raw']: continue
            s0 = a + 34; n = e['end'] - s0
            best = min([e['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512],
                       key=lambda dd: len(pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'])))
            enc = pic2.encode(raw, e['flag'], e['b4'], e['size'], best, hdr2=e['hdr2'], length=n)
            assert pic2.decode(enc, 0)['raw'] == raw and len(enc) == n
            out.append((s0, enc))
        return out
    def image(self):
        from PIL import Image
        pal = [int.from_bytes(self.pal[2 + 2 * k:4 + 2 * k], 'little') for k in range(16)]
        im = Image.new('RGB', (256, 256)); P = im.load()
        for (x, y), v in self.px.items(): c = pal[v]; P[x, y] = (((c >> 3) & 7) * 36, ((c >> 6) & 7) * 36, (c & 7) * 36)
        return im

def icons(p):
    """Button icons 実行 / 終了 (pink kanji 10 on green 12, inside x 18-38 / rows 193-205 and 209-221 on both the
    Characters list and the Sound Gallery) -> plain green with I / II."""
    for y0, b in ((193, 'I'), (209, 'II')):
        on = {(x, y) for x in range(18, 39) for y in range(y0, y0 + 13)}
        p.paint(on, 12); p.text(b, 28, y0 + 1, 10, centre=True)

def do_list(d):
    p = Pic(d, LIST)
    p.erase((28, 20, 230, 49), (15, 5, 0))                           # title 登場人物紹介 (white, dark shadow 5 / 0)
    p.ttf('Characters', TITLE_FONT, 20, (24, 0, 232, 0), 23, 15)   # (a shadow does not fit the tile data)
    for cx, first, last in ((48, 'Noriko', 'Takaya'), (128, 'Kazumi', 'Amano'), (208, 'Jung', 'Freud')):
        p.erase((cx - 40, 128, cx + 40, 152), (15, 8, 9))           # katakana names -> given name over family name
        p.text(first, cx, 128, 15, centre=True); p.text(last, cx, 140, 15, centre=True)
    icons(p)
    p.erase((44, 192, 200, 224), (15,))                              # Ⅰボタンで実行します / Ⅱボタンで終了します
    p.text('Select', 50, 195, 15); p.text('Quit', 50, 211, 15)
    return p

# 8x8 font (tools/font8.py, letters) + digits drawn here in the same style (rows 1-6, column 0 blank)
def _g8():
    import font8
    G = dict(font8.G)
    D = {'0': ['.###', '#...#', '#..##', '#.#.#', '##..#', '.###'], '1': ['..#', '.##', '..#', '..#', '..#', '.###'],
         '2': ['.###', '#...#', '...#', '..#', '.#', '#####'], '3': ['####', '....#', '..##', '....#', '....#', '####'],
         '4': ['...#', '..##', '.#.#', '#..#', '#####', '...#'], '5': ['#####', '#', '####', '....#', '....#', '####'],
         '6': ['.###', '#', '####', '#...#', '#...#', '.###'], '7': ['#####', '....#', '...#', '..#', '..#', '..#'],
         '8': ['.###', '#...#', '.###', '#...#', '#...#', '.###'], '9': ['.###', '#...#', '#...#', '.####', '....#', '.###']}
    for ch, rows in D.items():
        rows = ['........'] + rows + ['........']
        G[ch] = bytes(int(r.ljust(8, '.').replace('.', '0').replace('#', '1'), 2) for r in rows)
    return G
G8 = _g8()

def text8(p, s, x, y, fg, adv=6):
    on = {(x + i * adv + xx, y + yy) for i, ch in enumerate(s) for yy in range(8) for xx in range(8)
          if G8[ch][yy] >> (7 - xx) & 1}
    p.paint(on, fg)

def do_prof(d, at, info):
    name, born, height, blood = info
    p = Pic(d, at); p.spare = True                   # (slots the map never uses, all zero: loaded to VRAM $0800+ as
                                                     # zeros and left alone on the profile screen - work/v1samp/pr*)
    p.erase((166, 20, 252, 50), (15, 8, 9))          # katakana name
    p.text(name, 172, 27, 15)
    # (the game's 6x12 font for the name; the 8x8 font below keeps each line in one tile row - in 6x12 Noriko's
    # panel needs more tile data than its record holds)
    p.erase((140, 52, 252, 124), (15, 5, 2, 8))      # 生年月日 / 身長 / 血液型 (orange 5) and their values (white)
    for y, lab, val in ((64, 'Born', born), (88, 'Height', height), (112, 'Blood type', blood)):   # one tile row each
        text8(p, lab, 144, y, 5); text8(p, val, 144 + 6 * len(lab) + 6, y, 15)
    return p

# The 目次 and 番外編 cards are stored twice: once with the extras (CARD, SIDE_CARD) and once with the opening
# (CARD_OP, SIDE_OP: shown after the opening sequence - the user saw the Japanese logo there, 2026-12-21).
CARD_OP, SIDE_OP = 2432 * 2048, 2479 * 2048 + 0x7B3

def logo_card(d, at, label, size, erase):
    """Logo card: logo トップをねらえ！ -> "Aim for the" (red 2) / "Top" (blue 8) "!" (green 11), black outline, in
    Comic Sans Bold (closest to the hand-lettered original); the word under it (black 0, grey edge 5 on cream 15)
    -> label in Times Bold. Fits because the whole logo is replaced: its tiles become cream / the new letters."""
    from PIL import ImageFont
    p = Pic(d, at)
    for (x, y) in list(p.px):
        if y < 172 or (y < 180 and x > 205): p.px[(x, y)] = 15           # old logo (incl. the "!" foot) -> cream
    p.touch((0, 0, 256, 180))
    p.erase(erase, (0, 5, 8, 9, 10))
    font = 'C:/Windows/Fonts/comicbd.ttf'
    p.ttf('Aim for the', font, 40, (8, 0, 248, 0), 18, 2, edge=0)
    p.ttf('Top!', font, 88, (8, 0, 248, 0), 66, 8, edge=0)
    f = ImageFont.truetype(font, 88); x0 = 8 + (240 - f.getlength('Top!')) / 2 + f.getlength('Top')
    for (x, y), v in list(p.px.items()):
        if v == 8 and x >= x0 - 1 and 62 <= y < 160: p.px[(x, y)] = 11   # green "!" as in the original
    p.ttf(label, 'C:/Windows/Fonts/timesbd.ttf', size, (24, 0, 232, 0), 182 if size == 24 else 178, 0)
    return p

def do_card(d, at=CARD):
    """目次 title card -> Contents. Voice 74 says トップをねらえ！目次！ over this card (the picture carries that line
    instead of a subtitle)."""
    p = logo_card(d, at, 'Contents', 24, (60, 172, 200, 214))
    # credit under "Contents", as on Vol. 2's card (until 2026-12-22 it was under the Riverhill Soft logo -
    # user: should be on the Contents screen like game 2); red = the "Aim for the" colour
    p.text(menu2.CREDIT, 128, 212, 2, centre=True)
    return p

def do_sound(d): return galleries(SprPic(d, SOUND), 'Sound Gallery')     # サウンドギャラリー

SOUND_BG = 16805 * 2048 + 0x7E6

def do_sound_bg(d):
    """Sound Gallery while the Coach introduces it: the same picture as a background record (tiles loaded at tile
    $80 - the stored map counts from 0; work/v1samp/sndi_vram.bin). Replaced by the sprite version (do_sound)
    when the list opens."""
    return galleries(Pic(d, SOUND_BG), 'Sound Gallery')

OUTTAKE = [16798 * 2048 + 0x479, 16800 * 2048 + 0x294, 16801 * 2048 + 0x776, 16803 * 2048 + 0x7CD]
OUTTAKE_BG = 16796 * 2048 + 0x3C9

def galleries(p, title):
    """Sound Gallery / Outtake Lines layout: title (white 15, shadow 5 / 6) over the red ellipse, button help."""
    p.erase((24, 20, 234, 49), (15, 5, 6))
    p.ttf(title, TITLE_FONT, 20, (24, 0, 232, 0), 23, 15, sh=5)
    icons(p)
    p.erase((44, 190, 200, 224), (15,))                              # Ⅰボタンで実行します。/ Ⅱボタンで終了します。
    p.text('Play', 50, 195, 15); p.text('Quit', 50, 211, 15)
    return p

def do_outtake(d): return galleries(SprPic(d, OUTTAKE), 'Outtake Lines')   # 没セリフ集 (menu name, menu2.py)
def do_outtake_bg(d): return galleries(Pic(d, OUTTAKE_BG), 'Outtake Lines')

SIDE_CARD, BYE = 16815 * 2048 + 0x369, 17018 * 2048 + 0x534

def do_side_card(d, at=SIDE_CARD):
    """トップをねらえ！番外編 title card: logo as do_card; 番外編 -> Side Story (menu name, menu2.py)."""
    return logo_card(d, at, 'Side Story', 24, (60, 170, 200, 214))

def do_bye(d):
    """Closing card またね♥ (ma blue 1-3, ta red 5-7, ne green 9-11, heart pink, on black) -> "See you!" in the same colours,
    heart kept. Comic Sans Bold, like the hand-drawn letters."""
    from PIL import Image, ImageDraw, ImageFont
    p = Pic(d, BYE)
    for (x, y), v in list(p.px.items()):
        if x < 186 and 70 <= y <= 140 and v not in (13, 14): p.px[(x, y)] = 0; p.touch((x, y, x + 1, y + 1))
    f = ImageFont.truetype('C:/Windows/Fonts/comicbd.ttf', 40)
    x = 184 - int(sum(f.getlength(w) for w in ('See', ' you', '!')))     # (ends just before the heart)
    for word, fg, edge in (('See', 7, 5), (' you', 3, 1), ('!', 11, 9)):
        im = Image.new('1', (200, 60), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'
        dr.text((0, 0), word, font=f, fill=1); P = im.load(); bb = im.getbbox()
        on = {(x + xx, 82 + yy) for xx in range(im.width) for yy in range(im.height) if P[xx, yy]}
        ring = {(a + dx, b + dy) for (a, b) in on for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - on
        p.paint(ring, edge); p.paint(on, fg)
        x += int(dr.textlength(word, font=f))
    return p

USO = 17009 * 2048 + 0x10B

def do_uso(d):
    """Side Story: Noriko's speech bubble うそ？ (light blue 10 with dark edge 8 / 9 on white 15) -> No way?"""
    p = Pic(d, USO)
    p.erase((164, 98, 218, 144), (8, 9, 10))
    for line, y in (('No', 101), ('way?', 120)):
        p.ttf(line, 'C:/Windows/Fonts/comicbd.ttf', 17, (158, 0, 224, 0), y, 10, edge=8)
    return p

END_CARD = 16823 * 2048 + 0x205
# Side Story caption over the curtain: fixed 12-character full-width field (+ 0) in the extras program (sector 102),
# printed with the System Card font like the Ng01.. list.
CAPTION = (102 * 2048 + 0x162, '風呂場にて' + '　' * 7, 'Ａｔ　ｔｈｅ　Ｂａｔｈ')

def do_end(d):
    """Side Story closing card おしまい (white 15, blue edge 5-8, on black) -> The End."""
    p = Pic(d, END_CARD)
    for (x, y), v in list(p.px.items()):
        if v and 30 <= x <= 232 and 66 <= y <= 160: p.px[(x, y)] = 0; p.touch((x, y, x + 1, y + 1))
    p.ttf('The End', 'C:/Windows/Fonts/comicbd.ttf', 40, (0, 0, 256, 0), 92, 15, edge=7)
    return p

def caption(data):
    o, old, new = CAPTION
    ob, nb = old.encode('cp932'), new.ljust(12, '　').encode('cp932')
    assert bytes(data[o:o + 25]) == ob + b'\0' and len(nb) == 24, 'caption field changed'
    return [(o, nb)]

def build(data):
    out = []
    for p in [do_list(data), do_card(data), do_sound(data), do_sound_bg(data), do_outtake(data), do_outtake_bg(data), do_side_card(data), do_card(data, CARD_OP), do_side_card(data, SIDE_OP), do_bye(data), do_uso(data), do_end(data)] + [do_prof(data, at, i) for at, i in PROFS.items()]: out += p.finish()
    return out + caption(data)

def preview():
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read()
    os.makedirs(os.path.join(ROOT, 'captures', 'v1x'), exist_ok=True)
    for name, p in [('list', do_list(d)), ('card', do_card(d)), ('sound', do_sound(d)), ('sound_bg', do_sound_bg(d)), ('out', do_outtake(d)), ('out_bg', do_outtake_bg(d)), ('side', do_side_card(d)), ('card_op', do_card(d, CARD_OP)), ('side_op', do_side_card(d, SIDE_OP)), ('bye', do_bye(d)), ('uso', do_uso(d)), ('end', do_end(d))] + [(f'prof{k}', do_prof(d, at, i)) for k, (at, i) in enumerate(PROFS.items())]:
        p.finish(); p.image().resize((512, 512)).save(os.path.join(ROOT, 'captures', 'v1x', f'new_{name}.png'))
    print('ok')

if __name__ == '__main__':
    preview()
