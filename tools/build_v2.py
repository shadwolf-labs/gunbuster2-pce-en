"""Build a Vol. 2 test disc: English font + screen text + voice subtitles (tools/subs2.py).
Writes work/test/<name>.bin/.cue (copy of work/orig/vol2.bin; never touches work/orig) and work/test/<name>_cues.json.
- boot record: load 18 sectors from sector 94 (94-95 empty on the original) to $3000, start $3000: copier puts the engine
  blob into CD RAM bank $85 at subs2.BASE, then JMP $4000 as the original boot did.
- program: 27-byte stub at $4BC1 (subs2.stub); main loop $7C1F JSR $7D49 -> JSR F; scene player's vsync wait
  $7C24 JSR $E07B -> JSR F (FRAME tells them apart by the return address).
- file 1 (scene player, sectors 128-131): JSR $E03F at $9FAD -> JSR V.
- each voice clip with subtitles: one cue block in a sector appended to the picture file played before it
  (stream directory count + 1); only into a sector no directory entry uses.
RULES enforced (build stops): every cue ends >= GUARD frames before its voice ends; cues do not overlap; a block fits
in $600 bytes; no cue is shown/changed/cleared within MARGIN frames of a dark/fade interval of its clip
(work/v2_fades.json from tools/fademap2.py; cues spanning one are split at a word break, impossible ones refused).
Usage: python -X utf8 tools/build_v2.py [name]"""
import os, sys, json, shutil, re
ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(ROOT, 'script'))
from asm import Asm
import subs2, cast2, menu2, cdsector, insert_text, v2voice, clips2

TRACK2_LBA = 47 * 75 + 65
# the disc's second copy of the data track (track 42, sector for sector the same as track 2 - checked against the
# Redump image): the game reads some files from it (Vol. 1: the extras program is reloaded from it in Outtake Lines),
# so every changed sector is written to both copies.
COPY_LBA = (41 * 60 + 3) * 75 + 41
BOOT_SECTOR, BOOT_ADDR = 94, 0x3000    # 2 boot sectors (94-95, empty on the original) land at $3000-$3FFF
CAST_SECTOR = 93                       # cast-card code (tools/cast2.py): read by the boot code with CD_READ to its place
FPS = 59.68                      # frames per second of the extracted voice files (16 kHz) as played: 16.04 kHz, 59.83 Hz
GUARD = 12                       # frames between a cue's end and the end of its voice
GAP = 3                          # frames between two cues
MARGIN = 10                      # frames kept clear before and after each dark/fade interval
MINCUE = 24                      # shortest cue (frames)
DROPPED = []                     # cues that cannot be shown outside a dark interval (left out)
STRICT = '--strict' in sys.argv   # stop the build instead
FLASH = 6                        # dark runs this short are flashes in an animation: cues stay on through them
MAXLINES, WIDTH = 4, 37
STREAM_DIR = 131 * 2048 + 0x337

def boot_sector(blob, cast=b'', cglue=b''):
    a = Asm(BOOT_ADDR)
    a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.tii('BLOB', subs2.BASE, len(blob))
    if cglue: a.tii('CGLUE', clips2.GLUE, len(cglue))          # extras voice-clip glue (tools/clips2.py)
    if cast:                                                   # opening cast-card names (tools/cast2.py): sector 93
        clips2.cd_read(a, 'CSL', 'CSH', cast2.CBASE, 'CSX', 'CST', len(cast))
        a.label('CSX')
    a.lda('imm', 0x84); a.tam('imm', 0x40)
    a.jmp('abs', 0x4000)
    a.label('CSL'); a.db(bytes([CAST_SECTOR & 0xFF])); a.label('CSH'); a.db(bytes([CAST_SECTOR >> 8]))
    a.label('CST'); a.db(b'\0')
    a.label('BLOB'); a.db(blob)
    a.label('CGLUE'); a.db(cglue)
    out = a.assemble(); assert len(out) <= 4096, len(out)
    return out + bytes(4096 - len(out))

def wrap(text, width=WIDTH):
    text = text.replace('…', '...').replace('’', "'").replace('—', '-').replace('“', '"').replace('”', '"')
    assert all(32 <= ord(c) < 0x7B for c in text), text
    lines = []; cur = ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width: lines.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    if cur: lines.append(cur)
    return lines

def split_text(lines, frac):
    """Split a cue's text at the word break nearest to `frac` of its length, preferring . ! ? , ; : - ... breaks
    within +-25 % of the length. Returns (first words, rest) as strings (either may be empty)."""
    words = ' '.join(lines).split(); total = len(' '.join(words))
    if len(words) < 2: return (' '.join(words), '') if frac >= 0.5 else ('', ' '.join(words))
    best = None; pos = 0
    for k in range(1, len(words)):
        pos += len(words[k - 1]) + (1 if k > 1 else 0)
        d = abs(pos / total - frac)
        punct = words[k - 1][-1] in '.!?,;:-'
        score = d - (0.25 if punct else 0)
        if best is None or score < best[0]: best = (score, k)
    k = best[1]; return ' '.join(words[:k]), ' '.join(words[k:])

DARK_SCENES = {742: [(0, 667)]}  # dark intervals that are a pitch-dark scene with speech, not a transition: cues may be
                                 # shown inside (no disc access during the voice: work/v2_cdlog.jsonl), not across its edges

def dark_rules(vfile, dark):
    """[(a, b, kind)]: 'flash' (<= FLASH frames: cues stay on through it, no cue edge on its black frames), 'dark'
    (no cue edge within MARGIN; spanning cues split). A pitch-dark scene counts only by its edges (start, end)."""
    out = []
    scenes = DARK_SCENES.get(vfile, [])
    for a, b in dark:
        sc = [x for x in scenes if x[0] <= a and b <= x[1] or a <= x[0] and x[1] <= b]
        if sc:
            if a > 0: out.append((a, a, 'dark'))
            out.append((b, b, 'dark'))
        elif b - a + 1 <= FLASH: out.append((a, b, 'flash'))
        else: out.append((a, b, 'dark'))
    return out

def apply_dark(vfile, out, dark, lim, loads=()):
    """Black-screen rule: no cue may be shown, changed or cleared inside a dark interval (+MARGIN). A cue overlapping
    one is trimmed; one spanning one is split at a word break into a part before and a part after.
    Flashes (a few black frames inside an animation): cues follow the speech and stay on; only their start/end is
    moved off the black frames themselves."""
    rules = dark_rules(vfile, dark) + [(a, b, 'load') for a, b in loads]
    hard = [(a - MARGIN, b + MARGIN) for a, b, kind in rules if kind == 'dark']
    for _ in range(6):                             # loads and darks can push a cue into each other: repeat
        before_pass = [list(c) for c in out]
        out = _dark_pass(vfile, out, rules, hard, lim)
        if out == before_pass: break
    def allowed(s, e):
        return e <= lim and not [1 for a, b, kind in rules if (kind in ('flash', 'load') and (a <= s <= b or a <= e <= b))
                                 or (kind == 'dark' and not (e < a - MARGIN or s > b + MARGIN))]
    def join(x, y):
        m = wrap(' '.join(x) + ' ' + ' '.join(y)); return m if len(m) <= MAXLINES else None
    import mindur                                                      # at least 1 s on screen where possible
    out = mindur.lengthen(sorted(out), lim, GAP, allowed, join, tag=vfile)
    ok = []
    for s, e, lines in out:                                            # final proof
        bad = [(a, b, kind) for a, b, kind in rules if (kind in ('flash', 'load') and (a <= s <= b or a <= e <= b))
               or (kind == 'dark' and not (e < a - MARGIN or s > b + MARGIN))]
        if bad:                                                        # refused (reported), never shown
            DROPPED.append((vfile, s, e, bad[0][0], bad[0][1], ' '.join(lines))); continue
        assert e <= lim and e - s >= MINCUE and len(lines) <= MAXLINES, (vfile, s, e, lines)
        ok.append([s, e, lines])
    for (s1, e1, _), (s2, e2, _) in zip(ok, ok[1:]): assert e1 < s2, (vfile, e1, s2)
    return ok
    return out

def _dark_pass(vfile, out, rules, hard, lim):
    for a, b, kind in rules:
        if kind == 'load':                         # Vol. 1 chunk load: the engine can't run there, so no cue may
            res = []; k = 0                        # start or end inside; it may stay on across (visibility only)
            while k < len(out):
                s, e, lines = out[k]; s0, e0 = s, e; k += 1
                if s < a and a <= e <= b:                      # ends during the load: trim, or keep it on across
                    room = (k >= len(out) or out[k][0] > b + 1 + GAP) and not [1 for ha, hb in hard if ha <= b + 1 and hb >= a]
                    e = a - 1 if a - 1 - s >= MINCUE and not (room and b + 1 - e < e - a) else b + (1 if room and a - 1 - s >= MINCUE else 15)
                pe = res[-1][1] if res else 0
                if a <= s <= b and a > 0 and s - a < b - s and a - 1 - pe >= 0 and (not res or a - 1 - GAP - res[-1][0] >= 45) \
                        and not [1 for ha, hb in hard if ha <= a <= hb + 1]:
                    s = a - 1                                  # nearer to the start of the load: shown just before it
                    if res and res[-1][1] > s - GAP: res[-1][1] = s - GAP
                if a <= s <= b:                                # said during the load: show it right after, together
                    n = 1                                      # with the next lines said there (box permitting)
                    while k < len(out) and a <= out[k][0] <= b and len(lines) + len(out[k][2]) <= MAXLINES:
                        lines = lines + out[k][2]; e = max(e, out[k][1]); k += 1; n += 1
                    s = b + 1; e = max(e, s + 45 + 30 * (n - 1))
                if res and s < res[-1][1] + GAP:               # keep the order: after the previous one
                    s = res[-1][1] + GAP; e = max(e, s + 45)
                cap = min([lim] + [ha - 1 for ha, hb in hard if ha > s0 and ha - 1 >= s])   # never into a dark
                e = min(e, cap)
                if e - s >= MINCUE: res.append([s, e, lines])
                else:
                    DROPPED.append((vfile, s0, e0, a, b, ' '.join(lines)))
                    if STRICT: raise SystemExit(f'REFUSED movie {vfile}: cue "{" ".join(lines)}" lost in load {a}-{b}')
            out = res; continue
        if kind == 'flash':
            res = []
            for s, e, lines in out:
                if a <= s <= b: s = b + 1
                if a <= e <= b: e = a - 1
                if e - s >= MINCUE or e < a or s > b: res.append([s, e, lines])
                else: raise SystemExit(f'REFUSED voice {vfile}: cue "{" ".join(lines)}" squeezed by flash {a}-{b}')
            out = res; continue
        a -= MARGIN; b += MARGIN; res = []
        for k, (s, e, lines) in enumerate(out):
            if e < a or s > b: res.append([s, e, lines]); continue
            nxt = out[k + 1][0] - GAP if k + 1 < len(out) else lim
            before = a - 1 - s; after = e - (b + 1)
            if before >= MINCUE and after >= MINCUE:                   # spans the dark: split the text
                t1, t2 = split_text(lines, before / (before + after))
                if t1: res.append([s, a - 1, wrap(t1)])
                if t2: res.append([b + 1, e, wrap(t2)])
                if not (t1 and t2): print(f'  voice {vfile}: cue split around dark {a}-{b} kept one side only')
            elif before >= MINCUE: res.append([s, a - 1, lines])
            elif after >= MINCUE: res.append([b + 1, e, lines])
            elif min(b + 46, nxt) - (b + 1) >= MINCUE and s <= b:      # short line said across the fade: show it
                res.append([b + 1, min(b + 46, nxt), lines])           # just after, while it is still heard
            else:
                DROPPED.append((vfile, s, e, a, b, ' '.join(lines)))
                if STRICT: raise SystemExit(f'REFUSED voice {vfile}: cue {s}-{e} "{" ".join(lines)}" lies in dark/fade '
                                            f'{a}-{b} (needs >= {MINCUE} frames outside it)')
        out = res
    return out

# Voices whose scene loads the picture before them with its own fixed sector count (battle scenes; found
# 2026-12-20: the appended cue sector is never read - checked in the game for 428 and 451), so their block must go
# into the free tail of the picture's first sector (header mode).
HDR_ONLY = {495, 428, 451, 556, 654, 694, 862}

def cues_for_voice(vfile, rows, D, vlen_frames, dark=(), loads=()):
    """[(start, end, [lines])] in frames from voice start; long lines split into several cues by length."""
    out = []
    subrows = []
    for i, r in rows:
        v = D.get(i)
        if v and len(v) > 3 and v[3]:                               # own sub-timings: [(start s, end s, English)]
            subrows += [(i, dict(start=a, end=b), (None, en)) for a, b, en in v[3]]
        elif v and v[1]: subrows.append((i, r, v))
    for i, r, v in subrows:
        lines = wrap(v[1]); s = round(r['start'] * FPS); e = round(r['end'] * FPS)
        chunks = [lines[k:k + MAXLINES] for k in range(0, len(lines), MAXLINES)]
        tot = sum(len(' '.join(c)) for c in chunks); t = s
        for c in chunks:
            d = round((e - s) * len(' '.join(c)) / tot); out.append([t, t + d, c]); t += d
    out.sort()
    for k in range(len(out) - 1):                                   # no overlap: cut the earlier cue
        if out[k][1] > out[k + 1][0] - GAP: out[k][1] = out[k + 1][0] - GAP
    lim = vlen_frames - GUARD
    for k, c in enumerate(out):                                     # last words of a voice: shown a little early, for 1 s
        if lim - 30 <= c[0] < lim + GUARD and (k == 0 or out[k - 1][0] < lim - 120): c[0] = lim - 60; c[1] = lim
    for x, y in zip(out, out[1:]): x[1] = min(x[1], y[0] - GAP)
    out = [c for c in out if c[0] < lim - 30]
    for k, c in enumerate(out):                                     # short cue: stretch to 45 frames if room
        nxt = out[k + 1][0] - GAP if k + 1 < len(out) else lim
        c[1] = min(max(c[1], c[0] + 45), nxt, lim)
    k = 0
    while k < len(out):                                             # still too short: merge into the next cue
        c = out[k]
        if c[1] - c[0] < 30 and k + 1 < len(out):
            merged = wrap(' '.join(c[2]) + ' ' + ' '.join(out[k + 1][2]))
            if len(merged) <= MAXLINES: out[k + 1][0] = c[0]; out[k + 1][2] = merged; del out[k]; continue
        k += 1
    for c in out: assert c[1] - c[0] >= 12, (vfile, c)
    return apply_dark(vfile, out, dark, lim, loads)

HOLD = 90      # 1.5 s
def linger(vfile, cues, lim, dark=(), loads=()):
    """User's rule (2026-12-24): a subtitle starts and stops with the voice. Only a line whose voice is so short that it would
    just flash by is held to HOLD frames - never into the next line, a dark / fade, a disc read (Vol. 1) or the voice file's end."""
    rules = dark_rules(vfile, dark)
    for k, c in enumerate(cues):
        if c[1] >= 0xFF00: continue                                # hidden by the movie's end
        top = min(lim, cues[k + 1][0] - GAP if k + 1 < len(cues) else lim)
        for e in range(min(top, c[0] + HOLD), c[1], -1):
            if [1 for a, b in loads if a <= e <= b]: continue
            if not [1 for a, b, kd in rules if (a <= e <= b if kd == 'flash' else c[0] <= b + MARGIN and e >= a - MARGIN)]: c[1] = e; break
    return cues

def block(key, cues):
    head = bytearray(b'GBS1' + bytes(key) + bytes([len(cues), 0])); texts = bytearray()
    toff = 8 + 6 * len(cues)
    for s, e, lines in cues:
        head += s.to_bytes(2, 'little') + e.to_bytes(2, 'little') + (toff + len(texts)).to_bytes(2, 'little')
        texts += '\r'.join(lines).encode('ascii') + b'\0'
    b = bytes(head + texts); assert len(b) <= subs2.BATSAVE, (key, len(b))
    return b + bytes(2048 - len(b))

def main(name='vol2_subA'):
    os.makedirs(os.path.join(ROOT, 'work', 'test'), exist_ok=True)
    dst = os.path.join(ROOT, 'work', 'test', name + '.bin')
    shutil.copyfile(os.path.join(ROOT, 'work', 'orig', 'vol2.bin'), dst)
    cue = open(os.path.join(ROOT, 'work', 'orig', 'vol2.cue')).read().replace('vol2.bin', name + '.bin')
    open(os.path.join(ROOT, 'work', 'test', name + '.cue'), 'w').write(cue)
    data = bytearray(open(os.path.join(ROOT, 'work', 'orig', 'vol2_track02.bin'), 'rb').read()); orig = bytes(data)
    r = subs2.build()
    # boot + program patches
    assert not any(data[BOOT_SECTOR * 2048:(BOOT_SECTOR + 2) * 2048])
    cblob, cpatch = cast2.build(orig, r['labels'])
    assert cast2.CBASE + len(cblob) <= clips2.GLUE, hex(cast2.CBASE + len(cblob))
    # resident areas in bank $85 ($C000 view) must not overlap: cast code, cast line buffer, clip glue, subtitle blob
    areas = sorted([(cast2.CBASE, cast2.CBASE + len(cblob), 'cast code'), (cast2.LBUF, cast2.LBUF + 160, 'cast line buffer'),
                    (clips2.GLUE, 0xD563, 'clip glue'), (subs2.BASE, 0xE000, 'subtitle blob')])
    for (a0, a1, n0), (b0, b1, n1) in zip(areas, areas[1:]): assert a1 <= b0, ('overlap', n0, hex(a1), n1, hex(b0))
    import v2_clip_draft as VC                                        # extras voice clips (tools/clips2.py)
    crows = json.load(open(os.path.join(ROOT, 'work', 'v2_clip_rows.json'), encoding='utf-8'))
    cclips = json.load(open(os.path.join(ROOT, 'work', 'v2_clips', 'clips.json')))
    cglue, cgl, csecs, creport = clips2.build(r['labels'], crows, VC.D, cclips, clips2.JANKEN)
    for sec, b in csecs.items():
        assert not any(orig[sec * 2048:(sec + 1) * 2048]), sec              # only sectors empty on the original
        data[sec * 2048:(sec + 1) * 2048] = b
    L0 = r['stub_labels']
    for addr, old, new in ((0x52FD, bytes([0x4C, 0x3C, 0xE0]), bytes([0x4C]) + L0['V'].to_bytes(2, 'little')),
                           (0x531D, bytes([0x4C, 0x3F, 0xE0]), bytes([0x4C]) + L0['V'].to_bytes(2, 'little')),
                           (0x7E2E, bytes([0x20, 0x7B, 0xE0]), bytes([0x20]) + L0['F'].to_bytes(2, 'little'))):
        o = 96 * 2048 - 0x4000 + addr; assert data[o:o + 3] == old, hex(addr); data[o:o + 3] = new
    for o, var in clips2.PROGWAIT_AT:                                  # extras programs' frame waits -> stub F
        assert data[o:o + 5] == bytes([0xA9, 0x01, 0x8D]) + var.to_bytes(2, 'little'), hex(o)
        data[o:o + 5] = bytes([0x20]) + L0['F'].to_bytes(2, 'little') + bytes([0x60, 0xEA])
    if clips2.JANKEN:                                                   # Battle of Janken's frame waits -> glue JWAIT
        for w in clips2.JANKEN_WAITS:
            o = clips2.JANKEN_FILE_SEC * 2048 + w - 0x8000
            assert data[o:o + 3] == bytes([0x20, 0x7B, 0xE0]), hex(w)
            data[o:o + 3] = bytes([0x20]) + (clips2.GLUE + 6).to_bytes(2, 'little')
        for w in clips2.JANKEN_LOOPS:
            o = clips2.JANKEN_FILE_SEC * 2048 + w - 0x8000; assert data[o:o + 4] == bytes.fromhex('a585d0fc'), hex(w)
            data[o:o + 4] = bytes([0x20]) + (clips2.GLUE + 18).to_bytes(2, 'little') + b'\xea'
        o = clips2.JANKEN_FILE_SEC * 2048 + clips2.JANKEN_LOOP2 - 0x8000; assert data[o:o + 6] == bytes.fromhex('a5850586d0fa')
        data[o:o + 6] = bytes([0x20]) + cgl['JLOOP2'].to_bytes(2, 'little') + b'\xea' * 3
    for w, lab in zip(clips2.CHARS_FONT_CALLS if os.environ.get('NOCF') != '1' else [], ('H12', 'H16')):  # Characters program's own font calls -> glue
        o = 224 * 2048 + w - 0x8000; assert data[o:o + 3] == bytes([0x20, 0x60, 0xE0]), hex(w)
        data[o:o + 3] = bytes([0x20]) + L0['F'].to_bytes(2, 'little')     # (stub F maps bank $85; CLIPF -> lab)
    F = L0['F'].to_bytes(2, 'little')                                 # CD-audio hooks in file 4 (tools/clips2.py)
    def f4(addr, old, new):
        o = 224 * 2048 + addr - 0x8000; old = bytes.fromhex(old); new = bytes.fromhex(new.replace('FF', F.hex()))
        assert data[o:o + len(old)] == old and len(new) == len(old), hex(addr); data[o:o + len(new)] = new
    f4(clips2.CD_LIST_PLAYS[0] - 12, '48a95aa2ab20ac97fabdec83201794', '48a95aa2ab20ac97fabcec8320FF')    # Y = track
    f4(clips2.CD_LIST_PLAYS[1] - 12, '48a95aa2ab20ac9768186 91a201794'.replace(' ', ''), '18691a48a95aa2ab20ac977a20FF')
    f4(clips2.CD_SCRIPT_PLAY, '20ea972078406 0'.replace(' ', ''), '20FF60eaeaea')
    f4(clips2.CD_WAITLOOP, 'ad9588d0fb60', '20FF60eaea')
    f4(clips2.CD_SUBQ_CALL, '201ee0', '20FF')
    o = clips2.PROGPOLL[1]; assert data[o:o + 6] == bytes([0x20, 0x45, 0xE0, 0xAA, 0xF0, 0x17]), hex(o)
    data[o:o + 3] = bytes([0x20]) + L0['F'].to_bytes(2, 'little')
    data[BOOT_SECTOR * 2048:(BOOT_SECTOR + 2) * 2048] = boot_sector(r['blob'], cblob, cglue)
    assert not any(orig[CAST_SECTOR * 2048:(CAST_SECTOR + 1) * 2048]) and len(cblob) <= 2048
    data[CAST_SECTOR * 2048:CAST_SECTOR * 2048 + len(cblob)] = cblob
    gs = subs2.GSEC * 2048; assert clips2.GLUE + len(cglue) <= subs2.BASE and not any(orig[gs:gs + 2048]) and not any(data[gs:gs + 2048])
    data[gs:gs + len(cglue)] = cglue                                  # read again after the save menu (subs2 GBACK)
    assert data[2048:2056] == bytes([0, 0, 96, 16, 0, 0x40, 0, 0x40])
    data[2048:2056] = bytes([0, 0, BOOT_SECTOR, 18]) + BOOT_ADDR.to_bytes(2, 'little') * 2
    res = 96 * 2048 - 0x4000; a, code = r['stub']; L = r['stub_labels']
    assert data[res + a:res + a + 2] == bytes([0xA9, 0x1A])                # LDA #<$2E1A (glyph routine tail)
    data[res + a:res + a + len(code)] = code
    assert data[res + 0x7C1F:res + 0x7C22] == bytes([0x20, 0x49, 0x7D])
    data[res + 0x7C1F:res + 0x7C22] = bytes([0x20]) + L['F'].to_bytes(2, 'little')
    assert data[res + 0x7C24:res + 0x7C27] == bytes([0x20, 0x7B, 0xE0])
    data[res + 0x7C24:res + 0x7C27] = bytes([0x20]) + L['F'].to_bytes(2, 'little')
    b = subs2.SAVE_BACK; assert data[res + b:res + b + 3] == bytes([0x20]) + subs2.SAVE_BACK_ORIG.to_bytes(2, 'little')
    data[res + b:res + b + 3] = bytes([0x20]) + L['F'].to_bytes(2, 'little')
    b = subs2.BOOT_BACK; assert data[res + b:res + b + 3] == bytes([0x9C, 0xB0, 0x39])            # STZ $39B0
    data[res + b:res + b + 3] = bytes([0x20]) + L['F'].to_bytes(2, 'little')
    p = 128 * 2048 + (0x9FAD - 0x8000); assert data[p:p + 3] == bytes([0x20, 0x3F, 0xE0])
    data[p:p + 3] = bytes([0x20]) + L['V'].to_bytes(2, 'little')
    # screen text
    data = bytearray(insert_text.build(2, bytes(data), log=lambda *x: None)[0])
    for o, b in (cpatch if os.environ.get('NOCAST') != '1' else []): data[o:o + len(b)] = b   # cast cards (file 2 is not touched by insert_text)
    mpatch, _ = menu2.build(orig)                                  # main menu pages (pictures, tools/menu2.py)
    for o, b in mpatch: data[o:o + len(b)] = b
    import xpics                                                   # extras-screen pictures (tools/xpics.py)
    for o, b in xpics.build(orig): data[o:o + len(b)] = b
    import bkwarn                                                  # backup-full / wrong-card screens (tools/bkwarn.py)
    for o, b in bkwarn.build(orig, 2):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import savemenu                                                # save menu (tools/savemenu.py)
    for o, b in savemenu.build(orig, 2):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import v2title                                                 # title logo captions (tools/v2title.py)
    for o, b in v2title.build(orig):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import v2logo                                                  # title logo in English (tools/v2logo.py)
    for o, b in v2logo.build(bytes(data)): data[o:o + len(b)] = b   # (on top of v2title: shares record 4)
    import rhsoft                                                  # Riverhill Soft screens ending the opening (tools/rhsoft.py)
    for o, b in rhsoft.build(orig):
        assert data[o:o + len(b)] == orig[o:o + len(b)] or not any(orig[o:o + len(b)][len(b) - 64:]); data[o:o + len(b)] = b
    import credits2                                                # staff credit rolls F003 / F006 (tools/credits2.py)
    for o, b in credits2.build(orig, r['labels']):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    # subtitles
    import v2_voice_draft as V
    rows = json.load(open(os.path.join(ROOT, 'work', 'v2_voice_rows.json'), encoding='utf-8'))
    ents = v2voice.directory(orig); cov = insert_text.covered(2, orig)
    fades = {}
    fp = os.path.join(ROOT, 'work', 'v2_fades.json')
    if os.path.exists(fp): fades = {int(k): v for k, v in json.load(open(fp)).items()}
    report = {}; allcues = {}; nofade = []; header = []
    import retime2; T = retime2.times()                          # line times fitted to the speech (2026-12-24)
    for k, (n, c) in enumerate(ents):
        if not v2voice.is_voice(orig, (n + 3) * 32): continue
        if n not in T: continue
        vlen = round(c * 4096 / 16000 * FPS)
        fm = fades.get(n)
        if fm and fm['frames'] < 0.9 * vlen: fm = None                   # recording incomplete: not a valid map
        if fm: vlen = min(vlen, fm['frames'])                          # measured length when known
        cues = cues_for_voice(n, [(0, None)], {0: ('', '', '', T[n])}, vlen, fm['dark'] if fm else ())
        cues = linger(n, cues, vlen - GUARD, fm['dark'] if fm else ())
        if not cues: continue
        if not fm: nofade.append(n)
        pn, pc = ents[k - 1]; assert not v2voice.is_voice(orig, (pn + 3) * 32)
        sec = (pn + 3) * 32 + pc
        key = ((((n + 3) * 32) >> 8) & 0xFF, ((n + 3) * 32) & 0xFF)
        if sec in cov or sec >= (n + 3) * 32 or pc >= 96 or n in HDR_ONLY:
            # header mode: block in the free tail of the picture's first sector (scene player loads it to $9337);
            # BAT copy in Super RAM $7F:$1E00, which only picture 722 (97 sectors) reaches -> not for that one
            h0 = (pn + 3) * 32 * 2048
            raw = block(key, cues).rstrip(b'\0') + b'\0'       # the last text's end byte must be on the disc: what follows
                                                              # the sector is game memory (voice 635, v1.0-v1.2: garbage graphics)
            if pc < 97 and not any(data[h0 + 2048 - 398:h0 + 2048]) and len(raw) <= 2048 - subs2.HDR_OFF:
                data[h0 + subs2.HDR_OFF:h0 + subs2.HDR_OFF + len(raw)] = raw
                report[n] = len(cues); allcues[n] = cues; header.append(n); continue
            report[n] = 'NO ROOM (picture %d, %d sectors)' % (pn, pc); continue
        data[sec * 2048:(sec + 1) * 2048] = block(key, cues)
        # stream directory: picture count + 1
        o = STREAM_DIR + 4 * (k - 1); assert int.from_bytes(data[o:o + 2], 'little') == pn
        data[o + 2:o + 4] = (pc + 1).to_bytes(2, 'little')
        report[n] = len(cues); allcues[n] = cues
    json.dump(allcues, open(os.path.join(ROOT, 'work', 'test', name + '_cues.json'), 'w'), indent=0)
    with open(dst, 'r+b') as f:
        for s in range(len(data) // 2048):
            if data[s * 2048:(s + 1) * 2048] == orig[s * 2048:(s + 1) * 2048]: continue
            for base in (TRACK2_LBA, COPY_LBA):
                f.seek((base + s) * 2352); raw = bytearray(f.read(2352))
                if len(raw) < 2352: assert base == COPY_LBA; continue        # (the copy is a few sectors shorter)
                assert raw[16:16 + 2048] == orig[s * 2048:(s + 1) * 2048], ('copy differs', base, s)
                raw[16:16 + 2048] = data[s * 2048:(s + 1) * 2048]
                f.seek((base + s) * 2352); f.write(cdsector.fix_mode1(raw))
    nr = [k for k, v in report.items() if isinstance(v, str)]
    print(name, 'clips with cues', sum(1 for v in creport.values() if not isinstance(v, str)),
          'not placed yet', [f for f, v in creport.items() if isinstance(v, str)])
    json.dump({f: v for f, v in creport.items() if not isinstance(v, str)}, open(os.path.join(ROOT, 'work', 'test', name + '_clipcues.json'), 'w'), indent=0)
    print(name, 'blob', len(r['blob']), 'bytes; voices with cues', sum(1 for v in report.values() if not isinstance(v, str)),
          'cues', sum(v for v in report.values() if not isinstance(v, str)), '; in header:', header, '; no room:', nr,
          '; NO FADE MAP YET (black-screen rule not checked):', nofade)

if __name__ == '__main__':
    main(*[x for x in sys.argv[1:] if not x.startswith('--')])
    for d in DROPPED: print('LEFT OUT (spoken during dark %d-%d): voice %d frames %d-%d "%s"' % (d[3], d[4], d[0], d[1], d[2], d[5]))
