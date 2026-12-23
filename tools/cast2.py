"""Vol. 2 opening cast cards in English (found 2026-12-18 in Geargrafx, work/v2x_*.py).

How the game draws a card name: script file 2 (sector 160, CPU $8000) command `0c lo hi` points at an SJIS string;
the routine at $8BA1 sets the VRAM write address $7C00 (sprite patterns $1F0+) and draws each 2-byte character as a
16x16 glyph (EX_GETFNT) into one sprite pattern, in string order. The sprites that show those patterns come from a
per-card sprite list inside the card's archive entry (raw on disc, sectors 632-699; loaded with the card picture):
count, then count x (y, x, pattern, attribute) words. Patterns $1FC+ hold the sprite table copy -> at most 12
patterns ($1F0-$1FB; the Jung card already uses 12).

English: the 16x16 glyphs can't hold Latin text well, so the string becomes a 3-byte marker 01 card 00 and the
routine is entered through a small check (HOOKF2, in the space of the old cast strings at the end of file 2):
marker -> map CD RAM bank $85 at MPR6 and call CASTR there, else the original code. CASTR draws each line with the
6x12 font of the subtitle engine (tools/subs2.py FONT, 6 pixels per letter) into a line buffer and sends it to
the patterns 16 pixels at a time; the card's sprite list is rewritten for the new cells: 32-pixel-wide sprites
(two patterns each, even pattern numbers) so 6 list entries can show 12 cells.
CASTR + texts live in bank $85 $1000-$1562 (CPU $D000 with MPR6 = $85): zero in every Vol. 2 save state checked
(15 units across the game, work/v2x_i.py), copied there at boot by the copier that installs subs2 (build_v2).
build(data, labels) -> (blob for $D000, list of (data offset, bytes) patches)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm

CBASE = 0xD000                      # bank $85 offset $1000 seen through MPR6
LBUF = 0xCF00                       # line buffer, 10 rows x 16 bytes (not stored in the blob). Bank $85 $0F00-$0F9F:
                                    # empty and never read or written by the original game through many opening
                                    # loops (2026-12-21); the Janken package's tile save area only lives during a
                                    # Janken session. (Was $D480 = inside the clip glue -> the glue was overwritten by
                                    # every cast card and the next voice clip hung the game: the user's freeze on
                                    # the CONTENTS card after pressing Run during the cast cards.)
F2SEC, F2CPU = 160, 0x8000          # script file 2
SLOT0, SLOTEND = 0x2DCF, 0x2E5C     # file 2 offsets of the 7 old cast strings (141 bytes, contiguous)
ROUTINE = 0x8BA1                    # 'JSR $92A6' at the start of the cast text routine
PATBUF = 0x87F5                     # the routine's 32-byte glyph buffer
TOVRAM = 0x8C30                     # writes 16 words from PATBUF to the VDC
ADV = 6                             # pixels per letter
MAXPAT = 12
# card: (script reference of its 0c lo hi pointer, sprite list data offset, original count, line 1, line 2)
CARDS = [
    (9356,  632 * 2048 + 0x574, 11, 'Noriko Takaya', 'Noriko Hidaka'),
    (9611,  644 * 2048 + 0x735, 11, 'Kazumi Amano', 'Rei Sakuma'),
    (9867,  658 * 2048 + 0x71C, 12, 'Jung Freud', 'Maria Kawamura'),
    (10108, 666 * 2048 + 0x7C4, 10, 'Coach Ohta', 'Norio Wakamoto'),
    (10337, 672 * 2048 + 0x63D,  6, 'Captain', 'Tamio Ohki'),
    (10693, 684 * 2048 + 0x698,  6, 'Vice Capt.', 'Tomomichi Nishimura'),   # 'Vice Captain' + full name = 13 cells
    (11029, 699 * 2048 + 0x4C1, 11, 'Smith Toren', 'Kazuki Yao'),
]

def cells(s): return math.ceil(len(s) * ADV / 16)

def layout(orig, n, l1, l2, patbase=0x1F0, keep_count=False):
    """New sprite list for one card + its pattern count. orig = original list bytes (count + entries)."""
    ents = [[int.from_bytes(orig[1 + 8 * k + 2 * j:3 + 8 * k + 2 * j], 'little') for j in range(4)] for k in range(n)]
    ys = sorted({e[0] for e in ents})
    assert len(ys) == 2, ys
    x0 = min(e[1] for e in ents if e[0] == ys[0])
    width = max(len(l1), len(l2)) * ADV
    x0 = min(x0, 256 + 32 - 8 - width)                     # keep on screen (raw x = screen x + 32)
    attr = ents[0][3] & ~0x0100
    out = []; pat = 0
    for y, s in zip(ys, (l1, l2)):
        c = cells(s); pat += pat & 1                        # 32-wide sprites need an even pattern number
        for j in range(0, c, 2):
            wide = j + 1 < c
            out.append([y, x0 + 16 * j, (patbase + pat + j) << 1, attr | (0x0100 if wide else 0)])
        pat += c
    assert len(out) <= n and pat <= MAXPAT, (l1, l2, len(out), n, pat)
    if keep_count:                                          # same count; spare entries parked off screen (y=0)
        out += [[0, 0, patbase << 1, attr]] * (n - len(out))
    return bytes([len(out)]) + b''.join(v.to_bytes(2, 'little') for e in out for v in e), pat

def castr(labels, cards=None, base=CBASE, lbuf=LBUF, patbuf=PATBUF, tovram=TOVRAM):
    """CASTR (X = card): draw line 1, pad to an even pattern, draw line 2."""
    cards = cards or CARDS; LBUF, PATBUF, TOVRAM = lbuf, patbuf, tovram
    a = Asm(base)
    a.label('CASTR')
    a.txa(); a.asl('acc'); a.tax()
    a.lda('abx', 'CTAB'); a.sta('zp', 0xFA); a.lda('abx', 'CTAB+1'); a.sta('zp', 0xFB)
    a.cly(); a.lda('izy', 0xFA); a.sta('abs', 'NC'); a.jsr('abs', 'LINE')
    a.lda('abs', 'NC'); a.and_('imm', 1); a.beq('rel', 'NOPAD')
    a.ldx('imm', 31)
    a.label('BZ'); a.stz('abx', PATBUF); a.dex(); a.bpl('rel', 'BZ')
    a.jsr('abs', 'SEND')
    a.label('NOPAD')
    a.cly(); a.lda('izy', 0xFA); a.sta('abs', 'NC'); a.jsr('abs', 'LINE')
    a.rts()
    # LINE: [FA] = cell count, text..., 0 -> draws the cells; FA left after the 0
    a.label('LINE')
    a.inc('zp', 0xFA); a.bne('rel', 'L0'); a.inc('zp', 0xFB)
    a.label('L0')
    a.clx()
    a.label('LC'); a.stz('abx', LBUF); a.inx(); a.cpx('imm', 160); a.bne('rel', 'LC')
    a.stz('abs', 'BO')
    a.label('LL')
    a.cly(); a.lda('izy', 0xFA); a.beq('rel', 'LDONE')
    a.jsr('abs', labels['CALC']); a.sta('abs', 'GA+1'); a.stx('abs', 'GA+2')
    a.lda('abs', 'BO'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.tax()
    a.lda('abs', 'BO'); a.and_('imm', 7); a.sta('abs', 'SH')
    a.cly()
    a.label('LR')
    a.label('GA'); a.lda('aby', 0xFFFF); a.sta('abs', 'H'); a.stz('abs', 'L')
    a.lda('abs', 'SH'); a.beq('rel', 'NOSH'); a.sta('abs', 'CNT')
    a.label('SL'); a.lsr('abs', 'H'); a.ror('abs', 'L'); a.dec('abs', 'CNT'); a.bne('rel', 'SL')
    a.label('NOSH')
    a.lda('abs', 'H'); a.ora('abx', LBUF); a.sta('abx', LBUF)
    a.lda('abs', 'L'); a.ora('abx', LBUF + 1); a.sta('abx', LBUF + 1)
    a.txa(); a.clc(); a.adc('imm', 16); a.tax()
    a.iny(); a.cpy('imm', 10); a.bne('rel', 'LR')
    a.lda('abs', 'BO'); a.clc(); a.adc('imm', ADV); a.sta('abs', 'BO')
    a.inc('zp', 0xFA); a.bne('rel', 'LL'); a.inc('zp', 0xFB); a.bra('rel', 'LL')
    a.label('LDONE')
    a.inc('zp', 0xFA); a.bne('rel', 'L1'); a.inc('zp', 0xFB)
    a.label('L1')
    a.stz('abs', 'K')
    a.label('LK')
    a.lda('abs', 'K'); a.cmp('abs', 'NC'); a.beq('rel', 'LEND')
    a.ldx('imm', 31)
    a.label('CZ'); a.stz('abx', PATBUF); a.dex(); a.bpl('rel', 'CZ')
    a.lda('abs', 'K'); a.asl('acc'); a.tay(); a.ldx('imm', 6)           # rows 3-12 of the 16 = font rows 0-9
    a.label('CR')
    a.lda('aby', LBUF); a.sta('abx', PATBUF); a.inx()
    a.lda('aby', LBUF + 1); a.sta('abx', PATBUF); a.inx()
    a.tya(); a.clc(); a.adc('imm', 16); a.tay()
    a.cpx('imm', 26); a.bne('rel', 'CR')
    a.jsr('abs', 'SEND')
    a.inc('abs', 'K'); a.bra('rel', 'LK')
    a.label('LEND'); a.rts()
    a.label('SEND')                                                     # one pattern = the same 16 rows in 4 planes
    for _ in range(4): a.jsr('abs', TOVRAM)
    a.rts()
    for v in ('NC', 'BO', 'SH', 'H', 'L', 'CNT', 'K'): a.label(v); a.db(b'\0')
    a.label('CTAB')
    a.items.append(('D', b'')); [a.items.append(('W', f'C{i}')) for i in range(len(cards))]
    for i, c in enumerate(cards):
        a.label(f'C{i}')
        for s in c[3:5]: a.db(bytes([cells(s)]) + s.encode('ascii') + b'\0')
    code = a.assemble(); assert base + len(code) <= LBUF or base > LBUF, hex(base + len(code))
    return code, a.labels

def hookf2(castr_addr, at):
    a = Asm(at)
    a.jsr('abs', 0x92A6); a.sta('zp', 0xFA); a.stx('zp', 0xFB)
    a.cly(); a.lda('izy', 0xFA); a.cmp('imm', 1); a.beq('rel', 'MINE')
    a.lda('zp', 0xFA); a.jmp('abs', ROUTINE + 3)                       # original: STA FA / STX FB ...
    a.label('MINE')
    a.lda('imm', 0); a.ldx('imm', 0x7C); a.jsr('abs', 0xE0AE)           # VRAM write address $7C00, as the original
    a.ldy('imm', 1); a.lda('izy', 0xFA); a.tax()
    a.tma('imm', 0x40); a.pha(); a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.jsr('abs', castr_addr)
    a.pla(); a.tam('imm', 0x40); a.rts()
    return a.assemble()

def build(data, labels):
    """data = Vol. 2 data track (2048-byte sectors), labels = subs2 labels. Returns (blob, patches)."""
    blob, cl = castr(labels)
    f2 = F2SEC * 2048; P = []
    assert data[f2 + ROUTINE - F2CPU:f2 + ROUTINE - F2CPU + 3] == bytes([0x20, 0xA6, 0x92])
    hk = hookf2(cl['CASTR'], F2CPU + SLOT0)
    area = bytearray(hk)
    for i, (ref, lst, n, l1, l2) in enumerate(CARDS):
        old = int.from_bytes(data[f2 + ref:f2 + ref + 2], 'little')
        assert SLOT0 <= old - F2CPU < SLOTEND, (i, hex(old))
        P.append((f2 + ref, (F2CPU + SLOT0 + len(area)).to_bytes(2, 'little')))
        area += bytes([1, i, 0])
        orig = data[lst:lst + 1 + 8 * n]; assert orig[0] == n and orig[5:7] == b'\xe0\x03', (i, orig[:8].hex())
        new, npat = layout(orig, n, l1, l2)
        P.append((lst, new))
    assert len(area) <= SLOTEND - SLOT0, len(area)
    P.append((f2 + SLOT0, bytes(area) + bytes(SLOTEND - SLOT0 - len(area))))
    P.append((f2 + ROUTINE - F2CPU, bytes([0x4C]) + (F2CPU + SLOT0).to_bytes(2, 'little')))
    return blob, P

if __name__ == '__main__':
    import subs2
    d = open(os.path.join(os.path.dirname(__file__), '..', 'work', 'orig', 'vol2_track02.bin'), 'rb').read()
    blob, P = build(d, subs2.build()['labels'])
    print('CASTR blob', len(blob), 'bytes at', hex(CBASE), '; patches', [(hex(o), len(b)) for o, b in P])
    for c in CARDS: print(c[3], '/', c[4], 'cells', cells(c[3]), cells(c[4]))
