"""Vol. 1 movie subtitles + English font: one code blob for CD RAM bank $85 $1563-$1FFF (seen at $D563 via MPR6).
(Vol. 2's engine is tools/subs2.py; this one shares its glyph, text and box code.)

Movies (NOTES.md "Vol. 1 movie player at run time"): the player (sectors 80-83 = bank $7F at $6000) runs with its own
vsync interrupt; the System Card frame counter stops, the player's 16-bit counter $7C1A/$7C1B counts every frame.
MPR6 = $85 whenever the player runs, so its hooks call the blob directly (fixed entry points at $D563).
Hooks in the player bank:
  $61DF JSR $7075 -> JSR MSTART  movie start, before any disc read for it: movie number = ($FA/$FB after the DEC) ->
                                 table MSEC (1 byte per movie: cue sector - CUESEC0, $FF = none) -> CD_READ that one
                                 sector into bank $87 $1500-$1CFF (free: write-watched), finds the movie's block (FIND),
                                 then the original JSR $7075.
  $62EB JSR $71C2 -> JSR EARLY   end of the movie set-up (screen drawn, interrupts off, no disc read running, sound
                                 not started): shows a cue that starts at 0 = a line said during the first chunk read
                                 (build_v1 EARLY). Drawing at MSTART was overdrawn by the set-up (grey bar in the box).
  $71E1 JSR $E03C -> JSR PLAY    sound start: clock zero = $7C1A/$7C1B, find the movie's block in the loaded sector.
  $6053 LDA $7BFB -> JSR WAIT    main program's wait for the next chunk (it idles here between chunk loads): once per
                                 new frame ($7C19 changed) hide / show cues by CLK = counter - zero; returns LDA $7BFB
                                 so the following BEQ $6053 works as before.  No subtitle work can happen while the
                                 main program loads a chunk (the build keeps cue changes out of those windows).
  $6074 JSR $E042 -> JSR MEND    movie over (AD_STOP): hide a cue still up, stop.
  $7131, $717A JSR $E045 -> JSR POLL   the main program's loops that poll AD_STAT until the sound has played far
                                 enough (before / after each chunk's ADPCM write; in long movies the main program
                                 spends most of its time there): the same update as WAIT, then AD_STAT. Left without
                                 updates: the chunk CD_READ itself (~45 frames, $604A-$604D) and the movie start.
Resident: glyph stub at $4BAD (maps $85 at MPR6, JSR GLYPH) as tools/fonthook.py.
Cue sector (2048 bytes): blocks back to back: movie, n, size lo, size hi, n x (start, end, text offset) (16-bit,
frames from the sound start; text offset from the block start), texts (lines split by $0D, ending $00); size 0 ends.
Box: BAT rows 18-25 cols 2-29 -> $F000|tile, tiles $5F5-$6D4 (the game's own message tiles, unused during movies).
The BAT words are saved in VRAM tiles $5E0-$5ED (empty in every movie and scene state checked) instead of RAM.
VDC access: register number to $F7 before ST0, interrupts off around address + data writes (the player's interrupt
handler writes VDC registers and only restores $F7)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import font6x12

BASE = 0xD563
FCHARS = [c for c in font6x12.CHARS if c not in '[\\]^_`']
GROWS = 10
STUB, STUB_END = 0x4BAD, 0x4BC8   # Vol. 1 glyph routine tail
GLYPH_BUF = 0x2624
TILE0, BOXW, BOXH = 0x5F5, 28, 8
BATROW, BATCOL = 18, 2
SAVEV = 0x5E00                    # VRAM word address of the BAT copy (224 words)
CUEBANK, CUEOFF = 0x87, 0x1500    # loaded cue sector (2048 bytes) - seen at $B500 through MPR5
CUESEC0 = 8353                    # first of the empty sectors 8353-8383 (next to the movie header sector 8384)
NMOV = 151
FCOUNT, FTICK = 0x7C1A, 0x7C19    # player frame counter (16-bit) / tick byte
WAITFLAG = 0x7BFB
HOOKS = {0x61DF: (0x20, 0x7075, 'MSTART'), 0x71E1: (0x20, 0xE03C, 'PLAY'), 0x6053: (0xAD, 0x7BFB, 'WAIT'),
         0x6074: (0x20, 0xE042, 'MEND'), 0x62EB: (0x20, 0x71C2, 'EARLY'),
         0x7131: (0x20, 0xE045, 'POLL'), 0x717A: (0x20, 0xE045, 'POLL')}   # player address: (original opcode, operand, our entry)
FILL_PLANES, TEXT_PLANE = (0,), 1  # box colour 1, text colour 3 (white, $1FF) of palette 15 - the game's own message colours

def vdc_reg(a, r):
    a.lda('imm', r); a.sta('zp', 0xF7); a.st0('imm', r)

def stub():
    a = Asm(STUB)
    a.tma('imm', 0x40); a.pha(); a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.jsr('abs', BASE); a.pla(); a.tam('imm', 0x40); a.rts()
    code = a.assemble(); room = STUB_END - STUB; assert len(code) <= room
    return code + b'\xEA' * (room - len(code))

def blob(msec):
    a = Asm(BASE)
    for e in ('GLYPH', 'MSTART', 'PLAY', 'WAIT', 'MEND', 'POLL'): a.jmp('abs', e)  # $D563, $D566, ...
    a.label('T'); a.db(b'\0' * 6)
    for v, n in (('ACT', 1), ('FOUND', 1), ('MOV', 1), ('LOADED', 1), ('ZERO', 2), ('LASTT', 1), ('CLK', 2), ('NLEFT', 1),
                 ('CUE', 2), ('SHOW', 1), ('BLK', 2), ('ZPS', 8), ('TRY', 1), ('LINEBUF', 29), ('TP', 2), ('XOFF', 1),
                 ('ROW', 1), ('GY', 1), ('TMP', 2), ('LEN', 1), ('VA', 2), ('NL', 1), ('M5', 1), ('SVA', 2),
                 ('PX', 1), ('CI', 1), ('GH', 1), ('GL', 1)):
        a.label(v); a.db(b'\0' * n)
    def rd(label, reg='Y'):
        a.label(label); (a.lda('aby', 0) if reg == 'Y' else a.lda('abx', 0))
    def setp(label, lo, hi):
        a.lda('abs', lo); a.sta('abs', label + '+1'); a.lda('abs', hi); a.sta('abs', label + '+2')
    # ---------------------------------------------------------------- GLYPH (font hook, as subs2)
    a.label('GLYPH')
    a.lda('imm', GLYPH_BUF & 0xFF); a.sta('zp', 0xFA); a.lda('imm', GLYPH_BUF >> 8); a.sta('zp', 0xFB)
    a.lda('imm', 1); a.sta('zp', 0xFF)
    a.lda('zp', 0xF9); a.bpl('rel', 'GLET')
    a.jsr('abs', 0xE060); a.jmp('abs', 'GCLR')
    a.label('GLET'); a.jsr('abs', 'GDRAW'); a.jmp('abs', 'GCLR')
    a.label('GDRAW')                                                 # two ASCII letters $F9/$F8 -> [$FA], 24 bytes (blank row, 10 rows, blank row); also used by tools/credits1.py
    a.jsr('abs', 'CALC'); a.sta('abs', 'L1+1'); a.stx('abs', 'L1+2')
    a.lda('zp', 0xF8); a.jsr('abs', 'CALC'); a.sta('abs', 'L2+1'); a.stx('abs', 'L2+2')
    a.cly(); a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA); a.iny()
    a.clx()
    a.label('GLOOP')
    a.label('L2'); a.lda('abx', 0); a.sta('abs', 'T+4')
    for _ in range(6): a.lsr('acc')
    a.label('L1'); a.ora('abx', 0)
    a.sta('izy', 0xFA); a.iny()
    a.lda('abs', 'T+4'); a.asl('acc'); a.asl('acc'); a.sta('izy', 0xFA); a.iny()
    a.inx(); a.cpx('imm', GROWS); a.bne('rel', 'GLOOP')
    a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA)
    a.rts()
    a.label('GCLR'); a.ldx('imm', 3)
    a.label('GC'); a.stz('abx', GLYPH_BUF - 4); a.stz('abx', GLYPH_BUF + 24); a.dex(); a.bpl('rel', 'GC')
    a.rts()
    a.label('CALC')
    a.sec(); a.sbc('imm', 0x20); a.cmp('imm', 0x41); a.bcc('rel', 'C0'); a.sbc('imm', 6)
    a.label('C0'); a.cmp('imm', len(FCHARS)); a.bcc('rel', 'C1'); a.cla()
    a.label('C1')
    a.sta('abs', 'T'); a.stz('abs', 'T+1')
    a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.sta('abs', 'T+2'); a.lda('abs', 'T+1'); a.sta('abs', 'T+3')
    a.asl('abs', 'T'); a.rol('abs', 'T+1'); a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('abs', 'T+2'); a.sta('abs', 'T')
    a.lda('abs', 'T+1'); a.adc('abs', 'T+3'); a.sta('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('imm', '<FONT'); a.pha()
    a.lda('abs', 'T+1'); a.adc('imm', '>FONT'); a.tax(); a.pla(); a.rts()
    # ---------------------------------------------------------------- MSTART
    a.label('MSE'); a.jmp('abs', 0x7075)                       # (MSTART's early exits)
    a.label('MSTART')                                          # $FA/$FB = movie number (after the player's DEC)
    a.lda('abs', 'SHOW'); a.beq('rel', 'MS0'); a.jsr('abs', 'HIDE')
    a.label('MS0'); a.stz('abs', 'ACT'); a.stz('abs', 'LOADED'); a.stz('abs', 'FOUND')
    a.lda('imm', 0xFF); a.sta('abs', 'MOV')
    a.lda('zp', 0xFB); a.bne('rel', 'MSE'); a.ldx('zp', 0xFA); a.cpx('imm', NMOV); a.bcs('rel', 'MSE')
    a.stx('abs', 'MOV')
    a.lda('abx', 'MSEC'); a.cmp('imm', 0xFF); a.beq('rel', 'MSE')
    a.pha(); a.ldx('imm', 7)
    a.label('MS1'); a.lda('zpx', 0xF8); a.sta('abx', 'ZPS'); a.dex(); a.bpl('rel', 'MS1')
    a.pla(); a.clc(); a.adc('imm', CUESEC0 & 0xFF); a.sta('abs', 'TMP'); a.lda('imm', CUESEC0 >> 8); a.adc('imm', 0)
    a.sta('abs', 'TMP+1')
    a.tma('imm', 0x20); a.sta('abs', 'M5'); a.lda('imm', CUEBANK); a.tam('imm', 0x20)
    a.lda('imm', 3); a.sta('abs', 'TRY')
    a.label('MS2')
    a.stz('zp', 0xFC); a.lda('abs', 'TMP+1'); a.sta('zp', 0xFD); a.lda('abs', 'TMP'); a.sta('zp', 0xFE)
    a.stz('zp', 0xFF)                                          # mode 0: bytes to the CPU address in $FA/$FB
    a.stz('zp', 0xFA); a.lda('imm', 0xA0 | (CUEOFF >> 8)); a.sta('zp', 0xFB)
    a.stz('zp', 0xF8); a.lda('imm', 0x08); a.sta('zp', 0xF9)  # 2048 bytes
    a.jsr('abs', 0xE009)
    a.cmp('imm', 0); a.beq('rel', 'MS3'); a.dec('abs', 'TRY'); a.bne('rel', 'MS2'); a.bra('rel', 'MS4')
    a.label('MS3'); a.inc('abs', 'LOADED')
    a.label('MS4')
    a.lda('abs', 'M5'); a.tam('imm', 0x20)
    a.ldx('imm', 7)
    a.label('MS5'); a.lda('abx', 'ZPS'); a.sta('zpx', 0xF8); a.dex(); a.bpl('rel', 'MS5')
    a.lda('abs', 'LOADED'); a.beq('rel', 'MS9')
    a.jsr('abs', 'FIND')                                       # this movie's block -> CUE / NLEFT (FOUND)
    a.label('MS9'); a.jmp('abs', 0x7075)
    # ---------------------------------------------------------------- EARLY (player $62EB, end of the movie set-up:
    a.label('EARLY')                                           # screen drawn, no disc read running, interrupts off,
    a.lda('abs', 'FOUND'); a.beq('rel', 'EA9')                 # sound not started): a cue starting at 0 (a line said
    a.lda('zp', 0xF7); a.pha()                                 # during the first chunk read, build_v1 EARLY) is shown
    a.stz('abs', 'CLK'); a.stz('abs', 'CLK+1'); a.jsr('abs', 'UPC')   # now; the clock starts at PLAY right after
    a.pla(); a.sta('zp', 0xF7); a.sta('abs', 0x0000)           # (VDC register select as the player left it)
    a.label('EA9'); a.jmp('abs', 0x71C2)
    # ---------------------------------------------------------------- PLAY
    a.label('PLAY')
    a.jsr('abs', 0xE03C); a.pha()
    a.lda('abs', 'FOUND'); a.beq('rel', 'PL9')
    a.lda('abs', FCOUNT); a.sta('abs', 'ZERO'); a.lda('abs', FCOUNT + 1); a.sta('abs', 'ZERO+1')
    a.lda('abs', FTICK); a.sta('abs', 'LASTT')
    a.lda('imm', 1); a.sta('abs', 'ACT')
    a.label('PL9'); a.pla(); a.rts()
    # ---------------------------------------------------------------- FIND
    a.label('FIND')
    a.stz('abs', 'FOUND'); a.stz('abs', 'NLEFT')
    a.jsr('abs', 'MAPB')
    a.lda('imm', 0xA0 | (CUEOFF >> 8)); a.sta('abs', 'BLK+1'); a.stz('abs', 'BLK')
    a.label('PL1')                                             # walk the blocks: movie, n, size
    setp('PR1', 'BLK', 'BLK+1'); setp('PR2', 'BLK', 'BLK+1')
    a.ldy('imm', 2); rd('PR1'); a.sta('abs', 'TMP'); a.iny(); rd('PR2'); a.sta('abs', 'TMP+1')
    a.ora('abs', 'TMP'); a.beq('rel', 'PL8')                   # size 0: not found
    a.ldy('imm', 0); setp('PR3', 'BLK', 'BLK+1'); rd('PR3'); a.cmp('abs', 'MOV'); a.beq('rel', 'PL2')
    a.clc(); a.lda('abs', 'BLK'); a.adc('abs', 'TMP'); a.sta('abs', 'BLK')
    a.lda('abs', 'BLK+1'); a.adc('abs', 'TMP+1'); a.sta('abs', 'BLK+1'); a.bra('rel', 'PL1')
    a.label('PL2')
    a.iny(); setp('PR4', 'BLK', 'BLK+1'); rd('PR4'); a.sta('abs', 'NLEFT')
    a.clc(); a.lda('abs', 'BLK'); a.adc('imm', 4); a.sta('abs', 'CUE'); a.lda('abs', 'BLK+1'); a.adc('imm', 0); a.sta('abs', 'CUE+1')
    a.lda('imm', 1); a.sta('abs', 'FOUND')
    a.label('PL8'); a.jmp('abs', 'UNMAP')
    # ---------------------------------------------------------------- MEND
    a.label('MEND')
    a.lda('abs', 'SHOW'); a.beq('rel', 'ME1'); a.jsr('abs', 'HIDE')
    a.label('ME1'); a.stz('abs', 'ACT'); a.stz('abs', 'LOADED'); a.stz('abs', 'FOUND'); a.jmp('abs', 0xE042)
    # ---------------------------------------------------------------- WAIT (main program idle loop)
    a.label('WAIT'); a.jsr('abs', 'UPD'); a.lda('abs', WAITFLAG); a.rts()
    a.label('POLL'); a.jsr('abs', 'UPD'); a.jmp('abs', 0xE045)         # player's ADPCM-status polls: AD_STAT after
    a.label('UPD')
    a.lda('abs', 'ACT'); a.beq('rel', 'WX')
    a.lda('abs', FTICK); a.cmp('abs', 'LASTT'); a.beq('rel', 'WX'); a.sta('abs', 'LASTT')
    a.label('TICK')                                                    # (test tools: once per frame the engine runs)
    a.sec(); a.lda('abs', FCOUNT); a.sbc('abs', 'ZERO'); a.sta('abs', 'CLK')
    a.lda('abs', FCOUNT + 1); a.sbc('abs', 'ZERO+1'); a.sta('abs', 'CLK+1')
    a.label('UPC')                                                     # (MSTART: CLK = 0)
    a.jsr('abs', 'MAPB')
    setp('CR1', 'CUE', 'CUE+1'); setp('CR2', 'CUE', 'CUE+1')
    a.lda('abs', 'SHOW'); a.beq('rel', 'FS')
    a.ldy('imm', 2); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')
    a.jsr('abs', 'HIDE'); a.jsr('abs', 'NEXT'); a.bra('rel', 'FX')
    a.label('FS')
    a.lda('abs', 'NLEFT'); a.beq('rel', 'FX')
    a.ldy('imm', 0); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')
    a.jsr('abs', 'SHOWC')
    a.label('FX'); a.jsr('abs', 'UNMAP')
    a.label('WX'); a.rts()
    a.label('MAPB'); a.tma('imm', 0x20); a.sta('abs', 'M5'); a.lda('imm', CUEBANK); a.tam('imm', 0x20); a.rts()
    a.label('UNMAP'); a.lda('abs', 'M5'); a.tam('imm', 0x20); a.rts()
    a.label('NEXT'); a.clc(); a.lda('abs', 'CUE'); a.adc('imm', 6); a.sta('abs', 'CUE'); a.bcc('rel', 'NX1'); a.inc('abs', 'CUE+1')
    a.label('NX1'); a.dec('abs', 'NLEFT'); a.rts()
    a.label('CUEGE')
    a.iny(); rd('CR1'); a.cmp('abs', 'CLK+1'); a.beq('rel', 'CG1'); a.bcs('rel', 'CGN'); a.sec(); a.rts()
    a.label('CG1'); a.dey(); rd('CR2'); a.sta('abs', 'TMP'); a.lda('abs', 'CLK'); a.cmp('abs', 'TMP'); a.rts()
    a.label('CGN'); a.clc(); a.rts()
    # ---------------------------------------------------------------- SHOWC (as subs2, BAT copy to VRAM)
    a.label('SHOWC')                                           # clear the box tiles one tile at a time
    a.lda('imm', (TILE0 * 16) & 0xFF); a.sta('abs', 'VA'); a.lda('imm', (TILE0 * 16) >> 8); a.sta('abs', 'VA+1')
    a.ldy('imm', BOXW * BOXH)
    a.label('CT')
    a.php(); a.sei()
    vdc_reg(a, 0); a.lda('abs', 'VA'); a.sta('abs', 0x0002); a.lda('abs', 'VA+1'); a.sta('abs', 0x0003)
    vdc_reg(a, 2)
    a.ldx('imm', 8)
    a.label('CT1'); a.st1('imm', 0xFF if 0 in FILL_PLANES else 0); a.st2('imm', 0xFF if 1 in FILL_PLANES else 0); a.dex(); a.bne('rel', 'CT1')
    a.ldx('imm', 8)
    a.label('CT2'); a.st1('imm', 0xFF if 2 in FILL_PLANES else 0); a.st2('imm', 0xFF if 3 in FILL_PLANES else 0); a.dex(); a.bne('rel', 'CT2')
    a.plp()
    a.clc(); a.lda('abs', 'VA'); a.adc('imm', 16); a.sta('abs', 'VA'); a.bcc('rel', 'CT3'); a.inc('abs', 'VA+1')
    a.label('CT3'); a.dey(); a.bne('rel', 'CT')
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
    a.label('PUT')
    a.lda('abs', 'GY'); a.clc(); a.adc('imm', 3); a.sta('abs', 'TMP')
    a.lda('abs', 'ROW'); a.asl('acc'); a.sta('abs', 'TMP+1')
    a.lda('abs', 'TMP'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.clc(); a.adc('abs', 'TMP+1'); a.tax()
    a.lda('abx', 'ROWLO'); a.sta('abs', 'VA'); a.lda('abx', 'ROWHI'); a.sta('abs', 'VA+1')
    a.lda('abs', 'TMP'); a.and_('imm', 7); a.clc(); a.adc('imm', 8 if TEXT_PLANE >= 2 else 0); a.adc('abs', 'VA'); a.sta('abs', 'VA')
    a.lda('abs', 'VA+1'); a.adc('imm', 0); a.sta('abs', 'VA+1')
    a.clx()
    a.label('PW')
    a.php(); a.sei()
    vdc_reg(a, 0); a.lda('abs', 'VA'); a.sta('abs', 0x0002); a.lda('abs', 'VA+1'); a.sta('abs', 0x0003)
    vdc_reg(a, 2)
    if TEXT_PLANE & 1: a.st1('imm', 0xFF if (TEXT_PLANE - 1) in FILL_PLANES else 0); a.lda('abx', 'LINEBUF'); a.sta('abs', 0x0003)
    else: a.lda('abx', 'LINEBUF'); a.sta('abs', 0x0002); a.st2('imm', 0xFF if (TEXT_PLANE + 1) in FILL_PLANES else 0)
    a.plp()
    a.clc(); a.lda('abs', 'VA'); a.adc('imm', 16); a.sta('abs', 'VA'); a.bcc('rel', 'PW1'); a.inc('abs', 'VA+1')
    a.label('PW1'); a.inx(); a.cpx('imm', BOXW); a.bne('rel', 'PW')
    a.inc('abs', 'GY'); a.lda('abs', 'GY'); a.cmp('imm', GROWS); a.beq('rel', 'NXL'); a.jmp('abs', 'GROW')
    a.label('NXL')
    a.lda('abs', 'NL'); a.beq('rel', 'BATON')
    a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('imm', 4); a.beq('rel', 'BATON')
    a.sec(); a.lda('abs', 'TP'); a.adc('abs', 'LEN'); a.sta('abs', 'TP'); a.bcc('rel', 'NX2'); a.inc('abs', 'TP+1')
    a.label('NX2'); a.jmp('abs', 'LINE')
    a.label('BATON')                                           # per BAT row: copy its 28 words to VRAM SAVEV, then
    a.lda('imm', SAVEV & 0xFF); a.sta('abs', 'SVA'); a.lda('imm', SAVEV >> 8); a.sta('abs', 'SVA+1')
    a.stz('abs', 'ROW')                                        # point them at the box tiles
    a.label('BR')
    a.ldx('abs', 'ROW')
    a.ldy('imm', 0)
    a.label('BR1')                                             # one word at a time: read BAT, write save area
    a.php(); a.sei()
    vdc_reg(a, 1); a.tya(); a.clc(); a.adc('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.adc('imm', 0)
    a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.lda('abs', 0x0002); a.sta('abs', 'TMP'); a.lda('abs', 0x0003); a.sta('abs', 'TMP+1')
    vdc_reg(a, 0); a.lda('abs', 'SVA'); a.sta('abs', 0x0002); a.lda('abs', 'SVA+1'); a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.lda('abs', 'TMP'); a.sta('abs', 0x0002); a.lda('abs', 'TMP+1'); a.sta('abs', 0x0003)
    a.plp()
    a.inc('abs', 'SVA'); a.bne('rel', 'BR2'); a.inc('abs', 'SVA+1')
    a.label('BR2'); a.iny(); a.cpy('imm', BOXW); a.bne('rel', 'BR1')
    a.php(); a.sei()
    vdc_reg(a, 0); a.lda('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.sta('abs', 0x0003)
    vdc_reg(a, 2)
    a.lda('abx', 'ROWLO'); a.sta('abs', 'VA'); a.lda('abx', 'ROWHI'); a.sta('abs', 'VA+1')
    for _ in range(4): a.lsr('abs', 'VA+1'); a.ror('abs', 'VA')
    a.ldy('imm', BOXW)
    a.label('BR3'); a.lda('abs', 'VA'); a.sta('abs', 0x0002); a.lda('abs', 'VA+1'); a.ora('imm', 0xF0); a.sta('abs', 0x0003)
    a.inc('abs', 'VA'); a.bne('rel', 'BR4'); a.inc('abs', 'VA+1')
    a.label('BR4'); a.dey(); a.bne('rel', 'BR3')
    a.plp()
    a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('imm', BOXH); a.beq('rel', 'BR5'); a.jmp('abs', 'BR')
    a.label('BR5')
    a.lda('imm', 1); a.sta('abs', 'SHOW'); a.rts()
    # ---------------------------------------------------------------- HIDE: saved BAT words back from VRAM
    a.label('HIDE')
    a.lda('imm', SAVEV & 0xFF); a.sta('abs', 'SVA'); a.lda('imm', SAVEV >> 8); a.sta('abs', 'SVA+1')
    a.ldx('imm', 0)
    a.label('HR')
    a.ldy('imm', 0)
    a.label('HR1')
    a.php(); a.sei()
    vdc_reg(a, 1); a.lda('abs', 'SVA'); a.sta('abs', 0x0002); a.lda('abs', 'SVA+1'); a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.lda('abs', 0x0002); a.sta('abs', 'TMP'); a.lda('abs', 0x0003); a.sta('abs', 'TMP+1')
    vdc_reg(a, 0); a.tya(); a.clc(); a.adc('abx', 'BATLO'); a.sta('abs', 0x0002); a.lda('abx', 'BATHI'); a.adc('imm', 0)
    a.sta('abs', 0x0003)
    vdc_reg(a, 2); a.lda('abs', 'TMP'); a.sta('abs', 0x0002); a.lda('abs', 'TMP+1'); a.sta('abs', 0x0003)
    a.plp()
    a.inc('abs', 'SVA'); a.bne('rel', 'HR2'); a.inc('abs', 'SVA+1')
    a.label('HR2'); a.iny(); a.cpy('imm', BOXW); a.bne('rel', 'HR1')
    a.inx(); a.cpx('imm', BOXH); a.bne('rel', 'HR')
    a.stz('abs', 'SHOW'); a.rts()
    # tables
    a.label('ROWLO'); a.db(bytes(((TILE0 + r * BOXW) * 16) & 0xFF for r in range(BOXH)))
    a.label('ROWHI'); a.db(bytes(((TILE0 + r * BOXW) * 16) >> 8 for r in range(BOXH)))
    a.label('BATLO'); a.db(bytes(((BATROW + r) * 64 + BATCOL) & 0xFF for r in range(BOXH)))
    a.label('BATHI'); a.db(bytes(((BATROW + r) * 64 + BATCOL) >> 8 for r in range(BOXH)))
    a.label('MSEC'); a.db(bytes(msec))
    g = font6x12.render('lucon'); a.label('FONT'); a.db(b''.join(bytes((r << 2) & 0xFC for r in g[c][:GROWS]) for c in FCHARS))
    a.label('END')
    return a

def build(msec=None):
    msec = msec or [0xFF] * NMOV
    assert len(msec) == NMOV
    a = blob(msec); code = a.assemble(); assert BASE + len(code) <= 0xE000, hex(BASE + len(code))
    return dict(blob=code, labels=a.labels, stub=(STUB, stub()))

def patches(labels):
    """[(player cpu address, original 3 bytes, new 3 bytes)] for the player bank (sectors 80-83 at $6000)."""
    out = []
    for addr, (op, operand, entry) in HOOKS.items():
        orig = bytes([op]) + operand.to_bytes(2, 'little')
        out.append((addr, orig, bytes([0x20]) + labels[entry].to_bytes(2, 'little')))
    return out

if __name__ == '__main__':
    r = build(); print('blob', len(r['blob']), 'bytes, ends', hex(BASE + len(r['blob'])), 'free', 0xE000 - BASE - len(r['blob']))
    print({k: hex(v) for k, v in r['labels'].items() if k in ('GLYPH', 'MSTART', 'PLAY', 'WAIT', 'MEND', 'FONT', 'MSEC')})
