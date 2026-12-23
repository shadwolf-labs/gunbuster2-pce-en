"""Vol. 1 story-screen panel label ストレス -> "STRESS" (found 2026-12-20 by the user: the red/orange hazard-stripe label
right of the monitor, above the red gauge).

The label is 4 x 2 background tiles (32 x 16 pixels, VRAM tiles $B3-$B6 / $C3-$C6, palette 0), stored UNPACKED in
four panel tile sets on the data track; in each, tile t sits at (copy base) + t * 32:
  sector 8483 + $160 - $B3*32  (the set the story screen loads - matches VRAM tiles $80-$FF exactly)
  sector 1315 + $160 - ...     (near-identical set)
  sectors 1221 / 1223 + $600 - ...  (same label; one stripe pixel differs)
Letters are colour 15 with a dark (colour 1) shadow below; the stripes repeat every 8 pixels along the diagonal.
Each copy is rebuilt from its own tiles: letter + shadow pixels are erased and refilled by a majority vote over
pixels of the same row and stripe phase ((x + y) % 8), then "STRESS" is drawn in a 4 x 7 pixel font, colour 15 with
the same shadow. build(data) -> [(offset, bytes)]; preview() -> captures/v1panel/stress_preview.png.

Also in the 8483 set: two one-line messages shown only when a disc read fails, tiles $D0-$DF / $E0-$EF (16 tiles =
128 x 8 pixels each, letters colour 15): CDリードエラーリトライします / チェックサムエラーリトライします ->
"CD READ ERROR, RETRYING" / "CHECKSUM ERROR, RETRYING" in the same 4 x 7 font (5-pixel pitch), on colour 0."""
import os
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROWS = ([0xB3, 0xB4, 0xB5, 0xB6], [0xC3, 0xC4, 0xC5, 0xC6])
COPIES = [8483 * 2048 + 0x160, 1315 * 2048 + 0x160, 1221 * 2048 + 0x600, 1223 * 2048 + 0x600]   # offset of tile $B3
LET, SH = 15, 1
FONT = {'S': ['.###', '#...', '#...', '.##.', '...#', '...#', '###.'],
        'T': ['####', '.#..', '.#..', '.#..', '.#..', '.#..', '.#..'],
        'R': ['###.', '#..#', '#..#', '###.', '#.#.', '#..#', '#..#'],
        'E': ['####', '#...', '#...', '###.', '#...', '#...', '####'],
        'C': ['.##.', '#..#', '#...', '#...', '#...', '#..#', '.##.'],
        'D': ['###.', '#..#', '#..#', '#..#', '#..#', '#..#', '###.'],
        'A': ['.##.', '#..#', '#..#', '####', '#..#', '#..#', '#..#'],
        'O': ['.##.', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'],
        'Y': ['#..#', '#..#', '#..#', '.###', '...#', '#..#', '.##.'],
        'I': ['###.', '.#..', '.#..', '.#..', '.#..', '.#..', '###.'],
        'N': ['#..#', '##.#', '##.#', '#.##', '#.##', '#..#', '#..#'],
        'G': ['.##.', '#..#', '#...', '#.##', '#..#', '#..#', '.###'],
        'H': ['#..#', '#..#', '#..#', '####', '#..#', '#..#', '#..#'],
        'K': ['#..#', '#.#.', '##..', '#...', '##..', '#.#.', '#..#'],
        'U': ['#..#', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'],
        'M': ['#..#', '####', '####', '#..#', '#..#', '#..#', '#..#'],
        ',': ['....', '....', '....', '....', '....', '.#..', '#...'],
        ' ': ['....'] * 7}
MSGS = [(0xD0, 'CD READ ERROR, RETRYING'), (0xE0, 'CHECKSUM ERROR, RETRYING')]
MSG_BASE = 8483 * 2048 + 0x160 - 0xB3 * 32                                      # tile 0 of the 8483 set
TEXT, X0, Y0 = 'STRESS', 2, 4

def _tile(b):
    return [[sum(((b[(y * 2, y * 2 + 1, 16 + y * 2, 17 + y * 2)[i]] >> (7 - x)) & 1) << i for i in range(4))
             for x in range(8)] for y in range(8)]

def _untile(px):
    b = bytearray(32)
    for y in range(8):
        for x in range(8):
            p = px[y][x]
            for i, o in enumerate((y * 2, y * 2 + 1, 16 + y * 2, 17 + y * 2)):
                if p >> i & 1: b[o] |= 0x80 >> x
    return bytes(b)

def read(data, base):
    img = [[0] * 32 for _ in range(16)]
    for r, row in enumerate(ROWS):
        for c, t in enumerate(row):
            o = base + (t - 0xB3) * 32; px = _tile(data[o:o + 32])
            for y in range(8):
                for x in range(8): img[r * 8 + y][c * 8 + x] = px[y][x]
    return img

def redraw(img):
    H, W = 16, 32
    letter = [[img[y][x] == LET and 0 < x < W - 1 and 0 < y < H - 1 for x in range(W)] for y in range(H)]
    bad = [[letter[y][x] or (y > 0 and letter[y - 1][x]) for x in range(W)] for y in range(H)]   # + shadow below
    vote = {}
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            if not bad[y][x]: vote.setdefault((y, (x + y) % 8), Counter())[img[y][x]] += 1
    out = [row[:] for row in img]
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            if bad[y][x]:
                c = vote.get((y, (x + y) % 8)) or vote.get((y - 1, (x + y - 1) % 8)) or Counter({3: 1})
                out[y][x] = c.most_common(1)[0][0]
    x = X0
    for ch in TEXT:
        for gy, line in enumerate(FONT[ch]):
            for gx, p in enumerate(line):
                if p == '#':
                    out[Y0 + gy][x + gx] = LET
                    if Y0 + gy + 1 < H - 1 and not (gy + 1 < 7 and FONT[ch][gy + 1][gx] == '#'):
                        out[Y0 + gy + 1][x + gx] = SH
        x += 5
    return out

def write(img):
    tiles = []
    for r, row in enumerate(ROWS):
        for c, t in enumerate(row):
            tiles.append((t, _untile([img[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)])))
    return tiles

def msg_tiles(t0, txt):
    img = [[0] * 128 for _ in range(8)]; x = 2
    for ch in txt:
        for gy, line in enumerate(FONT[ch]):
            for gx, p in enumerate(line):
                if p == '#': img[gy][x + gx] = LET
        x += 3 if ch in ', ' else 5
    assert x <= 128, txt
    return [(t0 + k, _untile([img[y][k * 8:k * 8 + 8] for y in range(8)])) for k in range(16)]

def build(data):
    out = []
    for t0, txt in MSGS:
        o = MSG_BASE + t0 * 32
        assert sum(stress1_px == LET for t in range(16) for row in _tile(data[o + t * 32:o + t * 32 + 32]) for stress1_px in row) > 100
        for t, b in msg_tiles(t0, txt): out.append((MSG_BASE + t * 32, b))
    for base in COPIES:
        assert sum(v == LET for row in read(data, base) for v in row) > 40, ('label not found', hex(base))
        for t, b in write(redraw(read(data, base))):
            out.append((base + (t - 0xB3) * 32, b))
    return out

PAL = bytes.fromhex('0000000018003000b00038017801c40083004200000041008a00d3001c016501')
def rgb(i):
    v = PAL[i * 2] | PAL[i * 2 + 1] << 8
    return ((v >> 3 & 7) * 36, (v >> 6 & 7) * 36, (v & 7) * 36)

def preview():
    from PIL import Image
    data = open(f'{ROOT}/work/orig/vol1_track02.bin', 'rb').read()
    W = Image.new('RGB', (32 * 2 + 4, 16 * len(COPIES) + 4 * len(COPIES)))
    new = bytearray(data)
    for o, b in build(data): new[o:o + len(b)] = b
    for k, base in enumerate(COPIES):
        for j, d in enumerate((data, new)):
            img = read(d, base)
            for y in range(16):
                for x in range(32): W.putpixel((j * 36 + x, k * 20 + y), rgb(img[y][x]))
    os.makedirs(f'{ROOT}/captures/v1panel', exist_ok=True)
    W.resize((W.width * 8, W.height * 8), Image.NEAREST).save(f'{ROOT}/captures/v1panel/stress_preview.png')

if __name__ == '__main__':
    preview(); print('ok')
