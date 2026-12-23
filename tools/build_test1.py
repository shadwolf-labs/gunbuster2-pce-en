"""Font-hook test disc for Vol. 1 (work/test/vol1_fontA.bin/.cue). Never touches work/orig.
- sector 84 (empty on the original) = font hook blob (tools/fonthook.py), loaded at boot to CD RAM bank $85 $1600
- resident (sectors 64-79): glyph stub at $4BAD; boot loader at $7F6D (149 free bytes); boot record start -> loader
- C10 messages/choices replaced IN PLACE by English of the same byte length (2 letters per kanji cell) - test only.
Usage: python -X utf8 tools/build_test1.py [name]"""
import os, sys, json, shutil
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'script'))
from asm import Asm
import fonthook, cdsector, screen_draft

ROOT = os.path.join(os.path.dirname(__file__), '..')
TRACK2_LBA = 47 * 75 + 65            # vol1.cue: TRACK 02 INDEX 01 00:47:65
FONT_SECTOR, LOADER = 84, 0x7F6D

def loader(size):
    a = Asm(LOADER)
    a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.stz('zp', 0xFC); a.stz('zp', 0xFD); a.lda('imm', FONT_SECTOR); a.sta('zp', 0xFE); a.stz('zp', 0xFF)
    a.stz('zp', 0xFA); a.lda('imm', fonthook.BASE >> 8); a.sta('zp', 0xFB)
    a.lda('imm', size & 0xFF); a.sta('zp', 0xF8); a.lda('imm', size >> 8); a.sta('zp', 0xF9)
    a.jsr('abs', 0xE009)
    a.lda('imm', 0x84); a.tam('imm', 0x40)
    a.jmp('abs', 0x4000)
    code = a.assemble(); assert len(code) <= 0x8000 - LOADER; return code

def english_fill(raw, en):
    """Replace each 2-byte SJIS char by 2 letters of en (padded with spaces); keep control bytes."""
    out = bytearray(); i = 0; k = 0; en = en.replace('\n', ' ')
    while i < len(raw):
        b = raw[i]
        if b >= 0x81:
            pair = (en[k:k + 2] + '  ')[:2]; k += 2
            out += pair.encode('ascii', 'replace'); i += 2
        else: out.append(b); i += 1
    return bytes(out)

def main(name='vol1_textA'):
    os.makedirs(os.path.join(ROOT, 'work', 'test'), exist_ok=True)
    dst = os.path.join(ROOT, 'work', 'test', name + '.bin')
    shutil.copyfile(os.path.join(ROOT, 'work', 'orig', 'vol1.bin'), dst)
    cue = open(os.path.join(ROOT, 'work', 'orig', 'vol1.cue')).read().replace('vol1.bin', name + '.bin')
    open(os.path.join(ROOT, 'work', 'test', name + '.cue'), 'w').write(cue)
    data = bytearray(open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read())
    orig = bytes(data)
    r = fonthook.build(1); blob = r['blob']
    data[FONT_SECTOR * 2048:FONT_SECTOR * 2048 + len(blob)] = blob
    res = 64 * 2048 - 0x4000
    a, code = r['stub']; data[res + a:res + a + len(code)] = code
    ld = loader(len(blob)); assert not any(data[res + LOADER:res + LOADER + len(ld)])
    data[res + LOADER:res + LOADER + len(ld)] = ld
    data[2048 + 6:2048 + 8] = LOADER.to_bytes(2, 'little')       # boot record: start address
    import insert_text
    data, rep = insert_text.build(1, data); data = bytearray(data); n = rep
    with open(dst, 'r+b') as f:
        for s in range(len(data) // 2048):
            if data[s * 2048:(s + 1) * 2048] == orig[s * 2048:(s + 1) * 2048]: continue
            f.seek((TRACK2_LBA + s) * 2352); raw = bytearray(f.read(2352))
            raw[16:16 + 2048] = data[s * 2048:(s + 1) * 2048]
            f.seek((TRACK2_LBA + s) * 2352); f.write(cdsector.fix_mode1(raw))
    print(name, r['info'], 'loader', len(ld), 'bytes; C10 texts replaced:', n)

if __name__ == '__main__': main(*sys.argv[1:])
