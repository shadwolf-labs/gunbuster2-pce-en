"""Exec'd inside ggserve (GGREQ=req2 server): test Vol. 1 movie subtitles movie by movie from the movie-entry state.
ARGS: name (test build: work/test/<name>.cue, <name>_mov.state paused at the player entry $6000, <name>_cues.json),
      movies (list; default = every movie with cues).
Per movie: load the state, write the current engine (subs1, cue-sector map as build_v1) into bank $85, set
$FA/$FB = movie + 1, run to the engine's PLAY entry (sound start = cue clock 0), then step frames and screenshot the
middle of every cue, 3 frames after its end, and the frame before each dark interval (work/v1_fades.json); run to
the movie end ($6074) and 30 frames more. Checks: white text in the box at every cue, none before a dark, the box
changes between a cue and its 'after' shot, the movie reached its end and the box is restored (same as just
before the sound start). Sheets + results: captures/movies/<name>/mNNN.png, results.jsonl."""
import os, json, time, sys, importlib
sys.path.insert(0, 'tools')
import subs1, build_v1, build_v2
for m_ in (subs1, build_v2, build_v1): importlib.reload(m_)
from PIL import Image, ImageDraw
P = os.path.abspath('.').replace('\\', '/')
A = dict(name='vol1_subB', movies=None); A.update(globals().get('ARGS', {}))
CUES = json.load(open(f'work/test/{A["name"]}_cues.json'))
FADES = json.load(open('work/v1_fades.json')) if os.path.exists('work/v1_fades.json') else {}
LOADS = json.load(open('work/v1_loads.json')) if os.path.exists('work/v1_loads.json') else {}
msec = [0xFF] * subs1.NMOV; n = 0; used = 0
for m in sorted(int(k) for k in CUES):
    b = build_v1.block(m, CUES[str(m)])
    if used + len(b) > 2044: n += 1; used = 0
    msec[m] = n; used += len(b)
R = subs1.build(msec); L = R['labels']; PLAY = '%04X' % L['PLAY']
TMP = 'tmp' + str(A.get('tag', '')); OUT = f'{P}/captures/movies/{A["name"]}'; os.makedirs(OUT, exist_ok=True)
def st(): return json.loads(text(g.call('debug_get_status')))
def bp(a, on):
    try: g.call('set_breakpoint' if on else 'remove_breakpoint', address=a, **({'execute': True} if on else {}))
    except Exception: pass
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
def run_to(addrs, limit=300):
    for a in addrs: bp(a, True)
    g.call('debug_continue'); t0 = time.time()
    while not st().get('paused'):
        time.sleep(0.02)
        if time.time() - t0 > limit: g.call('debug_pause'); break
    for a in addrs: bp(a, False)
    return st()['pc'].upper()
def boxim(p): return Image.open(p).convert('RGB').crop((16, 144, 240, 208))
def white(p): return sum(1 for r, g_, b in boxim(p).getdata() if r > 200 and g_ > 200 and b > 200)

g.call('load_media', file_path=f'{P}/work/test/{A["name"]}.cue')
for m in (A['movies'] or sorted(int(k) for k in CUES)):
    g.call('load_state_file', file_path=f'{P}/work/test/{A["name"]}_mov.state')
    poke(2, 5 * 0x2000 + (subs1.BASE - 0xC000), R['blob'])
    for ha, _, hn in subs1.patches(L): poke(9, (0x7F - 0x68) * 0x2000 + ha - 0x6000, hn)   # state's hooks -> this engine
    poke(1, 0xFA, bytes([(m + 1) & 0xFF, (m + 1) >> 8]))
    t0 = time.time()
    pc = run_to([PLAY])
    if pc != PLAY: res = dict(movie=m, error='no PLAY', pc=pc); print(json.dumps(res)); open(f'{OUT}/results.jsonl', 'a').write(json.dumps(res) + '\n'); continue
    shot(g, f'{OUT}/{TMP}_pre.png')
    cues = CUES.get(str(m), []); dark = FADES.get(str(m), {}).get('dark', [])
    marks = []
    for s, e, lines in cues:
        if e >= 0xFF00:                           # early cue hidden by MEND at the movie end: check it mid-movie
            fr = LOADS.get(str(m), {}).get('frames') or 90; marks.append((min(fr // 2, 40), 'cue', ' / '.join(lines)))
        else: marks += [((s + e) // 2, 'cue', ' / '.join(lines)), (e + 3, 'after', '')]
    for d0, d1, kind in build_v2.dark_rules(1000 + m, dark):
        if kind == 'dark': marks.append((max(0, d0 - 1), 'pre-dark', f'{d0}-{d1}'))
    marks.sort(); now = 0; shots = []
    for f, kind, label in marks:
        if f > now: frames(g, f - now); now = f
        p = f'{OUT}/{TMP}_{len(shots):03d}.png'; shot(g, p); shots.append((f, kind, label, p))
    pc = run_to(['6074'], limit=240); ended = pc == '6074'
    g.call('debug_continue'); frames(g, 30); shot(g, f'{OUT}/{TMP}_end.png')
    W = 4; cw, ch = 256, 242 + 28
    sheet = Image.new('RGB', (cw * W, ch * ((len(shots) + W) // W)), 'white'); d = ImageDraw.Draw(sheet)
    for i, (f, kind, label, p) in enumerate(shots + [(now, 'end+30', '', f'{OUT}/{TMP}_end.png')]):
        x, y = (i % W) * cw, (i // W) * ch
        sheet.paste(Image.open(p).convert('RGB'), (x, y)); d.text((x + 2, y + 244), f'{f} {kind}', fill='black')
        d.text((x + 2, y + 256), label[:42], fill='blue')
    nocue = [f for f, kind, label, p in shots if kind == 'cue' and white(p) < 20]
    textdark = [f for f, kind, label, p in shots if kind == 'pre-dark' and white(p) > white(f'{OUT}/{TMP}_pre.png')]
    same = sum(1 for i, (f, kind, label, p) in enumerate(shots)
               if kind == 'cue' and i + 1 < len(shots) and shots[i + 1][1] == 'after'
               and boxim(p).tobytes() == boxim(shots[i + 1][3]).tobytes())
    out = f'{OUT}/m{m:03d}.png'; sheet.save(out)
    open(out[:-4] + '.txt', 'w', encoding='utf-8').write('\n'.join(f'{f}\t{k}\t{l}' for f, k, l, _ in shots))
    for _, _, _, p in shots: os.remove(p)
    res = dict(movie=m, cues=len(cues), darks=len(dark), cue_without_text=nocue, text_before_dark=textdark,
               same_box=same, ended=ended, end_white=white(f'{OUT}/{TMP}_end.png'), sheet=out, sec=round(time.time() - t0))
    print(json.dumps(res)); open(f'{OUT}/results.jsonl', 'a').write(json.dumps(res) + '\n')
    g.call('debug_pause')
