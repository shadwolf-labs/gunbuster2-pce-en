"""Exec'd inside ggserve: play every Vol. 2 scene ("unit") directly and record each voice clip for the fade map.
Jump method: work/test/unit_entry.state is paused at $5C07, where X = scene number about to be loaded ($44C8,
file $8C record X+1) and played (JSR $42B9 -> scene player $8998). Setting X there plays any scene.
For each unit u: work/units/uNN.state = that state with X = u (the jump state for testing the unit), then run:
 - voice hook V hit -> as tools/fadeplay2.py: run AD_CPLAY to VPLAYED, record work/fade/vSSSS.avi until ACT = 0
   (or, when the clip has no subtitles, until ADPCM stops; at most clip length + 3 s);
 - $5C19 hit (scene player returned) -> unit done.  Limits: 8 min per unit; units list from ARGS['units'].
Log: work/units/units.json {u: [voice sectors]}."""
import os, json, time
P = os.path.abspath('.').replace('\\', '/')
A = dict(disc=f'{P}/work/test/vol2_subB.cue', units=range(0, 64), entry=f'{P}/work/test/unit_entry.state')
A.update(globals().get('ARGS', {}))
import sys, importlib; sys.path.insert(0, 'tools'); import subs2; importlib.reload(subs2)
R = subs2.build(); L = R['labels']                       # the engine is written into RAM after each state load
V = '%04X' % R['stub_labels']['V']
def poke(area, off, data):
    for i in range(0, len(data), 256):
        g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in data[i:i + 256]))
VP = '%04X' % L['VPLAYED']; END = '5C19'
ACT = 5 * 0x2000 + (L['ACT'] - 0xC000)
OUT = f'{P}/work/fade'; UD = f'{P}/work/units'; os.makedirs(OUT, exist_ok=True); os.makedirs(UD, exist_ok=True)
lp = f'{UD}/units.json'; units = json.load(open(lp)) if os.path.exists(lp) else {}
log = open(f'{UD}/play.log', 'a')
def say(*x): print(*x); log.write(' '.join(map(str, x)) + '\n'); log.flush()
def st(): return json.loads(text(g.call('debug_get_status')))
def bp(a, on):
    try: g.call('set_breakpoint' if on else 'remove_breakpoint', address=a, **({'execute': True} if on else {}))
    except Exception: pass
def adpcm_playing(): return json.loads(text(g.call('get_adpcm_status'))).get('playing')

g.call('load_media', file_path=A['disc'])
for u in A['units']:
    g.call('load_state_file', file_path=A['entry'])
    poke(2, 5 * 0x2000 + (subs2.BASE - 0xC000), R['blob']); poke(14, R['stub'][0], R['stub'][1])   # current engine
    bp('5C07', False)
    g.rpc('tools/call', name='write_huc6280_register', arguments={'name': 'X', 'value': '%02X' % u})
    g.call('save_state_file', file_path=f'{UD}/u{u:02d}.state')
    bp(V, True); bp(END, True)
    t0 = time.time(); voices = []; last_tap = time.time()
    g.call('toggle_fast_forward', enabled=True); g.call('debug_continue')
    while time.time() - t0 < 480:
        s = st()
        if s.get('paused'):
            pc = s['pc'].upper()
            if pc == END: break
            say('unit', u, 'paused at', pc)
            if pc != V: g.call('debug_continue'); continue
            z = mem(g, 1, 0xF8, 8); key = '%04X' % ((z[5] << 8) | z[6]); voices.append(key)
            vlen = (z[0] | z[1] << 8) * 4096 / 16000            # clip length (s) from the sector count
            g.call('toggle_fast_forward', enabled=False)
            bp(V, False); bp(VP, True); g.call('debug_continue')
            tw = time.time()
            while not st().get('paused') and time.time() - tw < 30: time.sleep(0.02)
            s2 = st(); say('unit', u, 'at VPLAYED?', s2)
            bp(VP, False); bp(V, True)
            if s2.get('pc', '').upper() != VP: g.call('debug_pause'); say('unit', u, 'VPLAYED not reached'); break
            avi = f'{OUT}/v{key}.avi'
            if os.path.exists(avi): os.remove(avi)
            g.call('start_video_recording', file_path=avi, quality='high', scale=1, aspect_ratio='square')
            g.call('debug_continue'); ts = time.time(); time.sleep(1.0)
            while time.time() - ts < vlen + 3:
                if mem(g, 2, ACT, 1)[0] == 0 and not adpcm_playing(): break
                time.sleep(0.25)
            g.call('stop_video_recording'); g.call('toggle_fast_forward', enabled=True)
            say('unit', u, 'voice', key, '%.1f s' % (time.time() - ts)); last_tap = time.time()
            continue
        if time.time() - last_tap > 3:                       # text pages inside a unit, if any
            g.call('controller_macro', commands=[{'tap': 'I'}]); last_tap = time.time()
        time.sleep(0.05)
    else:
        say('unit', u, 'TIMEOUT')
    g.call('debug_pause'); bp(V, False); bp(END, False); g.call('toggle_fast_forward', enabled=False)
    shot(g, f'{UD}/u{u:02d}_end.png')
    units[str(u)] = voices; json.dump(units, open(lp, 'w'), indent=0)
    say('unit', u, 'done', voices, '%.0f s' % (time.time() - t0))
