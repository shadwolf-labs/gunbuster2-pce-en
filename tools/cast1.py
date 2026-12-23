"""Vol. 1 opening cast cards in English (same method as tools/cast2.py for Vol. 2; found 2026-12-18, work/v1x_*.py).

The game: sectors 96-103 are loaded at $8000-$BFFF. The opening script (sector 98, $9000) draws a card name with
`0c lo hi` -> SJIS string in sector 102 ($B092-$B141, 7 strings of name + actor, 12 full-width chars; Kimiko's uses
the raw-glyph escape 47 lo hi -> $B142, 32 bytes). Routine $8CF7 (JSR $9341 = fetch the pointer) sets the VRAM write
address $7800 (sprite patterns $1E0+) and draws each character as a 16x16 glyph into one pattern ($894B buffer, $8D86
writes 16 words, called 4x = colour 15). The sprites come from per-card lists (count + count x (y, x, pattern,
attribute)) in sectors 102-103 (checked in the emulator: work/v1x_f.py, v1x_g.py; 103+$28E with y 137/153 is not a cast card).

English: the strings become 01 card 00, the routine's first JSR jumps to HOOK (in the old string space at $B092):
marker -> map CD RAM bank $85 at MPR6 and run CASTR there (tools/cast2.castr: 6x12 font of tools/subs1.py, 32-pixel
sprites), else the original code. CASTR lives in bank $85 $1100 ($D100; bank $85 $1100-$15FF zero in every Vol. 1
state checked), loaded at boot from sector CSEC by the build_v1 loader. The lists keep their counts (spare entries
parked at y=0, off screen) because they sit back to back in the file.
build(data, labels) -> (blob for $D100, list of (data offset, bytes))."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import cast2

CBASE, LBUF = 0xD100, 0xD480
CSEC = 86                           # empty sector on the original: CASTR blob
SCRIPT_SEC, SCRIPT_CPU = 98, 0x9000
STR_SEC, STR_CPU = 102, 0xB000
SLOT0, SLOTEND = 0xB092, 0xB162     # 7 old strings + Kimiko's raw glyph (only used by her string)
ROUTINE = 0x8CF7                    # 'JSR $9341' at the start of the cast text routine (sector 97 = $8800)
ROUTINE_SEC, ROUTINE_CPU = 97, 0x8800
PATBUF, TOVRAM, PATBASE = 0x894B, 0x8D86, 0x1E0
# card: (script address of its pointer, old string address, sprite list data offset, count, line 1, line 2)
CARDS = [
    (0x9460, 0xB092, 102 * 2048 + 0x21D, 11, 'Noriko Takaya', 'Noriko Hidaka'),
    (0x9496, 0xB0AB, 102 * 2048 + 0x2B7, 11, 'Kazumi Amano', 'Rei Sakuma'),
    (0x94CC, 0xB0C4, 102 * 2048 + 0x351, 10, 'Coach Ohta', 'Norio Wakamoto'),
    (0x9502, 0xB0DD, 102 * 2048 + 0x3E3, 12, 'Jung Freud', 'Maria Kawamura'),
    (0x963C, 0xB0F6, 103 * 2048 + 0x12E, 10, 'Kimiko Higuchi', 'Junko Hagimori'),
    (0x9698, 0xB110, 103 * 2048 + 0x17F, 12, 'Reiko Kashihara', 'Masako Katsuki'),
    (0x9731, 0xB129, 103 * 2048 + 0x1E0, 12, 'Captain Tashiro', 'Tamio Ohki'),   # its list is not in pattern order
]

def hook(castr_addr, at):
    a = Asm(at)
    a.jsr('abs', 0x9341); a.sta('zp', 0xFA); a.stx('zp', 0xFB)
    a.cly(); a.lda('izy', 0xFA); a.cmp('imm', 1); a.beq('rel', 'MINE')
    a.lda('zp', 0xFA); a.jmp('abs', ROUTINE + 3)                       # original: STA FA / STX FB ...
    a.label('MINE')
    a.lda('imm', 0); a.ldx('imm', 0x78); a.jsr('abs', 0xE0AE)           # VRAM write address $7800, as the original
    a.ldy('imm', 1); a.lda('izy', 0xFA); a.tax()
    a.tma('imm', 0x40); a.pha(); a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.jsr('abs', castr_addr)
    a.pla(); a.tam('imm', 0x40); a.rts()
    return a.assemble()

def build(data, labels):
    blob, cl = cast2.castr(labels, cards=[(0, 0, 0) + c[4:6] for c in CARDS], base=CBASE, lbuf=LBUF,
                           patbuf=PATBUF, tovram=TOVRAM)
    P = []
    r = ROUTINE_SEC * 2048 + ROUTINE - ROUTINE_CPU
    assert data[r:r + 3] == bytes([0x20, 0x41, 0x93])
    strs = STR_SEC * 2048 - STR_CPU
    assert data[strs + 0xB092:strs + 0xB098] == 'タカヤ'.encode('cp932')
    hk = hook(cl['CASTR'], SLOT0); area = bytearray(hk)
    for i, (ref, old, lst, n, l1, l2) in enumerate(CARDS):
        s = SCRIPT_SEC * 2048 + ref - SCRIPT_CPU
        assert data[s - 1] == 0x0C and int.from_bytes(data[s:s + 2], 'little') == old, (i, data[s - 1:s + 2].hex())
        P.append((s, (SLOT0 + len(area)).to_bytes(2, 'little')))
        area += bytes([1, i, 0])
        orig = data[lst:lst + 1 + 8 * n]; assert orig[0] == n and orig[5:7] == b'\xc0\x03', (i, orig[:8].hex())
        new, npat = cast2.layout(orig, n, l1, l2, patbase=PATBASE, keep_count=True)
        assert len(new) == len(orig); P.append((lst, new))
    assert len(area) <= SLOTEND - SLOT0, len(area)
    P.append((strs + SLOT0, bytes(area) + bytes(SLOTEND - SLOT0 - len(area))))
    P.append((r, bytes([0x4C]) + SLOT0.to_bytes(2, 'little')))
    assert CBASE + len(blob) <= LBUF
    return blob, P

if __name__ == '__main__':
    import subs1
    d = open(os.path.join(os.path.dirname(__file__), '..', 'work', 'orig', 'vol1_track02.bin'), 'rb').read()
    blob, P = build(d, subs1.build([0xFF] * subs1.NMOV)['labels'])
    print('CASTR blob', len(blob), 'bytes at', hex(CBASE), '; patches', [(hex(o), len(b)) for o, b in P])
    for c in CARDS: print(c[4], '/', c[5], 'cells', cast2.cells(c[4]), cast2.cells(c[5]))
