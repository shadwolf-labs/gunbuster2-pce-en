"""Vol. 1 extras voice subtitles (Characters / profiles / Sound Gallery; NOTES.md "Vol. 1 extras voice").

The extras program (disc sectors 96-99, CD RAM bank $82 at $8000) plays a voice line with its script commands:
voices are played by the resident clip player $532A (API $4075; the extras' script command $8FCD calls it): number
in zp $73/$74, then JMP $E03C (short clip, $5371) or JMP $E03F (long clip streamed from the disc, $5391). Those
jumps go to RSTUB (resident $7FC0), which goes to the glue only when CD RAM bank $82 is at $8000 and holds the
glue's signature; else exactly the BIOS call as before (story scenes).
Its frame waits: $851E (LDA $853F / BNE / RTS: script 'wait n frames') and $87A5 (LDA $872D / BNE / RTS: the list
loops); its vsync handler ($8524, user vsync hook) counts both variables down.

GLUE (bank $82 $8A03-$8ACA, zero on disc and in every sampled state; was $8B4F until the Outtake Lines list was
found drawing its text there, wiping the glue):
  PLAY  (from RSTUB): file without cues -> AD_PLAY as before. Else map Super RAM bank MBANK at MPR5
        ($A000; bank $84 is there normally - the vsync handler never uses it), CD_READ the package (4 sectors from
        MSEC: master code, cue group, font) unless its magic is there, master CSTART with the file number as id
        (in $F8, zp $F8-$FF saved and put back), AD_PLAY, master CPLAYED, MPR5 back. (CSTART..CPLAYED is PKGPLAY,
        in the package at PBASE, to keep the bank $82 part small.)
  WAITA / WAITB (JMP from $851E / $87A5): the same wait one frame at a time; after each frame the master's CFRAME.
  POLL (resident, after RSTUB; from the AD_STAT polls POLL_AT, loops with no frame wait - e.g. a profile's 2nd line):
        CFRAME once per new frame (System Card frame counter $2241), then AD_STAT as before.
MASTER: tools/clips2.master (the Vol. 2 code, same block format), assembled for this package: the font and CALC are
  copied into the package (FBASE), so nothing else needs mapping. Group = one block per voice file at GBASE.
Box: BG palette 3 (colour 15 = white, set by the master each time; colour 0 = the black backdrop), tiles $700+
(no map or sprite uses tiles $6FF-$7EF on these screens), BAT 32x32 (MWR 0)."""
import os, sys, json, wave
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import clips2, subs1, font6x12

MBANK = 0x7A                     # Super RAM bank $7A: zero on every sampled extras screen (banks $77-$7F)
MSEC = 88                        # package: sectors 88-91 (+ 92-93 cue group 2; empty on the original, outside every file)
NSEC = 4
MBASE, GBASE = 0xC000, 0xE000 - 0x1000   # the package is mapped at MPR6 ($C000-$DFFF): master $C000, cue group $D000
FBASE = 0xCAC0                   # CALC + font inside the package: in the master's padding (master code ends ~$CA4B;
                                 # checked in build) so the cue group has all of $D000-$DFFF (= its 2 sectors)
PBASE = 0xCE80                   # package part of the glue (PKGPLAY; after the font, before the cue group)
GLUE, GLUE_END = 0xBF6D, 0xC000  # glue: bank $83 (second extras program, sectors 100-103, always at MPR5 $A000 in
                                 # the extras): zero on disc, in every sampled state, no code refers to it.
                                 # (Was bank $82 $8B4F, then $8A03: both are the program's kanji glyph buffers
                                 # $894B-$8BCA - the System Card font call EX_GETFNT writes there when the Outtake
                                 # Lines list draws its labels, wiping the glue.)
PROG2_SEC, PROG2_CPU = 100, 0xA000
PROG_SEC, PROG_CPU = 96, 0x8000
WAITA_AT, WAITB_AT = 0x851E, 0x87A5
POLL_AT = (0x92D5, 0x903A)       # AD_STAT polls with no frame wait (JSR $E045): script command 'while the voice plays,
                                 # jump' / 'stop the voice' $9030's wait for quiet (a streamed clip plays on to its end)
VOICENO, WVA, WVB = 0x73, 0x853F, 0x872D   # zp $73/$74 = voice file number (resident loader $52C5)
RES_PLAY, RES_CPLAY = 0x5371, 0x5391   # resident clip player $532A (API $4075): JMP $E03C (short clip) / JMP $E03F
                                 # (long clip, streamed from the disc) -> JMP RSTUB / RSTUB + 4
RSTUB = 0x7FC0                   # resident bank $81 $7FC0-$7FFF: zero on disc and in every sampled state (extras, movies)
RES_SEC, RES_CPU = 64, 0x4000
PV = 0x7FFE                      # (resident byte: last frame count seen by POLL)
RVARS = dict(ZS=0x7FF3, M6=0x7FFB, CQT=0x7FFC)   # glue variables (resident bytes after RSTUB;
                                 # zero on disc and in every sampled state, as the rest of $7FC0-$7FFF)
RMODE = 0x7FFF                   # (resident byte: 0 = AD_PLAY, 1 = AD_CPLAY - set by RSTUB)
SIG = b'G1'                      # glue signature: RSTUB jumps to the glue only when bank $82 holds it
AD_PLAY, AD_CPLAY, CD_READ = 0xE03C, 0xE03F, 0xE009
NID = 200
MAGIC = b'GBV1'                   # package magic (master code at $A000)
TILE0 = 0x700
# screens: box in BAT tiles (col, row, w, h) - the BAT position, measured from the screen with its scroll
SCREENS = {
    'menu':  dict(box=(9, 17, 16, 4)),    # Contents menu: inside the blue window under Quit, between the girls (y 136-167)
    'chars': dict(box=(0, 19, 24, 4)),    # Characters list: under the names, left of the Coach (screen y 152-183)
    'prof':  dict(box=(16, 16, 16, 4)),   # profile: right panel under the data, above the Coach (y 128-159)
    # Sound Gallery: the background layer is only the list window's canvas (title, frame, help = sprites); the
    # scroll registers read back ($3D8/$1B6) are not what the window shows - measured: BAT col 0 = screen x 0,
    # row 11 = y ~95 (captures/v1clip/s14x3.png). The window is empty while the Coach talks (list comes after).
    'sound': dict(box=(3, 11, 26, 4)),
    # Side Story (bath drama, 118): BAT 32x64 (MWR $40), BYR 256 -> rows 32-63 are on screen (all black tile $87);
    # the heads are sprites at y 118-182. Box rows 55-58 = screen y ~184-215. Tiles $700+ hold leftovers here:
    # own tile area $500+ (VRAM $5000-$5BFF zero in every sampled Side Story state, work/v1samp/side_*_vram.bin).
    'side': dict(box=(3, 55, 26, 4), rows=64, tile0=0x500),
    # Outtake Lines list (long menu): the background layer is only the list canvas (BAT 32x32, tiles $40-$27F: 18
    # columns of label bitmaps); backdrop, title, window frame and help are sprites, the window (screen x ~22-232,
    # y ~78-128) a hole in them. The canvas scrolls with the list (BYR $1B6 at Ng01, +16 per entry; BXR $3D8), so the
    # box follows the scroll as Vol. 2's CD-track boxes do (clips2 FOLLOW): box = (screen x, screen y, w, h) in the
    # hole. Measured (box seen at y 66 when aimed at 84 with the first guess, captures/v1x/xa04.png): map line =
    # screen y + BYR - 8, map x = screen x + BXR.
    # Scroll copies: bank $82 $872B = BYR + 1 (the vsync routine's list position; = BYR at the first Ng01 list),
    # bank $83 $BDB0 = $3D8 (the screen's script data; low byte = BXR). The master takes the first whole tile
    # at or after (copy + y) / 8 -> y = wanted screen y - 2. The box (32 px) covers part of the list while it shows.
    'olist': dict(box=(56, 86, 22, 4), follow=True),     # (x 56: right of the list cursor sprite, x ~32-48)
}
FILES = {74: 'menu', 76: 'chars', 79: 'prof', 81: 'prof', 83: 'prof', 85: 'prof', 87: 'prof', 90: 'prof', 114: 'sound',
         93: 'sound', 118: 'side'}   # (93 = Outtake Lines intro: same layout as the Sound Gallery)
# Outtake Lines list clips (long menu; box under the list window)
FILES.update({n: 'olist' for n in (95, 101, 107, 133, 134, 136, 137, 167, 169, 170, 171, 172, 173, 174, 175, 176,
                                   177, 178, 179)})
# cue groups: group 0 rides in the package (sectors MSEC+2, +3); GROUP2 files are in a second group at sectors
# MSEC+4, +5 (92-93, empty on the original), which the master reads (2 sectors to $B000) when one of them starts -
# the long-menu extras (Side Story, Outtake Lines list); the master's group index = sector offset from MSEC+2.
GROUP2 = {118, 95, 101, 107, 133, 134, 136, 137, 167, 169, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179}
TAILS = {85, 87, 90}             # box may stay up to clips2.TAIL frames after the voice (as Vol. 2's answers)
FAST = {76, 85, 87, 90}   # played on a screen that is already up (76/79/81/83 since 2026-12-21: greetings
                                 # start after the fade-in; with the settle wait "I'm Ohta." was up 1/4 s - user report)
FPS = 59.83                       # PC Engine frame rate (measured 2026-12-21: CLK vs ADPCM played, 59.84)
# fades / black screens inside a clip (frames from the clip start, generous): no cue may be shown or hidden in them;
# a cue starting inside is moved after, one ending inside is cut before, else the build stops.
# 74: the 目次 title card fades out and the menu fades in (measured 8-frame steps: card full to ~128, black
# ~136-176, menu full from ~184; work/v1clip_t5.py, captures/v1clip/e*.png)
# 118 (Side Story bath drama, 120 s): the curtain closes from ~6709 frames, black ~6930, おしまい card after
# (work/side_timeline.json, v1x_t12.py; voice start = 413 frames before that log)
# 76: the Characters list fades in while the Coach starts "I'm Ohta." (full from ~+16 frames; captures/v1x/charsgreet)
# 79/81/83 (profile pages) and 114 (Sound Gallery): the voice starts on black and the page fades in over its first
# ~18 frames (captures/v1x/scrstart, 2026-12-21) - no box before 25, then shown at once (NOGAP)
DARK = {74: [(112, 206)], 76: [(0, 22)], 79: [(0, 24)], 81: [(0, 24)], 83: [(0, 24)], 114: [(0, 24)],
        118: [(6600, 7300)]}
NOGAP = {74, 76, 79, 81, 83, 114}   # (74: its first line is after the card fade-out, DARK above)                     # shown as soon as its cue starts (after the fade above), no settle wait - with it
                                 # "I'm Ohta." was up 1/5 s (user report 2026-12-21)

FOLLOW_BYR, FOLLOW_BXR = 0x872B, 0xBDB0   # scroll copies for 'follow' screens (see 'olist')

def geo(name):
    if SCREENS[name].get('follow'):
        x, y, w, h = SCREENS[name]['box']; t0 = SCREENS[name].get('tile0', TILE0)
        return dict(bat=(y - 2) * 256 + x, bsh=5, w=w, h=h, tile0=t0, save=t0 * 16 + w * h * 16, pal=3,
                    modes=(1, 1, 1, 1), tcol=15, follow=1)
    col, row, w, h = SCREENS[name]['box']; t0 = SCREENS[name].get('tile0', TILE0)
    assert col + w <= 32 and row + h <= SCREENS[name].get('rows', 32) and w * h * 2 * 16 <= 0x7F00 - t0 * 16
    return dict(bat=row * 32 + col, bsh=5, w=w, h=h, tile0=t0, save=t0 * 16 + w * h * 16, pal=3,
                modes=(1, 1, 1, 1), tcol=15)

def font_code():
    """CALC (A = ASCII -> A/X = 10 glyph rows) + FONT at FBASE, as subs1."""
    a = Asm(FBASE)
    a.label('CALC')
    a.sec(); a.sbc('imm', 0x20); a.cmp('imm', 0x41); a.bcc('rel', 'C0'); a.sbc('imm', 6)
    a.label('C0'); a.cmp('imm', len(subs1.FCHARS)); a.bcc('rel', 'C1'); a.cla()
    a.label('C1')
    a.sta('abs', 'T'); a.stz('abs', 'T+1')
    a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.sta('abs', 'T+2'); a.lda('abs', 'T+1'); a.sta('abs', 'T+3')
    a.asl('abs', 'T'); a.rol('abs', 'T+1'); a.asl('abs', 'T'); a.rol('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('abs', 'T+2'); a.sta('abs', 'T')
    a.lda('abs', 'T+1'); a.adc('abs', 'T+3'); a.sta('abs', 'T+1')
    a.lda('abs', 'T'); a.clc(); a.adc('imm', '<FONT'); a.pha()
    a.lda('abs', 'T+1'); a.adc('imm', '>FONT'); a.tax(); a.pla(); a.rts()
    a.label('T'); a.db(b'\0' * 4)
    g = font6x12.render('lucon'); a.label('FONT')
    a.db(b''.join(bytes((r << 2) & 0xFC for r in g[c][:subs1.GROWS]) for c in subs1.FCHARS))
    code = a.assemble(); assert FBASE + len(code) <= PBASE, hex(FBASE + len(code))
    return code, a.labels

def glue(xlabel):
    """-> (bank $83 code at GLUE, package code at PBASE, labels). xlabel = RSTUB's 'X' (AD_PLAY or AD_CPLAY as the
    game asked, from RMODE). The package is mapped at MPR6 only by MAP/UNMAP (M6 = the game's bank, put back):
    nothing in the extras' vsync handler ($8524: $853F count, $86BF list scroll, $85A1 palette fade from bank $82
    buffers $91B9-$9279, System Card $E063) reads $C000-$DFFF, and the game's own loader maps Super RAM there too."""
    a = Asm(GLUE)
    MB = MBASE; V = RVARS
    a.db(SIG)
    a.label('PLAY')                                                     # every voice of the extras programs
    a.tii(0x20F8, V['ZS'], 8)                                           # save AD_PLAY's parameters (zp $F8-$FF)
    a.jsr('abs', 'MAP'); a.bcs('rel', 'P3')
    assert MSEC < 256 and MB & 0xFF == 0 and (NSEC * 0x800) & 0xFF == 0
    a.stz('zp', 0xFC); a.stz('zp', 0xFD); a.lda('imm', MSEC); a.sta('zp', 0xFE); a.stz('zp', 0xFF)   # CD_READ the
    a.stz('zp', 0xFA); a.lda('imm', MB >> 8); a.sta('zp', 0xFB); a.stz('zp', 0xF8); a.lda('imm', NSEC * 8); a.sta('zp', 0xF9)   # package
    a.jsr('abs', CD_READ); a.cmp('imm', 0); a.bne('rel', 'P4')
    a.jsr('abs', 'CHK'); a.bcc('rel', 'P4')
    a.label('P3'); a.jsr('abs', PBASE)                                  # PKGPLAY (returns AD_PLAY's A)
    a.pha(); a.jsr('abs', 'UNMAP'); a.pla(); a.rts()
    a.label('P4'); a.jsr('abs', 'UNMAP'); a.tii(V['ZS'], 0x20F8, 8); a.jmp('abs', xlabel)   # no package: as the game
    for lab, var in (('WAITA', WVA), ('WAITB', WVB)):                   # 'JSR WAITx' replaces the 'LDA var' of the
        a.label(lab); a.jsr('abs', 'CFV'); a.lda('abs', var); a.rts()   #  program's wait loops (LDA var / BNE / RTS)
    a.label('CFV'); a.lda('abs', clips2.VCOUNT); a.cmp('abs', PV); a.beq('rel', 'RT')   # new frame (System Card count)?
    a.sta('abs', PV)
    a.phx(); a.phy(); a.jsr('abs', 'MAP'); a.bcc('rel', 'CF2'); a.jsr('abs', MB + 10)   # CFRAME (if the package is there)
    a.label('CF2'); a.jsr('abs', 'UNMAP'); a.ply(); a.plx()
    a.label('RT'); a.rts()
    a.label('UNMAP'); a.lda('abs', V['M6']); a.tam('imm', 0x40); a.rts()
    a.label('MAP'); a.tma('imm', 0x40); a.sta('abs', V['M6']); a.lda('imm', MBANK); a.tam('imm', 0x40)   # (-> CHK)
    a.label('CHK')                                                      # package magic? -> C (A only)
    a.lda('abs', MB); a.cmp('imm', MAGIC[0]); a.bne('rel', 'CK0')
    a.lda('abs', MB + 3); a.cmp('imm', MAGIC[3]); a.bne('rel', 'CK0'); a.rts()   # (equal: C = 1)
    a.label('CK0'); a.clc(); a.rts()
    code = a.assemble(); assert GLUE + len(code) <= GLUE_END, ('glue too big', hex(GLUE + len(code)))
    L = dict(a.labels); L.update(RVARS)
    b = Asm(PBASE)                                                      # PKGPLAY (in the package, mapped)
    b.lda('zp', VOICENO); b.sta('zp', 0xF8); b.lda('zp', VOICENO + 1); b.sta('zp', 0xF9)
    b.jsr('abs', MB + 4)                                                # CSTART (id in $F8/$F9; no cues -> nothing)
    b.tii(V['ZS'], 0x20F8, 8); b.jsr('abs', xlabel); b.pha()            # AD_PLAY / AD_CPLAY as the game asked
    b.jsr('abs', L['CHK']); b.bcc('rel', 'Q5'); b.jsr('abs', MB + 7)    # CPLAYED
    b.label('Q5'); b.pla(); b.rts()
    pcode = b.assemble()
    return code, pcode, L

def cues():
    """{file: [(start, end, lines)]} from script/v1_clip_draft.py + the Whisper segments."""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'script'))
    import v1_clip_draft as V
    root = os.path.join(os.path.dirname(__file__), '..', 'work', 'v1_bvoice')
    out = {}
    for f, name in sorted(FILES.items()):
        fn = os.path.join(root, f'b{f:03d}.wav.novad.asr.json')     # (re-run without the voice filter, asr.py --novad)
        if not os.path.exists(fn): fn = os.path.join(root, f'b{f:03d}.wav.asr.json')
        j = json.load(open(fn, encoding='utf-8'))
        segs = j['segments'] if isinstance(j, dict) else j
        L = V.D[f]; assert len(L) == len(segs), f
        rows = [(i, dict(start=s['start'], end=s['end'])) for i, s in enumerate(segs)]
        with wave.open(os.path.join(root, f'b{f:03d}.wav')) as w: secs = w.getnframes() / w.getframerate()
        g = geo(name); width = (g['w'] * 8 - 8) // 6; maxl = g['h'] // 2
        out[f] = split_cues(rows, L, round(secs * FPS), width, maxl, DARK.get(f, []),
                            tail=clips2.TAIL if f in TAILS or name == 'olist' else 0,
                            audio=os.path.join(root, f'b{f:03d}.wav'))
    return out

def split_cues(rows, L, vlen, width, maxl, dark=(), tail=0, audio=None):
    """Cue breaks are set by hand in the draft ('|'); each piece must fit the box. A row's time is shared by its
    pieces in proportion to their length; then the usual gap / end guard / short-cue stretch (clips2.cues_for)."""
    import snap                                       # row times fitted to the speech, boxes cut at pauses
    sp = snap.speech(audio); out = []; prev_e = 0.0
    rl = [(i, r) for i, r in rows if L[i] and L[i][1]]   # (None, or (Japanese, None): no subtitle)
    for k, (i, r) in enumerate(rl):
        pieces = [p.strip() for p in L[i][1].split('|')]
        ls = []
        for p in pieces:
            lines = [l.strip() for l in p.split('/')] if '/' in p else clips2.wrap(p, width)
            assert len(lines) <= maxl and all(len(l) <= width for l in lines), (p, lines, width)
            ls.append(lines)
        if sp:
            hi = rl[k + 1][1]['start'] + 0.2 if k + 1 < len(rl) else 1e9
            rs, re_ = sp.fit_row(r['start'], r['end'], prev_e + 0.02, hi); prev_e = re_
            for (a2, b2), lines in zip(sp.split(rs, re_, [len(p.replace('/', ' ')) for p in pieces]), ls):
                out.append([round(a2 * FPS), round(b2 * FPS), lines])
            continue
        s = round(r['start'] * FPS); e = round(r['end'] * FPS); tot = sum(len(p.replace('/', ' ')) for p in pieces); t = s
        for p, lines in zip(pieces, ls):
            d = round((e - s) * len(p.replace('/', ' ')) / tot); out.append([t, t + d, lines]); t += d
    out.sort()
    lim = vlen - clips2.GUARD + tail
    for k in range(len(out) - 1):
        if out[k][1] > out[k + 1][0] - clips2.GAP: out[k][1] = out[k + 1][0] - clips2.GAP
    out = [c for c in out if c[0] < lim - 20]
    for c in out:
        for a, b in dark:
            if c[0] <= b and c[1] >= a:
                if c[0] >= a or a - 1 - c[0] < 45: c[0] = b + 1       # (too little time before it: after it)
                else: c[1] = a - 1
    for k, c in enumerate(out):
        nxt = out[k + 1][0] - clips2.GAP if k + 1 < len(out) else lim
        nxt = min([nxt] + [a - 1 for a, _ in dark if a > c[0]])
        c[1] = min(max(c[1], c[0] + 45), nxt, lim)
        assert not any(c[0] <= b and c[1] >= a for a, b in dark), ('cue touches a fade', c)
        assert k == 0 or out[k - 1][1] < c[0], ('cues overlap', out[k - 1], c)
    import mindur                                                     # at least 1 s on screen where possible
    def join(x, y):
        m = clips2.wrap(' '.join(x) + ' ' + ' '.join(y), width); return m if len(m) <= maxl else None
    out = mindur.lengthen(out, lim, clips2.GAP, lambda s, e: e <= lim and not any(s <= b and e >= a for a, b in dark),
                          join, tag='v1 clip', minf=mindur.CLIPMIN, lag=60, lead=50)   # (76: the line after the fade
    clips2.read_time(out, lim, clips2.GAP, dark)
    for c in out: assert c[1] - c[0] >= 24, c                       #  pushes the next one ~1 s)
    return [tuple(c) for c in out]

def rstub(play, cfv=0x8000):
    """Resident stub (bank $81 $7FC0): the clip player's AD_PLAY (RSTUB) / AD_CPLAY (RSTUB + 4) -> the glue when the
    extras run (bank $82 at MPR4 and the glue's signature in the bank at MPR5), else the BIOS call as before.
    POLL: the extras' AD_STAT polls (POLL_AT) -> CFV, then AD_STAT."""
    r = Asm(RSTUB)
    r.lda('imm', 0); r.bra('rel', 'C')                           # RSTUB: short clip
    r.lda('imm', 1)                                              # RSTUB + 4: long clip
    r.label('C'); r.sta('abs', RMODE)
    r.tma('imm', 0x10); r.cmp('imm', 0x82); r.bne('rel', 'X')    # extras program (bank $82 at $8000)?
    for i in range(len(SIG)): r.lda('abs', GLUE + i); r.cmp('imm', SIG[i]); r.bne('rel', 'X')
    r.jmp('abs', play)
    r.label('X'); r.lda('abs', RMODE); r.bne('rel', 'XC'); r.jmp('abs', AD_PLAY)
    r.label('XC'); r.jmp('abs', AD_CPLAY)
    r.label('POLL'); r.jsr('abs', cfv); r.jmp('abs', 0xE045)
    rs = r.assemble(); assert RSTUB + len(rs) <= min(RVARS.values()), hex(RSTUB + len(rs))
    assert max(RVARS.values()) < PV and RVARS['ZS'] + 8 <= RVARS['M6']
    return rs, r.labels

def build():
    """-> (package bytes for sectors MSEC.., glue bytes, [(disc offset, bytes)] program patches, report)."""
    fc, fl = font_code()
    rs, rl = rstub(0x8000)                                       # (pass 1: only its X label is needed)
    gl, pcode, gll = glue(rl['X'])
    x = rl['X']; rs, rl = rstub(gll['PLAY'], gll['CFV']); assert rl['X'] == x
    assert FBASE + len(fc) <= PBASE and PBASE + len(pcode) <= GBASE, 'font / package glue overlap'
    save = (clips2.MBASE, clips2.GBASE, clips2.CLIP_ID, clips2.NID, clips2.MAGIC, clips2.FOLLOW, clips2.CD_BYR, clips2.CD_BXR)
    try:
        clips2.MBASE, clips2.GBASE, clips2.CLIP_ID, clips2.NID, clips2.MAGIC = MBASE, GBASE, 0xF8, NID, MAGIC
        clips2.FOLLOW, clips2.CD_BYR, clips2.CD_BXR = True, FOLLOW_BYR, FOLLOW_BXR
        cs = cues(); grps = {}
        for f, c in cs.items():
            g = geo(FILES[f]); g['fast'] = f in FAST or FILES[f] == 'olist'   # (list already up when its clips play)
            g['nogap'] = f in NOGAP
            g['tail'] = f in TAILS or FILES[f] == 'olist'                       # (screen waits for a choice after it)
            k = 2 if f in GROUP2 else 0
            grps[k] = grps.get(k, b'') + clips2.block(f, g, c)
        grps = {k: clips2.GMAGIC + bytes([k]) + b + bytes(24) for k, b in grps.items()}
        for k, gr in grps.items(): assert len(gr) <= 0x1000, ('cue group too big', k, hex(len(gr)))
        idtab = [(2 if f in GROUP2 else 0) if f in cs else 0xFF for f in range(NID)]
        mcode, ml = clips2.master(idtab, MSEC + 2, {'CALC': fl['CALC']}, {'CQT': gll['CQT']})
        assert ml['IDTAB'] + NID <= FBASE and FBASE + len(fc) <= GBASE, 'master / font overlap'
        assert not any(mcode[FBASE - MBASE:]), 'font would overwrite master code'
    finally:
        clips2.MBASE, clips2.GBASE, clips2.CLIP_ID, clips2.NID, clips2.MAGIC, clips2.FOLLOW, clips2.CD_BYR, clips2.CD_BXR = save
    pkg = bytearray((NSEC + (2 if 2 in grps else 0)) * 0x800)       # (+ group 2 = sectors MSEC+4.., read by the master)
    pkg[0:len(mcode)] = mcode
    o = GBASE - MBASE; pkg[o:o + len(grps[0])] = grps[0]
    if 2 in grps: o = NSEC * 0x800; pkg[o:o + len(grps[2])] = grps[2]
    o = FBASE - MBASE; pkg[o:o + len(fc)] = fc
    o = PBASE - MBASE; assert not any(pkg[o:o + len(pcode)]); pkg[o:o + len(pcode)] = pcode
    def off(cpu): return PROG_SEC * 2048 + cpu - PROG_CPU
    def off2(cpu): return PROG2_SEC * 2048 + cpu - PROG2_CPU
    def roff(cpu): return RES_SEC * 2048 + cpu - RES_CPU
    patches = [(off2(GLUE), gl), (roff(RSTUB), rs),
               (roff(RES_PLAY), bytes([0x4C, RSTUB & 0xFF, RSTUB >> 8])),
               (roff(RES_CPLAY), bytes([0x4C, (RSTUB + 4) & 0xFF, (RSTUB + 4) >> 8])),
               *[(off(at), bytes([0x20, rl['POLL'] & 0xFF, rl['POLL'] >> 8])) for at in POLL_AT],
               (off(WAITA_AT), bytes([0x20, gll['WAITA'] & 0xFF, gll['WAITA'] >> 8])),   # JSR (was LDA $853F)
               (off(WAITB_AT), bytes([0x20, gll['WAITB'] & 0xFF, gll['WAITB'] >> 8]))]   # JSR (was LDA $872D)
    return bytes(pkg), patches, cs, gll

def apply(data):
    """Patch a Vol. 1 track-2 image (bytearray of 2048-byte sectors) in place; returns the report."""
    pkg, patches, cs, gll = build()
    p = MSEC * 2048; assert not any(data[p:p + len(pkg)]), 'package sectors not empty'; data[p:p + len(pkg)] = pkg
    def off(cpu): return PROG_SEC * 2048 + cpu - PROG_CPU
    orig = {off(WAITA_AT): b'\xad\x3f\x85', off(WAITB_AT): b'\xad\x2d\x87', **{off(at): b'\x20\x45\xe0' for at in POLL_AT},
            RES_SEC * 2048 + RES_PLAY - RES_CPU: b'\x4c\x3c\xe0', RES_SEC * 2048 + RES_CPLAY - RES_CPU: b'\x4c\x3f\xe0'}
    for o, b in patches:
        if o in orig: assert bytes(data[o:o + 3]) == orig[o], hex(o)
        else: assert not any(data[o:o + len(b)]), ('area not empty', hex(o))
        data[o:o + len(b)] = b
    return cs

if __name__ == '__main__':
    pkg, patches, cs, gll = build()
    print('glue', hex(GLUE), len(patches[0][1]), 'bytes; labels', {k: hex(v) for k, v in gll.items() if k in ('PLAY', 'WAITA', 'WAITB')})
    for f, c in cs.items():
        print(f, FILES[f])
        for s, e, lines in c: print(f'   {s:5d}-{e:5d}  ' + ' / '.join(lines))
