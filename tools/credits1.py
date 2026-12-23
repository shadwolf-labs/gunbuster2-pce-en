"""Vol. 1 staff credits in English (the scrolling roll after the story / All Stories; found 2026-12-20).

The credits program is data sectors 112-119, loaded at $8000-$BFFF. Its text lines are 0-terminated SJIS strings of
10 full-width cells (20 bytes; '47 lo hi' = a raw-glyph escape) from $96F3 on, read BACK TO BACK (each line
starts after the previous 0 - a longer line shifts every later one). Printers:
  $8A03 (the roll, checked in the game): $FF = 1, JSR $E060 at $8A15 -> 12x12 glyph at [$84], then $84 += $20;
        the cells end up 12 pixels apart on screen.
  $8A93 (16x16): STZ $FF, JSR $E060 at $8AA5 -> glyph at $8680, copied to VRAM 4x by $8ABB.
Both read the string 2 bytes at a time into $F9/$F8 (byte $47 = escape, $00 = end).
English: each JSR $E060 -> JSR to our drawer at $A700 (the program's zero tail $A2F0-$A7FF, still zero during the
credits): a kanji pair -> $E060 as before; two ASCII letters -> drawn side by side from the subtitle font
(tools/subs1.py CALC, bank $85 mapped at MPR6 meanwhile): 6-pixel letters in the 12-pixel cells of $8A03, one
letter per 8-pixel half in the 16x16 cells of $8A93.
Text: the block is rewritten as a whole, every English line 20 letters + 0 (10 cells, like the original lines:
the roll reuses screen rows); 'G' ($47) would be read as the escape, so it is stored as '\\' and turned back into
G by the drawer. Checked: captures/v1panel/m_sheet.png (whole roll, from a save made just before it on a
power-on run of the same disc).
build(data, labels) -> [(offset, bytes)]."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm

SEC0, CPU0 = 112, 0x8000
CODE = 0xA700
JSR_A, JSR_B = 0x8A15, 0x8AA5
TEXT0 = 0x96F3                      # first credit line

# English for each Japanese line (address of the string -> text). Roles indented 2, names 4 (like the original's
# 1 / 2 full-width spaces); lines that do not fit are shortened (initials, "Arr.").
EN = {
    0x96F3: '  Aim for the Top!', 0x9708: '    GUNBUSTER', 0x971D: '      Vol. 1',
    0x9747: '  Producer', 0x975C: '    Kazuhiro Okazaki',
    0x9787: '  Planning/Direction', 0x979C: '   Kenichiro Hayashi',
    0x97C6: '  Programming', 0x97DB: '  Toshihiko Ichimaru', 0x97F0: '    Kinya Yokoyama',
    0x981B: '  Key Animation', 0x9830: '    Studio Live',
    0x985A: ' Graphics Supervisor', 0x986F: '   Kenichiro Hayashi',
    0x9899: '  Graphics', 0x98AE: '    Kotaro Mitoma', 0x98C3: '    Tomona Yamada', 0x98D8: '    Risa Yamada',
    0x98ED: '    Koji Nishida', 0x9902: '    Setsuko Ohama', 0x9917: '    Koji Ikemoto',
    0x9941: '  Sound', 0x9956: "    Tee's Music", 0x996B: '',
    0x9995: '  RMCS Studio', 0x99AA: '  Shigehiko Miyazaki', 0x99BF: '    Ichiro Tetsuo',
    0x99EA: '  Voice Editing', 0x99FF: '   Kenichiro Hayashi',
    0x9A29: '  Cast', 0x9A3E: '    Noriko Hidaka', 0x9A53: '    Rei Sakuma', 0x9A68: '    Maria Kawamura',
    0x9A7D: '    Norio Wakamoto', 0x9A92: '    Tamio Ohki', 0x9AA7: '    Masako Katsuki', 0x9ABC: '    Junko Hagimori',
    0x9AD2: '    Chieko Nanba', 0x9AE7: '    Mayumi Seto', 0x9AFC: '    Kimiko Toriumi',
    0x9B26: '      Recording', 0x9B3B: '    Tavac Studio',
    0x9B65: '      SPECIAL', 0x9B7A: '     THANKS TO', 0x9B8F: '    Hideaki Anno',
    0x9BCE: '     Theme Song', 0x9BE3: '     "Fly High"',
    0x9BF8: 'Lyrics: K. Matsumiya', 0x9C0D: ' Music: Kohei Tanaka', 0x9C22: '  Arr.: Kohei Tanaka',
    0x9C37: 'Song: Noriko Hidaka', 0x9C4C: '      Rei Sakuma',
    0x9C76: '    Ending Theme', 0x9C8B: '    "Genki de Ne"',
    0x9CA0: 'Lyrics: K. Matsumiya', 0x9CB5: ' Music: Kohei Tanaka', 0x9CCA: '  Arr.: Kohei Tanaka',
    0x9CDF: 'Song: Noriko Hidaka', 0x9CF4: '      Rei Sakuma', 0x9D09: '      Maria Kawamura',
    0x9D48: '      Publicity', 0x9D5D: '    Kiyokazu Hara', 0x9D72: '    Yumi Kawasaki',
    0x9D9C: '   Manual Design', 0x9DB1: '    Kazutoyo Morita',
    0x9E05: '     Cooperation', 0x9E1A: '  GAINAX Co., Ltd.', 0x9E30: '  Hudson Co., Ltd.', 0x9E46: ' Victor Musical Ind.',
    0x9E71: '  (C) 1991', 0x9E87: '  BANDAI', 0x9E9C: ' Victor Musical Ind.', 0x9EB1: '  GAINAX',
    0x9EDB: '  (C) 1992', 0x9EF1: '  HUDSON SOFT', 0x9F06: '',
    0x9F30: '  (C) 1992', 0x9F46: '    Riverhill Soft',
    0xA081: '      Production', 0xA096: ' Riverhill Soft Inc.',
}

def lay(t):
    """<= 20 letters, even length (pairs); every G stored as GALT."""
    t = t.rstrip()
    if len(t) % 2: t += ' '
    assert len(t) <= 20, (t, len(t))
    return t

GALT = 0x5C                                          # 'G' is stored as '\\' (the printers read $47 as an escape)

def drawer(a, calc, font_bank=0x85, only16=False):
    """CR12 / CR16: kanji pair -> $E060 as before; else two letters from the 6x12 font of the subtitle blob (its CALC,
    bank $85 mapped at MPR6 meanwhile). CR12 (12x12 cells, 12 pixels apart): letters at pixels 0-5 and 6-11, rows
    1-10 of 12. CR16 (16x16 cells, 16 pixels apart): one letter per 8-pixel half, rows 3-12 of 16."""
    if not only16:
        a.label('CR12')
        a.lda('zp', 0xF9); a.bmi('rel', 'KAN'); a.ldx('imm', 23); a.ldy('imm', 2); a.lda('imm', 6); a.bra('rel', 'COM')
    a.label('CR16')
    a.lda('zp', 0xF9); a.bmi('rel', 'KAN'); a.ldx('imm', 31); a.ldy('imm', 6); a.lda('imm', 8); a.bra('rel', 'COM')
    a.label('KAN'); a.jmp('abs', 0xE060)
    a.label('COM')
    a.sta('abs', 'PITCH'); a.sty('abs', 'YS+1')
    a.tma('imm', 0x40); a.pha(); a.lda('imm', font_bank); a.tam('imm', 0x40)
    a.txa(); a.tay(); a.cla()
    a.label('CL'); a.sta('izy', 0xFA); a.dey(); a.bpl('rel', 'CL')
    a.lda('zp', 0xF9); a.jsr('abs', 'GCH'); a.sta('abs', 'P1+1'); a.stx('abs', 'P1+2')
    a.lda('zp', 0xF8); a.jsr('abs', 'GCH'); a.sta('abs', 'P2+1'); a.stx('abs', 'P2+2')
    a.label('YS'); a.ldy('imm', 0); a.clx()
    a.label('LP')
    a.label('P2'); a.lda('abx', 0); a.sta('abs', 'R2')                # second letter's row
    if not only16:
        a.lda('abs', 'PITCH'); a.cmp('imm', 8); a.beq('rel', 'H8')
        a.lda('abs', 'R2'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc')
        a.label('P1'); a.ora('abx', 0); a.sta('izy', 0xFA); a.iny()     # 6-pixel pitch: L1 | L2 >> 6, then L2 << 2
        a.lda('abs', 'R2'); a.asl('acc'); a.asl('acc'); a.bra('rel', 'ST2')
        a.label('H8'); a.lda('abs', 'P1+1'); a.sta('abs', 'P1B+1'); a.lda('abs', 'P1+2'); a.sta('abs', 'P1B+2')
    else:
        a.label('P1'); a.label('H8')
    a.label('P1B'); a.lda('abx', 0); a.sta('izy', 0xFA); a.iny()        # 8-pixel pitch: L1, L2
    a.lda('abs', 'R2')
    a.label('ST2'); a.sta('izy', 0xFA); a.iny()
    a.inx(); a.cpx('imm', 10); a.bne('rel', 'LP')
    a.pla(); a.tam('imm', 0x40); a.rts()
    a.label('GCH')                                   # A = code -> A/X = its font rows ('\\' = G)
    a.cmp('imm', GALT); a.bne('rel', 'GC1'); a.lda('imm', 0x47)
    a.label('GC1'); a.jmp('abs', calc)
    a.label('PITCH'); a.db(b'\0'); a.label('R2'); a.db(b'\0')

def code(calc):
    a = Asm(CODE); drawer(a, calc)
    return a.assemble(), a.labels

def off(cpu): return SEC0 * 2048 + cpu - CPU0

def build(data, labels):
    out = []
    blob, lab = code(labels['CALC'])
    o = off(CODE); assert data[o:o + len(blob)] == bytes(len(blob)), 'code area not empty'
    out.append((o, blob))
    for at, new in ((JSR_A, lab['CR12']), (JSR_B, lab['CR16'])):
        o = off(at); assert data[o:o + 3] == b'\x20\x60\xE0', hex(at)
        out.append((o, bytes([0x20, new & 0xFF, new >> 8])))
    # The roll reads its lines back to back (each starts after the previous 0), so the whole block is rewritten:
    # every line 20 bytes + 0 (10 cells: the roll reuses screen rows); untranslated lines (blank ones) kept as they
    # are. Lines with a 3-byte glyph escape were 1 byte longer, so the block ends a few bytes early: those bytes
    # become extra empty lines after the long run of blank lines that closes the roll.
    p = TEXT0; block = bytearray(); seen = set()
    while True:
        e = data.index(0, off(p)) - off(p)
        if e not in (20, 21): break
        if p in EN:
            block += lay(EN[p]).ljust(20).replace('G', chr(GALT)).encode('ascii'); seen.add(p)
        else:
            s = data[off(p):off(p) + e]; assert s == '　'.encode('cp932') * 10, (hex(p), s)
            block += s
        block.append(0); p += e + 1
    assert seen == set(EN), sorted(hex(x) for x in set(EN) - seen)
    assert p - TEXT0 >= len(block) and data[off(p) - 21:off(p)] == '　'.encode('cp932') * 10 + b'\0'
    out.append((off(TEXT0), bytes(block) + bytes(p - TEXT0 - len(block))))
    return out

if __name__ == '__main__':
    for en in EN.values(): print(repr(lay(en)))
