"""Vol. 2 main menu (picture) in English.

The menu screen is record 3 of the picture archive at data sector 736 (96 sectors, read whole into Super RAM):
table of 128 x (bank, 0, offset) at the start; a record = 34 bytes (palette: 2-byte count $20 + 16 colours) then
a BAT entry (flag 0, 32 x 32 words, tile numbers relative to the tile base $80) and a tile entry (flag 1, 256 tiles
at VRAM $0800 = tile $80) in the tools/pic2.py packing. The 7 menu items are 2 BAT rows each (rows 7-20, found from the data), text
from column 8, 12x12 kanji drawn in white on the blue window.
English: render each label with the game's 6x12 English font (tools/font6x12.py, as the in-game text) into new
tiles that reuse the kanji tile numbers, point the item rows at them (blank window tile elsewhere), re-pack, and
put the new record at the end of the archive (24 KB free there) with table entry 3 pointing at it.
build(data) -> list of (data offset, bytes); preview() renders old/new menus to captures/v2x/menu_preview.png."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import pic2, font6x12

ROOT = os.path.join(os.path.dirname(__file__), '..')
ARC, NSEC = 736, 96
TBASE = 0x80
COL0, COL1 = 8, 25                                # text columns (window interior: columns 5-24)
PAGES = {3: ['New Game', 'Continue', 'Characters', 'Mecha', 'Sound Collection', 'Quit', 'Next Page'],
         # はじめから始める 記録したところから 人物紹介 メカ紹介 効果音集 やめる 次頁
         4: ['All Stories', 'Outtake Lines', 'Radio Drama', 'Battle of Janken', 'Previous Page']}
         # オールストーリー ボツセリフ集 ラジオドラマ バトルofジャンケン 前頁に戻る

def tile_px(t):
    """32-byte PCE BG tile -> 8x8 colour indices."""
    out = []
    for y in range(8):
        p0, p1, p2, p3 = t[2 * y], t[2 * y + 1], t[16 + 2 * y], t[16 + 2 * y + 1]
        out.append([((p0 >> (7 - x)) & 1) | ((p1 >> (7 - x)) & 1) << 1 | ((p2 >> (7 - x)) & 1) << 2 | ((p3 >> (7 - x)) & 1) << 3
                    for x in range(8)])
    return out

def px_tile(px):
    t = bytearray(32)
    for y in range(8):
        for x in range(8):
            c = px[y][x]
            for p in range(4):
                if c >> p & 1: t[(16 if p >= 2 else 0) + 2 * y + (p & 1)] |= 0x80 >> x
    return bytes(t)

def load(data, rec):
    arc = data[ARC * 2048:(ARC + NSEC) * 2048]
    t = pic2.table(arc); r = t[rec]
    pal = arc[r:r + 34]; bat = pic2.decode(arc, r + 34); til = pic2.decode(arc, bat['end'])
    return arc, t, r, pal, bat, til

def words(raw): return [raw[2 * i] | raw[2 * i + 1] << 8 for i in range(len(raw) // 2)]

def render(batw, tiles, pal):
    from PIL import Image
    cols = [int.from_bytes(pal[2 + 2 * i:4 + 2 * i], 'little') for i in range(16)]
    rgb = [(((c >> 3) & 7) * 36, ((c >> 6) & 7) * 36, (c & 7) * 36) for c in cols]
    im = Image.new('RGB', (256, 256)); P = im.load()
    for r in range(32):
        for c in range(32):
            w = batw[r * 32 + c]; tn = (w & 0x7FF) + TBASE - TBASE   # BAT words are relative to the base
            k = (w & 0x7FF)
            if not (0 <= k < len(tiles) // 32): continue
            px = tile_px(tiles[k * 32:k * 32 + 32])
            for y in range(8):
                for x in range(8): P[c * 8 + x, r * 8 + y] = rgb[px[y][x]]
    return im

def new_menu(batw, tiles, labels, COL0=COL0, COL1=COL1, start=None):
    start = COL0 if start is None else start           # first text column (Vol. 1: as the original kanji)
    batw = list(batw); tiles = bytearray(tiles)
    ntile = len(tiles) // 32
    used = {w & 0x7FF for w in batw}
    from collections import Counter
    blank = Counter(batw[r * 32 + c] & 0x7FF for r in range(6, 22) for c in range(COL0, COL1)).most_common(1)[0][0]
    txt = [r for r in range(32) if any(batw[r * 32 + c] & 0x7FF != blank for c in range(COL0, COL1 - 1))
           and all(batw[r * 32 + c] & 0x7FF == blank for c in (COL1 - 1,))]
    ITEM_ROWS = [txt[0] + 2 * i for i in range(len(labels))]   # 2 map rows per item (a short last item may leave its 2nd row empty)
    assert all(r in txt for r in ITEM_ROWS) and set(txt) <= {x for r in ITEM_ROWS for x in (r, r + 1)}, txt
    bpx = tile_px(tiles[blank * 32:blank * 32 + 32]); bg = bpx[4][4]
    old = set()
    for r in ITEM_ROWS:
        for rr in (r, r + 1):
            for c in range(COL0, COL1):
                k = batw[rr * 32 + c] & 0x7FF
                if k != blank: old.add(k)
    # text colour = the colour of the kanji pixels that is not the background
    cnt = Counter(v for k in old for row in tile_px(tiles[k * 32:k * 32 + 32]) for v in row if v != bg)
    fg = cnt.most_common(1)[0][0]
    # glyph rows: first row (of 16) with kanji pixels, across the first item
    def item_rows_px(r):
        rows = []
        for y in range(16):
            rr = r + y // 8
            rows.append(any(v != bg for c in range(COL0, COL1)
                            for v in tile_px(tiles[(batw[rr * 32 + c] & 0x7FF) * 32:][:32])[y % 8]))
        return rows
    top = item_rows_px(ITEM_ROWS[0]).index(True)
    still = {w & 0x7FF for i, w in enumerate(batw) if not any(r <= i // 32 <= r + 1 and COL0 <= i % 32 < COL1 for r in ITEM_ROWS)}
    free = sorted(k for k in old if k not in still) + sorted(k for k in range(ntile) if k not in used and not any(tiles[k * 32:k * 32 + 32]))
    g = font6x12.render('lucon'); pal_hi = batw[ITEM_ROWS[0] * 32 + COL0] & 0xF000
    for r, lab in zip(ITEM_ROWS, labels):
        w = len(lab) * 6; ncell = (w + 7) // 8
        strip = [[bg] * (ncell * 8) for _ in range(16)]
        for i, ch in enumerate(lab):
            for y, bits in enumerate(g[ch]):
                for x in range(6):
                    if bits >> (5 - x) & 1 and 0 <= top + y < 16: strip[top + y][i * 6 + x] = fg
        for half in (0, 1):
            for c in range(COL1 - COL0):
                idx = (r + half) * 32 + COL0 + c
                cc = c - (start - COL0)
                if not 0 <= cc < ncell: batw[idx] = (batw[idx] & 0xF000) | blank; continue
                px = [row[cc * 8:cc * 8 + 8] for row in strip[half * 8:half * 8 + 8]]
                if all(v == bg for row in px for v in row): batw[idx] = (batw[idx] & 0xF000) | blank; continue
                k = free.pop(0); tiles[k * 32:k * 32 + 32] = px_tile(px)
                batw[idx] = pal_hi | k
    return batw, bytes(tiles), dict(fg=fg, bg=bg, top=top, blank=blank, rows=ITEM_ROWS, free_left=len(free))

def build(data):
    """Both menu pages, re-packed and appended back to back at the end of the archive (the game reads page 2 by
    continuing after page 1's data, not through the table, and then record 5, the menu sprites, the same way ->
    an unchanged copy of record 5 follows); table entries 3 and 4 repointed as well."""
    P = []; infos = {}; arc = data[ARC * 2048:(ARC + NSEC) * 2048]
    end = (len(arc.rstrip(b'\0')) + 16) & ~15; base = ARC * 2048
    for rec, labels in PAGES.items():
        _, t, r, pal, bat, til = load(data, rec)
        batw = words(bat['raw']); nb, nt, info = new_menu(batw, til['raw'], labels, start=9)   # as the kanji: column 9,
        # leaving column 8 for the cursor arrow (start 8 until 2026-12-21: the arrow covered the first letter)
        braw = b''.join(w.to_bytes(2, 'little') for w in nb)
        e1 = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'], bat['hdr2'])
        e2 = pic2.encode(nt, til['flag'], til['b4'], til['size'], til['dist'], til['hdr2'])
        assert pic2.decode(e1, 0)['raw'] == braw and pic2.decode(e2, 0)['raw'] == nt
        rec_b = bytes(pal) + e1 + e2
        assert end + len(rec_b) <= NSEC * 2048, (hex(end), len(rec_b))
        assert (end >> 13) == ((end + len(rec_b)) >> 13) or True      # the loader steps banks at $E000 itself
        P.append((base + end, rec_b)); P.append((base + 4 * rec, bytes([end >> 13, 0]) + (end & 0x1FFF).to_bytes(2, 'little')))
        infos[rec] = dict(info, at=hex(end), size=len(rec_b)); end = end + len(rec_b)   # page 2 is read by continuing after page 1
    pt, _, _, _ = v2_oshimai(data); P += pt                          # おしまい after Quit (raw tiles)
    for r, labels in V2_END:                                         # end screen, in place
        pt, inf, _ = inplace(data, r, labels, COL0=0, COL1=32, start=8); P.append(pt); infos['end%d' % (r // 2048)] = inf
    t = pic2.table(arc); tail = arc[t[5]:t[6]]                     # record 5 (menu sprites) follows by continuation
    assert t[4] < t[5] < t[6] and end + len(tail) <= NSEC * 2048
    P.append((base + end, bytes(tail))); infos['rec5_copy'] = dict(at=hex(end), size=len(tail))
    end += len(tail)
    tb = title_card(arc)                                             # title screen credit + English logo: records 0+1 moved here (after the menu chain)
    assert end + len(tb) <= NSEC * 2048
    P.append((base + end, tb)); P.append((base, bytes([end >> 13, 0]) + (end & 0x1FFF).to_bytes(2, 'little')))
    infos['title'] = dict(at=hex(end), size=len(tb)); end += len(tb)
    return P, infos

CREDIT, CREDIT_ROW = 'Translation by shadwolf-labs', 26

def title_credit(arc):
    """Title (CONTENTS) screen = record 0 (palette, map, tiles $80-$17F) followed directly by record 1 (palette, tiles
    $180-$27F; only 3 used) - the game reads them back to back. The credit is drawn in CONTENTS' red on the yellow
    in map rows 26-27 with new tiles in record 1's empty slots. Returns the new bytes for records 0+1 together."""
    from collections import Counter
    r0 = pic2.table(arc)[0]
    pal = arc[r0:r0 + 34]; bat = pic2.decode(arc, r0 + 34); til = pic2.decode(arc, bat['end'])
    r1 = til['end']; pal1 = arc[r1:r1 + 34]; t1 = pic2.decode(arc, r1 + 34)
    batw = words(bat['raw']); tiles = til['raw'] + t1['raw']
    bg = tile_px(tiles[0:32])[0][0]
    red = Counter(v for c in range(11, 20) for r in (23, 24) for row in tile_px(tiles[(batw[r * 32 + c] & 0x7FF) * 32:][:32])
                  for v in row if v != bg).most_common(1)[0][0]
    used = {w & 0x7FF for w in batw}
    free = [k for k in range(256, 512) if k not in used and not any(tiles[k * 32:k * 32 + 32])]
    g = font6x12.render('lucon'); w = len(CREDIT) * 6; x0 = (256 - w) // 2
    strip = [[bg] * 256 for _ in range(16)]
    for i, ch in enumerate(CREDIT):
        for y, bits in enumerate(g[ch]):
            for x in range(6):
                if bits >> (5 - x) & 1: strip[2 + y][x0 + i * 6 + x] = red
    t1n = bytearray(t1['raw'])
    for half in (0, 1):
        for c in range(32):
            px = [row[c * 8:c * 8 + 8] for row in strip[half * 8:half * 8 + 8]]
            if all(v == bg for row in px for v in row): continue
            k = free.pop(0); t1n[(k - 256) * 32:(k - 255) * 32] = px_tile(px)
            assert batw[(CREDIT_ROW + half) * 32 + c] & 0x7FF == 0
            batw[(CREDIT_ROW + half) * 32 + c] = k
    braw = b''.join(x.to_bytes(2, 'little') for x in batw)
    e1 = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'], bat['hdr2'])
    e3 = pic2.encode(bytes(t1n), t1['flag'], t1['b4'], t1['size'], t1['dist'], t1['hdr2'])
    assert pic2.decode(e1, 0)['raw'] == braw and pic2.decode(e3, 0)['raw'] == bytes(t1n)
    out = bytes(pal) + e1 + arc[bat['end']:til['end']] + bytes(pal1) + e3
    return out, batw, til['raw'] + bytes(t1n), pal

def title_card(arc):
    """Vol. 2 CONTENTS card in English (user 2026-12-21): logo トップをねらえ！ (red 1 / green 9) -> "Aim for the" (red)
    / "Top!" (green), Comic Sans Bold as the other logos; "GunBuster" (black 0, x 26-123 y 104-126) kept; 目次 (blue 5)
    -> "Contents" (blue, Times Bold); the small red CONTENTS under it erased (would say it twice); credit line as
    title_credit. Records 0+1 re-packed freely (they are moved to the end of the archive by build()).
    Returns the new bytes for records 0+1 together."""
    import xpics1
    r0 = pic2.table(arc)[0]
    p = xpics1.Pic(arc, r0, force2=True); p.spare = True
    gun = lambda x, y: 26 <= x < 124 and 104 <= y < 127
    for (x, y), c in list(p.px.items()):
        if y < 200 and c != 15 and not (gun(x, y) and c == 0): p.px[(x, y)] = 15
    p.touch((0, 0, 256, 200))
    font = 'C:/Windows/Fonts/comicbd.ttf'
    p.ttf('Aim for the', font, 40, (8, 0, 248, 0), 34, 1)
    p.ttf('Top!', font, 60, (124, 0, 252, 0), 70, 9)
    p.ttf('Contents', 'C:/Windows/Fonts/timesbd.ttf', 30, (40, 0, 216, 0), 148, 5)
    red = 1
    p.text(CREDIT, 128, CREDIT_ROW * 8 + 2, red, centre=True)
    p.finish(pack=False)
    bat, til, t2 = p.bat, p.til, p.t2
    braw = b''.join(w.to_bytes(2, 'little') for w in p.bw)
    def enc(raw, e):
        best = min([e['dist'], 2, 4, 8, 16, 32, 64, 128, 256, 512],
                   key=lambda dd: len(pic2.encode(raw, e['flag'], e['b4'], e['size'], dd, hdr2=e['hdr2'])))
        b = pic2.encode(raw, e['flag'], e['b4'], e['size'], best, hdr2=e['hdr2'])
        assert pic2.decode(b, 0)['raw'] == raw; return b
    r1 = til['end']
    return bytes(p.pal) + enc(braw, bat) + enc(bytes(p.banks[0]), til) + bytes(arc[r1:r1 + 34]) + enc(bytes(p.banks[1]), t2)

# Vol. 1 main menus: archive at sector 16768 (loaded to Super RAM $68; table at CPU $BE79, entry 2 -> record at +$1839),
# and an 8-item variant at sector 16824+$6D4. Re-packed in place (a new record must not be longer than the old one).
V1_MENUS = [   # (record offset in the data track, labels)
    (16768 * 2048 + 0x1839, ['New Game', 'Continue', 'Characters', 'Sound Collection', 'Quit']),
    # はじめから始める 記録したところから 人物紹介 効果音集 やめる
    (16824 * 2048 + 0x6F6 - 34, ['New Game', 'Continue', 'Characters', 'Sound Collection', 'Quit',
                                 'Outtake Lines', 'All Stories', 'Side Story']),
    # second menu (more items): ... ボツセリフ集 オールストーリー 番外編
]

def inplace(data, r, labels, **kw):
    """Re-draw the text of the picture record at data offset r (palette, map, tiles) and re-pack it to exactly its
    old length (the game may read on from its end). Returns (patch, info, views)."""
    pal = data[r:r + 34]; bat = pic2.decode(data, r + 34); til = pic2.decode(data, bat['end'])
    ob = words(bat['raw'])
    nb, nt, info = new_menu(ob, til['raw'], labels, **kw)
    braw = b''.join(w.to_bytes(2, 'little') for w in nb)
    e2 = pic2.encode(nt, til['flag'], til['b4'], til['size'], til['dist'])
    e1 = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'], length=til['end'] - r - 34 - len(e2))
    assert pic2.decode(e1, 0)['raw'] == braw and pic2.decode(e2, 0)['raw'] == nt
    new = bytes(pal) + e1 + e2; assert len(new) == til['end'] - r
    return (r, new), info, (ob, til['raw'], nb, nt, pal)

# Vol. 2 end screen お疲れさまでした (two identical copies)
V2_END = [(s * 2048 + 0x507 - 34, ['Thanks for playing!']) for s in (930, 1026)]

# Vol. 1 credit: the title picture has no empty area, so the credit goes under the Riverhill Soft logo, the black
# screen shown just before it. Title archive = sectors 16640-16671 (64 KB -> Super RAM $68-$6F), table at CPU $BD75
# (sector 103 + $575): entry 1 = logo record (found only through the table). New record -> free space at the end.
V1_ARC, V1_TBL, V1_LOGO = 16640, 103 * 2048 + 0x575, 1

def v1_logo_credit(data):
    arc = data[V1_ARC * 2048:(V1_ARC + 32) * 2048]
    e = data[V1_TBL + 4 * V1_LOGO:V1_TBL + 4 * V1_LOGO + 4]
    r = e[0] * 0x2000 + (e[2] | e[3] << 8) - 0xC000
    pal = arc[r:r + 34]; bat = pic2.decode(arc, r + 34); til = pic2.decode(arc, bat['end'])
    batw = words(bat['raw']); tiles = bytearray(til['raw'])
    cols = [int.from_bytes(pal[2 + 2 * i:4 + 2 * i], 'little') for i in range(16)]
    used = {w & 0x7FF for w in batw}
    bg = tile_px(tiles[0:32])[0][0]
    def dark(k): return all(v == bg for rr in tile_px(tiles[k * 32:k * 32 + 32]) for v in rr)
    # text colour: the brightest colour used by the logo
    from collections import Counter
    cnt = Counter(v for k in used if k for row in tile_px(tiles[k * 32:k * 32 + 32]) for v in row if v != bg)
    fg = max(cnt, key=lambda i: ((cols[i] >> 3) & 7) + ((cols[i] >> 6) & 7) + (cols[i] & 7))
    row = 23                                            # y 184-199: under the logo (it ends at row 20)
    assert all(dark(batw[rr * 32 + c] & 0x7FF) for rr in (row, row + 1) for c in range(32))
    free = [k for k in range(1, len(tiles) // 32) if k not in used and not any(tiles[k * 32:k * 32 + 32])]
    g = font6x12.render('lucon'); w = len(CREDIT) * 6; x0 = (256 - w) // 2
    strip = [[bg] * 256 for _ in range(16)]
    for i, ch in enumerate(CREDIT):
        for y, bits in enumerate(g[ch]):
            for x in range(6):
                if bits >> (5 - x) & 1: strip[2 + y][x0 + i * 6 + x] = fg
    for half in (0, 1):
        for c in range(32):
            px = [rr[c * 8:c * 8 + 8] for rr in strip[half * 8:half * 8 + 8]]
            if all(v == bg for rr in px for v in rr): continue
            k = free.pop(0); tiles[k * 32:k * 32 + 32] = px_tile(px)
            batw[(row + half) * 32 + c] = (batw[(row + half) * 32 + c] & 0xF000) | k
    braw = b''.join(x.to_bytes(2, 'little') for x in batw)
    e1 = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'])
    e2 = pic2.encode(bytes(tiles), til['flag'], til['b4'], til['size'], til['dist'])
    assert pic2.decode(e1, 0)['raw'] == braw and pic2.decode(e2, 0)['raw'] == bytes(tiles)
    rec = bytes(pal) + e1 + e2
    end = (len(arc.rstrip(b'\0')) + 16) & ~15; assert end + len(rec) <= len(arc)
    ent = bytes([end >> 13, 0]) + (0xC000 + (end & 0x1FFF)).to_bytes(2, 'little')
    P = [(V1_ARC * 2048 + end, rec), (V1_TBL + 4 * V1_LOGO, ent)]
    return P, dict(row=row, fg=fg, at=hex(end), size=len(rec)), (batw, bytes(tiles), pal)

# Vol. 2 おしまい ("The end", shown after Quit): raw VRAM image on disc (tile k at OSH_BASE + 32k, tiles $81-$110
# make the letters; map (64 wide, made by the game) unchanged. English: "The End" 2x size in the block of unique
# tiles at map rows 8-10, columns 4-13; every other letter tile blanked. Map/positions: work/v2_end_vram.bin.
OSH_BASE, OSH_TXT = 3456 * 2048 + 0x400, 'The End'

def v2_oshimai(data, vram=None):
    vram = vram or open(os.path.join(ROOT, 'work', 'v2_end_vram.bin'), 'rb').read()
    bat = [vram[2 * i] | vram[2 * i + 1] << 8 for i in range(2048)]
    tiles = bytearray(data[OSH_BASE:OSH_BASE + 0x111 * 32])
    assert tiles[0x81 * 32:0x111 * 32] == vram[0x81 * 32:0x111 * 32]
    from collections import Counter
    px = Counter(v for k in range(0x81, 0x111) for row in tile_px(tiles[k * 32:k * 32 + 32]) for v in row)
    bg = 0; fill = px.most_common(3)                       # most common non-0 colours: fill (white) and outline
    fg = [c for c, _ in fill if c != bg][0]
    R0, C0, NR, NC = 8, 4, 3, 10
    blockt = [[bat[(R0 + r) * 64 + C0 + c] & 0x7FF for c in range(NC)] for r in range(NR)]
    flat = [k for row in blockt for k in row]; assert 0x80 not in flat and len(set(flat)) == len(flat)
    assert all(sum(1 for x in bat if x & 0x7FF == k) == 1 for k in flat)
    g = font6x12.render('lucon')
    img = [[bg] * (NC * 8) for _ in range(NR * 8)]
    x0 = (NC * 8 - len(OSH_TXT) * 11) // 2; y0 = (NR * 8 - 20) // 2
    for i, ch in enumerate(OSH_TXT):
        for y, bits in enumerate(g[ch][:10]):
            for x in range(6):
                if bits >> (5 - x) & 1:
                    for dy in (0, 1):
                        for dx in (0, 1): img[y0 + 2 * y + dy][x0 + i * 11 + 2 * x + dx] = fg
    edge = [c for c, _ in fill if c not in (bg, fg)][0]     # outline colour of the original letters
    H, W = len(img), len(img[0])
    for y in range(H):
        for x in range(W):
            if img[y][x] == bg and any(0 <= y + dy < H and 0 <= x + dx < W and img[y + dy][x + dx] == fg
                                       for dy in (-1, 0, 1) for dx in (-1, 0, 1)): img[y][x] = -1
    img = [[edge if v == -1 else v for v in row] for row in img]
    for k in range(0x81, 0x111): tiles[k * 32:k * 32 + 32] = bytes(32) if bg == 0 else px_tile([[bg] * 8] * 8)
    for r in range(NR):
        for c in range(NC):
            k = blockt[r][c]; tiles[k * 32:k * 32 + 32] = px_tile([row[c * 8:c * 8 + 8] for row in img[r * 8:r * 8 + 8]])
    return [(OSH_BASE + 0x81 * 32, bytes(tiles[0x81 * 32:]))], dict(fg=fg, colours=fill), bat, bytes(tiles)

def build_v1(data):
    P = []; infos = []; views = []
    for r, labels in V1_MENUS:
        pal = data[r:r + 34]; bat = pic2.decode(data, r + 34); til = pic2.decode(data, bat['end'])
        ob = words(bat['raw'])
        nb, nt, info = new_menu(ob, til['raw'], labels, COL0=9, COL1=25, start=10)
        braw = b''.join(w.to_bytes(2, 'little') for w in nb)
        # same entry lengths as the original: the game reads on from the end of the menu's data (continuation)
        e2 = pic2.encode(nt, til['flag'], til['b4'], til['size'], til['dist'])
        e1 = pic2.encode(braw, bat['flag'], bat['b4'], bat['size'], bat['dist'], length=til['end'] - r - 34 - len(e2))
        assert pic2.decode(e1, 0)['raw'] == braw and pic2.decode(e2, 0)['raw'] == nt
        new = bytes(pal) + e1 + e2; old = til['end'] - r
        assert len(new) == old, (hex(r), len(new), old)      # re-packed in place, exactly as long
        info.update(size=len(new), old=old); infos.append(info)
        P.append((r, new + bytes(old - len(new)))); views.append((ob, til['raw'], nb, nt, pal))
    # (credit under the Riverhill Soft logo until 2026-12-22: now on the Contents card, xpics1.do_card)
    return P, infos, views

def preview():
    from PIL import Image
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    ims = []
    for rec, labels in PAGES.items():
        arc, t, r, pal, bat, til = load(d, rec)
        batw = words(bat['raw']); ims.append(render(batw, til['raw'], pal))
        nb, nt, info = new_menu(batw, til['raw'], labels); ims.append(render(nb, nt, pal)); print(rec, info)
    im = Image.new('RGB', (256 * len(ims), 256))
    for i, x in enumerate(ims): im.paste(x, (256 * i, 0))
    im.save(os.path.join(ROOT, 'captures', 'v2x', 'menu_preview.png'))
    d1 = open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read()
    _, info, views = build_v1(d1); print('vol1', info)
    im = Image.new('RGB', (512, 256 * len(views)))
    for i, (ob, ot, nb, nt, pal1) in enumerate(views):
        im.paste(render(ob, ot, pal1), (0, 256 * i)); im.paste(render(nb, nt, pal1), (256, 256 * i))
    im.save(os.path.join(ROOT, 'captures', 'v1x', 'menu_preview.png'))
    _, io, ob2, ot2 = v2_oshimai(d); print('oshimai', io)
    im = Image.new('RGB', (256, 128)); Pp = im.load()
    for r in range(16):
        for c in range(32):
            k = ob2[r * 64 + c] & 0x7FF; t = tile_px(ot2[k * 32:k * 32 + 32]) if k < 0x111 else [[0] * 8] * 8
            for y in range(8):
                for x in range(8): Pp[c * 8 + x, r * 8 + y] = (255, 255, 255) if t[y][x] == io['fg'] else ((0, 0, 200) if t[y][x] else (0, 0, 0))
    im.save(os.path.join(ROOT, 'captures', 'v2x', 'oshimai_preview.png'))
    _, ic, (bw1, tl1, pl1) = v1_logo_credit(d1); print('v1 logo', ic)
    render(bw1, tl1, pl1).save(os.path.join(ROOT, 'captures', 'v1x', 'logo_preview.png'))
    _, inf, (ob, ot, nb, nt, pe) = inplace(d, V2_END[0][0], V2_END[0][1], COL0=0, COL1=32, start=8); print('end', inf)
    im = Image.new('RGB', (512, 256)); im.paste(render(ob, ot, pe), (0, 0)); im.paste(render(nb, nt, pe), (256, 0))
    im.save(os.path.join(ROOT, 'captures', 'v2x', 'end_preview.png'))
    _, bw, tl, pal = title_credit(d[ARC * 2048:(ARC + NSEC) * 2048]); render(bw, tl, pal).save(os.path.join(ROOT, 'captures', 'v2x', 'title_preview.png'))

if __name__ == '__main__':
    preview()
