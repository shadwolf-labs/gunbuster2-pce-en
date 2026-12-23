"""Exec'd inside ggserve (second server, GGREQ=req2): record Vol. 1 movies one by one from the movie-entry state.
ARGS: name (test build, for work/test/<name>.cue and <name>_mov.state = paused at the player entry $6000),
      movies (list of movie numbers).
Per movie: load the state, write the current engine (subs1) into bank $85, set $FA/$FB = movie + 1 (the player
DECs it), run. At the sound start (engine PLAY entry) start an AVI (frame 0 = sound start, as the cue clock) ->
work/fade1/mNNN.avi; log the chunk-load windows in which the subtitle code cannot run: from $6058 (main program
leaves its wait: the interrupt finished a chunk) to $6050 (about to wait again), in frames of the player counter
$7C1A/$7C1B since the sound start; the first window runs from the sound start to the first $6050. Stop at $6074.
Result: work/v1_loads.json {movie: {"loads": [[a, b], ...], "frames": movie length}} (merged with earlier runs) + a line per movie in work/fade1/log.txt."""
import os, json, time, sys, importlib
sys.path.insert(0, 'tools')
import subs1; importlib.reload(subs1)
P = os.path.abspath('.').replace('\\', '/')
A = dict(name='vol1_subA', movies=[0]); A.update(globals().get('ARGS', {}))
import build_v1; importlib.reload(build_v1)
CUES = json.load(open(f'work/test/{A["name"]}_cues.json'))         # cue-sector map as build_v1 / testmov1: the
msec = [0xFF] * subs1.NMOV; n_ = 0; used = 0                       # engine only starts its clock (PLAY) for movies
for m_ in sorted(int(k) for k in CUES):                            # that have a cue sector
    b_ = build_v1.block(m_, CUES[str(m_)])
    if used + len(b_) > 2044: n_ += 1; used = 0
    msec[m_] = n_; used += len(b_)
R = subs1.build(msec); L = R['labels']
os.makedirs(f'{P}/work/fade1', exist_ok=True)
OUT = f'{P}/work/v1_loads.json'
def st(): return json.loads(text(g.call('debug_get_status')))
def bp(a, on):
    try: g.call('set_breakpoint' if on else 'remove_breakpoint', address=a, **({'execute': True} if on else {}))
    except Exception: pass
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
def counter():
    b = mem(g, 9, 0x17 * 0x2000 + 0x1C1A, 2); return b[0] | b[1] << 8
g.call('load_media', file_path=f'{P}/work/test/{A["name"]}.cue')
PLAY = '%04X' % L['PLAY']
for m in A['movies']:
    g.call('load_state_file', file_path=f'{P}/work/test/{A["name"]}_mov.state')
    poke(2, 5 * 0x2000 + (subs1.BASE - 0xC000), R['blob'])
    for ha, _, hn in subs1.patches(L): poke(9, (0x7F - 0x68) * 0x2000 + ha - 0x6000, hn)   # state's hooks -> this engine
    poke(1, 0xFA, bytes([(m + 1) & 0xFF, (m + 1) >> 8]))
    for a in (PLAY, '6058', '6050', '6074'): bp(a, True)
    avi = f'{P}/work/fade1/m{m:03d}.avi'
    zero = None; wins = []; open_at = None; t0 = time.time(); rec = False
    while time.time() - t0 < 400:
        g.call('debug_continue')
        while not st().get('paused'):
            time.sleep(0.02)
            if time.time() - t0 > 400: break
        pc = st().get('pc', '').upper()
        if not pc: print('movie', m, 'timed out'); break
        if pc == PLAY and zero is None:
            zero = counter(); open_at = 0
            g.call('start_video_recording', file_path=avi, quality='high', scale=1, aspect_ratio='square'); rec = True
        elif pc == '6058' and zero is not None: open_at = (counter() - zero) & 0xFFFF
        elif pc == '6050' and zero is not None and open_at is not None:
            wins.append([open_at, (counter() - zero) & 0xFFFF]); open_at = None
        elif pc == '6074': break
    end = (counter() - zero) & 0xFFFF if zero is not None else None
    if rec: g.call('stop_video_recording')
    for a in (PLAY, '6058', '6050', '6074'): bp(a, False)
    g.call('debug_pause')
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    res[str(m)] = dict(loads=wins, frames=end); json.dump(res, open(OUT, 'w'), indent=0)
    line = f'movie {m} frames {end} windows {wins} ({time.time() - t0:.0f} s)'
    print(line); open(f'{P}/work/fade1/log.txt', 'a').write(line + '\n')
