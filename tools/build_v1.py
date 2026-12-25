"""Build a Vol. 1 test disc: English font + screen text + movie subtitles (tools/subs1.py).
Writes work/test/<name>.bin/.cue (copy of work/orig/vol1.bin; never touches work/orig) and work/test/<name>_cues.json.
- sectors 84-85 (empty on the original): engine + font blob, loaded at boot to CD RAM bank $85 $1563 by the loader
  at $7F6D (resident's free bytes; the boot record's start address points at it), which then JMPs $4000.
- sector 86 (empty): cast-card code (tools/cast1.py), loaded by the same loader to bank $85 $1100.
- sectors 88-93 (empty) + glue in the extras program (sectors 96-99): extras voice subtitles (tools/clips1.py).
- resident: glyph stub at $4BAD.  Player bank (sectors 80-83 at $6000): the four hooks of subs1.HOOKS.
- cue sectors 8353-8383 (empty, in no file slot): per movie one block (subs1 docstring); a block never crosses a
  sector; the engine's table MSEC gives each movie's sector.
RULES (build stops): as tools/build_v2.py (cue ends >= GUARD frames before the sound ends, no overlap, black/fade
rule from work/v1_fades.json when present, chunk-load windows from work/v1_loads.json when present).
Usage: python -X utf8 tools/build_v1.py [name]"""
import os, sys, json, shutil, wave
ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(ROOT, 'script'))
from asm import Asm
import subs1, cdsector, insert_text, build_v2, cast1, menu2, clips1, xpics1, bkwarn, v1logo

TRACK2_LBA = 47 * 75 + 65
# the disc's second copy of the data track (track 5, sector for sector the same as track 2 - checked against the
# Redump image): the game reads some files from it (Vol. 1: the extras program is reloaded from it in Outtake Lines),
# so every changed sector is written to both copies.
COPY_LBA = (17 * 60 + 52) * 75 + 30
FONT_SECTOR, LOADER = 84, 0x7F6D
PLAYER_SEC = 80                    # sectors 80-83 = $6000-$7FFF
LOAD_BEFORE, LOAD_AFTER = 4, 8     # chunk-load window as measured, widened a little (only delays text: the engine runs right after)

def loader(size, csize=0):
    a = Asm(LOADER)
    a.lda('imm', 0x85); a.tam('imm', 0x40)
    a.stz('zp', 0xFC); a.stz('zp', 0xFD); a.lda('imm', FONT_SECTOR); a.sta('zp', 0xFE); a.stz('zp', 0xFF)
    a.lda('imm', subs1.BASE & 0xFF); a.sta('zp', 0xFA); a.lda('imm', subs1.BASE >> 8); a.sta('zp', 0xFB)
    a.lda('imm', size & 0xFF); a.sta('zp', 0xF8); a.lda('imm', size >> 8); a.sta('zp', 0xF9)
    a.jsr('abs', 0xE009)
    if csize:                                                  # cast-card code (tools/cast1.py) -> bank $85 $1100
        a.stz('zp', 0xFC); a.stz('zp', 0xFD); a.lda('imm', cast1.CSEC); a.sta('zp', 0xFE); a.stz('zp', 0xFF)
        a.lda('imm', cast1.CBASE & 0xFF); a.sta('zp', 0xFA); a.lda('imm', cast1.CBASE >> 8); a.sta('zp', 0xFB)
        a.lda('imm', csize & 0xFF); a.sta('zp', 0xF8); a.lda('imm', csize >> 8); a.sta('zp', 0xF9)
        a.jsr('abs', 0xE009)
    a.lda('imm', 0x84); a.tam('imm', 0x40)
    a.jmp('abs', 0x4000)
    code = a.assemble(); assert len(code) <= 0x8000 - LOADER; return code

def movie_cues(fades, loads):
    import v1_voice_draft as V
    rows = json.load(open(os.path.join(ROOT, 'work', 'v1_voice_rows.json'), encoding='utf-8'))
    import retime1                                               # line times fitted to the speech (2026-12-24)
    T = retime1.times(); out = {}
    for m in sorted(T):
        vr = [(0, None)]; D = {0: ('', '', '', T[m])}
        w = wave.open(os.path.join(ROOT, 'work', 'v1_movies', 'mov%03d.wav' % m))
        vlen = round(w.getnframes() / w.getframerate() * build_v2.FPS)
        lm = loads.get(m)
        if lm and lm.get('frames'): vlen = min(vlen, lm['frames'])      # the movie stops before its sound data ends
        fm = fades.get(m)
        dark = list(fm['dark']) if fm else []
        win = [[max(0, a - LOAD_BEFORE), b + LOAD_AFTER] for a, b in (lm['loads'] if lm else [])]
        for k in range(len(win) - 1, 0, -1):                          # reads that touch once widened: one window
            if win[k][0] <= win[k - 1][1] + 1: win[k - 1][1] = max(win[k][1], win[k - 1][1]); del win[k]
        if lm and not lm['loads'] and lm.get('frames'):              # movie ended before the player's first sound poll:
            win = [[0, lm['frames'] + LOAD_AFTER]]                    # the subtitle code never runs in it (movies 29, 34)
        nd = len(build_v2.DROPPED)
        cues = build_v2.cues_for_voice(1000 + m, vr, D, vlen, sorted(dark), win)
        cues = early(m, cues, build_v2.DROPPED[nd:], win, vlen - build_v2.GUARD, dark, round(T[m][0][0] * build_v2.FPS))
        if cues: out[m] = build_v2.linger(1000 + m, stop(m, pull(m, unjoin(m, cues, T[m], win, vlen - build_v2.GUARD, dark), T[m], win, dark), T[m], win, dark), vlen - build_v2.GUARD, dark, win)
    return out

def pull(m, cues, lines, win, dark):
    """A box that starts later than its voice moves to the frame nearest the voice where the engine can draw it (2026-12-24, user: "too
    late"): outside disc reads and blacks; the line before it gives way but keeps at least 45 frames."""
    G = build_v2; rules = G.dark_rules(1000 + m, dark); n = lambda t: ' '.join(t.split())
    def ok(f): return not [1 for a, b in win if a <= f <= b] and not [1 for a, b, k in rules
                          if (a <= f <= b if k == 'flash' else a - G.MARGIN <= f <= b + G.MARGIN)]
    for k, c in enumerate(cues):
        t = n(' '.join(c[2])); v = [l[0] for l in lines if t.startswith(n(' '.join(G.wrap(l[2])))) and abs(l[0] * G.FPS - c[0]) < 200]
        if not v or c[0] == 0: continue
        want = round(min(v, key=lambda x: abs(x * G.FPS - c[0])) * G.FPS)
        if c[0] - want <= 6: continue
        for f in sorted(range(max(1, 2 * want - c[0] + 1), c[0]), key=lambda f: abs(f - want)):
            if not ok(f) or [1 for a, b, kd in rules if kd == 'dark' and a > 0 and a - G.MARGIN <= c[0] and b + G.MARGIN >= f]: continue
            if k:
                e = min(cues[k - 1][1], f - G.GAP)
                while e > cues[k - 1][0] and not ok(e): e -= 1
                if e - cues[k - 1][0] < 45: continue
                cues[k - 1][1] = e
            c[0] = f; break
    return cues

def stop(m, cues, lines, win, dark):
    """User's rule (2026-12-24): a subtitle stops with the voice. A box still up after its last spoken line has ended goes at the
    first frame the engine can clear it (it can't during a disc read; never in / next to a black)."""
    G = build_v2; rules = G.dark_rules(1000 + m, dark); n = lambda t: ' '.join(t.split())
    for c in cues:
        if c[1] >= 0xFF00: continue
        t = n(' '.join(c[2])); v = [l[1] for l in lines if n(' '.join(G.wrap(l[2]))) in t and abs(l[0] * G.FPS - c[0]) < 400]
        if not v: continue
        for e in range(max(round(max(v) * G.FPS), c[0] + 60), c[1]):
            if [1 for a, b in win if a <= e <= b] or [1 for a, b, k in rules if (a <= e <= b if k == 'flash' else a - G.MARGIN <= e <= b + G.MARGIN)]: continue
            c[1] = e; break
    return cues

def unjoin(m, cues, lines, win, lim, dark):
    """A box holding several spoken lines (joined because of a disc read) is split again where both parts can be on
    screen >= 1 s, the second starting as near its own voice as the disc reads / blacks allow."""
    G = build_v2; Q = G.FPS; rules = G.dark_rules(1000 + m, dark); cues = [list(c) for c in cues]; k = 0
    def ok(f): return not [1 for a, b in win if a <= f <= b] and not [1 for a, b, kd in rules
                          if (a <= f <= b if kd == 'flash' else a - G.MARGIN <= f <= b + G.MARGIN)]
    while k < len(cues):
        s, e, tx = cues[k]; t = ' '.join(' '.join(tx).split()); best = None
        if e != 0xFFFF:
            top = min(cues[k + 1][0] - G.GAP if k + 1 < len(cues) else lim, e + 60)
            for i in range(len(lines) - 1):
                a = ' '.join(' '.join(G.wrap(lines[i][2])).split()); b = ' '.join(' '.join(G.wrap(lines[i + 1][2])).split())
                cut = t.find(a + ' ' + b)
                if cut < 0: continue
                want = round(lines[i + 1][0] * Q)
                for f in range(s + 60 + G.GAP, top - 59):
                    if not (ok(f) and ok(f - G.GAP)) or abs(f - want) > 45: continue
                    ends = [x for x in range(max(f + 60, min(e, top)), top + 1) if ok(x) and not
                            [1 for da, db, kd in rules if kd == 'dark' and da - G.MARGIN <= x and db + G.MARGIN >= f]]
                    if ends and (best is None or abs(f - want) < best[0]): best = (abs(f - want), f, ends[0], cut + len(a))
        if best:
            _, f, e2, cut = best
            cues[k:k + 1] = [[s, f - G.GAP, G.wrap(t[:cut])], [f, e2, G.wrap(t[cut + 1:])]]; continue
        k += 1
    return cues

EARLY = []    # (movie, start, end, text) - lines said during the movie's first disc read, shown from frame 0

def early(m, cues, dropped, win, lim, dark, s0=9999):
    """A line said during the movie's first chunk read (no room after it): shown at clock 0 by the engine's PLAY hook
    (before that read starts), kept on through the read, hidden after it - or by MEND (AD_STOP) when the movie ends
    first (end $FFFF). Tested in game (testmov1); DECISIONS.md 'Vol. 1 lines said during the first disc read'."""
    G = build_v2
    first = [d for d in dropped if win and d[1] <= win[0][1]]
    if not first:
        # the first line starts during the first disc read (~2 s; the engine can't run): shown from clock 0 when that is
        # nearer to the speech than after the read (2026-12-24; before, ~100 movies opened with a 2 s late line)
        if win and win[0][0] == 0 and cues and win[0][1] < cues[0][0] <= win[0][1] + 12 and s0 <= 0.55 * win[0][1] \
                and not [1 for a, b, k in G.dark_rules(1000 + m, dark) if k == 'dark' and not (a == 0 and b <= 8) and a - G.MARGIN <= cues[0][1]]:
            # (a movie's own first <= 9 black frames don't count: the text is drawn before them, nothing runs in them; user 2026-12-24)
            EARLY.append((m, 0, cues[0][1], ' '.join(cues[0][2])))
            return [[0, cues[0][1], cues[0][2]]] + cues[1:]
        # a line said during the first read and shown right after it, but too short there (under 1 s, user
        # 2026-12-21; short movies): shown from clock 0 like the lines above, same end
        if win and cues and win[0][1] < cues[0][0] <= win[0][1] + 12 and cues[0][1] - cues[0][0] < 60 \
                and win[0][0] == 0:
            EARLY.append((m, 0, cues[0][1], ' '.join(cues[0][2])))
            return [[0, cues[0][1], cues[0][2]]] + cues[1:]
        return cues
    lines = G.wrap(' '.join(d[5] for d in first))
    if len(lines) > G.MAXLINES: return cues
    b = win[0][1]
    nxt = min([c[0] - G.GAP for c in cues] + [a - G.MARGIN - 1 for a, _ in dark if a > b] + [0xFFFF])
    e = min(max(max(d[2] for d in first), b + 21), lim, nxt)
    for a2, b2 in win[1:]:
        if a2 <= e <= b2: e = a2 - 1
    if e <= b:                                   # no frame left after the read: the movie end (MEND) hides it
        if cues: return cues
        e = 0xFFFF
    for d in first: G.DROPPED.remove(d)
    EARLY.append((m, 0, e, ' '.join(lines)))
    return [[0, e, lines]] + cues

def block(m, cues):
    head = bytearray([m, len(cues), 0, 0]); texts = bytearray(); toff = 4 + 6 * len(cues)
    for s, e, lines in cues:
        head += s.to_bytes(2, 'little') + e.to_bytes(2, 'little') + (toff + len(texts)).to_bytes(2, 'little')
        texts += '\r'.join(lines).encode('ascii') + b'\0'
    b = head + texts; b[2:4] = len(b).to_bytes(2, 'little'); return bytes(b)

def main(name='vol1_subA'):
    os.makedirs(os.path.join(ROOT, 'work', 'test'), exist_ok=True)
    dst = os.path.join(ROOT, 'work', 'test', name + '.bin')
    shutil.copyfile(os.path.join(ROOT, 'work', 'orig', 'vol1.bin'), dst)
    cue = open(os.path.join(ROOT, 'work', 'orig', 'vol1.cue')).read().replace('vol1.bin', name + '.bin')
    open(os.path.join(ROOT, 'work', 'test', name + '.cue'), 'w').write(cue)
    data = bytearray(open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read()); orig = bytes(data)
    def load(fn):
        p = os.path.join(ROOT, 'work', fn)
        return {int(k): v for k, v in json.load(open(p)).items()} if os.path.exists(p) else {}
    fades, loads = load('v1_fades.json'), load('v1_loads.json')
    cues = movie_cues(fades, loads)
    # pack blocks into the cue sectors
    msec = [0xFF] * subs1.NMOV; secs = [bytearray()]
    for m, c in sorted(cues.items()):
        b = block(m, c); assert len(b) <= 2044, (m, len(b))
        if len(secs[-1]) + len(b) > 2044: secs.append(bytearray())
        msec[m] = len(secs) - 1; secs[-1] += b
    assert len(secs) <= 31, len(secs)
    for k, s in enumerate(secs):
        p = (subs1.CUESEC0 + k) * 2048; assert not any(data[p:p + 2048]); data[p:p + len(s)] = s
    r = subs1.build(msec); blob = r['blob']; L = r['labels']
    p = FONT_SECTOR * 2048; assert not any(data[p:p + len(blob)]); data[p:p + len(blob)] = blob
    res = 64 * 2048 - 0x4000
    a, code = r['stub']; data[res + a:res + a + len(code)] = code
    cblob, cpatch = cast1.build(orig, L)
    p = cast1.CSEC * 2048; assert not any(data[p:p + 2048]); data[p:p + len(cblob)] = cblob
    ld = loader(len(blob), len(cblob)); assert not any(data[res + LOADER:res + LOADER + len(ld)])
    data[res + LOADER:res + LOADER + len(ld)] = ld
    data[2048 + 6:2048 + 8] = LOADER.to_bytes(2, 'little')
    pl = PLAYER_SEC * 2048 - 0x6000
    for addr, o, n in subs1.patches(L):
        assert data[pl + addr:pl + addr + 3] == o, (hex(addr), data[pl + addr:pl + addr + 3].hex())
        data[pl + addr:pl + addr + 3] = n
    data = bytearray(insert_text.build(1, bytes(data), log=lambda *x: None)[0])
    for o, b in cpatch: data[o:o + len(b)] = b                     # cast cards (sectors 97-103; not touched by insert_text)
    for o, b in ([] if os.environ.get('NOMENU') else menu2.build_v1(orig)[0]): data[o:o + len(b)] = b      # main menus (pictures, tools/menu2.py)
    if not os.environ.get('NOCLIPS'): clips1.apply(data)                # extras voice subtitles (tools/clips1.py)
    for o, b in xpics1.build(orig): data[o:o + len(b)] = b             # extras pictures in English (tools/xpics1.py)
    for o, b in v1logo.build(orig): data[o:o + len(b)] = b             # title logo in English (tools/v1logo.py)
    for o, b in bkwarn.build(orig, 1):                                    # backup-RAM-full warning screen (tools/bkwarn.py)
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import savemenu                                                    # save / resume / retry menus (tools/savemenu.py)
    for o, b in savemenu.build(orig, 1):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import stress1                                                     # story panel label ストレス -> STRESS (tools/stress1.py)
    for o, b in stress1.build(orig):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    import credits1                                                    # staff credits roll (tools/credits1.py)
    for o, b in credits1.build(orig, L):
        assert data[o:o + len(b)] == orig[o:o + len(b)]; data[o:o + len(b)] = b
    json.dump({m: c for m, c in cues.items()}, open(os.path.join(ROOT, 'work', 'test', name + '_cues.json'), 'w'), indent=0)
    with open(dst, 'r+b') as f:
        for s in range(len(data) // 2048):
            if data[s * 2048:(s + 1) * 2048] == orig[s * 2048:(s + 1) * 2048]: continue
            for base in (TRACK2_LBA, COPY_LBA):
                f.seek((base + s) * 2352); raw = bytearray(f.read(2352))
                if len(raw) < 2352: assert base == COPY_LBA; continue        # (the copy is a few sectors shorter)
                assert raw[16:16 + 2048] == orig[s * 2048:(s + 1) * 2048], ('copy differs', base, s)
                raw[16:16 + 2048] = data[s * 2048:(s + 1) * 2048]
                f.seek((base + s) * 2352); f.write(cdsector.fix_mode1(raw))
    print(name, 'blob', len(blob), 'bytes; movies with cues', len(cues), 'cues', sum(len(c) for c in cues.values()),
          'cue sectors', len(secs), '; fade maps', len(fades), 'load maps', len(loads))

if __name__ == '__main__':
    main(*[x for x in sys.argv[1:] if not x.startswith('--')])
    for m, s, e, t in EARLY: print("EARLY: movie %d frames %d-%d \"%s\"" % (m, s, e, t))
    for d in build_v2.DROPPED: print('LEFT OUT: movie %d frames %d-%d (dark %d-%d) "%s"' % (d[0] - 1000, d[1], d[2], d[3], d[4], d[5]))
