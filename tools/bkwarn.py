"""System-message screens in English: the Vol. 1 Quit screen ("please turn off the power"), "backup RAM full" (shown at power-on when the backup memory has no room; voice
071 / Vol. 2 voice 204 says the same words) and "wrong System Card version" (shown with a card older than 3.00).
Each screen is an UNCOMPRESSED picture inside a data file: tile map 64 x 32 words at MAP (tile numbers relative to
the first tile), the tiles right after the map (MAP + 4096). Background = the Contents-menu window; the message is
12x12 kanji drawn into the window (found 2026-12-20: work/v1bk_t2.py / v2bk_t2.py show the screen in the emulator
with a full backup RAM; its VRAM tiles were then found raw on the disc).
English: inside AREA (rows r0-r1, columns c0-c1, end exclusive) every cell is rebuilt from the same column of a
CLEAN row (window background without text, keeps the window edge), then the English lines are drawn with the game's
6x12 English font at the old lines' heights and left edges (the choice cursor sprite stays put). Tiles are re-used
from the old text tiles. Same length, in place.
build(data, vol) -> list of (data offset, bytes);  python tools/bkwarn.py -> captures/v1bk/preview_v1/v2.png"""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
import font6x12
from menu2 import tile_px, px_tile

FULL = ["Backup RAM is full.", "Game data can't be", "saved.", 'Start anyway', 'Back to title screen']
CARD = ['This System Card is the', 'wrong version. Please use', 'version 3.00 or later.']
SCREENS = {
    1: [dict(name='full', MAP=8448 * 2048 + 0x500, AREA=(6, 18, 5, 27), CLEAN=13, LINES=FULL),
        dict(name='card', MAP=8416 * 2048 + 0x600, AREA=(7, 16, 6, 27), CLEAN=16, LINES=CARD),
        # C34 (sector 1248): an older layout of the card message in a listed script file - probably unused, done anyway.
        # (C35, sector 1280: an older backup-full layout in another format - left alone, see DECISIONS.md.)
        # Quit (Vol. 1 Contents menu): "電源を切って終了して下さい。" over a small icon, centred.
        dict(name='quit', MAP=8544 * 2048 + 0x300, AREA=(12, 14, 2, 30), CLEAN=10, LINES=['Please turn off the power.'],
             CENTER=True),
        dict(name='card_c34', MAP=1248 * 2048 + 0x400, AREA=(8, 18, 8, 27), CLEAN=7, LINES=CARD)],
    2: [dict(name='full', MAP=3360 * 2048 + 0x600, AREA=(7, 19, 7, 26), CLEAN=20, LINES=FULL),
        dict(name='card', MAP=3328 * 2048 + 0x600, AREA=(7, 16, 6, 27), CLEAN=17, LINES=CARD)]}

def one(data, S, views=None):
    M = S['MAP']; T = M + 4096
    m = [int.from_bytes(data[M + 2 * i:M + 2 * i + 2], 'little') for i in range(64 * 32)]
    ntiles = max(w & 0x7FF for w in m) + 1
    tiles = bytearray(data[T:T + ntiles * 32])
    r0, r1, c0, c1 = S['AREA']; area = [(r, c) for r in range(r0, r1) for c in range(c0, c1)]
    def px_of(k): return tile_px(tiles[k * 32:k * 32 + 32])
    clean = {c: m[S['CLEAN'] * 64 + c] for c in range(c0, c1)}
    bg = Counter(px_of(clean[c] & 0x7FF)[4][4] for c in clean).most_common(1)[0][0]
    keep = {w & 0x7FF for i, w in enumerate(m) if (i // 64, i % 64) not in set(area)} | {w & 0x7FF for w in clean.values()}
    old = {m[r * 64 + c] & 0x7FF for r, c in area} - keep
    fg = Counter(v for k in old for row in px_of(k) for v in row if v != bg).most_common(1)[0][0]
    H = (r1 - r0) * 8; W = (c1 - c0) * 8
    oldpx = [[bg] * W for _ in range(H)]
    for r, c in area:
        t = px_of(m[r * 64 + c] & 0x7FF)
        for y in range(8):
            for x in range(8): oldpx[(r - r0) * 8 + y][(c - c0) * 8 + x] = t[y][x]
    # old text lines: rows with text-colour pixels that the clean background does not have
    cpx = [px_of(clean[c0 + x // 8] & 0x7FF)[y % 8][x % 8] for y in range(8) for x in range(W)]
    def inked(y, x): return oldpx[y][x] == fg and cpx[(y % 8) * W + x] != fg
    ink = [any(inked(y, x) for x in range(W)) for y in range(H)]
    lines = []
    for y in range(H):
        if ink[y] and (y == 0 or not ink[y - 1]) and (not lines or y - lines[-1][0] >= 10):
            lines.append([y, W])
    for ln in lines:                                                 # left edge of each old line
        ln[1] = min(x for y in range(ln[0], min(H, ln[0] + 12)) for x in range(W) if inked(y, x))
    assert len(S['LINES']) <= len(lines), (S['name'], lines)
    new = [[cpx[(y % 8) * W + x] for x in range(W)] for y in range(H)]
    g = font6x12.render('lucon')
    for (top, x0), txt in zip(lines, S['LINES']):
        x0 = min(l[1] for l in lines if abs(l[1] - x0) < 6)        # lines that start nearly together: one left edge
        if S.get('CENTER'): x0 = (256 - 6 * len(txt)) // 2 - c0 * 8
        assert x0 + 6 * len(txt) <= W, (S['name'], txt, x0)
        for i, ch in enumerate(txt):
            for y, bits in enumerate(g[ch]):
                for x in range(6):
                    if bits >> (5 - x) & 1 and top + y < H: new[top + y][x0 + i * 6 + x] = fg
    free = sorted(old); m2 = list(m); seen = {}
    for r, c in area:
        i = r * 64 + c
        t = px_tile([row[(c - c0) * 8:(c - c0) * 8 + 8] for row in new[(r - r0) * 8:(r - r0) * 8 + 8]])
        if t == bytes(tiles[(clean[c] & 0x7FF) * 32:][:32]): m2[i] = clean[c]; continue
        if t not in seen:
            k = free.pop(0); tiles[k * 32:k * 32 + 32] = t; seen[t] = k
        m2[i] = (m[i] & 0xF000) | seen[t]
    if views is not None: views[S['name']] = dict(old=(m, bytes(data[T:T + ntiles * 32])), new=(m2, bytes(tiles)),
                                                  lines=lines, free_left=len(free))
    return [(M, b''.join(w.to_bytes(2, 'little') for w in m2)), (T, bytes(tiles))]

def build(data, vol=1, views=None):
    out = []
    for S in SCREENS[vol]: out += one(data, S, views)
    return out

def preview(vol):
    from PIL import Image
    data = open(os.path.join(os.path.dirname(__file__), '..', 'work', 'orig', f'vol{vol}_track02.bin'), 'rb').read()
    v = {}; build(data, vol, v)
    im = Image.new('L', (512, 256 * len(v))); P = im.load()
    for j, (name, d) in enumerate(v.items()):
        for n, (m, tiles) in enumerate((d['old'], d['new'])):
            for r in range(30):
                for c in range(32):
                    t = tile_px(tiles[(m[r * 64 + c] & 0x7FF) * 32:][:32])
                    for y in range(8):
                        for x in range(8): P[n * 256 + c * 8 + x, j * 256 + r * 8 + y] = 16 * t[y][x]
        print(vol, name, 'lines', d['lines'], 'free tiles left', d['free_left'])
    out = f'captures/v1bk/preview_v{vol}.png'; im.resize((1024, 512 * len(v)), Image.NEAREST).save(out); print(out)

if __name__ == '__main__':
    preview(1); preview(2)
