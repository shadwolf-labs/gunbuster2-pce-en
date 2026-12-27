"""Vol. 2 voice subtitles + English font: one code blob for CD RAM bank $85 $1600-$1FFF (seen at $D600 via MPR6).

Resident stub (27 bytes at $4BC1, replacing the tail of the glyph routine; tools/fonthook.py VOL[2]):
  G: LDX #0 / BRA C   - glyph fetch (from the glyph routine itself)
  V: LDX #2 / BRA C   - voice start: the scene player's JSR $E03F (AD_CPLAY) at $9FAD (file 1) is pointed here
  F: LDX #4           - every frame: the main loop's JSR $7D49 at $7C1F is pointed here
  C: TMA #$40 / PHA / LDA #$85 / TAM #$40 / JSR $D580 / TAX / PLA / TAM #$40 / TXA / RTS (A = result)
$D600: JMP ($D603,X) -> GLYPH / VOICE / FRAME.

Cue blocks: one per voice clip, in the sector appended to the picture file played before it (the game's own picture
read puts it in Super RAM from bank $68). Block: 'GBS1', voice sector (mid, lo), n, 0, n x (start, end, text offset)
(16-bit, frames from voice start), texts (lines separated by $0D, ending $00). BAT save area at block + $600.
VOICE: remember the voice sector, find its block (scan sector boundaries of banks $68-$7F), call AD_CPLAY, CLK = 0.
FRAME: JSR $7D49; if a clip is active: stop at once when ADPCM is idle; CLK += 1 and exact sync on the System Card
refill edge ($22A4 0->1: voice played = next read - 16 - start sectors, x 15.344 frames); hide a cue at its end,
show the next at its start (skipped if the game's own window is open).
Show: clear the box tiles $70D-$7EB (colour 1), draw the lines centred (colour 9), save BAT rows 18-25 cols 1-28,
point them at the box tiles (palette 15). Hide: put the saved BAT words back.
VDC access: register number to $F7 (System Card shadow) before ST0, interrupts off around address + data writes."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import font6x12
import clips2
CLIPV, CLIPF = clips2.GLUE, clips2.GLUE + 3           # the glue's fixed jump table (its code may grow)

BASE = 0xD563                     # bank $85 $1563-$1FFF: no writes in 20 min auto-play of either disc (work/watch_free.json)
FCHARS = [c for c in font6x12.CHARS if c not in '[\\]^_`']   # 85 letters: never used in the English text
GROWS = 10                        # font rows stored (rows 10-11 of the 6x12 cell are blank for every letter)
STUB = 0x4BC1                     # Vol. 2 glyph routine tail (27 bytes)
GLYPH_BUF = 0x2E1A
TILE0, BOXW, BOXH = 0x70D, 28, 8  # box tiles, 28 x 8 tiles; BAT rows 18-25, cols 1-28
BATROW, BATCOL = 18, 1
MAGIC = b'GBS1'
FRAME_ORIG = 0x7D49
MAIN_HOOK, SCENE_WAIT = 0x7C1F, 0x7C24   # JSR $7D49 / JSR $E07B, both pointed at F
EXTRA_WAIT = 0x7E2E               # extras' frame wait JSR $E07B, pointed at F too (-> clips2 CLIPF)
SAVE_BACK, SAVE_BACK_ORIG = 0x602E, 0x7F5E   # after 'save / continue': JSR $7F5E, pointed at F
BOOT_BACK = 0x7C65                 # before the title / main menu programs are loaded: STZ $39B0 -> JSR F
GSEC, GBASE = 78, clips2.GLUE     # disc copy of the clip glue (build_v2 writes it); empty sector on the original
CLIP_PLAY, CLIP_CPLAY = 0x52FD, 0x531D   # clip loader's tail jumps JMP $E03C / JMP $E03F, pointed at V (-> CLIPV)
VCOUNT = 0x2241                   # System Card vsync counter (+1 every frame in its IRQ handler)
AD_REQ, AD_LBA = 0x22A4, 0x22A3   # System Card 3.0: refill pending flag, next stream sector (low byte; $22A2 = mid)
BATSAVE = 0x600                   # offset in the cue block
HDR_OFF = 0x680                   # header mode: block at this offset of the picture's first sector, which the scene
HDR_CPU = 0x9337 + HDR_OFF        # player loads to $9337 in bank $84; then the BAT copy goes to bank $7F $1E00
HDR_SAVE_BANK, HDR_SAVE = 0x7F, 0xBE00   # (no picture but 722 reaches it - pictures end by $7F:$1000)

def stub():
    a = Asm(STUB)
    a.label('G'); a.ldx('imm', 0); a.bra('rel', 'C')
    a.label('V'); a.ldx('imm', 2); a.bra('rel', 'C')
    a.label('F'); a.ldx('imm', 4)
    a.label('C'); a.tma('imm', 0x40); a.pha(); a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.jsr('abs', BASE); a.tax(); a.pla(); a.tam('imm', 0x40); a.txa(); a.rts()   # A = result (AD_CPLAY status)
    code = a.assemble(); assert len(code) <= 27, len(code)
    return code + b'\xEA' * (27 - len(code)), a.labels

def vdc_reg(a, r):
    a.lda('imm', r); a.sta('zp', 0xF7); a.st0('imm', r)

def blob():
    a = Asm(BASE)
    a.jmp('iax', 'TAB'); a.label('TAB')
    a.items.append(('D', b'')); [a.items.append(('W', n)) for n in ('GLYPH', 'VOICE', 'FRAME')]
    # ---------------------------------------------------------------- variables
    a.label('T'); a.db(b'\0' * 6)                              # glyph work
    a.label('MK'); a.db(MAGIC)                                 # MK = what a cue block must start with: magic + KEY
    for v, n in (('KEY', 2), ('ACT', 1), ('BANK', 1), ('LASTV', 1), ('SVB', 1), ('SAV', 2), ('CLK', 2), ('NLEFT', 1), ('CUE', 2), ('SHOW', 1),
                 ('TRG', 1), ('S0', 2), ('TGT', 2), ('HALF', 2), ('LINEBUF', 29), ('TP', 2), ('XOFF', 1),
                 ('ROW', 1), ('GY', 1), ('TMP', 2), ('LEN', 1), ('VA', 2), ('NL', 1), ('M5', 1), ('BLK', 2), ('SP', 2),
                 ('PX', 1), ('CI', 1), ('GH', 1), ('GL', 1)):
        a.label(v); a.db(b'\0' * n)
    # ---------------------------------------------------------------- GLYPH (font hook)
    a.label('GLYPH')
    a.lda('imm', GLYPH_BUF & 0xFF); a.sta('zp', 0xFA); a.lda('imm', GLYPH_BUF >> 8); a.sta('zp', 0xFB)
    a.lda('imm', 1); a.sta('zp', 0xFF)
    a.lda('zp', 0xF9); a.bpl('rel', 'GLET')
    a.jsr('abs', 0xE060); a.bra('rel', 'GCLR')
    a.label('GLET')
    a.jsr('abs', 'CALC'); a.sta('abs', 'L1+1'); a.stx('abs', 'L1+2')
    a.lda('zp', 0xF8); a.jsr('abs', 'CALC'); a.sta('abs', 'L2+1'); a.stx('abs', 'L2+2')
    a.cly(); a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA); a.iny()      # cell row 0 blank
    a.clx()
    a.label('GLOOP')
    a.label('L2'); a.lda('abx', 0); a.sta('abs', 'T+4')
    for _ in range(6): a.lsr('acc')
    a.label('L1'); a.ora('abx', 0)
    a.sta('izy', 0xFA); a.iny()
    a.lda('abs', 'T+4'); a.asl('acc'); a.asl('acc'); a.sta('izy', 0xFA); a.iny()
    a.inx(); a.cpx('imm', GROWS); a.bne('rel', 'GLOOP')
    a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA)                             # cell row 11 blank
    a.label('GCLR'); a.ldx('imm', 3)
    a.label('GC'); a.stz('abx', GLYPH_BUF - 4); a.stz('abx', GLYPH_BUF + 24); a.dex(); a.bpl('rel', 'GC')
    a.rts()
    a.label('CALC')                                            # A = ASCII -> A/X = FONT + (A-$20)*12
    a.sec(); a.sbc('imm', 0x20); a.cmp('imm', 0x41); a.bcc('rel', 'C0'); a.sbc('imm', 6)   # a-z follow Z: [\]^_` dropped
    a.label('C0'); a.cmp('imm', len(FCHARS)); a.bcc('rel', 'C1'); a.cla()
    a.label('C1')
    a.sta('abs', 'T'); a.stz('abs', 'T+1')
    a.asl('abs', 'T'); a.rol('abs', 'T+1')                                               # 2c
    a.lda('abs', 'T'); a.sta('abs', 'T+2'); a.lda('abs', 'T+1'); a.sta('abs', 'T+3')
    a.asl('abs', 'T'); a.rol('abs', 'T+1'); a.asl('abs', 'T'); a.rol('abs', 'T+1')       # 8c (+2c = 10c)
    a.lda('abs', 'T'); a.clc(); a.adc('abs', 'T+2'); a.sta('abs', 'T')
    a.lda('abs', 'T+1'); a.adc('abs', 'T+3'); a.sta('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('imm', '<FONT'); a.pha()
    a.lda('abs', 'T+1'); a.adc('imm', '>FONT'); a.tax(); a.pla(); a.rts()
    # ---------------------------------------------------------------- VOICE (wraps AD_CPLAY)
    def rd(label, reg='Y'):          # self-modifying absolute read: operand of `label` = pointer
        a.label(label); (a.lda('aby', 0) if reg == 'Y' else a.lda('abx', 0))
    def setp(label, lo, hi):         # operand of `label` <- word at lo/hi (labels)
        a.lda('abs', lo); a.sta('abs', label + '+1'); a.lda('abs', hi); a.sta('abs', label + '+2')
    a.label('VOICE')                                           # story caller = JSR at $9FAD (pushed $9FAF); any
    a.tsx(); a.lda('abx', 0x2105); a.cmp('imm', 0x9F); a.bne('rel', 'VC')   # other = a voice clip (tools/clips2.py)
    a.lda('abx', 0x2104); a.cmp('imm', 0xAF); a.beq('rel', 'VS')
    a.label('VC'); a.jmp('abs', CLIPV)
    a.label('VS')
    a.lda('abs', 'SHOW'); a.beq('rel', 'V0'); a.jsr('abs', 'HIDE')
    a.label('V0'); a.stz('abs', 'ACT')
    a.lda('zp', 0xFD); a.sta('abs', 'KEY'); a.lda('zp', 0xFE); a.sta('abs', 'KEY+1')
    a.jsr('abs', 'FIND')                                       # C set = block found (BANK, BLK)
    a.php()
    a.jsr('abs', 0xE03F)                                       # AD_CPLAY with the game's own arguments
    a.label('VPLAYED'); a.plp(); a.bcc('rel', 'V9'); a.pha()
    a.stz('abs', 'CLK'); a.stz('abs', 'CLK+1'); a.stz('abs', 'TRG'); a.lda('abs', VCOUNT); a.sta('abs', 'LASTV')
    a.sec(); a.lda('abs', AD_LBA); a.sbc('imm', 32); a.sta('abs', 'S0+1')
    a.lda('abs', AD_LBA - 1); a.sbc('imm', 0); a.sta('abs', 'S0')
    a.jsr('abs', 'MAPB')
    setp('VR1', 'BLK', 'BLK+1'); a.ldy('imm', 6); rd('VR1'); a.sta('abs', 'NLEFT')
    a.clc(); a.lda('abs', 'BLK'); a.adc('imm', 8); a.sta('abs', 'CUE'); a.lda('abs', 'BLK+1'); a.adc('imm', 0); a.sta('abs', 'CUE+1')
    a.jsr('abs', 'UNMAP')
    a.lda('imm', 1); a.sta('abs', 'ACT'); a.pla()
    a.label('V9'); a.rts()
    # FIND: banks $68..$7F, offsets 0/$800/$1000/$1800 seen at $A000 (MPR5)
    a.label('FIND')
    a.tma('imm', 0x20); a.sta('abs', 'M5')
    a.lda('imm', 0x84); a.tam('imm', 0x20)                     # header mode first: bank $84 at HDR_CPU
    H5 = HDR_CPU + 0x2000; assert H5 == 47543                  # (bank $84 seen through MPR5)
    a.ldx('imm', 5)
    a.label('FH'); a.lda('abx', H5); a.cmp('abx', 'MK'); a.bne('rel', 'FSR'); a.dex(); a.bpl('rel', 'FH')
    a.lda('imm', 0x84); a.sta('abs', 'BANK'); a.lda('imm', 47543 & 0xFF); a.sta('abs', 'BLK')
    a.lda('imm', 47543 >> 8); a.sta('abs', 'BLK+1')
    a.lda('imm', HDR_SAVE_BANK); a.sta('abs', 'SVB'); a.stz('abs', 'SAV'); a.lda('imm', HDR_SAVE >> 8); a.sta('abs', 'SAV+1')
    a.lda('abs', 'M5'); a.tam('imm', 0x20); a.sec(); a.rts()
    a.label('FSR')
    a.lda('imm', 0x68); a.sta('abs', 'BANK')
    a.label('FB'); a.lda('abs', 'BANK'); a.tam('imm', 0x20)
    a.ldx('imm', 0xA0)
    a.label('FO')
    a.stx('abs', 'FC+2'); a.ldy('imm', 5)
    a.label('FC'); a.lda('aby', 0xA000); a.cmp('aby', 'MK'); a.bne('rel', 'FN'); a.dey(); a.bpl('rel', 'FC')
    a.stz('abs', 'BLK'); a.stx('abs', 'BLK+1')
    a.lda('abs', 'BANK'); a.sta('abs', 'SVB'); a.stz('abs', 'SAV'); a.txa(); a.clc(); a.adc('imm', BATSAVE >> 8); a.sta('abs', 'SAV+1')
    a.lda('abs', 'M5'); a.tam('imm', 0x20); a.sec(); a.rts()
    a.label('FN'); a.txa(); a.clc(); a.adc('imm', 8); a.tax(); a.cpx('imm', 0xC0); a.bne('rel', 'FO')
    a.inc('abs', 'BANK'); a.lda('abs', 'BANK'); a.cmp('imm', 0x80); a.bne('rel', 'FB')
    a.lda('abs', 'M5'); a.tam('imm', 0x20); a.clc(); a.rts()
    a.label('MAPB'); a.tma('imm', 0x20); a.sta('abs', 'M5'); a.lda('abs', 'BANK'); a.tam('imm', 0x20); a.rts()
    a.label('UNMAP'); a.lda('abs', 'M5'); a.tam('imm', 0x20); a.rts()
    # ---------------------------------------------------------------- FRAME
    a.label('FRAME')                                           # two callers: main loop $7C1F (JSR $7D49) and the
    a.tsx(); a.lda('abx', 0x2104)                              # scene player's vsync wait $7C24 (JSR $E07B):
    a.cmp('imm', (SCENE_WAIT + 2) & 0xFF); a.beq('rel', 'FW')  # caller's return address (pushed as addr+2) decides
    a.cmp('imm', (MAIN_HOOK + 2) & 0xFF); a.beq('rel', 'FR0')     # any other caller (extras'
                                                               # frame waits): clips2 glue tells them apart
    # The save menu's screen data overwrites the cast code + glue (bank $85 $1100-$1503: the game's own memory pool
    # grows up to there on that screen only). While it is up the glue must not be called (v1.0 / v1.1 froze there);
    # when the story comes back ($602E JSR $7F5E, pointed at F) the glue is read again from GSEC. Not the cast code: the
    # opening is over, and the game's pool uses up to $10F2 on the story screen.
    a.lda('abx', 0x2105); a.cmp('imm', SAVE_BACK >> 8); a.beq('rel', 'GBACK')
    a.cmp('imm', BOOT_BACK >> 8); a.beq('rel', 'GBOOT')         # the boot's "Backup RAM is full" screen wipes it too
    a.lda('abs', clips2.GLUE); a.cmp('imm', 0x4C); a.bne('rel', 'GGONE'); a.jmp('abs', CLIPF)
    a.label('GGONE'); a.jmp('abs', 0xE07B)
    a.label('GBOOT'); a.stz('abs', 0x39B0); a.bra('rel', 'GB1')   # (the instruction replaced at BOOT_BACK)
    a.label('GBACK'); a.jsr('abs', SAVE_BACK_ORIG)
    a.label('GB1'); a.tii('GBT', 0x20F8, 8); a.jsr('abs', 0xE009); a.cmp('imm', 0); a.bne('rel', 'GB1'); a.rts()
    a.label('GBT'); n = BASE - GBASE; a.db(bytes([n & 0xFF, n >> 8, GBASE & 0xFF, GBASE >> 8, 0, 0, GSEC, 0]))   # $F8-$FF of CD_READ
    a.label('FR0')
    a.jsr('abs', FRAME_ORIG); a.bra('rel', 'FW1')
    a.label('FW'); a.jsr('abs', 0xE07B)
    a.label('FW1')
    a.lda('abs', 'ACT'); a.bne('rel', 'FR1'); a.rts()
    a.label('FR1')
    a.jsr('abs', 0xE045); a.cmp('imm', 0); a.bne('rel', 'FR2')        # AD_STAT idle -> voice over or cut short
    a.lda('abs', 'SHOW'); a.beq('rel', 'FR1b'); a.jsr('abs', 'HIDE')
    a.label('FR1b'); a.stz('abs', 'ACT'); a.rts()
    a.label('FR2')
    a.lda('abs', VCOUNT); a.tax(); a.sec(); a.sbc('abs', 'LASTV'); a.stx('abs', 'LASTV')   # frames since last call
    a.clc(); a.adc('abs', 'CLK'); a.sta('abs', 'CLK'); a.bcc('rel', 'FR3'); a.inc('abs', 'CLK+1')
    a.label('FR3')
    a.lda('abs', AD_REQ); a.bne('rel', 'SYA'); a.jmp('abs', 'SZ0')
    a.label('SYA'); a.ldx('abs', 'TRG'); a.beq('rel', 'SYB'); a.jmp('abs', 'SY9')
    a.label('SYB'); a.sta('abs', 'TRG')
    a.sec(); a.lda('abs', AD_LBA); a.sbc('abs', 'S0+1'); a.sta('abs', 'HALF')
    a.lda('abs', AD_LBA - 1); a.sbc('abs', 'S0'); a.sta('abs', 'HALF+1')
    a.sec(); a.lda('abs', 'HALF'); a.sbc('imm', 16); a.sta('abs', 'HALF'); a.lda('abs', 'HALF+1'); a.sbc('imm', 0)
    a.sta('abs', 'HALF+1'); a.bcc('rel', 'SYQ'); a.cmp('imm', 4); a.bcc('rel', 'SYC')
    a.label('SYQ'); a.jmp('abs', 'SY9')
    a.label('SYC')
    a.lda('abs', 'HALF'); a.sta('abs', 'TGT'); a.lda('abs', 'HALF+1'); a.sta('abs', 'TGT+1')
    for _ in range(4): a.asl('abs', 'TGT'); a.rol('abs', 'TGT+1')
    a.sec(); a.lda('abs', 'TGT'); a.sbc('abs', 'HALF'); a.sta('abs', 'TGT')
    a.lda('abs', 'TGT+1'); a.sbc('abs', 'HALF+1'); a.sta('abs', 'TGT+1')                  # 15X
    for n in (2, 3):                     # + X/4 + X/32 = 15.28 frames per sector (4096 samples at 16.04 kHz, 59.83 Hz)
        for _ in range(n): a.lsr('abs', 'HALF+1'); a.ror('abs', 'HALF')
        a.clc(); a.lda('abs', 'TGT'); a.adc('abs', 'HALF'); a.sta('abs', 'TGT')
        a.lda('abs', 'TGT+1'); a.adc('abs', 'HALF+1'); a.sta('abs', 'TGT+1')
    a.lda('abs', 'TGT'); a.sta('abs', 'CLK'); a.lda('abs', 'TGT+1'); a.sta('abs', 'CLK+1')
    a.bra('rel', 'SY9')
    a.label('SZ0'); a.stz('abs', 'TRG')
    a.label('SY9')
    a.jsr('abs', 'MAPB')
    setp('CR1', 'CUE', 'CUE+1'); setp('CR2', 'CUE', 'CUE+1')
    a.lda('abs', 'SHOW'); a.beq('rel', 'FS')
    a.ldy('imm', 2); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')                          # CLK >= end -> hide, next cue
    a.jsr('abs', 'HIDE'); a.jsr('abs', 'NEXT'); a.bra('rel', 'FX')
    a.label('FS')
    a.lda('abs', 'NLEFT'); a.beq('rel', 'FX')
    a.ldy('imm', 0); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')                          # CLK >= start -> show
    a.jsr('abs', 'SHOWC')
    a.label('FX'); a.jmp('abs', 'UNMAP')
    a.label('NEXT'); a.clc(); a.lda('abs', 'CUE'); a.adc('imm', 6); a.sta('abs', 'CUE'); a.bcc('rel', 'NX1'); a.inc('abs', 'CUE+1')
    a.label('NX1'); a.dec('abs', 'NLEFT'); a.rts()
    a.label('CUEGE')                                           # C = CLK >= word at CUE+Y
    a.iny(); rd('CR1'); a.cmp('abs', 'CLK+1'); a.beq('rel', 'CG1'); a.bcs('rel', 'CGN'); a.sec(); a.rts()
    a.label('CG1'); a.dey(); rd('CR2'); a.sta('abs', 'TMP'); a.lda('abs', 'CLK'); a.cmp('abs', 'TMP'); a.rts()
    a.label('CGN'); a.clc(); a.rts()
    # ---------------------------------------------------------------- SHOWC
    a.label('SHOWC')
    a.php(); a.sei()                                           # game window already open? -> skip the cue
    vdc_reg(a, 1); bat0 = BATROW * 64 + BATCOL; a.st1('imm', bat0 & 0xFF); a.st2('imm', bat0 >> 8)
    vdc_reg(a, 2); a.lda('abs', 0x0002); a.ldx('abs', 0x0003); a.plp()
    a.cmp('imm', TILE0 & 0xFF); a.bne('rel', 'SC1'); a.cpx('imm', 0xF0 | (TILE0 >> 8)); a.bne('rel', 'SC1')
    a.jmp('abs', 'NEXT')
    a.label('SC1')
    a.php(); a.sei()                                           # clear the box tiles: colour 1
    vdc_reg(a, 0); a.st1('imm', (TILE0 * 16) & 0xFF); a.st2('imm', (TILE0 * 16) >> 8)
    vdc_reg(a, 2)
    a.ldy('imm', BOXW * BOXH)
    a.label('CT'); a.ldx('imm', 8)
    a.label('CT1'); a.st1('imm', 0xFF); a.st2('imm', 0); a.dex(); a.bne('rel', 'CT1')
    a.ldx('imm', 8)
    a.label('CT2'); a.st1('imm', 0); a.st2('imm', 0); a.dex(); a.bne('rel', 'CT2')
    a.dey(); a.bne('rel', 'CT')
    a.plp()
    setp('CR3a', 'CUE', 'CUE+1'); setp('CR3b', 'CUE', 'CUE+1')
    a.ldy('imm', 4); rd('CR3a'); a.clc(); a.adc('abs', 'BLK'); a.sta('abs', 'TP')
    a.iny(); rd('CR3b'); a.adc('abs', 'BLK+1'); a.sta('abs', 'TP+1')
    a.stz('abs', 'ROW')
    a.label('LINE')
    setp('TR1', 'TP', 'TP+1'); setp('TR2', 'TP', 'TP+1')
    a.cly()
    a.label('LL'); rd('TR1'); a.beq('rel', 'LL9'); a.cmp('imm', 0x0D); a.beq('rel', 'LL9'); a.iny(); a.bra('rel', 'LL')
    a.label('LL9'); a.sty('abs', 'LEN'); a.sta('abs', 'NL')
    a.tya(); a.asl('acc'); a.sta('abs', 'TMP'); a.asl('acc'); a.clc(); a.adc('abs', 'TMP'); a.sta('abs', 'TMP')
    a.sec(); a.lda('imm', 224); a.sbc('abs', 'TMP'); a.lsr('acc'); a.sta('abs', 'XOFF')
    a.stz('abs', 'GY')
    a.label('GROW')
    a.ldx('imm', 28)
    a.label('LB0'); a.stz('abx', 'LINEBUF'); a.dex(); a.bpl('rel', 'LB0')
    a.lda('abs', 'XOFF'); a.sta('abs', 'PX')
    a.stz('abs', 'CI')
    a.label('CH'); a.ldy('abs', 'CI'); a.cpy('abs', 'LEN'); a.bne('rel', 'CH1'); a.jmp('abs', 'PUT')
    a.label('CH1'); rd('TR2'); a.jsr('abs', 'CALC')
    a.clc(); a.adc('abs', 'GY'); a.sta('abs', 'GR+1'); a.txa(); a.adc('imm', 0); a.sta('abs', 'GR+2')
    a.label('GR'); a.lda('abs', 0); a.sta('abs', 'GH'); a.stz('abs', 'GL')
    a.lda('abs', 'PX'); a.and_('imm', 7); a.tax(); a.beq('rel', 'SH9')
    a.label('SH'); a.lsr('abs', 'GH'); a.ror('abs', 'GL'); a.dex(); a.bne('rel', 'SH')
    a.label('SH9'); a.lda('abs', 'PX'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.tax()
    a.lda('abx', 'LINEBUF'); a.ora('abs', 'GH'); a.sta('abx', 'LINEBUF')
    a.lda('abx', 'LINEBUF+1'); a.ora('abs', 'GL'); a.sta('abx', 'LINEBUF+1')
    a.clc(); a.lda('abs', 'PX'); a.adc('imm', 6); a.sta('abs', 'PX')
    a.inc('abs', 'CI'); a.jmp('abs', 'CH')
    a.label('PUT')                                             # LINEBUF -> plane 3 of line (GY+2) of text row ROW
    a.lda('abs', 'GY'); a.clc(); a.adc('imm', 3); a.sta('abs', 'TMP')                    # y in the 16-px row
    a.lda('abs', 'ROW'); a.asl('acc'); a.sta('abs', 'TMP+1')
    a.lda('abs', 'TMP'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.clc(); a.adc('abs', 'TMP+1'); a.tax()   # tile row
    a.lda('abx', 'ROWLO'); a.sta('abs', 'VA'); a.lda('abx', 'ROWHI'); a.sta('abs', 'VA+1')
    a.lda('abs', 'TMP'); a.and_('imm', 7); a.clc(); a.adc('imm', 8); a.adc('abs', 'VA'); a.sta('abs', 'VA')
    a.lda('abs', 'VA+1'); a.adc('imm', 0); a.sta('abs', 'VA+1')
    a.clx()
    a.label('PW')
    a.php(); a.sei()
    vdc_reg(a, 0); a.lda('abs', 'VA'); a.sta('abs', 0x0002); a.lda('abs', 'VA+1'); a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.st1('imm', 0); a.lda('abx', 'LINEBUF'); a.sta('abs', 0x0003)
    a.plp()
    a.clc(); a.lda('abs', 'VA'); a.adc('imm', 16); a.sta('abs', 'VA'); a.bcc('rel', 'PW1'); a.inc('abs', 'VA+1')
    a.label('PW1'); a.inx(); a.cpx('imm', BOXW); a.bne('rel', 'PW')
    a.inc('abs', 'GY'); a.lda('abs', 'GY'); a.cmp('imm', GROWS); a.beq('rel', 'NXL'); a.jmp('abs', 'GROW')
    a.label('NXL')                                             # next line
    a.lda('abs', 'NL'); a.beq('rel', 'BATON')
    a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('imm', 4); a.beq('rel', 'BATON')
    a.sec(); a.lda('abs', 'TP'); a.adc('abs', 'LEN'); a.sta('abs', 'TP'); a.bcc('rel', 'NX2'); a.inc('abs', 'TP+1')
    a.label('NX2'); a.jmp('abs', 'LINE')
    a.label('BATON')                                           # save BAT rows, point them at the box tiles
    a.lda('abs', 'SVB'); a.tam('imm', 0x20)                    # (UNMAP at the end of FRAME restores MPR5)
    a.lda('abs', 'SAV'); a.sta('abs', 'SP'); a.lda('abs', 'SAV+1'); a.sta('abs', 'SP+1')
    a.stz('abs', 'ROW')
    a.label('BR')
    setp('BS1', 'SP', 'SP+1'); setp('BS2', 'SP', 'SP+1')
    a.ldx('abs', 'ROW')
    a.php(); a.sei()
    vdc_reg(a, 1); a.lda('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.cly()
    a.label('BR1'); a.lda('abs', 0x0002); a.label('BS1'); a.sta('aby', 0); a.iny(); a.lda('abs', 0x0003)
    a.jsr('abs', 'BSST'); a.iny(); a.cpy('imm', BOXW * 2); a.bne('rel', 'BR1')
    vdc_reg(a, 0); a.lda('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.sta('abs', 0x0003)
    vdc_reg(a, 2)
    a.lda('abx', 'ROWLO'); a.sta('abs', 'VA'); a.lda('abx', 'ROWHI'); a.sta('abs', 'VA+1')    # tile number = VA/16
    for _ in range(4): a.lsr('abs', 'VA+1'); a.ror('abs', 'VA')
    a.ldy('imm', BOXW)
    a.label('BR2'); a.lda('abs', 'VA'); a.sta('abs', 0x0002); a.lda('abs', 'VA+1'); a.ora('imm', 0xF0); a.sta('abs', 0x0003)
    a.inc('abs', 'VA'); a.bne('rel', 'BR3'); a.inc('abs', 'VA+1')
    a.label('BR3'); a.dey(); a.bne('rel', 'BR2')
    a.plp()
    a.clc(); a.lda('abs', 'SP'); a.adc('imm', BOXW * 2); a.sta('abs', 'SP'); a.bcc('rel', 'BR4'); a.inc('abs', 'SP+1')
    a.label('BR4'); a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('imm', BOXH); a.beq('rel', 'BR5'); a.jmp('abs', 'BR')
    a.label('BR5')
    a.lda('imm', 1); a.sta('abs', 'SHOW'); a.rts()
    a.label('BSST'); a.label('BS2'); a.sta('aby', 0); a.rts()                    # BS2 operand = BS1 operand (set below)
    # ---------------------------------------------------------------- HIDE: saved BAT words back
    a.label('HIDE')
    a.tma('imm', 0x20); a.pha(); a.lda('abs', 'SVB'); a.tam('imm', 0x20)
    a.lda('abs', 'SAV'); a.sta('abs', 'SP'); a.lda('abs', 'SAV+1'); a.sta('abs', 'SP+1')
    a.ldx('imm', 0)
    a.label('HR')
    setp('HS1', 'SP', 'SP+1'); setp('HS2', 'SP', 'SP+1')
    a.php(); a.sei()
    vdc_reg(a, 0); a.lda('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.cly()
    a.label('HR1'); a.label('HS1'); a.lda('aby', 0); a.sta('abs', 0x0002); a.iny(); a.jsr('abs', 'HS2r')
    a.sta('abs', 0x0003); a.iny(); a.cpy('imm', BOXW * 2); a.bne('rel', 'HR1')
    a.plp()
    a.clc(); a.lda('abs', 'SP'); a.adc('imm', BOXW * 2); a.sta('abs', 'SP'); a.bcc('rel', 'HR2'); a.inc('abs', 'SP+1')
    a.label('HR2'); a.inx(); a.cpx('imm', BOXH); a.beq('rel', 'HR3'); a.jmp('abs', 'HR')
    a.label('HR3')
    a.stz('abs', 'SHOW'); a.pla(); a.tam('imm', 0x20); a.rts()
    a.label('HS2r'); a.label('HS2'); a.lda('aby', 0); a.rts()                  # HS2 operand = HS1 operand
    # tables
    a.label('ROWLO'); a.db(bytes(((TILE0 + r * BOXW) * 16) & 0xFF for r in range(BOXH)))
    a.label('ROWHI'); a.db(bytes(((TILE0 + r * BOXW) * 16) >> 8 for r in range(BOXH)))
    a.label('BATLO'); a.db(bytes(((BATROW + r) * 64 + BATCOL) & 0xFF for r in range(BOXH)))
    a.label('BATHI'); a.db(bytes(((BATROW + r) * 64 + BATCOL) >> 8 for r in range(BOXH)))
    g = font6x12.render('lucon'); a.label('FONT'); a.db(b''.join(bytes((r << 2) & 0xFC for r in g[c][:GROWS]) for c in FCHARS))
    a.label('END')
    return a

def build():
    a = blob(); code = a.assemble(); assert BASE + len(code) <= 0xE000, hex(BASE + len(code))
    st, sl = stub(); return dict(blob=code, labels=a.labels, stub=(STUB, st), stub_labels=sl)

if __name__ == '__main__':
    r = build(); print('blob', len(r['blob']), 'bytes, ends', hex(BASE + len(r['blob'])), 'free', 0xE000 - BASE - len(r['blob']))
    code, lab = stub(); print('stub', code.hex(' '), {k: hex(v) for k, v in lab.items()})
