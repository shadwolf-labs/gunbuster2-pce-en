"""English narrow-font hook for both Gunbuster discs.

The glyph routine (Vol. 1 $4B9B, Vol. 2 $4BAF) sets $FA/$FB = glyph buffer, $FF = 1 and calls EX_GETFNT ($E060),
then clears the 2 rows above and below the 12x12 glyph. We replace that tail (from "LDA #<buf" to the RTS) with
a 14-byte stub that maps CD RAM bank $85 at $C000 (MPR6), calls HOOK at $D600 and restores MPR6.
HOOK: first byte ($F9) >= $80 -> EX_GETFNT as before; else draw the two ASCII letters $F9,$F8 from the 6x12 font.
Bank $85 $1600-$1FFF is unused by both games (zero in every save state; no writes in 20 min of auto-play).
build(vol) -> dict(stub=(cpu_addr, bytes), blob=bytes for bank $85 offset $1600, info=...)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import font6x12

FONT_NAME = 'lucon'
BASE = 0xD600                      # bank $85 offset $1600 seen through MPR6
VOL = {1: dict(stub=0x4BAD, stub_end=0x4BC8, buf=0x2624),
       2: dict(stub=0x4BC1, stub_end=0x4BDC, buf=0x2E1A)}

def hook_code(buf):
    a = Asm(BASE)
    a.label('T'); a.db(b'\0' * 6)                       # T,TH (x8), S,SH (x4), C2, C2H work bytes
    a.label('HOOK')
    a.lda('imm', buf & 0xFF); a.sta('zp', 0xFA); a.lda('imm', buf >> 8); a.sta('zp', 0xFB)
    a.lda('imm', 1); a.sta('zp', 0xFF)
    a.lda('zp', 0xF9); a.bpl('rel', 'LET')
    a.jsr('abs', 0xE060); a.bra('rel', 'CLR')
    a.label('LET')
    a.jsr('abs', 'CALC'); a.sta('abs', 'L1+1'); a.stx('abs', 'L1+2')
    a.lda('zp', 0xF8); a.jsr('abs', 'CALC'); a.sta('abs', 'L2+1'); a.stx('abs', 'L2+2')
    a.clx(); a.cly()
    a.label('LOOP')
    a.label('L2'); a.lda('abx', 0)                      # second letter row (pixels in bits 7..2)
    a.sta('abs', 'T+4')
    for _ in range(6): a.lsr('acc')                    # its left 2 pixels -> bits 1..0
    a.label('L1'); a.ora('abx', 0)                      # first letter row
    a.sta('izy', 0xFA); a.iny()
    a.lda('abs', 'T+4'); a.asl('acc'); a.asl('acc')     # its right 4 pixels -> bits 7..4
    a.sta('izy', 0xFA); a.iny()
    a.inx(); a.cpx('imm', 12); a.bne('rel', 'LOOP')
    a.label('CLR')                                      # same as the game: clear 2 rows above and below
    a.ldx('imm', 3)
    a.label('CL'); a.stz('abx', buf - 4); a.stz('abx', buf + 24); a.dex(); a.bpl('rel', 'CL')
    a.rts()
    a.label('CALC')                                     # A = ASCII -> A/X = FONT + (A-$20)*12
    a.sec(); a.sbc('imm', 0x20); a.cmp('imm', len(font6x12.CHARS)); a.bcc('rel', 'C1'); a.cla()
    a.label('C1')
    a.sta('abs', 'T'); a.stz('abs', 'T+1')
    a.asl('abs', 'T'); a.rol('abs', 'T+1'); a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.sta('abs', 'T+2'); a.lda('abs', 'T+1'); a.sta('abs', 'T+3')
    a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('abs', 'T+2'); a.sta('abs', 'T')
    a.lda('abs', 'T+1'); a.adc('abs', 'T+3'); a.sta('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('imm', '<FONT'); a.pha()
    a.lda('abs', 'T+1'); a.adc('imm', '>FONT'); a.tax(); a.pla(); a.rts()
    a.label('FONT'); a.db(font6x12.to_bytes(font6x12.render(FONT_NAME)))
    a.label('END')
    blob = a.assemble()
    return blob, a.labels

def stub_code(vol, hook):
    v = VOL[vol]; a = Asm(v['stub'])
    a.tma('imm', 0x40); a.pha(); a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.jsr('abs', hook); a.pla(); a.tam('imm', 0x40); a.rts()
    code = a.assemble(); room = v['stub_end'] - v['stub']
    assert len(code) <= room, (len(code), room)
    return code + b'\xEA' * (room - len(code))          # pad with NOP

def build(vol):
    blob, lab = hook_code(VOL[vol]['buf'])
    assert BASE + len(blob) <= 0xE000
    return dict(stub=(VOL[vol]['stub'], stub_code(vol, lab['HOOK'])), blob=blob,
                info=dict(hook=hex(lab['HOOK']), font=hex(lab['FONT']), end=hex(lab['END']), size=len(blob)))

if __name__ == '__main__':
    for v in (1, 2):
        r = build(v); print(v, r['info'], 'stub', hex(r['stub'][0]), r['stub'][1].hex(' '))
