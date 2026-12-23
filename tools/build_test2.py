"""Font-hook test disc for Vol. 2 (work/test/vol2_fontA.bin/.cue). Never touches work/orig.
Boot record: load 17 sectors from sector 95 (empty on the original; sectors 65-95 are all zero) to $3800 and start
at $3800. Sector 95 = boot copier + font hook blob: maps bank $85 at MPR6, copies the blob to $D600 (TII),
restores MPR6 = $84 and jumps to $4000 as the original boot did. The program itself (96-111) lands at $4000 as before.
Glyph stub at $4BC1. F091 messages: SJIS characters replaced IN PLACE by a sample English text (markup kept).
Usage: python -X utf8 tools/build_test2.py [name]"""
import os, sys, json, shutil
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import fonthook, cdsector

ROOT = os.path.join(os.path.dirname(__file__), '..')
TRACK2_LBA = 47 * 75 + 65            # vol2.cue: TRACK 02 INDEX 01 00:47:65
BOOT_SECTOR, BOOT_ADDR = 95, 0x3800
SAMPLE = ("Wh-what am I doing? It's only a test of the English font. ABCDEFGHIJKLMNOPQRSTUVWXYZ "
          "abcdefghijklmnopqrstuvwxyz 0123456789 !?.,'\"-() Onee-sama! Coach Ohta! ")

def boot_sector(blob):
    a = Asm(BOOT_ADDR)
    a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.tii('BLOB', fonthook.BASE, len(blob))
    a.lda('imm', 0x84); a.tam('imm', 0x40)
    a.jmp('abs', 0x4000)
    a.label('BLOB'); a.db(blob)
    out = a.assemble(); assert len(out) <= 2048, len(out)
    return out + bytes(2048 - len(out))

def english_fill(raw, text, k=0):
    out = bytearray(); i = 0
    while i < len(raw):
        b = raw[i]
        if raw[i:i + 2] == b'\x81\x97': out += raw[i:i + 4]; i += 4       # ＠ + colour kanji: keep
        elif b >= 0x81:
            out += text[k % len(text)].encode() + text[(k + 1) % len(text)].encode(); k += 2; i += 2
        else: out.append(b); i += 1
    return bytes(out), k

def main(name='vol2_textA'):
    os.makedirs(os.path.join(ROOT, 'work', 'test'), exist_ok=True)
    dst = os.path.join(ROOT, 'work', 'test', name + '.bin')
    shutil.copyfile(os.path.join(ROOT, 'work', 'orig', 'vol2.bin'), dst)
    cue = open(os.path.join(ROOT, 'work', 'orig', 'vol2.cue')).read().replace('vol2.bin', name + '.bin')
    open(os.path.join(ROOT, 'work', 'test', name + '.cue'), 'w').write(cue)
    data = bytearray(open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()); orig = bytes(data)
    r = fonthook.build(2)
    assert not any(data[BOOT_SECTOR * 2048:(BOOT_SECTOR + 1) * 2048])
    data[BOOT_SECTOR * 2048:(BOOT_SECTOR + 1) * 2048] = boot_sector(r['blob'])
    ipl = data[2048:2048 + 8]; assert ipl == bytes([0, 0, 96, 16, 0, 0x40, 0, 0x40]), ipl.hex()
    data[2048:2048 + 8] = bytes([0, 0, BOOT_SECTOR, 17]) + BOOT_ADDR.to_bytes(2, 'little') + BOOT_ADDR.to_bytes(2, 'little')
    res = 96 * 2048 - 0x4000
    a, code = r['stub']; data[res + a:res + a + len(code)] = code
    import insert_text
    data, rep = insert_text.build(2, data); data = bytearray(data); n = rep
    with open(dst, 'r+b') as f:
        for s in range(len(data) // 2048):
            if data[s * 2048:(s + 1) * 2048] == orig[s * 2048:(s + 1) * 2048]: continue
            f.seek((TRACK2_LBA + s) * 2352); raw = bytearray(f.read(2352))
            raw[16:16 + 2048] = data[s * 2048:(s + 1) * 2048]
            f.seek((TRACK2_LBA + s) * 2352); f.write(cdsector.fix_mode1(raw))
    print(name, r['info'], 'text:', n)

if __name__ == '__main__': main(*sys.argv[1:])
