"""Exec'd inside ggserve (GGREQ=req2): measure, per Vol. 1 movie, the frames in which the subtitle engine can't run.
ARGS: name (test build with <name>_mov.state), movies, cues (cue json of that build, to set the movie's cue map).
Per movie: load the state, write the current engine + player hooks, set $FA/$FB = movie + 1, run to $6074 and log
the player counter (frames since the sound start) at the start/end of every step that blocks the engine: the
chunk CD_READ, the two ADPCM writes, and the start until the first AD_STAT poll (the engine runs in every poll and
wait loop). Result: work/v1_loads.json {movie: {"loads": [[a, b], ...], "frames": n}}."""
import os, json, time, sys, importlib
sys.path.insert(0, 'tools')
import subs1, build_v1
for m_ in (subs1, build_v1): importlib.reload(m_)
P = os.path.abspath('.').replace('\\', '/')
A = dict(name='vol1_subA', movies=[0], cues='work/test/vol1_subB_cues.json'); A.update(globals().get('ARGS', {}))
CUES = json.load(open(A['cues']))
msec = [0xFF] * subs1.NMOV; n = 0; used = 0
for m in sorted(int(k) for k in CUES):
    b = build_v1.block(m, CUES[str(m)])
    if used + len(b) > 2044: n += 1; used = 0
    msec[m] = n; used += len(b)
R = subs1.build(msec); L = R['labels']; TICK = '%04X' % L['TICK']; PLAY = '%04X' % L['PLAY']
OUT = f'{P}/work/v1_loads.json'
def st(): return json.loads(text(g.call('debug_get_status')))
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
def counter():
    b = mem(g, 9, 0x17 * 0x2000 + 0x1C1A, 2); return b[0] | b[1] << 8
g.call('load_media', file_path=f'{P}/work/test/{A["name"]}.cue')
for m in A['movies']:
    g.call('load_state_file', file_path=f'{P}/work/test/{A["name"]}_mov.state')
    poke(2, 5 * 0x2000 + (subs1.BASE - 0xC000), R['blob'])
    for addr, orig, new in subs1.patches(L): poke(9, 0x17 * 0x2000 + addr - 0x6000, new)
    poke(1, 0xFA, bytes([(m + 1) & 0xFF, (m + 1) >> 8]))
    # blocking steps (engine can't run): chunk CD_READ $604A-$604D, ADPCM writes $7158-$715B and $71A7-$71AA;
    # from the sound start until the first AD_STAT poll ($7131); everything else polls through the engine
    BL = {'604A': '604D', '7158': '715B', '71A7': '71AA'}
    bps = [PLAY, '7131', '6074'] + list(BL) + list(BL.values())
    for a in bps: g.call('set_breakpoint', address=a, execute=True)
    zero = None; wins = []; t0 = time.time(); end = None; open_at = None; first = True
    while time.time() - t0 < 900:
        g.call('debug_continue')
        while not st().get('paused'): time.sleep(0.005)
        pc = st()['pc'].upper()
        c = (counter() - zero) & 0xFFFF if zero is not None else None
        if pc == PLAY and zero is None: zero = counter(); open_at = 0
        elif zero is None: continue
        elif pc == '7131' and first:
            wins.append([0, c]); open_at = None; first = False; g.call('remove_breakpoint', address='7131')
        elif pc in BL and not first: open_at = c
        elif pc in BL.values() and open_at is not None and not first: wins.append([open_at, c]); open_at = None
        elif pc == '6074': end = c; break
    for a in bps: g.call('remove_breakpoint', address=a)
    g.call('debug_pause')
    merged = []
    for a, b in sorted(wins):
        if merged and a <= merged[-1][1] + 2: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a, b])
    wins = merged; runs = []
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    res[str(m)] = dict(loads=wins, frames=end); json.dump(res, open(OUT, 'w'), indent=0)
    line = f'movie {m} frames {end} windows {wins} ({time.time() - t0:.0f} s)'
    print(line); open(f'{P}/work/fade1/winlog.txt', 'a').write(line + '\n')
