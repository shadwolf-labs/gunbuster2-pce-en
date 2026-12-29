"""Battle of Janken (Vol. 2 extras, program file 5) voice subtitles: a black band of 8x8 letters.

Why a separate engine: over a Janken game the screen uses nearly all of video memory and Super RAM, so the clip
engine (tools/clips2.py: 4 KB in bank $7F, pixel-drawn box tiles) has no room. Here:
- one 8x8 tile per letter (tools/font8.py; only the letters the Janken lines use), uploaded into tiles that are
  empty and not shown anywhere during every Janken voice line (measured: work/samp/jk2/), and emptied again after;
- the band = two whole BAT rows pointed at those tiles (an empty tile shows the backdrop colour, black);
- code + font + text = one package (< 2 KB, disc sector clips2.JANKEN['sec']) read by the glue into CD RAM bank $85
  $0100 (untouched all through a Janken session: work/samp/jk3) - always at the title call (fresh copy), otherwise
  only if missing; the glue calls into it only while a Janken line is active (JFRAME returns C = 0 when done).
Safety: before a line is shown every letter tile is checked to be still empty - if not, the line is skipped; the
band rows are restored only if the game has not redrawn them; same timing rules as clips2 (READY frames without a
gap before showing, a button press or the end of the sound hides at once, nothing drawn inside CPLAYED).

Package layout (assembled for its MPR5 address): 'GBJ1', JMP JSTART, JMP JPLAYED, JMP JFRAME, code, tile tables,
variables, BAT save (128 bytes), font (glyphs 1.. x 7 bytes, rows 1-7), clip records until $FF:
  id (file - 110), n cues, per cue: start lo/hi, end lo/hi (frames), len1, glyph indices, len2, glyph indices.
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
from font8 import GLYPHS
import clips2

JMAGIC = b'GBJ1'
JFILES = range(175, 187)               # Battle of Janken clips
FPS = clips2.FPS
LASTFRAME = {186: 625}                 # the picture changes at frame 637, before the Coach's voice file ends (measured 2026-12-28)
COLS = 30                              # letters per line (columns 1-30 of 32)

def glyph_set(texts):
    chars = sorted(set(''.join(texts)) - {' '})
    return [' '] + chars

def wrap(t, n=COLS):
    import textwrap
    return textwrap.wrap(t, n)

def cues_for(rows, D, secs=None):
    """[(file, [(start_frame, end_frame, line1, line2)])] - lines of up to COLS letters, 2 per cue; a row whose text
    needs more lines is split in time by letters."""
    out = {}
    for i, r in enumerate(rows):
        if r['file'] not in JFILES: continue
        L = wrap(D[i][1].upper()); groups = [L[k:k + 2] for k in range(0, len(L), 2)]
        tot = sum(len(' '.join(g)) for g in groups); t0, t1 = r['start'], r['end']; t = t0
        for g in groups:
            dt = (t1 - t0) * len(' '.join(g)) / tot
            out.setdefault(r['file'], []).append((round(t * FPS), round((t + dt) * FPS) - (0 if g is groups[-1] else 2),
                                                 g[0], g[1] if len(g) > 1 else ''))
            t += dt
    if secs:                                                       # at least 1 s on screen where possible
        import mindur
        def join(x, y):
            m = wrap(' '.join(x) + ' ' + ' '.join(y)); return m if len(m) <= 2 else None
        for f, cs in out.items():
            lim = min(round(secs[f] * FPS) - clips2.GUARD, LASTFRAME.get(f, 9999))
            L = mindur.lengthen([[a, min(b, lim), [l for l in (l1, l2) if l]] for a, b, l1, l2 in cs], lim, 0,
                                join=join, tag=f'janken {f}', minf=mindur.CLIPMIN)
            out[f] = [(a, b, ls[0], ls[1] if len(ls) > 1 else '') for a, b, ls in L]
    return sorted(out.items())

def tables(cl):
    """(glyph list, font bytes (rows 1-7 of glyphs 1..), clip records ending in $FF)"""
    texts = [l for f, cs in cl for c in cs for l in c[2:]]
    gs = glyph_set(texts); gi = {c: k for k, c in enumerate(gs)}
    font = bytearray()
    for c in gs[1:]: assert GLYPHS[c][0] == 0, c; font += GLYPHS[c][1:]   # row 0 is always blank: not stored
    clips = bytearray()
    for f, cs in cl:
        clips += bytes([f - 110, len(cs)])
        for s_, e, l1, l2 in cs:
            clips += s_.to_bytes(2, 'little') + e.to_bytes(2, 'little')
            for l in (l1, l2): clips += bytes([len(l)]) + bytes(gi[c] for c in l)
    clips += b'\xff'
    return gs, bytes(font), bytes(clips)

def package(org, cl, tiles, pal, brow, nfree, end):
    """The whole Janken package (code + font + text + variables), assembled for org (seen through MPR5). tiles: VRAM
    tile numbers for glyphs 0..NG-1; pal: BG palette whose colour 15 is the text colour; brow: first of the two BAT
    rows (32 x 32 BAT, scroll 0). The glue reads it from the disc and calls org+4 JSTART (A = clip id), org+7
    JPLAYED, org+10 JFRAME.
    Pointer into the package = zp $F8/$F9 while a routine runs (JSTART: the glue saved zp; JFRAME saves the two)."""
    P = 0xF8
    gs, font, clipdata = tables(cl); NG = len(gs); assert len(tiles) >= NG
    a = Asm(org)
    a.db(JMAGIC); a.jmp('abs', 'JSTART'); a.jmp('abs', 'JPLAYED'); a.jmp('abs', 'JFRAME')
    # ---------------------------------------------------------------- JSTART: glue, MPR5 = $7F, zp saved, A = id
    a.label('JSTART')
    a.sta('abs', 'JID')
    a.lda('abs', 'JSHOW'); a.beq('rel', 'JS0'); a.jsr('abs', 'JHIDE')
    a.label('JS0'); a.stz('abs', 'JACT'); a.stz('abs', 'JPEND')
    a.lda('imm', '<CLIPS'); a.sta('zp', P); a.lda('imm', '>CLIPS'); a.sta('zp', P + 1)
    a.label('JS3')
    a.lda('izp', P); a.cmp('imm', 0xFF); a.beq('rel', 'JSX')
    a.cmp('abs', 'JID')
    a.php(); a.ldy('imm', 1); a.lda('izy', P); a.sta('abs', 'JN'); a.lda('imm', 2); a.jsr('abs', 'JADD'); a.plp()
    a.beq('rel', 'JS5')
    a.label('JS4'); a.lda('abs', 'JN'); a.beq('rel', 'JS3'); a.jsr('abs', 'JSKIP'); a.dec('abs', 'JN'); a.bra('rel', 'JS4')
    a.label('JS5')
    a.lda('zp', P); a.sta('abs', 'JP'); a.lda('zp', P + 1); a.sta('abs', 'JP+1')
    a.lda('imm', 1); a.sta('abs', 'JPEND')
    a.ldx('imm', 1); a.lda('abs', 'JID'); a.cmp('imm', 175 - 110); a.bne('rel', 'JS6')
    a.clx()                                                    # the title call plays as the screen comes up: READY
    a.label('JS6'); a.stx('abs', 'JFAST')
    a.label('JSX'); a.rts()
    a.label('JADD'); a.clc(); a.adc('zp', P); a.sta('zp', P); a.bcc('rel', 'JA1'); a.inc('zp', P + 1)
    a.label('JA1'); a.rts()
    a.label('JSKIP')                                           # P past one cue (4 + 1 + len1 + 1 + len2)
    a.lda('imm', 4); a.jsr('abs', 'JADD')
    a.lda('izp', P); a.inc('acc'); a.jsr('abs', 'JADD')
    a.lda('izp', P); a.inc('acc'); a.jmp('abs', 'JADD')
    # ---------------------------------------------------------------- JPLAYED (after the AD call)
    a.label('JPLAYED')
    a.lda('abs', 'JPEND'); a.beq('rel', 'JP9'); a.stz('abs', 'JPEND')
    a.stz('abs', 'JCLK'); a.stz('abs', 'JCLK+1'); a.lda('abs', clips2.VCOUNT); a.sta('abs', 'JLAST')
    a.lda('imm', 1); a.sta('abs', 'JACT')
    a.lda('abs', 'JFAST'); a.bne('rel', 'JP9'); a.stz('abs', 'JRUN')
    a.label('JP9'); a.rts()
    # ---------------------------------------------------------------- JFRAME (every hooked frame, MPR5 = $7F)
    a.label('JFRAME')
    a.lda('zp', P); a.pha(); a.lda('zp', P + 1); a.pha()
    a.lda('abs', 'JP'); a.sta('zp', P); a.lda('abs', 'JP+1'); a.sta('zp', P + 1)
    a.jsr('abs', 'JF0')
    a.lda('zp', P); a.sta('abs', 'JP'); a.lda('zp', P + 1); a.sta('abs', 'JP+1')
    a.lda('abs', 'JACT'); a.ora('abs', 'JSHOW'); a.cmp('imm', 1)   # C = still active (PLA/STA keep C)
    a.pla(); a.sta('zp', P + 1); a.pla(); a.sta('zp', P); a.rts()
    a.label('JF0')
    a.lda('abs', clips2.VCOUNT); a.tax(); a.sec(); a.sbc('abs', 'JLAST'); a.stx('abs', 'JLAST'); a.sta('abs', 'JD')
    a.cmp('imm', 8); a.bcc('rel', 'JF1'); a.stz('abs', 'JRUN')
    a.label('JF1'); a.ldx('abs', 'JRUN'); a.cpx('imm', clips2.READY); a.bcs('rel', 'JF2'); a.inc('abs', 'JRUN')
    a.label('JF2'); a.lda('abs', 'JACT'); a.beq('rel', 'JUX')
    a.lda('abs', clips2.JOYTRG); a.and_('imm', 0x0F); a.bne('rel', 'JF4')
    a.jsr('abs', clips2.AD_STAT); a.cmp('imm', 0); a.bne('rel', 'JF5')
    a.label('JF4'); a.stz('abs', 'JACT')
    a.label('JHID'); a.lda('abs', 'JSHOW'); a.beq('rel', 'JUX'); a.jmp('abs', 'JHIDE')
    a.label('JF5'); a.clc(); a.lda('abs', 'JD'); a.adc('abs', 'JCLK'); a.sta('abs', 'JCLK'); a.bcc('rel', 'JU'); a.inc('abs', 'JCLK+1')
    a.label('JU')
    a.lda('abs', 'JSHOW'); a.beq('rel', 'JU1')
    a.ldy('imm', 2); a.jsr('abs', 'JGE'); a.bcc('rel', 'JUX')    # end <= clock: off, next
    a.jsr('abs', 'JHIDE'); a.bra('rel', 'JNEXT')
    a.label('JU1')
    a.lda('abs', 'JRUN'); a.cmp('imm', clips2.READY); a.bcc('rel', 'JUX')
    a.lda('abs', 'JN'); a.beq('rel', 'JUX')
    a.ldy('imm', 0); a.jsr('abs', 'JGE'); a.bcc('rel', 'JUX')
    a.ldy('imm', 2); a.jsr('abs', 'JGE'); a.bcs('rel', 'JNEXT')  # over already: skip, never flash
    a.jmp('abs', 'JSHOWC')
    a.label('JUX'); a.rts()
    a.label('JNEXT'); a.jsr('abs', 'JSKIP'); a.dec('abs', 'JN'); a.rts()
    a.label('JGE')                                             # C = (cue word at Y) <= JCLK
    a.iny(); a.lda('izy', P); a.cmp('abs', 'JCLK+1'); a.beq('rel', 'JG1'); a.bcs('rel', 'JGN'); a.sec(); a.rts()
    a.label('JG1'); a.dey(); a.lda('izy', P); a.sta('abs', 'JT'); a.lda('abs', 'JCLK'); a.cmp('abs', 'JT'); a.rts()
    a.label('JGN'); a.clc(); a.rts()
    # ---------------------------------------------------------------- VRAM helpers (address = JVA)
    a.label('AW'); a.stz('zp', 0xF7); a.st0('imm', 0); a.bra('rel', 'AX')
    a.label('AR'); a.lda('imm', 1); a.sta('zp', 0xF7); a.st0('imm', 1)
    a.label('AX'); a.lda('abs', 'JVA'); a.sta('abs', 2); a.lda('abs', 'JVA+1'); a.sta('abs', 3)
    a.lda('imm', 2); a.sta('zp', 0xF7); a.st0('imm', 2); a.rts()
    a.label('JTVA')                                            # JVA = tile(X) * 16
    a.lda('abx', 'JTL'); a.sta('abs', 'JVA'); a.lda('abx', 'JTH'); a.and_('imm', 0x07); a.sta('abs', 'JVA+1')
    for _ in range(4): a.asl('abs', 'JVA'); a.rol('abs', 'JVA+1')
    a.rts()
    a.label('JBAT'); a.lda('imm', (brow * 32) & 0xFF); a.sta('abs', 'JVA'); a.lda('imm', (brow * 32) >> 8); a.sta('abs', 'JVA+1'); a.rts()
    # ---------------------------------------------------------------- JSHOWC
    a.label('JSHOWC')
    a.php(); a.sei()
    a.clx()                                                    # 1. the empty tiles (and the space) still empty?
    a.label('JC1'); a.jsr('abs', 'JTVA'); a.jsr('abs', 'AR')
    a.ldy('imm', 16)
    a.label('JC2'); a.lda('abs', 2); a.ora('abs', 3); a.beq('rel', 'JC3'); a.jmp('abs', 'JCBAD')
    a.label('JC3'); a.dey(); a.bne('rel', 'JC2')
    a.inx(); a.cpx('imm', nfree); a.bne('rel', 'JC1')
    a.lda('zp', P); a.pha(); a.lda('zp', P + 1); a.pha()
    if nfree < NG:                                             # 1b. save the borrowed tiles' pictures
        a.jsr('abs', 'JTS0'); a.ldx('imm', nfree)
        a.label('JS7'); a.jsr('abs', 'JTVA'); a.jsr('abs', 'AR'); a.cly()
        a.label('JS8'); a.lda('abs', 2); a.sta('izy', P); a.iny(); a.lda('abs', 3); a.sta('izy', P); a.iny()
        a.cpy('imm', 32); a.bne('rel', 'JS8')
        a.lda('imm', 32); a.jsr('abs', 'JADD'); a.inx(); a.cpx('imm', NG); a.bne('rel', 'JS7')
    # 2. upload the font: glyph k (k >= 1) -> its tile, colour 15 (all four planes = the glyph row)
    a.lda('imm', '<FONT'); a.sta('zp', P); a.lda('imm', '>FONT'); a.sta('zp', P + 1)
    a.ldx('imm', 1)
    a.label('JU2'); a.jsr('abs', 'JTVA'); a.jsr('abs', 'AW')
    for k in range(2):                                         # words 0-7: planes 0/1, words 8-15: planes 2/3
        a.stz('abs', 2); a.stz('abs', 3); a.cly()              # row 0 blank
        a.label(f'JU3{k}'); a.lda('izy', P); a.sta('abs', 2); a.sta('abs', 3); a.iny(); a.cpy('imm', 7); a.bne('rel', f'JU3{k}')
    a.lda('imm', 7); a.jsr('abs', 'JADD')
    a.inx(); a.cpx('imm', NG); a.bne('rel', 'JU2')
    a.pla(); a.sta('zp', P + 1); a.pla(); a.sta('zp', P)
    # 3. save the two BAT rows, 4. write the band
    a.jsr('abs', 'JBAT'); a.jsr('abs', 'AR')
    a.clx()
    a.label('JB1'); a.lda('abs', 2); a.sta('abx', 'JSAVE'); a.inx(); a.lda('abs', 3); a.sta('abx', 'JSAVE'); a.inx()
    a.bpl('rel', 'JB1')                                        # 128 bytes
    a.jsr('abs', 'JBAT'); a.jsr('abs', 'AW')
    a.ldy('imm', 4)                                            # Y = offset of len1 in the cue
    a.label('JL')
    a.lda('izy', P); a.sta('abs', 'JLEN'); a.sty('abs', 'JT')
    a.lda('imm', 32); a.sec(); a.sbc('abs', 'JLEN'); a.lsr('acc'); a.sta('abs', 'JX0')   # centred
    a.clx()                                                    # column
    a.label('JW')
    a.txa(); a.sec(); a.sbc('abs', 'JX0'); a.bcc('rel', 'JSP'); a.cmp('abs', 'JLEN'); a.bcs('rel', 'JSP')
    a.sec(); a.adc('abs', 'JT'); a.tay(); a.lda('izy', P); a.bra('rel', 'JWT')   # Y = JT + 1 + index
    a.label('JSP'); a.cla()
    a.label('JWT'); a.tay(); a.lda('aby', 'JTL'); a.sta('abs', 2); a.lda('aby', 'JTH'); a.sta('abs', 3)
    a.inx(); a.cpx('imm', 32); a.bne('rel', 'JW')
    a.lda('abs', 'JT'); a.sec(); a.adc('abs', 'JLEN'); a.tay()   # Y = offset of len2
    a.lda('abs', 'JT'); a.cmp('imm', 4); a.beq('rel', 'JL')    # second line once
    a.label('JLX')
    a.lda('imm', 1); a.sta('abs', 'JSHOW')
    a.plp(); a.rts()
    a.label('JCBAD'); a.plp(); a.jmp('abs', 'JNEXT')           # a letter tile is in use: skip this line
    # ---------------------------------------------------------------- JHIDE
    a.label('JHIDE')
    a.stz('abs', 'JSHOW')
    a.php(); a.sei()
    a.jsr('abs', 'JBAT'); a.jsr('abs', 'AR')
    a.lda('abs', 2); a.cmp('abs', 'JTL'); a.bne('rel', 'JHX'); a.lda('abs', 3); a.cmp('abs', 'JTH'); a.bne('rel', 'JHX')
    a.jsr('abs', 'JBAT'); a.jsr('abs', 'AW')                   # band still ours: restore the rows
    a.clx()
    a.label('JH1'); a.lda('abx', 'JSAVE'); a.sta('abs', 2); a.inx(); a.lda('abx', 'JSAVE'); a.sta('abs', 3); a.inx()
    a.bpl('rel', 'JH1')
    if nfree > 1:
        a.ldx('imm', 1)                                        # empty the empty tiles again
        a.label('JH2'); a.jsr('abs', 'JTVA'); a.jsr('abs', 'AW')
        a.ldy('imm', 16)
        a.label('JH3'); a.stz('abs', 2); a.stz('abs', 3); a.dey(); a.bne('rel', 'JH3')
        a.inx(); a.cpx('imm', nfree); a.bne('rel', 'JH2')
    if nfree < NG:                                             # the borrowed tiles' pictures back
        a.lda('zp', P); a.pha(); a.lda('zp', P + 1); a.pha()
        a.jsr('abs', 'JTS0'); a.ldx('imm', nfree)
        a.label('JH4'); a.jsr('abs', 'JTVA'); a.jsr('abs', 'AW'); a.cly()
        a.label('JH5'); a.lda('izy', P); a.sta('abs', 2); a.iny(); a.lda('izy', P); a.sta('abs', 3); a.iny()
        a.cpy('imm', 32); a.bne('rel', 'JH5')
        a.lda('imm', 32); a.jsr('abs', 'JADD'); a.inx(); a.cpx('imm', NG); a.bne('rel', 'JH4')
        a.pla(); a.sta('zp', P + 1); a.pla(); a.sta('zp', P)
    a.label('JHX'); a.plp(); a.rts()
    a.label('JTS0'); a.lda('imm', '<TSAVE'); a.sta('zp', P); a.lda('imm', '>TSAVE'); a.sta('zp', P + 1); a.rts()
    # ---------------------------------------------------------------- data
    words = [t | (pal << 12) for t in tiles]
    a.label('JTL'); a.db(bytes(w & 0xFF for w in words))
    a.label('JTH'); a.db(bytes(w >> 8 for w in words))
    for v in ('JACT', 'JPEND', 'JRUN', 'JLAST', 'JSHOW', 'JN', 'JFAST', 'JLEN', 'JX0', 'JTRY', 'JID', 'JD'):
        a.label(v); a.db(b'\0')
    for v in ('JCLK', 'JP', 'JT', 'JVA'): a.label(v); a.db(b'\0\0')
    a.label('JSAVE'); a.db(b'\0' * 128)
    a.label('FONT'); a.db(font)
    a.label('CLIPS'); a.db(clipdata)
    a.label('TSAVE')                                           # (not stored on the disc)
    c = a.assemble()
    assert a.labels['TSAVE'] + (NG - nfree) * 32 <= end, hex(a.labels['TSAVE'] + (NG - nfree) * 32)
    return c, a.labels, gs
