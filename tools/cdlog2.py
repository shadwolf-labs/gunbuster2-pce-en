"""Exec'd inside ggserve: log every System Card CD / ADPCM call the game makes while a Vol. 2 voice clip plays.
ARGS: disc (cue), units (list), out (jsonl path).
For each unit: load work/units/uNN.state, write the current engine, run to the voice start (VPLAYED), then
break on the CD/ADPCM entry points of the System Card and note each call with the subtitle clock (engine CLK,
frames since the voice started - the same frames the cues use). Stops when the voice ends (engine ACT = 0) or
the scene returns ($5C19). Result per unit: {"unit", "voice", "calls": [[frame, "E009"], ...]}.
Purpose: prove that no disc read / sound command happens near a subtitle change (the real cause of the
freezes in Yamato), including inside the pitch-dark scene and the short flashes."""
import os, json, time, sys
sys.path.insert(0, 'tools')
import subs2, importlib; importlib.reload(subs2)
P = os.path.abspath('.').replace('\\', '/')
A = dict(disc=f'{P}/work/test/vol2_subD.cue', units=[0], out=f'{P}/work/v2_cdlog.jsonl')
A.update(globals().get('ARGS', {}))
R = subs2.build(); L = R['labels']; V = '%04X' % R['stub_labels']['V']; VP = '%04X' % L['VPLAYED']
ENTRIES = ['%04X' % a for a in range(0xE000, 0xE045, 3) if a not in (0xE01B, 0xE01E)]
NAMES = {'E009': 'CD_READ', 'E00C': 'CD_SEEK', 'E012': 'CD_PLAY', 'E018': 'CD_PAUSE', 'E02D': 'CD_FADE',
         'E030': 'AD_RESET', 'E033': 'AD_TRANS', 'E036': 'AD_READ', 'E039': 'AD_WRITE', 'E03C': 'AD_PLAY',
         'E03F': 'AD_CPLAY', 'E042': 'AD_STOP'}
def st(): return json.loads(text(g.call('debug_get_status')))
def bp(a, on):
    try: g.call('set_breakpoint' if on else 'remove_breakpoint', address=a, **({'execute': True} if on else {}))
    except Exception: pass
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
def var(name, n=1):
    b = mem(g, 2, 5 * 0x2000 + (L[name] - 0xC000), n); return int.from_bytes(bytes(b), 'little')

g.call('load_media', file_path=A['disc'])
for u in A['units']:
    g.call('load_state_file', file_path=f'{P}/work/units/u{u:02d}.state')
    poke(2, 5 * 0x2000 + (subs2.BASE - 0xC000), R['blob'])
    a, code = R['stub']; poke(14, a, code)
    bp('5C07', False); bp(V, True); bp('5C19', True)
    t0 = time.time(); res = None
    while time.time() - t0 < 400:
        g.call('debug_continue')
        while not st().get('paused'): time.sleep(0.05)
        pc = st()['pc'].upper()
        if pc == '5C19': break
        if pc != V: continue
        z = mem(g, 1, 0xF8, 8); key = (z[5] << 8) | z[6]; n = key // 32 - 3
        bp(V, False); bp(VP, True); g.call('debug_continue')
        while not st().get('paused'): time.sleep(0.02)
        bp(VP, False)
        for e in ENTRIES: bp(e, True)
        calls = []; hits = {}; t1 = time.time(); ended = None
        while time.time() - t1 < 300:
            g.call('debug_continue'); quiet = time.time()
            while True:
                s = st()
                if s.get('paused'): break
                if time.time() - quiet > 0.3:
                    quiet = time.time()
                    if var('ACT') == 0 and var('CLK', 2) > 0: ended = var('CLK', 2); break
            if ended is not None: g.call('debug_pause'); break
            pc = s['pc'].upper()
            if pc == '5C19': break
            f = var('CLK', 2); calls.append([f, pc]); hits[pc] = hits.get(pc, 0) + 1
            if hits[pc] > 300: bp(pc, False)                       # a polling call: stop logging it
        for e in ENTRIES: bp(e, False)
        res = dict(unit=u, voice=n, end=ended, calls=calls,
                   summary={NAMES.get(k, k): c for k, c in hits.items()})
        print(json.dumps(dict(unit=u, voice=n, end=ended, summary=res['summary'])))
        open(A['out'], 'a').write(json.dumps(res) + '\n')
        break
    bp(V, False); bp('5C19', False); g.call('debug_pause')
