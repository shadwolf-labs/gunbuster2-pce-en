"""Vol. 2 voice CLIP subtitles (extras: profiles, Mecha, Janken, menu greetings; NOTES.md "Vol. 2 voice CLIPS").

Clips are played by the resident: loader $51BC (id = file - 110 in $73/$74), then a tail jump to AD_PLAY ($52FD,
short clips) or AD_CPLAY ($531D, long clips: header flag $2E1D bit 7). Both jumps are pointed at the subs2 stub V;
subs2 VOICE sends every caller except the story's ($9FAD) to GLUE.CLIPV. The extras' frame wait $7E2E (JSR $E07B) is
pointed at the stub F; subs2 FRAME sends that caller to GLUE.CLIPF.

GLUE (bank $85 $11D0 = $D1D0, copied at boot with the cast code; tiny; maps bank $7F at MPR5 while it works):
  CLIPV: clip id without cues (16-byte bit table BITS) -> JMP AD_PLAY / AD_CPLAY exactly as the game did, ON = 0.
         Else ON = 1, map bank $7F; save zp $F8-$FF; master at $A000 ('GBC1')? else CD_READ it (MSEC, $800 bytes);
         JSR CSTART; restore zp; JSR AD_CPLAY or AD_PLAY (as the game would have); JSR CPLAYED; RTS with the game's A.
  CLIPF: the frame wait of its caller: resident $7E2E -> JSR $E07B; the extras programs' own waits (PROGWAITS, files
         3/4/6/7/8) -> set their counter to 1 and wait for their vsync handler to clear it; the profile's AD_STAT
         poll (PROGPOLL) -> wait one frame, then return AD_STAT's answer; then ON and master present -> JSR CFRAME. Y is kept (the stub returns X = A; every caller reloads A and X).
  Group sectors are loaded to bank $7F $0800 ($A800).
MASTER (one disc sector, loaded to Super RAM bank $7F $0000, seen at $A000 while the glue maps it at MPR5):
  entry table, code, IDTAB (id -> cue group sector index, $FF = no cues). CSTART hides a cue still up, finds the
  id's group (CD_READ to $A800 unless that group is already there) and its block. CPLAYED: clock 0 (System Card
  vsync counter $2241), ACT; draws nothing (the screen is often still loading / fading in when its clip starts).
  CFRAME: hide + stop when AD_STAT is idle (TAIL blocks - profile answers: a box already up stays to its cue's end);
  button I/II/SELECT/RUN just pressed ($222D): box off at once and none shown for HOLDF frames, the clip goes on
  (until 2026-12-21 a press ended the clip's subtitles, but the Mecha pages ignore buttons while they talk, so the
  rest of the talk went unsubtitled - user report; a press that leaves the screen stops the voice or loads, which
  ends the clip / resets RUN as before); CLK += frames; RUN = frames the extras' loop has run without a gap (a gap =
  CD load or busy screen set-up -> 0; counted on every hooked frame, clip or not; CPLAYED sets it to 0 unless the
  block is FAST); hide at a cue's end at once; show at a start only when RUN >= READY (a cue whose end has passed
  is skipped, never flashed).
GROUP sectors (loaded to $A800): 'GBG' + index, then blocks: id (2), n, 0, BAT address of the box's top-left (2),
  BAT width shift (5/6/7 = 32/64/128 words), w, h (tiles), first tile (2), save area (VRAM word address, 2),
  palette<<4, plane modes (2 bits per plane 0-3: 0 = 0, 1 = text, 2 = not text, 3 = all), FAST (1: the clip only
  plays on a screen that is already up, so a RUN count from before its load is kept), 2 zero bytes, block size (2),
  n x (start, end, text offset) (16-bit, frames from the clip start), texts (lines split by $0D, ending $00).
Box: w x h tiles from the first tile; text lines centred, one line per 2 tile rows; colours = the plane modes
  (fill colour / text colour picked from the screen's own palette). Show: draw tiles, copy the box's BAT words to
  the VRAM save area, point them at the box tiles. Hide: if the box's first BAT word is still ours (the game has not
  redrawn the screen), copy the saved words back.
VDC access as subs2: register number to $F7 before ST0, interrupts off around address + data."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm

MBANK = 0x7F                           # Super RAM bank $7F, mapped at MPR5 ($A000) only while clip code runs
MBASE, GBASE = 0xA000, 0xB000          # master (2 sectors) / group sectors (bank $7F $0000 / $1000). NOT bank $85 $0000-$1FFF:
                                       # the extras' memory manager keeps its table there (resident $474B/$47D9)
GLUE = 0xD1D0                          # bank $85 $11D0 (after the cast code, $D000-$D1CB)
MAGIC, GMAGIC = b'GBC2', b'GBG'
VCOUNT = 0x2241
JOYTRG = 0x222D                        # System Card: buttons newly pressed this frame (pad 1)
JOYHELD = 0x2228                       # System Card: buttons held (pad 1)
# extras programs' own one-frame waits (LDA #1 / STA var / wait until their vsync handler counts var to 0): the
# routine's first 5 bytes become JSR F / RTS; (return address pushed by that JSR, var); disc copies in PROGWAIT_AT
PROGWAITS = ((0x8871, 0x8895), (0x823A, 0x8259))
# the profile screen (file 4) waits for a voice line by polling AD_STAT ($93F2 JSR $E045) with no frame wait:
# that JSR becomes JSR F (return address, disc offset)
PROGPOLL = (0x93F4, 226 * 2048 + 0x3F2)
PROGWAIT_AT = ((225 * 2048 + 0x6F, 0x8895), (192 * 2048 + 0x238, 0x8259), (288 * 2048 + 0x238, 0x8259),
               (320 * 2048 + 0x238, 0x8259), (352 * 2048 + 0x238, 0x8259))
AD_PLAY, AD_CPLAY, AD_STAT, CD_READ = 0xE03C, 0xE03F, 0xE045, 0xE009
# Battle of Janken (program file 5, sector 256, loaded at $8000): its 15 frame waits JSR $E07B -> JSR GLUE+6 (JWAIT;
# none of the callers needs A/X afterwards - checked by disassembly 2026-12-19; Y is kept)
JANKEN_WAITS = (0x80D3, 0x81CF, 0x8218, 0x8239, 0x851B, 0x8583, 0x8703, 0x8756, 0x879E, 0x87A7, 0x87B2, 0x87E8,
                0x87FC, 0x8817, 0x882A)
JANKEN_FILE_SEC = 256
# file 4 (Characters program) CD-audio hooks, each a JSR F (return address = hook + 2):
CD_SUBQ_CALL = 0x8471                  # JSR $E01E in the Outtake play loop $8462
CD_WAITLOOP = 0x8874                   # 'LDA $8895 / BNE / RTS' = the loop of its N-frame wait ($8867 / $886A)
CD_SCRIPT_PLAY = 0x9414                # script command 'play CD track n' (the Radio Drama intro, track 5)
CD_LIST_PLAYS = (0x83C3, 0x8438)       # Outtake / Radio Drama list: 'JSR $9417' (CD play) -> JSR F, track in Y
CHARS_FONT_CALLS = [0x9090, 0x9120]   # file 4 (sector 224, at $8000): JSR $E060 -> JSR stub F -> CLIPF -> H12 / H16
JANKEN_LOOP2 = 0x8069                  # A5 85 05 86 D0 FA: the same with two counters, while clip 186 plays (not hooked until v1.3:
                                       # the lecture after beating Noriko had no subtitles)
JANKEN_LOOPS = [0x80B1, 0x819D, 0x8335, 0x8349, 0x8382, 0x83A2]   # A5 85 D0 FC (count-down waits; the rules line plays in one)
# package: CD RAM bank $85 $0100-$0FFF is untouched all through a Janken session (work/samp/jk3, 7 min of play).
# Letter tiles (capitals: 29 shapes): only background tiles, never the sprite area (tiles $500-$7EF - blank corners of
# sprite frames look empty but show up as specks; $7F0+ is the sprite table): the space = the program's own blank background
# tile $110, all 28 letters borrow tiles that appear only in the band's own BAT rows 26-27 (the GU / CYOKI /
# PA labels; their pictures are saved and put back). Until v1.2 the space + 4 letters used $4FB-$4FF, which the picture of
# the Coach's lecture (GAME CLEAR) fills: its 4 lines were skipped. Band = BAT rows 26-27 (screen lines 208-223).
JANKEN_CFG = dict(bank=0x85, addr=0xA100, end=0xB000, sec=79, pal=1, brow=26, nfree=1,
                  tiles=[0x110] + list(range(0x1ED, 0x209)))
JANKEN = JANKEN_CFG if os.environ.get('NOJK') != '1' else None
CLIP_ID = 0x73                         # $73/$74 = id the loader $51BC was given
HDRFLAG = 0x2E1D                       # clip header byte: bit 7 = long clip (AD_CPLAY)
NID = 252                              # ids = file - 110; files 110-295; 186 + BCD byte of CD-audio track (CDID0;
                                       # tracks 05-41 -> 191-251)
CDID0 = 186
GSPAN = 2                              # sectors read per cue group (a block may run into the next sector)
HDR = 20                               # block header bytes
TAIL = 50                              # profile answers: a box may stay this long after the voice ends
HOLDF = 90                             # after a button press: frames before a box may show again
READY = 40                             # frames the extras' frame loop must have run without a gap before a cue shows

def vdc_reg(a, r):
    a.lda('imm', r); a.sta('zp', 0xF7); a.st0('imm', r)

def cd_read(a, sec_lo_label, sec_hi_label, dest, fail_label, tries_label, count=0x800):
    """CD_READ count bytes of a sector (mode 0, to the CPU address dest): sector = $00:hi:lo from two labels; 3 tries."""
    a.lda('imm', 3); a.sta('abs', tries_label)
    a.label(tries_label + 'L')
    a.stz('zp', 0xFC); a.lda('abs', sec_hi_label); a.sta('zp', 0xFD); a.lda('abs', sec_lo_label); a.sta('zp', 0xFE)
    a.stz('zp', 0xFF); a.lda('imm', dest & 0xFF); a.sta('zp', 0xFA); a.lda('imm', dest >> 8); a.sta('zp', 0xFB)
    a.lda('imm', count & 0xFF); a.sta('zp', 0xF8); a.lda('imm', count >> 8); a.sta('zp', 0xF9)
    a.jsr('abs', CD_READ)
    a.cmp('imm', 0); a.beq('rel', tries_label + 'K')
    a.dec('abs', tries_label); a.bne('rel', tries_label + 'L'); a.jmp('abs', fail_label)
    a.label(tries_label + 'K')

def glue(msec, labels, idtab=None, jk=None):
    """Resident glue at GLUE (bank $85, copied at boot). msec = master sector number; idtab as master() (its
    'has cues' bits are kept here, so a clip without cues - every story clip - never maps bank $7F or reads the disc).
    jk: Battle of Janken package (tools/janken2.py) dict(bank, addr, sec, size, ids): those clips go to it (ON = 2)."""
    bits = bytearray((NID + 7) // 8)
    for i, g in enumerate(idtab or []):
        if g != 0xFF: bits[i >> 3] |= 0x80 >> (i & 7)
    jids = sorted(jk['ids']) if jk else []
    assert jids == list(range(jids[0], jids[-1] + 1)) if jids else True
    for i in jids: bits[i >> 3] |= 0x80 >> (i & 7)
    a = Asm(GLUE)
    a.jmp('abs', 'CLIPV'); a.jmp('abs', 'CLIPF')                # fixed entries GLUE / GLUE+3 (subs2 jumps here)
    a.label('JWAIT')                                           # GLUE+6: Battle of Janken's frame waits call this
    a.phy(); a.jsr('abs', 0xE07B); a.jsr('abs', 'CF'); a.ply(); a.rts()
    a.label('JPAD'); a.db(b'\0' * 3)                           # (spare: keeps JLOOP at GLUE+18)
    a.label('JLOOP')                                           # GLUE+18: replaces Janken's 'LDA <$85 / BNE *-2' loops
    a.phx(); a.label('JLP1'); a.lda('zp', 0x85); a.beq('rel', 'JLP2'); a.jsr('abs', 'JWAIT'); a.bra('rel', 'JLP1')
    a.label('JLP2'); a.plx(); a.lda('zp', 0x85); a.rts()        # A = 0, Z set, X kept - as after the original loop
    # Characters program (file 4) list/text printers call EX_GETFNT themselves ($9090: 12x12 into ($9D), $9120:
    # 16x16 into $8CFB for 16x16 sprites). Those JSRs go to the resident stub F (it maps bank $85 - the program
    # has Super RAM bank $7A at $C000 there), and CLIPF sends them here by return address. A pair of ASCII letters ($F9 < $80) is drawn from the
    # subtitle engine's 6x12 font (its CALC / FONT, 10 stored rows) - same look as the story text; else EX_GETFNT.
    a.label('H12'); a.lda('zp', 0xF9); a.bmi('rel', 'HK'); a.cly(); a.jsr('abs', 'HDRAW'); a.rts()
    a.label('H16'); a.lda('zp', 0xF9); a.bmi('rel', 'HK'); a.cly(); a.jsr('abs', 'HZ4')   # rows 0-1 blank: letters on
    a.jsr('abs', 'HDRAW')                                      # rows 2-13 of 16, rows 14-15 blank
    a.label('HZ4'); a.cla(); a.ldx('imm', 4)
    a.label('HZ'); a.sta('izy', 0xFA); a.iny(); a.dex(); a.bne('rel', 'HZ'); a.rts()
    a.label('HK'); a.jmp('abs', 0xE060)
    a.label('HDRAW')                                           # 12 rows (24 bytes) at ($FA),Y: blank, 10 font rows, blank
    a.lda('zp', 0xF9); a.cmp('imm', 0x7F); a.bne('rel', 'HG'); a.lda('imm', 0x47)   # $7F = G (see insert_text LISTS)
    a.label('HG'); a.jsr('abs', labels['CALC']); a.sta('abs', 'HL1+1'); a.stx('abs', 'HL1+2')
    a.lda('zp', 0xF8); a.jsr('abs', labels['CALC']); a.sta('abs', 'HL2+1'); a.stx('abs', 'HL2+2')
    a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA); a.iny()
    a.clx()
    a.label('HL2'); a.lda('abx', 0); a.sta('abs', 'HT')
    for _ in range(6): a.lsr('acc')
    a.label('HL1'); a.ora('abx', 0); a.sta('izy', 0xFA); a.iny()
    a.lda('abs', 'HT'); a.asl('acc'); a.asl('acc'); a.sta('izy', 0xFA); a.iny()
    a.inx(); a.cpx('imm', 10); a.bne('rel', 'HL2')
    a.cla(); a.sta('izy', 0xFA); a.iny(); a.sta('izy', 0xFA); a.iny(); a.rts()
    a.label('HT'); a.db(b'\0')
    # (directly: Janken keeps bank $85 at MPR6 all the time, but maps Super RAM over the resident code at $4000
    # while it loads pictures, so the resident stub F cannot be used there)
    # CD-audio tracks (Characters program). The cues are loaded (master CSTART may read the disc) BEFORE the game
    # starts the track: a disc read after CD_PLAY would stop the music. CDP = its CD play with the track (binary)
    # in Y (list hooks) / CDP0 = its script command (fetches the argument itself). SW = its N-frame wait loop: one
    # frame at a time with the usual frame work, plus (while a CD track has cues) the master's CD_SUBQ clock. CDQ =
    # the Outtake play loop's own CD_SUBQ poll: the same call, one frame, then the master reads the reply.
    a.label('CDP0'); a.jsr('abs', 0x97EA); a.tay()            # (script: next argument byte = track)
    a.label('CDP'); a.phy(); a.tya(); a.jsr('abs', 0xE0B4)     # track -> BCD (System Card), cues first,
    a.jsr('abs', 'CDGO'); a.pla(); a.jmp('abs', 0x4078)        # then the game's own play (resident -> CD_PLAY)
    a.label('SW'); a.phy()
    a.label('SW1'); a.lda('abs', 0x8895); a.beq('rel', 'SWX'); a.sta('abs', 'CQW')   # its vsync handler counts
    a.label('SW2'); a.lda('abs', 0x8895); a.cmp('abs', 'CQW'); a.beq('rel', 'SW2')   # $8895 down: one frame
    a.lda('abs', 'CQT'); a.beq('rel', 'SW3'); a.ldx('imm', 25); a.jsr('abs', 'CDM')
    a.label('SW3'); a.jsr('abs', 'CF'); a.bra('rel', 'SW1')
    a.label('SWX'); a.ply(); a.rts()                           # (A = 0, as the original loop leaves it)
    a.label('CDQ'); a.phy(); a.jsr('abs', 0xE01E); a.pha(); a.jsr('abs', 0xE07B)
    a.pla(); a.pha(); a.bne('rel', 'CQE'); a.ldx('imm', 28); a.jsr('abs', 'CDM'); a.jsr('abs', 'CF')
    a.label('CQE'); a.pla(); a.ply(); a.rts()
    a.label('CDGO')                                            # A = track (BCD byte): clip id = CDID0 + that byte
    a.sta('abs', 'CQT'); a.lda('zp', CLIP_ID); a.pha(); a.lda('zp', CLIP_ID + 1); a.pha()
    a.lda('abs', 'CQT'); a.clc(); a.adc('imm', CDID0); a.sta('zp', CLIP_ID); a.stz('zp', CLIP_ID + 1)
    a.inc('abs', 'CDF'); a.jsr('abs', 'CLIPV'); a.stz('abs', 'CDF')
    a.pla(); a.sta('zp', CLIP_ID + 1); a.pla(); a.sta('zp', CLIP_ID)
    a.lda('abs', 'ON'); a.beq('rel', 'CDX'); a.ldx('imm', 22)
    a.label('CDM')                                             # call master entry MBASE + X if the master is there
    a.tma('imm', 0x20); a.pha(); a.lda('imm', MBANK); a.tam('imm', 0x20)
    a.stx('abs', 'CDJ+1'); a.jsr('abs', 'CHK'); a.bcc('rel', 'CDM1')
    a.label('CDJ'); a.jsr('abs', MBASE)
    a.label('CDM1'); a.pla(); a.tam('imm', 0x20)
    a.label('CDX'); a.rts()
    a.label('CLIPV')
    a.stz('abs', 'ON')
    a.lda('zp', CLIP_ID + 1); a.bne('rel', 'G0'); a.lda('zp', CLIP_ID); a.cmp('imm', NID); a.bcs('rel', 'G0')
    a.pha(); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.tax(); a.pla(); a.and_('imm', 7); a.tay()
    a.lda('abx', 'BITS'); a.label('GB'); a.dey(); a.bmi('rel', 'GB1'); a.asl('acc'); a.bra('rel', 'GB')
    a.label('GB1'); a.asl('acc'); a.bcs('rel', 'GON')
    a.label('G0')                                              # no cues: exactly what the game did
    a.lda('abs', 'CDF'); a.bne('rel', 'CDX')                   # (CD track without cues: nothing)
    a.lda('abs', HDRFLAG); a.bmi('rel', 'G0b'); a.jmp('abs', AD_PLAY)
    a.label('G0b'); a.jmp('abs', AD_CPLAY)
    a.label('GON'); a.inc('abs', 'ON')
    a.tma('imm', 0x20); a.sta('abs', 'M5')
    a.ldx('imm', 7)
    a.label('G1'); a.lda('zpx', 0xF8); a.sta('abx', 'ZS'); a.dex(); a.bpl('rel', 'G1')
    if jk:                                                     # Battle of Janken: its own package
        a.lda('zp', CLIP_ID); a.cmp('imm', jids[0]); a.bcc('rel', 'GM'); a.cmp('imm', jids[-1] + 1); a.bcs('rel', 'GM')
        a.inc('abs', 'ON'); a.lda('imm', jk['bank']); a.tam('imm', 0x20)
        a.lda('zp', CLIP_ID); a.cmp('imm', jk['first']); a.beq('rel', 'GJR')   # title call: always a fresh copy
        a.jsr('abs', 'JCHK'); a.bcs('rel', 'GJ3')
        a.label('GJR')
        a.lda('imm', jk['sec'] & 0xFF); a.sta('abs', 'SL'); a.lda('imm', jk['sec'] >> 8); a.sta('abs', 'SH')
        cd_read(a, 'SL', 'SH', jk['addr'], 'G4', 'TJ', jk['size'])
        a.jsr('abs', 'JCHK'); a.bcc('rel', 'GJ4')
        a.label('GJ3'); a.lda('zp', CLIP_ID); a.jsr('abs', jk['addr'] + 4)
        a.label('GJ4'); a.jmp('abs', 'G4')
        a.label('GM')
    a.lda('imm', MBANK); a.tam('imm', 0x20)
    a.jsr('abs', 'CHK'); a.bcs('rel', 'G3')                    # master already there
    a.lda('imm', msec & 0xFF); a.sta('abs', 'SL'); a.lda('imm', msec >> 8); a.sta('abs', 'SH')
    cd_read(a, 'SL', 'SH', MBASE, 'G4', 'TR', GBASE - MBASE)
    a.jsr('abs', 'CHK'); a.bcc('rel', 'G4')
    a.label('G3'); a.jsr('abs', MBASE + 4)                     # CSTART
    a.label('G4')
    a.ldx('imm', 7)
    a.label('G5'); a.lda('abx', 'ZS'); a.sta('zpx', 0xF8); a.dex(); a.bpl('rel', 'G5')
    a.lda('abs', 'CDF'); a.beq('rel', 'G5a'); a.cla(); a.bra('rel', 'G7')   # CD track: the game already played it
    a.label('G5a'); a.lda('abs', HDRFLAG); a.bmi('rel', 'G6')
    a.jsr('abs', AD_PLAY); a.bra('rel', 'G7')
    a.label('G6'); a.jsr('abs', AD_CPLAY)
    a.label('G7'); a.pha()
    if jk:
        a.lda('abs', 'ON'); a.cmp('imm', 2); a.bne('rel', 'G7m')
        a.jsr('abs', 'JCHK'); a.bcc('rel', 'G8'); a.jsr('abs', jk['addr'] + 7); a.bra('rel', 'G8')   # JPLAYED
        a.label('G7m')
    a.jsr('abs', 'CHK'); a.bcc('rel', 'G8'); a.jsr('abs', MBASE + 7)   # CPLAYED
    a.label('G8'); a.lda('abs', 'M5'); a.tam('imm', 0x20); a.pla(); a.rts()
    a.label('CLIPF')                                           # caller's return address as in subs2 FRAME
    a.phy(); a.tsx()
    hooks = list(zip([c + 2 for c in CHARS_FONT_CALLS], ('H12', 'H16'))) + [(CD_SUBQ_CALL + 2, 'CDQ'),
             (CD_WAITLOOP + 2, 'SW'), (CD_SCRIPT_PLAY + 2, 'CDP0')] + [(r + 2, 'CDP') for r in CD_LIST_PLAYS]
                                                               # Characters program: font calls, CD-audio hooks
    a.ldy('imm', len(hooks) - 1)
    a.label('DL'); a.lda('abx', 0x2104 + 1); a.cmp('aby', 'DLO'); a.bne('rel', 'DN')
    a.lda('abx', 0x2105 + 1); a.cmp('aby', 'DHI'); a.bne('rel', 'DN')
    a.lda('aby', 'DTL'); a.sta('abs', 'DJ+1'); a.lda('aby', 'DTH'); a.sta('abs', 'DJ+2'); a.ply()
    a.label('DJ'); a.jmp('abs', 0)
    a.label('DN'); a.dey(); a.bpl('rel', 'DL')
    for k, (ret, var) in enumerate(PROGWAITS):
        a.lda('abx', 0x2104 + 1); a.cmp('imm', ret & 0xFF); a.bne('rel', f'W{k}n')      # (PHY: one byte deeper)
        a.lda('abx', 0x2105 + 1); a.cmp('imm', ret >> 8); a.bne('rel', f'W{k}n')
        if var == 0x8895: a.jsr('abs', 'FR4'); a.bra('rel', 'WE')   # (Characters program: shared with CDS)
        else:
            a.lda('imm', 1); a.sta('abs', var)                 # the program's own wait: its vsync handler counts
            a.label(f'W{k}l'); a.lda('abs', var); a.bne('rel', f'W{k}l')               # the variable down to 0
            a.bra('rel', 'WD')
        a.label(f'W{k}n')
    a.lda('abx', 0x2104 + 1); a.cmp('imm', PROGPOLL[0] & 0xFF); a.bne('rel', 'WPn')   # profile's AD_STAT poll:
    a.lda('abx', 0x2105 + 1); a.cmp('imm', PROGPOLL[0] >> 8); a.bne('rel', 'WPn')     # one frame, cues, then the
    a.jsr('abs', 0xE07B); a.jsr('abs', 'CF'); a.jsr('abs', AD_STAT)   # status it asked for
    a.ply(); a.rts()
    a.label('WPn')
    a.jsr('abs', 0xE07B)                                       # resident $7E2E
    a.label('WD'); a.jsr('abs', 'CF')
    a.label('WE'); a.ply(); a.rts()
    a.label('FR4'); a.lda('imm', 1); a.sta('abs', 0x8895)      # one frame of the Characters program + clip work
    a.label('FR4l'); a.lda('abs', 0x8895); a.bne('rel', 'FR4l'); a.jmp('abs', 'CF')
    a.label('CF'); a.inc('abs', 'CNT')                         # (CNT: frame-work counter, for the tests)
    a.lda('abs', 'ON'); a.bne('rel', 'F0'); a.rts()            # last clip had no cues: nothing to do
    a.label('F0')
    a.tma('imm', 0x20); a.sta('abs', 'M5')
    if jk:
        a.lda('abs', 'ON'); a.cmp('imm', 2); a.bne('rel', 'F0m')
        a.lda('imm', jk['bank']); a.tam('imm', 0x20)
        a.jsr('abs', 'JCHK'); a.bcc('rel', 'F9'); a.jsr('abs', jk['addr'] + 10)   # JFRAME: C = line still active
        a.bcs('rel', 'F9'); a.stz('abs', 'ON'); a.bra('rel', 'F9')   # over: no more calls into the package
        a.label('F0m')
    a.lda('imm', MBANK); a.tam('imm', 0x20)
    a.jsr('abs', 'CHK'); a.bcc('rel', 'F9'); a.jsr('abs', MBASE + 10)  # CFRAME
    a.label('F9'); a.lda('abs', 'M5'); a.tam('imm', 0x20); a.rts()
    a.label('CHK')                                             # C = master present
    for i in range(4):
        a.lda('abs', MBASE + i); a.cmp('imm', MAGIC[i]); a.bne('rel', 'CK0')
    a.sec(); a.rts()
    a.label('CK0'); a.clc(); a.rts()
    if jk:
        a.label('JCHK')                                        # C = Janken package present
        a.ldx('imm', 3)                                        # (no caller needs X)
        a.label('JCK1'); a.lda('abx', jk['addr']); a.cmp('abx', 'JMG'); a.bne('rel', 'CK0'); a.dex(); a.bpl('rel', 'JCK1')
        a.sec(); a.rts()
        a.label('JMG'); a.db(b'GBJ1')
        a.label('JLOOP2')                                      # replaces the loop at JANKEN_LOOP2 (the Coach's lecture
        a.jsr('abs', 'JWAIT'); a.lda('zp', 0x85); a.ora('zp', 0x86); a.bne('rel', 'JLOOP2'); a.rts()   # after the 4th win)
        a.label('TJ'); a.db(b'\0')
    a.label('ZS'); a.db(b'\0' * 8)
    a.label('SL'); a.db(b'\0'); a.label('SH'); a.db(b'\0'); a.label('TR'); a.db(b'\0'); a.label('M5'); a.db(b'\0')
    a.label('CQT'); a.db(b'\0'); a.label('CDF'); a.db(b'\0'); a.label('CQW'); a.db(b'\0')
    a.label('DLO'); a.db(bytes(r & 0xFF for r, _ in hooks)); a.label('DHI'); a.db(bytes(r >> 8 for r, _ in hooks))
    a.label('DTL'); a.db_lo([l for _, l in hooks]); a.label('DTH'); a.db_hi([l for _, l in hooks])
    a.label('ON'); a.db(b'\0'); a.label('CNT'); a.db(b'\0'); a.label('BITS'); a.db(bytes(bits))
    code = a.assemble(); assert GLUE + len(code) <= 0xD563, hex(GLUE + len(code))
    assert a.labels['JWAIT'] == GLUE + 6 and a.labels['JLOOP'] == GLUE + 18, 'fixed glue entries moved'
    return code, a.labels

def master(idtab, gsec0, sl, gl):
    """Master sector code. idtab: NID bytes (group index or $FF); gsec0: first group sector; sl: subs2 labels;
    gl: glue labels (CQT = the CD track whose cues run)."""
    CALC = sl['CALC']
    a = Asm(MBASE)
    a.db(MAGIC)
    a.jmp('abs', 'CSTART'); a.jmp('abs', 'CPLAYED'); a.jmp('abs', 'CFRAME'); a.jmp('abs', 'HIDE')
    a.jmp('abs', 'CDCLK'); a.jmp('abs', 'CDOFF'); a.jmp('abs', 'CDON')                       # +16 / +19 / +22
    a.jmp('abs', 'MRQ'); a.jmp('abs', 'MCQ')                                                # +25 / +28
    for v, n in (('ACT', 1), ('PEND', 1), ('RUN', 1), ('FAST', 1), ('SHOW', 1), ('LASTV', 1), ('CLK', 2), ('NLEFT', 1), ('CUE', 2), ('BLK', 2),
                 ('ID', 2), ('GL', 1), ('SH', 1), ('TRY', 1), ('TMP', 2), ('TP', 2), ('LEN', 1), ('NL', 1), ('XOFF', 1),
                 ('GY', 1), ('ROW', 1), ('PX', 1), ('CI', 1), ('GH', 1), ('GLO', 1), ('VA', 2), ('BA', 2), ('SV', 2),
                 ('R', 1), ('C', 1), ('W', 1), ('H', 1), ('T0', 2), ('PAL', 1), ('MODE', 1), ('BSH', 1), ('STR', 2),
                 ('LINEBUF', 34), ('RB', 70), ('TB', 1), ('M0', 1), ('M1', 1), ('M2', 1), ('M3', 1), ('CDM', 1), ('BROW', 1), ('BM', 1), ('TCOL', 1), ('BCOL', 1), ('W1', 1), ('VB', 2), ('HOLD', 1)) + ((('FOLW', 1),) if FOLLOW else ()):
        a.label(v); a.db(b'\0' * n)
    def rd(label, reg='Y'):
        a.label(label); (a.lda('aby', 0) if reg == 'Y' else a.lda('abx', 0))
    def setp(label, lo, hi):
        a.lda('abs', lo); a.sta('abs', label + '+1'); a.lda('abs', hi); a.sta('abs', label + '+2')
    # ------------------------------------------------------------ CSTART (zp may be used; glue restores it)
    a.label('SX0'); a.rts()
    a.label('CSTART')
    a.lda('abs', 'SHOW'); a.beq('rel', 'S0'); a.jsr('abs', 'HIDE')
    a.label('S0'); a.stz('abs', 'ACT'); a.stz('abs', 'PEND'); a.stz('abs', 'CDM')   # (CD path sets CDM after)
    a.lda('zp', CLIP_ID + 1); a.bne('rel', 'SX0'); a.ldx('zp', CLIP_ID); a.cpx('imm', NID); a.bcs('rel', 'SX0')
    a.stx('abs', 'ID'); a.lda('abx', 'IDTAB'); a.cmp('imm', 0xFF); a.beq('rel', 'SX0')
    a.sta('abs', 'GL')
    for i in range(3):                                         # group already loaded?
        a.lda('abs', GBASE + i); a.cmp('imm', GMAGIC[i]); a.bne('rel', 'S1')
    a.lda('abs', GBASE + 3); a.cmp('abs', 'GL'); a.beq('rel', 'S2')
    a.label('S1')
    a.lda('abs', 'GL'); a.cmp('imm', 0xC0); a.bcs('rel', 'S1b')  # group index -> sector (see gidx)
    a.clc(); a.adc('imm', gsec0 & 0xFF); a.sta('abs', 'TMP'); a.lda('imm', (gsec0 >> 8) & 0xFF); a.bra('rel', 'S1c')
    a.label('S1b'); a.sbc('imm', 0xC0); a.clc(); a.adc('imm', GSEC2 & 0xFF); a.sta('abs', 'TMP'); a.lda('imm', GSEC2 >> 8)
    a.label('S1c'); a.adc('imm', 0); a.sta('abs', 'TMP+1')
    a.stz('abs', GBASE)                                        # invalid until read
    cd_read(a, 'TMP', 'TMP+1', GBASE, 'SX', 'TRY', GSPAN * 0x800)
    a.label('S2')                                              # walk the blocks
    a.lda('imm', (GBASE + 4) & 0xFF); a.sta('abs', 'BLK'); a.lda('imm', (GBASE + 4) >> 8); a.sta('abs', 'BLK+1')
    a.label('S3')
    setp('SR0', 'BLK', 'BLK+1'); setp('SR1', 'BLK', 'BLK+1')
    a.ldy('imm', 18); rd('SR0'); a.sta('abs', 'TMP'); a.iny(); rd('SR1'); a.sta('abs', 'TMP+1')
    a.ora('abs', 'TMP'); a.beq('rel', 'SXB')                   # size 0: end
    a.ldy('imm', 0); setp('SR2', 'BLK', 'BLK+1'); rd('SR2'); a.cmp('abs', 'ID'); a.bne('rel', 'S4')
    a.iny(); setp('SR3', 'BLK', 'BLK+1'); rd('SR3'); a.beq('rel', 'S5')
    a.label('S4')
    a.clc(); a.lda('abs', 'BLK'); a.adc('abs', 'TMP'); a.sta('abs', 'BLK')
    a.lda('abs', 'BLK+1'); a.adc('abs', 'TMP+1'); a.sta('abs', 'BLK+1'); a.bra('rel', 'S3')
    a.label('SXB'); a.rts()
    a.label('S5')                                              # block header -> variables
    setp('SR4', 'BLK', 'BLK+1')
    for off, lab in ((2, 'NLEFT'), (4, 'BA'), (5, 'BA+1'), (6, 'BSH'), (7, 'W'), (8, 'H'), (9, 'T0'), (10, 'T0+1'),
                     (11, 'SV'), (12, 'SV+1'), (13, 'PAL'), (14, 'MODE'), (15, 'FAST'), (16, 'TCOL')) + (((17, 'FOLW'),) if FOLLOW else ()):
        a.ldy('imm', off); a.jsr('abs', 'SR4J'); a.sta('abs', lab)
    a.lda('abs', 'MODE')                                       # plane modes M0..M3
    for k in range(4):
        a.pha(); a.and_('imm', 3); a.sta('abs', f'M{k}'); a.pla(); a.lsr('acc'); a.lsr('acc')
    a.clc(); a.lda('abs', 'BLK'); a.adc('imm', HDR); a.sta('abs', 'CUE'); a.lda('abs', 'BLK+1'); a.adc('imm', 0); a.sta('abs', 'CUE+1')
    a.lda('imm', 1); a.sta('abs', 'PEND')
    a.label('SX'); a.rts()
    a.label('SR4J'); rd('SR4'); a.rts()
    # ------------------------------------------------------------ CPLAYED (after the AD call)
    a.label('CPLAYED')
    a.lda('abs', 'PEND'); a.beq('rel', 'P9'); a.stz('abs', 'PEND')
    a.stz('abs', 'CLK'); a.stz('abs', 'CLK+1'); a.stz('abs', 'HOLD'); a.lda('abs', VCOUNT); a.sta('abs', 'LASTV')
    a.lda('imm', 1); a.sta('abs', 'ACT')                       # nothing is drawn here: the screen may be loading
    a.lda('abs', 'FAST'); a.bne('rel', 'P9'); a.stz('abs', 'RUN')   # FAST (played on a settled screen): RUN kept
    a.label('P9'); a.rts()
    # ------------------------------------------------------------ CFRAME (every frame of the extras' wait)
    a.label('CFRAME')                                          # every hooked frame, clip or not:
    a.lda('abs', VCOUNT); a.tax(); a.sec(); a.sbc('abs', 'LASTV'); a.stx('abs', 'LASTV'); a.pha()
    a.cmp('imm', 8); a.bcc('rel', 'R1')                        # a gap of 8+ frames (load): not settled -
    a.lda('abs', 'FAST'); a.and_('imm', 4); a.ora('abs', 'CDM')   # except a CD track's seek (list screens stay)
    a.bne('rel', 'R1'); a.stz('abs', 'RUN')                    # and NOGAP blocks (card -> menu greeting)
    a.label('R1'); a.ldx('abs', 'RUN'); a.cpx('imm', READY); a.bcs('rel', 'R2'); a.inc('abs', 'RUN')
    a.label('R2'); a.lda('abs', 'HOLD'); a.beq('rel', 'R3'); a.dec('abs', 'HOLD')
    a.label('R3'); a.lda('abs', 'ACT'); a.bne('rel', 'F1'); a.pla(); a.rts()
    a.label('F1')                                              # button pressed -> box off at once, none shown for
    a.lda('abs', JOYTRG); a.and_('imm', 0x0F); a.bne('rel', 'F1p')   # HOLDF frames; the clip goes on if its voice
    a.lda('abs', 'CDM'); a.beq('rel', 'F1b')                   # does (Mecha pages ignore buttons while talking).
    a.lda('abs', JOYHELD); a.and_('imm', 0x02); a.beq('rel', 'F1b')   # CD track + II held: Radio Stop / list Quit -
    a.label('F1p')                                             # the game leaves for a loop without our hook
    a.lda('imm', HOLDF); a.sta('abs', 'HOLD')                  # (seen 2026-12-21: last line stuck on the radio)
    a.lda('abs', 'SHOW'); a.beq('rel', 'F1b'); a.jsr('abs', 'HIDE')
    a.label('F1b')
    a.lda('abs', 'CDM'); a.bne('rel', 'F3')                   # CD track: the glue's CD_SUBQ check stops it
    a.jsr('abs', AD_STAT); a.cmp('imm', 0); a.bne('rel', 'F3')
    a.lda('abs', 'FAST'); a.and_('imm', 2); a.beq('rel', 'F2')   # TAIL (profile answers: the screen waits for the
    a.lda('abs', 'SHOW'); a.bne('rel', 'F3')                  # next choice): the box shown stays to its cue's end
    a.label('F2'); a.pla(); a.lda('abs', 'SHOW'); a.beq('rel', 'F2b'); a.jsr('abs', 'HIDE')
    a.label('F2b'); a.stz('abs', 'ACT'); a.rts()
    a.label('F3'); a.pla(); a.clc(); a.adc('abs', 'CLK'); a.sta('abs', 'CLK'); a.bcc('rel', 'UPD'); a.inc('abs', 'CLK+1')
    a.label('UPD')                                             # hiding is never held back; showing needs RUN
    setp('CR1', 'CUE', 'CUE+1'); setp('CR2', 'CUE', 'CUE+1')
    a.lda('abs', 'SHOW'); a.beq('rel', 'FS')
    a.ldy('imm', 2); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')
    a.jsr('abs', 'HIDE'); a.jmp('abs', 'NEXT')
    a.label('FS')                                              # NOGAP block: its cues are timed clear of the fade
    a.lda('abs', 'FAST'); a.and_('imm', 4); a.bne('rel', 'FS2')   # (build-checked), no settle wait at all
    a.lda('abs', 'RUN'); a.cmp('imm', READY); a.bcc('rel', 'FX')
    a.label('FS2'); a.lda('abs', 'HOLD'); a.bne('rel', 'FX')
    a.lda('abs', 'NLEFT'); a.beq('rel', 'FX')
    a.ldy('imm', 0); a.jsr('abs', 'CUEGE'); a.bcc('rel', 'FX')
    a.ldy('imm', 2); a.jsr('abs', 'CUEGE'); a.bcs('rel', 'NEXT')  # its time is over already: skip, never flash
    a.jmp('abs', 'SHOWC')
    a.label('FX'); a.rts()
    a.label('NEXT'); a.clc(); a.lda('abs', 'CUE'); a.adc('imm', 6); a.sta('abs', 'CUE'); a.bcc('rel', 'NX1'); a.inc('abs', 'CUE+1')
    a.label('NX1'); a.dec('abs', 'NLEFT'); a.rts()
    a.label('CUEGE')
    a.iny(); rd('CR1'); a.cmp('abs', 'CLK+1'); a.beq('rel', 'CG1'); a.bcs('rel', 'CGN'); a.sec(); a.rts()
    a.label('CG1'); a.dey(); rd('CR2'); a.sta('abs', 'TMP'); a.lda('abs', 'CLK'); a.cmp('abs', 'TMP'); a.rts()
    a.label('CGN'); a.clc(); a.rts()
    # ------------------------------------------------------------ helpers
    a.label('AW'); a.stz('zp', 0xF7); a.st0('imm', 0)        # write address = A/X (A kept until stored)
    a.sta('abs', 0x0002); a.stx('abs', 0x0003); vdc_reg(a, 2); a.rts()
    a.label('AR'); a.ldy('imm', 1); a.sty('zp', 0xF7); a.st0('imm', 1)   # read address = A/X (Y lost: callers reload)
    a.sta('abs', 0x0002); a.stx('abs', 0x0003); vdc_reg(a, 2); a.rts()
    a.label('MODEB')                                           # A = plane byte for mode X (0/T/~T/$FF), T in TB
    a.cpx('imm', 0); a.bne('rel', 'MB1'); a.cla(); a.rts()
    a.label('MB1'); a.cpx('imm', 1); a.bne('rel', 'MB2'); a.lda('abs', 'TB'); a.rts()
    a.label('MB2'); a.cpx('imm', 2); a.bne('rel', 'MB3'); a.lda('abs', 'TB'); a.eor('imm', 0xFF); a.rts()
    a.label('MB3'); a.lda('imm', 0xFF); a.rts()
    a.label('WROW')                                            # write one pixel row (TB) of a tile at VA (word addr)
    a.php(); a.sei()
    a.lda('abs', 'VA'); a.ldx('abs', 'VA+1'); a.jsr('abs', 'AW')
    a.ldx('abs', 'M0'); a.jsr('abs', 'MODEB'); a.sta('abs', 0x0002)
    a.ldx('abs', 'M1'); a.jsr('abs', 'MODEB'); a.sta('abs', 0x0003)
    a.clc(); a.lda('abs', 'VA'); a.adc('imm', 8); a.pha(); a.lda('abs', 'VA+1'); a.adc('imm', 0); a.tax(); a.pla()
    a.jsr('abs', 'AW')
    a.ldx('abs', 'M2'); a.jsr('abs', 'MODEB'); a.sta('abs', 0x0002)
    a.ldx('abs', 'M3'); a.jsr('abs', 'MODEB'); a.sta('abs', 0x0003)
    a.plp(); a.rts()
    a.label('BATAD')                                           # VA = BA + ROW << BSH (word address of BAT row)
    a.lda('abs', 'ROW'); a.clc(); a.adc('abs', 'BROW'); a.and_('imm', 31); a.sta('abs', 'TMP')
    a.stz('abs', 'TMP+1'); a.ldx('abs', 'BSH')                 # (BROW: CD box's first map row, else 0)
    a.label('BA1'); a.asl('abs', 'TMP'); a.rol('abs', 'TMP+1'); a.dex(); a.bne('rel', 'BA1')
    a.ldx('abs', 'BA+1'); a.lda('abs', 'BM'); a.beq('rel', 'BA2')  # CD box: column BCOL, row BROW (+ ROW)
    a.clx(); a.lda('abs', 'BCOL'); a.bra('rel', 'BA3')
    a.label('BA2'); a.lda('abs', 'BA')
    a.label('BA3'); a.clc(); a.adc('abs', 'TMP'); a.sta('abs', 'VA'); a.txa(); a.adc('abs', 'TMP+1')
    a.sta('abs', 'VA+1')
    a.lda('imm', 0xFF); a.sta('abs', 'W1'); a.lda('abs', 'BM'); a.beq('rel', 'BAX')   # W1 = words before the
    a.lda('abs', 'VA'); a.and_('imm', 0xE0); a.sta('abs', 'VB'); a.lda('abs', 'VA+1'); a.sta('abs', 'VB+1')  # map's
    a.lda('abs', 'VA'); a.and_('imm', 31); a.eor('imm', 0xFF); a.sec(); a.adc('imm', 32)   # right edge (32 - col),
    a.cmp('abs', 'W'); a.bcs('rel', 'BAX'); a.sta('abs', 'W1')                  # then on from VB = column 0
    a.label('BAX'); a.rts()
    def wloop(lab, rw, body):                                  # W words at VA (wrapping at the map edge), X = 2 * i
        a.clx(); a.cly()
        a.label(lab); a.cpy('abs', 'W1'); a.bne('rel', lab + 'b')
        a.phx(); a.phy(); a.lda('abs', 'VB'); a.ldx('abs', 'VB+1'); a.jsr('abs', rw); a.ply(); a.plx()
        a.label(lab + 'b'); body(); a.iny(); a.cpy('abs', 'W'); a.bne('rel', lab)
    a.label('TILEAD')                                          # VA = (T0 + ROW*W + C) * 16
    a.lda('abs', 'T0'); a.sta('abs', 'VA')                     # (TMP untouched: PUT keeps the pixel row there)
    a.lda('abs', 'T0+1'); a.sta('abs', 'VA+1')
    a.ldx('abs', 'ROW'); a.beq('rel', 'TA2')
    a.label('TA1'); a.clc(); a.lda('abs', 'VA'); a.adc('abs', 'W'); a.sta('abs', 'VA'); a.bcc('rel', 'TA1b'); a.inc('abs', 'VA+1')
    a.label('TA1b'); a.dex(); a.bne('rel', 'TA1')
    a.label('TA2'); a.clc(); a.lda('abs', 'VA'); a.adc('abs', 'C'); a.sta('abs', 'VA'); a.bcc('rel', 'TA3'); a.inc('abs', 'VA+1')
    a.label('TA3')
    for _ in range(4): a.asl('abs', 'VA'); a.rol('abs', 'VA+1')
    a.rts()
    # ------------------------------------------------------------ SHOWC
    a.label('SHOWC')
    a.stz('abs', 'BROW'); a.stz('abs', 'BM'); a.lda('abs', 'CDM')                      # CD track (Outtake /
    if FOLLOW: a.ora('abs', 'FOLW')                            # (FOLLOW: or a block marked 'follow', any clip)
    a.beq('rel', 'K0')
    a.lda('abs', CD_BYR); a.clc(); a.adc('abs', 'BA+1')         # Radio): the box follows the screen's scroll; the
    a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.sta('abs', 'BROW')   # block's BA = wanted screen x + 256 * y; map
    if not FOLLOW:                                             # Radio intro (track 5, BYR $100): the screen shows BXR 0, but
        a.lda('abs', gl['CQT']); a.cmp('imm', 5); a.bne('rel', 'KX1')   # the copy still holds $3C4 if a list screen (outtakes, a
        a.lda('abs', CD_BYR); a.beq('rel', 'KX2')              # drama) was up before (v1.0-v1.2: text 54 pixels too far left)
        a.label('KX1')
    a.lda('abs', CD_BXR)
    a.label('KX2'); a.clc(); a.adc('abs', 'BA'); a.clc(); a.adc('imm', 7)   # line = screen line + BYR - 7,
    a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.sta('abs', 'BCOL'); a.inc('abs', 'BM')  # map x = screen x + BXR
                                                               # (measured): first whole tile at or after x / y
    a.label('K0')
    a.lda('abs', 'TCOL'); a.beq('rel', 'K0b')                  # screens that never set palette PAL (leftovers
    a.php(); a.sei(); a.ora('abs', 'PAL'); a.sta('abs', 0x0402); a.stz('abs', 0x0403)   # from earlier screens):
    a.lda('imm', 0xFF); a.sta('abs', 0x0404); a.lda('imm', 0x01); a.sta('abs', 0x0405); a.plp()   # text = white
    a.label('K0b')
    a.stz('abs', 'TB')                                         # clear every box tile (8 rows of "no text")
    a.stz('abs', 'ROW')
    a.label('K1'); a.stz('abs', 'C')
    a.label('K2'); a.jsr('abs', 'TILEAD'); a.ldy('imm', 8)
    a.label('K3'); a.phy(); a.jsr('abs', 'WROW'); a.ply(); a.inc('abs', 'VA'); a.bne('rel', 'K3b'); a.inc('abs', 'VA+1')
    a.label('K3b'); a.dey(); a.bne('rel', 'K3')
    a.inc('abs', 'C'); a.lda('abs', 'C'); a.cmp('abs', 'W'); a.bne('rel', 'K2')
    a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('abs', 'H'); a.bne('rel', 'K1')
    setp('CR3a', 'CUE', 'CUE+1'); setp('CR3b', 'CUE', 'CUE+1')
    a.ldy('imm', 4); rd('CR3a'); a.clc(); a.adc('abs', 'BLK'); a.sta('abs', 'TP')
    a.iny(); rd('CR3b'); a.adc('abs', 'BLK+1'); a.sta('abs', 'TP+1')
    a.stz('abs', 'R')                                          # text line number
    a.label('LINE')
    setp('TR1', 'TP', 'TP+1'); setp('TR2', 'TP', 'TP+1')
    a.cly()
    a.label('LL'); rd('TR1'); a.beq('rel', 'LL9'); a.cmp('imm', 0x0D); a.beq('rel', 'LL9'); a.iny(); a.bra('rel', 'LL')
    a.label('LL9'); a.sty('abs', 'LEN'); a.sta('abs', 'NL')
    a.lda('abs', 'W'); a.asl('acc'); a.asl('acc'); a.asl('acc'); a.sta('abs', 'XOFF')   # box width in pixels
    a.lda('abs', 'LEN'); a.asl('acc'); a.sta('abs', 'TMP'); a.asl('acc'); a.clc(); a.adc('abs', 'TMP'); a.sta('abs', 'TMP')
    a.sec(); a.lda('abs', 'XOFF'); a.sbc('abs', 'TMP'); a.lsr('acc'); a.sta('abs', 'XOFF')
    a.stz('abs', 'GY')
    a.label('GROW')
    a.ldx('imm', 33)
    a.label('LB0'); a.stz('abx', 'LINEBUF'); a.dex(); a.bpl('rel', 'LB0')
    a.lda('abs', 'XOFF'); a.sta('abs', 'PX'); a.stz('abs', 'CI')
    a.label('CH'); a.ldy('abs', 'CI'); a.cpy('abs', 'LEN'); a.bne('rel', 'CH1'); a.jmp('abs', 'PUT')
    a.label('CH1'); rd('TR2'); a.jsr('abs', CALC)
    a.clc(); a.adc('abs', 'GY'); a.sta('abs', 'GR+1'); a.txa(); a.adc('imm', 0); a.sta('abs', 'GR+2')
    a.label('GR'); a.lda('abs', 0); a.sta('abs', 'GH'); a.stz('abs', 'GLO')
    a.lda('abs', 'PX'); a.and_('imm', 7); a.tax(); a.beq('rel', 'SH9')
    a.label('SHL'); a.lsr('abs', 'GH'); a.ror('abs', 'GLO'); a.dex(); a.bne('rel', 'SHL')
    a.label('SH9'); a.lda('abs', 'PX'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.tax()
    a.lda('abx', 'LINEBUF'); a.ora('abs', 'GH'); a.sta('abx', 'LINEBUF')
    a.lda('abx', 'LINEBUF+1'); a.ora('abs', 'GLO'); a.sta('abx', 'LINEBUF+1')
    a.clc(); a.lda('abs', 'PX'); a.adc('imm', 6); a.sta('abs', 'PX')
    a.inc('abs', 'CI'); a.jmp('abs', 'CH')
    a.label('PUT')                                             # pixel row y = R*16 + GY + 3 of the box
    a.lda('abs', 'GY'); a.clc(); a.adc('imm', 3); a.sta('abs', 'TMP')
    a.lda('abs', 'R'); a.asl('acc'); a.sta('abs', 'TMP+1')
    a.lda('abs', 'TMP'); a.lsr('acc'); a.lsr('acc'); a.lsr('acc'); a.clc(); a.adc('abs', 'TMP+1'); a.sta('abs', 'ROW')
    a.stz('abs', 'C')
    a.label('PW'); a.jsr('abs', 'TILEAD')
    a.lda('abs', 'TMP'); a.and_('imm', 7); a.clc(); a.adc('abs', 'VA'); a.sta('abs', 'VA'); a.bcc('rel', 'PW0'); a.inc('abs', 'VA+1')
    a.label('PW0'); a.ldx('abs', 'C'); a.lda('abx', 'LINEBUF'); a.sta('abs', 'TB'); a.jsr('abs', 'WROW')
    a.inc('abs', 'C'); a.lda('abs', 'C'); a.cmp('abs', 'W'); a.bne('rel', 'PW')
    a.inc('abs', 'GY'); a.lda('abs', 'GY'); a.cmp('imm', 10); a.beq('rel', 'NXL'); a.jmp('abs', 'GROW')
    a.label('NXL')
    a.lda('abs', 'NL'); a.beq('rel', 'BATON')
    a.inc('abs', 'R'); a.lda('abs', 'R'); a.asl('acc'); a.cmp('abs', 'H'); a.bcs('rel', 'BATON')
    a.sec(); a.lda('abs', 'TP'); a.adc('abs', 'LEN'); a.sta('abs', 'TP'); a.bcc('rel', 'NX2'); a.inc('abs', 'TP+1')
    a.label('NX2'); a.jmp('abs', 'LINE')
    a.label('BATON')                                           # per BAT row: save its words, point them at the box
    a.lda('abs', 'SV'); a.sta('abs', 'STR'); a.lda('abs', 'SV+1'); a.sta('abs', 'STR+1')
    a.stz('abs', 'ROW')
    a.label('BR')
    a.jsr('abs', 'BATAD')
    a.php(); a.sei()                                           # read the row into RB
    a.lda('abs', 'VA'); a.ldx('abs', 'VA+1'); a.jsr('abs', 'AR')
    wloop('BR1', 'AR', lambda: (a.lda('abs', 0x0002), a.sta('abx', 'RB'), a.inx(), a.lda('abs', 0x0003), a.sta('abx', 'RB'), a.inx()))
    a.lda('abs', 'STR'); a.ldx('abs', 'STR+1'); a.jsr('abs', 'AW')   # -> save area
    a.clx(); a.ldy('abs', 'W')
    a.label('BR2'); a.lda('abx', 'RB'); a.sta('abs', 0x0002); a.inx(); a.lda('abx', 'RB'); a.sta('abs', 0x0003); a.inx()
    a.dey(); a.bne('rel', 'BR2')
    a.plp()
    a.stz('abs', 'C'); a.jsr('abs', 'TILEAD')                  # first tile of the row = VA / 16
    for _ in range(4): a.lsr('abs', 'VA+1'); a.ror('abs', 'VA')
    a.lda('abs', 'VA'); a.sta('abs', 'TP'); a.lda('abs', 'VA+1'); a.ora('abs', 'PAL'); a.sta('abs', 'TP+1')
    a.jsr('abs', 'BATAD')                                      # (BATAD uses TMP; TP is free once the text is drawn)
    a.php(); a.sei()
    a.lda('abs', 'VA'); a.ldx('abs', 'VA+1'); a.jsr('abs', 'AW')
    wloop('BR3', 'AW', lambda: (a.lda('abs', 'TP'), a.sta('abs', 0x0002), a.lda('abs', 'TP+1'), a.sta('abs', 0x0003),
                                a.inc('abs', 'TP'), a.bne('rel', 'BR4'), a.inc('abs', 'TP+1'), a.label('BR4')))
    a.plp()
    a.clc(); a.lda('abs', 'STR'); a.adc('abs', 'W'); a.sta('abs', 'STR'); a.bcc('rel', 'BR5'); a.inc('abs', 'STR+1')
    a.label('BR5'); a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('abs', 'H'); a.beq('rel', 'BR6'); a.jmp('abs', 'BR')
    a.label('BR6'); a.lda('imm', 1); a.sta('abs', 'SHOW'); a.rts()
    # ------------------------------------------------------------ HIDE
    a.label('HIDE')
    a.stz('abs', 'SHOW')
    a.stz('abs', 'ROW'); a.jsr('abs', 'BATAD')                 # still our box? (first BAT word = first box tile)
    a.php(); a.sei()
    a.lda('abs', 'VA'); a.ldx('abs', 'VA+1'); a.jsr('abs', 'AR')
    a.lda('abs', 0x0002); a.sta('abs', 'TMP'); a.lda('abs', 0x0003); a.sta('abs', 'TMP+1')
    a.plp()
    a.lda('abs', 'T0'); a.cmp('abs', 'TMP'); a.bne('rel', 'HXN')
    a.lda('abs', 'T0+1'); a.ora('abs', 'PAL'); a.cmp('abs', 'TMP+1'); a.beq('rel', 'HOK')
    a.label('HXN'); a.rts()
    a.label('HOK')
    a.lda('abs', 'SV'); a.sta('abs', 'STR'); a.lda('abs', 'SV+1'); a.sta('abs', 'STR+1')
    a.label('HR')
    a.php(); a.sei()
    a.lda('abs', 'STR'); a.ldx('abs', 'STR+1'); a.jsr('abs', 'AR')
    a.clx(); a.ldy('abs', 'W')
    a.label('HR1'); a.lda('abs', 0x0002); a.sta('abx', 'RB'); a.inx(); a.lda('abs', 0x0003); a.sta('abx', 'RB'); a.inx()
    a.dey(); a.bne('rel', 'HR1')
    a.plp()
    a.jsr('abs', 'BATAD')
    a.php(); a.sei()
    a.lda('abs', 'VA'); a.ldx('abs', 'VA+1'); a.jsr('abs', 'AW')
    wloop('HR2', 'AW', lambda: (a.lda('abx', 'RB'), a.sta('abs', 0x0002), a.inx(), a.lda('abx', 'RB'), a.sta('abs', 0x0003), a.inx()))
    a.plp()
    a.clc(); a.lda('abs', 'STR'); a.adc('abs', 'W'); a.sta('abs', 'STR'); a.bcc('rel', 'HR3'); a.inc('abs', 'STR+1')
    a.label('HR3'); a.inc('abs', 'ROW'); a.lda('abs', 'ROW'); a.cmp('abs', 'H'); a.bne('rel', 'HR')
    a.label('HX'); a.rts()
    # ------------------------------------------------------------ CD-audio tracks (glue CDQ / CDS)
    a.label('CDON'); a.lda('imm', 1); a.sta('abs', 'CDM'); a.rts()            # after CSTART/CPLAYED of a CD track
    a.label('CDOFF'); a.stz('abs', 'CDM')                                    # the track stopped
    a.lda('abs', 'SHOW'); a.beq('rel', 'CDO1'); a.jsr('abs', 'HIDE')
    a.label('CDO1'); a.stz('abs', 'ACT'); a.rts()
    CQT = gl['CQT']
    a.label('MRQ'); a.lda('zp', 0xFA); a.pha(); a.lda('zp', 0xFB); a.pha()   # CD_SUBQ into file 4's buffer
    a.lda('imm', CDQBUF & 0xFF); a.sta('zp', 0xFA); a.lda('imm', CDQBUF >> 8); a.sta('zp', 0xFB)
    a.jsr('abs', 0xE01E); a.tax(); a.pla(); a.sta('zp', 0xFB); a.pla(); a.sta('zp', 0xFA); a.txa(); a.bne('rel', 'MQX')
    a.label('MCQ'); a.lda('abs', CDQBUF); a.bne('rel', 'MQS')   # reply: playing our track -> clock; stopped -> off
    a.lda('abs', CDQBUF + 2); a.cmp('abs', CQT); a.bne('rel', 'MQX'); a.jmp('abs', 'CDCLK')
    a.label('MQS'); a.lda('abs', CQT); a.beq('rel', 'MQX'); a.stz('abs', CQT); a.jmp('abs', 'CDOFF')
    a.label('MQX'); a.rts()
    a.label('CDCLK')                                           # CLK = time into the track from the CD_SUBQ reply at
    a.lda('abs', 'CDM'); a.beq('rel', 'CDO1')                  # CDQBUF: ((min * 60 + sec) * 60) + frame * 4 / 5
    a.lda('abs', CDQBUF + 4); a.jsr('abs', 'BCD'); a.sta('abs', 'TMP'); a.stz('abs', 'TMP+1'); a.jsr('abs', 'MUL60')
    a.lda('abs', CDQBUF + 5); a.jsr('abs', 'BCD'); a.clc(); a.adc('abs', 'TMP'); a.sta('abs', 'TMP')
    a.bcc('rel', 'CDC1'); a.inc('abs', 'TMP+1')
    a.label('CDC1'); a.jsr('abs', 'MUL60')
    a.lda('abs', CDQBUF + 6); a.jsr('abs', 'BCD'); a.tax(); a.lda('abx', 'F45')
    a.clc(); a.adc('abs', 'TMP'); a.sta('abs', 'CLK'); a.lda('abs', 'TMP+1'); a.adc('imm', 0); a.sta('abs', 'CLK+1')
    a.lda('abs', VCOUNT); a.sta('abs', 'LASTV'); a.rts()     # (CFRAME adds only what passes after this)
    a.label('BCD'); a.pha(); a.and_('imm', 0x0F); a.sta('abs', 'TB'); a.pla(); a.lsr('acc'); a.lsr('acc'); a.lsr('acc')
    a.lsr('acc'); a.tax(); a.lda('abs', 'TB')
    a.label('BC1'); a.cpx('imm', 0); a.beq('rel', 'BC2'); a.clc(); a.adc('imm', 10); a.dex(); a.bra('rel', 'BC1')
    a.label('BC2'); a.rts()
    a.label('MUL60')                                           # TMP *= 60 (= *64 - *4)
    a.lda('abs', 'TMP'); a.sta('abs', 'VA'); a.lda('abs', 'TMP+1'); a.sta('abs', 'VA+1')
    for _ in range(2): a.asl('abs', 'VA'); a.rol('abs', 'VA+1')
    for _ in range(6): a.asl('abs', 'TMP'); a.rol('abs', 'TMP+1')
    a.sec(); a.lda('abs', 'TMP'); a.sbc('abs', 'VA'); a.sta('abs', 'TMP'); a.lda('abs', 'TMP+1'); a.sbc('abs', 'VA+1')
    a.sta('abs', 'TMP+1'); a.rts()
    a.label('F45'); a.db(bytes(round(f * 4 / 5) for f in range(75)))
    a.label('IDTAB'); a.db(bytes(idtab))
    code = a.assemble(); assert len(code) <= GBASE - MBASE, len(code)
    return code + bytes(GBASE - MBASE - len(code)), a.labels

def block(cid, geo, cues):
    """geo: dict(bat=word addr of box top-left, bsh=5/6/7, w, h, tile0, save, pal, modes=(m0,m1,m2,m3))."""
    n = len(cues)
    head = bytearray(cid.to_bytes(2, 'little') + bytes([n, 0]) + geo['bat'].to_bytes(2, 'little') +
                     bytes([geo['bsh'], geo['w'], geo['h']]) + geo['tile0'].to_bytes(2, 'little') +
                     geo['save'].to_bytes(2, 'little') + bytes([geo['pal'] << 4, sum(m << (2 * k) for k, m in enumerate(geo['modes']))]) +
                     bytes([(1 if geo.get('fast') else 0) | (2 if geo.get('tail') else 0) | (4 if geo.get('nogap') else 0), geo.get('tcol', 0), 1 if geo.get('follow') else 0]) + b'\0\0')
    assert len(head) == HDR, len(head)
    texts = bytearray(); toff = HDR + 6 * n; ent = bytearray()
    for s, e, lines in cues:
        ent += s.to_bytes(2, 'little') + e.to_bytes(2, 'little') + (toff + len(texts)).to_bytes(2, 'little')
        texts += '\r'.join(lines).encode('ascii') + b'\0'
    b = head + ent + texts; b[18:20] = len(b).to_bytes(2, 'little')
    return bytes(b)

CDQBUF = 0x8489                        # file 4's CD_SUBQ reply buffer: status (0 = playing), ctrl, track, index,
                                       # min, sec, frame (into the track, BCD), absolute min/sec/frame
CD_SCREEN = {t: 'outcd' for t in list(range(6, 27)) + [39]}     # Outtake Lines list (its last entry = 39)
CD_SCREEN.update({t: 'radio' for t in [5] + list(range(27, 38))})  # Radio Drama: intro (5) + list (27-37)
FOLLOW = False                         # master option (Vol. 1 sets it while building): block byte 17 = 'follow' ->
                                       # the box follows the scroll copies CD_BYR / CD_BXR as a CD-track box does
CD_BYR, CD_BXR = 0x8AA0, 0x8AA4        # file 4's copies of the scroll registers (written to the VDC every frame)
GSEC0, GSEC2 = 81, 821                 # group index (one byte): < $C0 -> sector GSEC0 + index; $C0-$FE -> GSEC2 + index - $C0
GROUP_SECS = list(range(82, 93)) + list(range(179, 192)) + list(range(200, 217)) + \
             list(range(821, 832)) + list(range(837, 864))   # (93: cast code, 94-95: boot) empty on the original disc and
                                       # outside every file (insert_text.covered); a group is read with the sector after it
def gidx(k):
    """Group index byte of group sector k (master S1 turns it back into the sector)."""
    i = k - GSEC0 if k < GSEC2 else 0xC0 + k - GSEC2
    assert (k < GSEC2 and 0 <= i < 0xC0) or 0xC0 <= i < 0xFF, k
    return i

def groups(blocks):
    """Pack blocks (id, bytes) into group sectors -> ({sector: 2048 bytes}, idtab). A block too big for one sector
    gets GSPAN consecutive sectors of its own. After the last block of a group there are always >= 20 zero bytes
    (the block walk reads the next block's size at +18)."""
    free = list(GROUP_SECS); out = {}; idtab = [0xFF] * NID; cur = None
    def take(n):
        for k in free:
            if all(k + i in free for i in range(n)):
                for i in range(n): free.remove(k + i)
                return k
        raise RuntimeError('no free group sectors')
    def close():
        if cur is not None:
            k, buf = cur; out[k] = bytes(buf) + bytes(2048 - len(buf))
    for cid, b in blocks:
        if len(b) + 4 + 20 > 2048:
            n = -(-(len(b) + 4 + 20) // 2048); assert n <= GSPAN, (cid, len(b))
            k = take(n); buf = GMAGIC + bytes([gidx(k)]) + b; buf += bytes(n * 2048 - len(buf))
            for i in range(n): out[k + i] = buf[i * 2048:(i + 1) * 2048]
            idtab[cid] = gidx(k); continue
        if cur is None or len(cur[1]) + len(b) + 20 > 2048:
            close(); k = take(1); cur = (k, bytearray(GMAGIC + bytes([gidx(k)])))
        cur[1].extend(b); idtab[cid] = gidx(cur[0])
    close()
    assert all(0 <= gidx(k) < 0xFF for k in out)
    return out, idtab

# ---------------------------------------------------------------- build side
MSEC = 80                              # master sector; groups from 81 (sectors 65-93 are empty on the original disc)
TILE0, SAVE = 0x784, 0x3300            # free on every extras screen (tiles $784-$7EF; save words $3300-$33FF)
# (was $782 until 2026-12-21: tiles $780-$783 are the menu / page 2 / profile cursor arrow sprite (pattern $3C0),
#  loaded after the greeting - the box overwrote half of it: garbled arrow, user report; SAT scan of every screen)
FPS, GUARD, GAP = 59.83, 12, 3          # (FPS was 59.68; measured 59.84 - CLK vs ADPCM played, 2026-12-21)
# screen geometry in screen tiles (x, y, w, h); palette, fill colour, text colour; BAT width shift (VDC MWR bits 4-5:
# every extras screen is 32 wide) and height in tiles (MWR bit 6: $40 -> 64, $00 -> 32); scroll as seen on screen
# (Sound / Outtakes: the BXR/BYR values read from the VDC are not what the box area shows - measured: 0, 0)
# setcol: the screen never sets palette `pal` itself (it holds leftovers - seen yellow), so the master sets the
# text colour entry to white when it shows the box
SCREENS = {
    'menu':    dict(box=(7, 23, 18, 6), pal=14, fill=0, text=15, bsh=5, bh=64, scroll=(0, 0), setcol=True),
    'chars':   dict(box=(7, 25, 24, 4), pal=14, fill=0, text=15, bsh=5, bh=64, scroll=(0, 0), setcol=True),
    'prof':    dict(box=(1, 21, 15, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),     # Noriko
    # profiles: the portrait is sprites and covers the background, so each box sits in that character's own clear
    # tiles (measured from screenshots, captures/v2x/profs_all7.png, grid/down.png)
    'profK':   dict(box=(1, 21, 11, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),     # Kazumi
    'profJ':   dict(box=(21, 21, 10, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),    # Jung
    'profO':   dict(box=(1, 21, 13, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),     # Coach Ohta
    'profT':   dict(box=(20, 21, 11, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),    # Tashiro
    'profS':   dict(box=(17, 21, 14, 6), pal=14, fill=0, text=14, bsh=5, bh=64, scroll=(0, 0), setcol=True),    # Smith
    'mecha':   dict(box=(7, 25, 24, 4), pal=14, fill=0, text=15, bsh=5, bh=64, scroll=(0, 0), setcol=True),
    'mecha1':  dict(box=(3, 1, 26, 4), pal=0, fill=5, text=15, bsh=5, bh=64, scroll=(0, 0)),
    'sound':   dict(box=(9, 25, 22, 4), pal=14, fill=0, text=15, bsh=5, bh=32, scroll=(0, 0), setcol=True),
    'outtake': dict(box=(5, 15, 22, 4), pal=14, fill=0, text=15, bsh=5, bh=32, scroll=(0, 0), setcol=True),
    # Outtake list while a CD track plays: the background layer is only the scrolling list (32x32 map; frame,
    # title and help are sprites), so the box goes in the list window: map column 0 = screen x 60; its map rows
    # follow the list's scroll (master SHOWC sets BROW from file 4's scroll copy)
    # CD-track screens (cd=True): box = (screen x, screen y, w, h); the master places it from the live scroll
    'outcd':   dict(box=(60, 71, 20, 4), pal=14, fill=0, text=15, bsh=5, bh=32, scroll=(0, 0), setcol=True, cd=True),  # list rows 2-3
    # (y 71: here $8AA0 = the VDC's BYR + 1, so the box lands on y 72-103)
    # Radio Drama: the same kind of screen - all sprites except the radio's display strip (screen x 22-236,
    # y 78-96); the scroll differs between the intro (BXR 0, BYR $100) and a drama (BXR $3C4, BYR $1D6): one line
    'radio':   dict(box=(22, 79, 26, 2), pal=14, fill=0, text=15, bsh=5, bh=32, scroll=(0, 0), setcol=True, cd=True),
    'janken':  dict(box=(3, 13, 26, 4), pal=1, fill=0, text=15, bsh=5, bh=32, scroll=(0, 0), tile0=0x340),
}
# card -> menu greeting: clip frame from which the menu is up (card fades out at ~110, menu settled ~180 -
# measured 2026-12-21, captures/v2x/cardgreet); nothing is shown before it
CARD_GREET = {206: 186, 287: 186}     # (block NOGAP: shown as soon as the menu is up, no settle wait)
# screens whose clips start well after the screen has faded in (traced captures/v2x/scrstart, charsgreet: 1-2 s):
# no settle wait (with it, the first line came up 2/3 s late and short - user report 2026-12-21)
FAST_SCREENS = {'chars', 'mecha', 'mecha1', 'outtake', 'sound'}
GREETINGS = (0, 7, 14, 21, 28, 36)     # profile clips played as the profile screen comes up; the others play on
                                       # the settled screen (block flag FAST: shown at once, no READY wait)
def screen_of(f):
    """Which extras screen voice file f plays on (None = not placed yet)."""
    if 110 <= f <= 153:
        return 'prof' if f < 117 else 'profK' if f < 124 else 'profJ' if f < 131 else 'profO' if f < 138 else \
               'profT' if f < 146 else 'profS'
    if f == 154: return 'mecha'
    if f in (156, 163, 168): return 'mecha1'
    if f == 173: return 'outtake'
    # Janken (175-186): not placed - in a playthrough it uses all of Super RAM and VRAM at some point, so there is
    # no fixed place for the clip data / box (docs/DECISIONS.md 2026-12-18). 'janken' geometry kept for later.
    if f in (206, 287): return 'menu'
    if f in (208, 289): return 'chars'
    if f in (211, 292): return 'sound'
    t = f - 110 - CDID0; t = int(f'{t:x}') if 0 <= t < 0x42 and (t & 15) < 10 else -1   # CD-audio track (BCD id)
    if t in CD_SCREEN: return CD_SCREEN[t]
    return None

def geo(name):
    S = SCREENS[name]; x, y, w, h = S['box']; sx, sy = S['scroll']; bw = 1 << S['bsh']
    col = (sx // 8 + x) % bw; row = (sy // 8 + y) % S['bh']
    if S.get('cd'): col, row = x, y * 256 // bw; assert w <= 32 and h <= 8   # (bat = x + 256 * y, see master SHOWC)
    else: assert col + w <= bw and row + h <= S['bh'], (name, col, row)       # box must not wrap in the BAT
    t0 = S.get('tile0', TILE0)                                          # Janken uses $782+: its own free run
    assert w * h <= (0x7F0 - TILE0 if t0 == TILE0 else 0x400 - t0) and w * h <= 256, (name, w * h)
    modes = tuple((1 if S['text'] >> k & 1 else 0) | (2 if S['fill'] >> k & 1 else 0) for k in range(4))
    # save area: right after the box tiles when it fits inside tiles $784-$7EF (never used by any extras screen,
    # sampling work/samp/); else $3300 - which profiles 3-7 use (work/samp/samp3.log), so it must fit for 'prof'
    sv = t0 * 16 + w * h * 16
    save = sv if t0 == TILE0 and sv + w * h <= 0x7F00 else SAVE
    assert not name.startswith('prof') or save != SAVE, name
    return dict(bat=row * bw + col, bsh=S['bsh'], w=w, h=h, tile0=t0, save=save, pal=S['pal'], modes=modes,
                tcol=S['text'] if S.get('setcol') else 0)

def wrap(text, width):
    text = text.replace('…', '...').replace('’', "'").replace('—', '-').replace('“', '"').replace('”', '"')
    assert all(32 <= ord(c) < 0x7B for c in text), text
    lines = []; cur = ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width: lines.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    if cur: lines.append(cur)
    return lines

def chunks(text, width, maxl):
    """Split a line's text into box-sized pieces (<= maxl wrapped lines each): whole sentences packed together where
    they fit; a sentence too long for one box is cut into equal-length parts at the word break nearest each cut,
    preferring a comma (within +-25 % of the part length)."""
    import re, math
    def fits(t): return len(wrap(t, width)) <= maxl
    def cut(sent):
        words = sent.split()
        def score(k, target):                                  # break after words[k]
            L = len(' '.join(words[:k + 1])); sc = abs(L - target)
            a, b = words[k], words[k + 1]
            if a.endswith(','): sc -= target * 0.3
            if a[:1].isupper() and b[:1].isupper(): sc += target                       # inside a name
            if b[:1].isdigit() or a.lower().rstrip('.') in ('no', 'the', 'a', 'an', 'of', 'to'): sc += target
            return sc
        n = math.ceil(len(wrap(sent, width)) / maxl)
        while n <= len(words):
            parts = []; start = 0
            for p in range(1, n):
                rest = words[start:]; target = len(' '.join(rest)) / (n - p + 1)
                ks = range(start, len(words) - (n - p))
                k = min(ks, key=lambda k: score(k, target + len(' '.join(words[:start])) + (1 if start else 0)))
                parts.append(' '.join(words[start:k + 1])); start = k + 1
            parts.append(' '.join(words[start:]))
            if all(fits(p) for p in parts): return parts
            n += 1
        return [w for w in words]
    out = []; cur = ''
    for sent in re.split(r'(?<![Nn]o\.)(?<=[.!?])\s+', text.strip()):            # "Buster Machine No. 1" stays
        cand = (cur + ' ' + sent).strip()
        if fits(cand): cur = cand; continue
        if cur: out.append(cur)
        if fits(sent): cur = sent
        else: ps = cut(sent); out += ps[:-1]; cur = ps[-1]
    if cur: out.append(cur)
    return [wrap(c, width) for c in out]

def cues_for(rows, D, vlen, width, maxl, fps=None, push=False, tail=0, audio=None, fitted=False):
    """rows [(row index, row)] of one clip -> [(start, end, lines)] in frames from the clip start.
    audio: the clip's sound file - row times fitted to the speech in it, boxes split at pauses (tools/snap.py)."""
    import snap
    sp = snap.speech(audio); fps = fps or FPS
    out = []; rl = [(i, r) for i, r in rows if D.get(i) and D.get(i)[1]]; prev_e = 0.0
    for k, (i, r) in enumerate(rl):
        v = D.get(i); rs, re_ = r['start'], r['end']
        cs = chunks(v[1], width, maxl)
        if sp:
            hi = rl[k + 1][1]['start'] + 0.2 if k + 1 < len(rl) else 1e9
            if not fitted: rs, re_ = sp.fit_row(rs, re_, prev_e + 0.02, hi)   # (fitted: times come from the words)
            prev_e = re_
            for (a2, b2), c in zip(sp.split(rs, re_, [len(' '.join(c)) for c in cs]), cs):
                out.append([round(a2 * fps), round(b2 * fps), c])
            continue
        s = round(rs * fps); e = round(re_ * fps)
        tot = sum(len(' '.join(c)) for c in cs); t = s
        for c in cs:
            d = round((e - s) * len(' '.join(c)) / tot); out.append([t, t + d, c]); t += d
    out.sort()
    lim = vlen - GUARD + tail
    for k in range(len(out) - 1):
        if out[k][1] > out[k + 1][0] - GAP: out[k][1] = out[k + 1][0] - GAP
    out = [c for c in out if c[0] < lim - 20]
    if push:                                                          # (CD tracks) a cue under 0.4 s starts the
        for k in range(len(out) - 1):                                 # next one later, if that one can spare it
            ns = out[k][0] + 24 + GAP
            if out[k][1] - out[k][0] < 24 and out[k + 1][0] < ns and out[k + 1][1] - ns >= 40:
                out[k + 1][0] = ns; out[k][1] = ns - GAP
        for k in range(len(out) - 2, -1, -1):                         # still too short: join the next one if
            a, b = ' '.join(out[k][2]), ' '.join(out[k + 1][2])       # both fit its lines ("Right? Right.")
            if out[k][1] - out[k][0] < 24 and out[k + 1][0] - out[k][0] < 60 and len(wrap(a + ' ' + b, width)) <= maxl:   # (not over a pause)
                out[k + 1] = [out[k][0], out[k + 1][1], wrap(a + ' ' + b, width)]; del out[k]
    for k, c in enumerate(out):                                       # short cue: stretch to 45 frames if room
        nxt = out[k + 1][0] - GAP if k + 1 < len(out) else lim
        c[1] = min(max(c[1], c[0] + 45), nxt, lim)
    import mindur                                                     # at least 1 s on screen where possible
    def join(x, y):
        m = wrap(' '.join(x) + ' ' + ' '.join(y), width); return m if len(m) <= maxl else None
    out = mindur.lengthen(out, lim, GAP, join=join, tag='clip', minf=round(mindur.CLIPMIN * (fps or FPS) / 60))
    read_time(out, lim, GAP)
    for c in out: assert c[1] - c[0] >= 12, c
    return [tuple(c) for c in out]

def read_time(out, lim, gap, dark=()):
    """User's rule (2026-12-24): a line stops with the voice; one that would just flash by is held to 1.5 s, never into the next
    line, a fade or the end."""
    for k, c in enumerate(out):
        top = min(lim, out[k + 1][0] - gap if k + 1 < len(out) else lim, *[a - 1 for a, b in dark if a > c[0]])
        c[1] = max(c[1], min(top, c[0] + 90))

def cd_cues():
    """[(track, pseudo file 296 + track, geo, cues)] for the CD-audio tracks with a screen. Cue times in 60ths of a
    second from the track start (the glue sets the clock from CD_SUBQ: (min * 60 + sec) * 60 + frame * 13 / 16)."""
    import json
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'script'))
    import v2_cdda_draft as CD, retime2
    out = []; RT = retime2.cd_times()                              # radio dramas: times fitted to the words (2026-12-24)
    for t, L in sorted(CD.T.items()):
        if t not in CD_SCREEN: continue
        root = os.path.join(os.path.dirname(__file__), '..', 'work', 'v2_cdda')
        j = json.load(open(os.path.join(root, f'track{t:02d}.flac.asr.json'), encoding='utf-8'))
        segs = j['segments'] if isinstance(j, dict) else j
        assert len(segs) == len(L), t
        fitd = CD_SCREEN[t] == 'radio'
        if fitd: rows = [(i, dict(start=x[0], end=x[1])) for i, x in enumerate(RT[t])]; D = {i: (None, x[2]) for i, x in enumerate(RT[t])}
        else:
            new = retime2.cd_new(t)                              # outtake lines: + lines that had no subtitle
            al = sorted([(sg['start'], sg['end'], en.lstrip('?')) for sg, en in zip(segs, L) if en] + new)
            rows = [(i, dict(start=x[0], end=x[1])) for i, x in enumerate(al)]; D = {i: (None, x[2]) for i, x in enumerate(al)}
        name = CD_SCREEN[t]; g = geo(name); g['fast'] = True       # played on a settled screen
        width = (g['w'] * 8 - 8) // 6; maxl = g['h'] // 2
        vlen = round(max([sg['end'] for sg in segs] + [r['end'] for _, r in rows]) * 60) + 60
        cs = cues_for(rows, D, vlen, width, maxl, fps=60, push=True, audio=os.path.join(root, f'track{t:02d}.flac'), fitted=fitd)
        if cs: out.append((t, 110 + CDID0 + int(str(t), 16), g, cs))   # id from the track's BCD byte
    return out

def build(sl, rows, D, clips, jk=None):
    """-> (glue bytes, {sector: 2048 bytes}, report). rows: work/v2_clip_rows.json; D: v2_clip_draft.D;
    clips: work/v2_clips/clips.json (clip lengths). jk: Battle of Janken band (tools/janken2.py) dict(bank, addr,
    sec, tiles, pal, brow) or None."""
    secs = {c['file']: c['seconds'] for c in clips}
    blocks = []; report = {}
    for f in sorted({r['file'] for r in rows}):
        name = screen_of(f)
        if name is None: report[f] = 'no screen yet'; continue
        g = geo(name); width = (g['w'] * 8 - 8) // 6; maxl = g['h'] // 2
        # FAST (no settle wait): profile clips, and since 2026-12-21 also the greetings of the Characters list and
        # the profiles - the game fades the screen in fully, then loads and starts the voice (~1 s later, traced:
        # captures/v2x/charsgreet, profgreet); with the wait, "I'm Ohta." (1 s) was up only 1/4 s - user report
        g['fast'] = name.startswith('prof') or name in FAST_SCREENS or (name == 'janken' and f != 175)
        # (and NOGAP: the game loads the voice from CD after the screen is up - a 2 s pause our frame hook counts as
        #  a load, which restarted the settle wait: first line 2/3 s late, traced captures/v2x/scrstart2)
        g['nogap'] = name.startswith('prof') or name in FAST_SCREENS
        vr = [(i, r) for i, r in enumerate(rows) if r['file'] == f]
        g['tail'] = name.startswith('prof') and f - 110 not in GREETINGS
        cs = cues_for(vr, D, round(secs[f] * FPS), width, maxl, tail=TAIL if g['tail'] else 0,
                      audio=os.path.join(os.path.dirname(__file__), '..', 'work', 'v2_clips', f'clip{f}.wav'))
        if f in CARD_GREET:                                        # card -> menu greeting (user 2026-12-21: a line
            gone = CARD_GREET[f]                                   # flashed on the card, the next one lost in the fade)
            cs = [c for c in cs if 'Contents!' not in ' '.join(c[2])]   # = the card's own words, on screen in English
            t = [c for c in cs if "Takaya!" in ' '.join(c[2]) or "Amano!" in ' '.join(c[2])]
            assert len(t) == 2, (f, t)
            m = (max(t[0][0], gone), t[1][1], ["Hi! I'm Takaya!", "And I'm Amano!"])   # one box once the menu is up
            cs = sorted([c for c in cs if c not in t] + [m])
            assert all(c[0] >= gone for c in cs), (f, cs)            # nothing on the card or during its fade-out
            g['nogap'] = True
        if not cs: continue
        blocks.append((f - 110, block(f - 110, g, cs))); report[f] = (name, cs)
    for t, f, g, cs in cd_cues():                                  # CD-audio tracks (clock = the disc's own time)
        blocks.append((f - 110, block(f - 110, g, cs))); report[f] = (f'cd track {t}', cs)
    gsecs, idtab = groups(blocks)
    jkg = None
    out = {}
    if jk:
        import janken2
        jcl = janken2.cues_for(rows, D, secs)
        pkg, jl, gs = janken2.package(jk['addr'], jcl, jk['tiles'], jk['pal'], jk['brow'], jk['nfree'], jk['end'])
        assert len(pkg) <= 2048 and jk['sec'] not in range(MSEC, 94), jk['sec']
        out[jk['sec']] = pkg + bytes(2048 - len(pkg))
        jkg = dict(jk, size=len(pkg), ids=range(min(janken2.JFILES) - 110, max(janken2.JFILES) - 110 + 1),
                   first=min(janken2.JFILES) - 110)
        report['janken'] = dict(bytes=len(pkg), glyphs=len(gs), clips=[(f, len(cs)) for f, cs in jcl])
    g, gl = glue(MSEC, sl, idtab, jkg)
    m, ml = master(idtab, GSEC0, sl, gl)
    out.update({MSEC + k: m[k * 2048:(k + 1) * 2048] for k in range(len(m) // 2048)})
    out.update(gsecs)
    return g, gl, out, report
