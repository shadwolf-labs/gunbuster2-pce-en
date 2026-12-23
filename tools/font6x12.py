"""6x12 English font for the 12x12 kanji cell (two letters per cell).
render(name) -> {char: 12 rows of 6-bit ints (bit5 = left pixel)}; preview() writes work/font_preview.png.
Glyphs '!'..'z' plus space; stored as 12 bytes each (bits 7..2 = pixels, low 2 bits 0)."""
from PIL import Image, ImageDraw, ImageFont
CHARS = [chr(c) for c in range(0x20, 0x7B)]
FONTS = {'tahoma': ('C:/Windows/Fonts/tahoma.ttf', 11, -1), 'verdana': ('C:/Windows/Fonts/verdana.ttf', 10, 0),
         'arial': ('C:/Windows/Fonts/arial.ttf', 11, 0), 'consolas': ('C:/Windows/Fonts/consola.ttf', 11, -1),
         'lucon': ('C:/Windows/Fonts/lucon.ttf', 10, 0), 'micross': ('C:/Windows/Fonts/micross.ttf', 11, -1)}
def render(name):
    path, size, yoff = FONTS[name]; f = ImageFont.truetype(path, size); out = {}
    for c in CHARS:
        im = Image.new('1', (6, 12), 0); dr = ImageDraw.Draw(im); dr.fontmode = '1'
        w = dr.textlength(c, font=f); dr.text((max(0, (6 - w) / 2), yoff), c, font=f, fill=1)
        px = im.load(); out[c] = [sum(px[x, y] << (5 - x) for x in range(6)) for y in range(12)]
    return out
def to_bytes(g, rows=12): return b''.join(bytes((r << 2) & 0xFC for r in g[c][:rows]) for c in CHARS)
def sample(g, text, scale=3):
    im = Image.new('L', (6 * len(text), 12), 0); px = im.load()
    for i, c in enumerate(text):
        for y, r in enumerate(g.get(c, [0] * 12)):
            for x in range(6):
                if r >> (5 - x) & 1: px[i * 6 + x, y] = 255
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST)
def preview(out='work/font_preview.png'):
    txt = ["Noriko, you can't give up now!", 'Onee-sama... Coach Ohta! Gunbuster', 'jgpqy 0123456789 ?!.,\'"-()']
    rows = [(n, sample(render(n), t)) for n in FONTS for t in txt]
    W = max(i.width for _, i in rows); im = Image.new('L', (W + 4, sum(i.height + 4 for _, i in rows)), 40)
    y = 0
    for n, i in rows: im.paste(i, (2, y + 2)); y += i.height + 4
    im.save(out); print('order:', list(FONTS))
if __name__ == '__main__': preview()
