"""Exec'd inside ggserve: test Vol. 2 subtitles scene by scene from the jump states work/units/uNN.state.
ARGS: entry (one state paused at $5C07 instead of states), tag (own temp names, several servers), disc (cue), name (build name, for work/test/<name>_cues.json), units (list), states (folder, default work/units;
Geargrafx refuses a save whose CRC32 of data sectors 1-64 differs from the disc's -> work/units_I: copies re-stamped).
For each unit: load the state, write the current engine (tools/subs2 build) into bank $85 and the stub into
$4BC1 (the state holds the engine of the build it was made with), run to each voice start, then step frame-exactly
from the moment AD_CPLAY returned and screenshot the middle of every cue plus 3 frames after its end, and the
frame before each dark interval (work/v2_fades.json). Sheets: captures/units/<name>/uNN_vSSSS.png (+ .txt list).
Checks printed: the engine's length of the last line = the text's (header blocks: with junk behind them), engine ACT set, cue count, whether each mid-cue shot differs from the after-cue shot in the box."""
import os, json, time, sys
sys.path.insert(0, 'tools')
import subs2, importlib; importlib.reload(subs2)   # the server caches modules
import build_v2; importlib.reload(build_v2)
from PIL import Image, ImageDraw
P = os.path.abspath('.').replace('\\', '/')
A = dict(disc=f'{P}/work/test/vol2_subB.cue', name='vol2_subB', units=[0])
A.update(globals().get('ARGS', {}))
R = subs2.build(); L = R['labels']; V = '%04X' % R['stub_labels']['V']; VP = '%04X' % L['VPLAYED']
CUES = json.load(open(f'work/test/{A["name"]}_cues.json'))
FADES = json.load(open('work/v2_fades.json')) if os.path.exists('work/v2_fades.json') else {}
OUT = f'{P}/captures/units/{A["name"]}'; os.makedirs(OUT, exist_ok=True)
def st(): return json.loads(text(g.call('debug_get_status')))
def bp(a, on):
    try: g.call('set_breakpoint' if on else 'remove_breakpoint', address=a, **({'execute': True} if on else {}))
    except Exception: pass
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
def box(path):
    im = Image.open(path).convert('L'); return im.crop((8, 146, 232, 208))

g.call('load_media', file_path=A['disc'])
for u in A['units']:
    r = g.call('load_state_file', file_path=A['entry'] if A.get('entry') else f'{P}/{A.get("states", "work/units")}/u{u:02d}.state')
    assert 'error' not in text(r), ('save state refused (disc fingerprint = data sectors 1-64 differs?)', u, text(r))
    poke(2, 5 * 0x2000 + (subs2.BASE - 0xC000), R['blob'])
    a, code = R['stub']; poke(14, a, code)                          # area 14 = CPU logical address space
    if A.get('entry'):                                              # one state paused at $5C07: X = scene number (NOTES.md)
        g.rpc('tools/call', name='write_huc6280_register', arguments={'name': 'X', 'value': '%02X' % u})
    bp('5C07', False); bp(V, True); bp('5C19', True)
    t0 = time.time()
    while time.time() - t0 < 600:
        g.call('debug_continue')
        while not st().get('paused'): time.sleep(0.05)
        pc = st()['pc'].upper()
        if pc == '5C19': break
        if pc != V: continue
        z = mem(g, 1, 0xF8, 8); key = (z[5] << 8) | z[6]; n = key // 32 - 3
        bp(V, False); bp(VP, True); g.call('debug_continue')
        while not st().get('paused'): time.sleep(0.02)
        bp(VP, False); bp(V, True)
        cues = CUES.get(str(n), []); dark = FADES.get(str(n), {}).get('dark', [])
        frames(g, 1); act = mem(g, 2, 5 * 0x2000 + (L['ACT'] - 0xC000), 1)[0]
        marks = []
        for s, e, lines in cues: marks += [((s + e) // 2, 'cue', ' / '.join(lines)), (e + 3, 'after', '')]
        for d0, d1, kind in build_v2.dark_rules(n, dark):
            if kind == 'dark': marks.append((max(0, d0 - 1), 'pre-dark', f'{d0}-{d1}'))
            elif any(s <= d0 and d1 <= e for s, e, _ in cues): marks.append(((d0 + d1) // 2, 'in-flash', f'{d0}-{d1}'))
        marks.sort(); now = 1; shots = []; badlen = []
        JB, JN = 4 * 0x2000 + 0x1B37, 64; hdr = mem(g, 2, JB - 384, 4) == b'GBS1'   # header-mode block: what follows its sector is
        if hdr: keep = mem(g, 2, JB, JN); poke(2, JB, bytes(0x41 + i % 26 for i in range(JN)))   # game memory - junk without 00 / 0D
        LENOF = {(s + e) // 2: len(lines[-1]) for s, e, lines in cues}
        for f, kind, label in marks:
            if f > now: frames(g, f - now); now = f
            if kind == 'cue' and (ln := mem(g, 2, 5 * 0x2000 + L['LEN'] - 0xC000, 1)[0]) != LENOF[f]: badlen.append((f, ln, LENOF[f]))
            p = f'{OUT}/tmp{A.get("tag", "")}_{len(shots):03d}.png'; shot(g, p); shots.append((f, kind, label, p))
        if hdr: poke(2, JB, keep)
        # rest of the clip
        W = 4; cw, ch = 256, 242 + 28
        sheet = Image.new('RGB', (cw * W, ch * ((len(shots) + W - 1) // W or 1)), 'white'); d = ImageDraw.Draw(sheet)
        bad = 0; lines_txt = []
        for i, (f, kind, label, p) in enumerate(shots):
            x, y = (i % W) * cw, (i // W) * ch
            sheet.paste(Image.open(p).convert('RGB'), (x, y)); d.text((x + 2, y + 244), f'{f} {kind}', fill='black')
            d.text((x + 2, y + 256), label[:42], fill='blue')
            lines_txt.append(f'{f}\t{kind}\t{label}')
        def green(p):
            im = Image.open(p).convert('RGB').crop((8, 146, 232, 208)); px = im.getdata()
            return sum(1 for r, g_, b in px if g_ > 150 and r < 120)
        nocue = [f for f, kind, label, p in shots if kind in ('cue', 'in-flash') and green(p) < 20]
        textdark = [f for f, kind, label, p in shots if kind == 'pre-dark' and green(p) > 0]
        for i, (f, kind, label, p) in enumerate(shots):                  # box must change between cue and after
            if kind == 'cue' and i + 1 < len(shots) and shots[i + 1][1] == 'after':
                if box(p).tobytes() == box(shots[i + 1][3]).tobytes(): bad += 1
        out = f'{OUT}/u{u:02d}_v{n}.png'; sheet.save(out)
        open(out[:-4] + '.txt', 'w', encoding='utf-8').write('\n'.join(lines_txt))
        for _, _, _, p in shots: os.remove(p)
        res = dict(unit=u, voice=n, act=act, cues=len(cues), darks=len(dark), same_box=bad, hdr=hdr, wrong_length=badlen, cue_without_text=nocue,
                   text_before_dark=textdark, sheet=out)
        print(json.dumps(res)); open(f'{OUT}/results.jsonl', 'a').write(json.dumps(res) + '\n')
    ret = time.time() - t0 < 600
    print(json.dumps(dict(unit=u, returned=ret))); open(f'{OUT}/results.jsonl', 'a').write(json.dumps(dict(unit=u, returned=ret)) + '\n')
    bp(V, False); bp('5C19', False); g.call('debug_pause')
