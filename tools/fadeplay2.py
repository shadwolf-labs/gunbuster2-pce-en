"""Exec'd inside ggserve (tools/ggrun.py tools/fadeplay2.py): auto-play a Vol. 2 subtitle test disc and record every
voice clip as video, for the black/fade map (tools/fademap2.py analyses the videos).
- breakpoint on the voice hook V (subs2 stub): at each voice start save work/fade/vNNNN_voice.state (NNNN = voice
  sector) and the most recent idle state (>= 3 s old) as vNNNN_pre.state (jump states for testing each scene),
  then record work/fade/vNNNN.avi from the moment AD_CPLAY returns (video frame 0 = engine clock 0) until the engine says the voice is over (ACT = 0).
- while no voice plays: tap I every ~0.6 s at fast-forward (text pages, choices take the first answer).
Settings come from the globals ARGS (dict) if defined: disc (cue path), state (start state or None = power-on),
minutes, labels (work/subs2_labels.json)."""
import os, json, time, shutil
P = os.path.abspath('.').replace('\\', '/')
A = dict(disc=f'{P}/work/test/vol2_subA.cue', state=None, minutes=60)
A.update(globals().get('ARGS', {}))
L = json.load(open('work/subs2_labels.json'))
V = '%04X' % json.load(open('work/subs2_stub_labels.json'))['V']
VP = '%04X' % L['VPLAYED']               # just after the engine's AD_CPLAY call
OUT = f'{P}/work/fade'; os.makedirs(OUT, exist_ok=True)
ACT = 5 * 0x2000 + (L['ACT'] - 0xC000)
log = open(f'{OUT}/play.log', 'a')
def say(*x): print(*x); log.write(' '.join(map(str, x)) + '\n'); log.flush()

g.call('load_media', file_path=A['disc'])
if A['state']: g.call('load_state_file', file_path=A['state'])
g.call('set_breakpoint', address=V, execute=True)
g.call('set_fast_forward_speed', speed=4)
t0 = time.time(); last_tap = 0; idle_states = []; seen = set(); nidle = 0
g.call('toggle_fast_forward', enabled=True); g.call('debug_continue')
while time.time() - t0 < A['minutes'] * 60:
    st = json.loads(text(g.call('debug_get_status')))
    if st.get('paused'):
        if st['pc'].upper().lstrip('0X$') != V: g.call('debug_continue'); continue
        z = mem(g, 1, 0xF8, 8); key = '%04X' % ((z[5] << 8) | z[6])
        rep = key in seen; seen.add(key); tag = key + ('_r%d' % len([k for k in seen if k == key]) if rep else '')
        g.call('save_state_file', file_path=f'{OUT}/v{key}_voice.state')
        old = [s for s in idle_states if time.time() - s[0] >= 3]
        if old: shutil.copyfile(old[-1][1], f'{OUT}/v{key}_pre.state')
        g.call('toggle_fast_forward', enabled=False)
        avi = f'{OUT}/v{key}.avi'
        if os.path.exists(avi): os.remove(avi)
        g.call('remove_breakpoint', address=V); g.call('set_breakpoint', address=VP, execute=True)
        g.call('debug_continue')                            # run AD_CPLAY: video frame 0 = engine clock 0
        while not json.loads(text(g.call('debug_get_status'))).get('paused'): time.sleep(0.02)
        g.call('remove_breakpoint', address=VP); g.call('set_breakpoint', address=V, execute=True)
        g.call('start_video_recording', file_path=avi, quality='high', scale=1, aspect_ratio='square')
        g.call('debug_continue'); ts = time.time()
        time.sleep(1.0)
        while True:
            a = mem(g, 2, ACT, 1)[0]
            if a == 0: break
            if time.time() - ts > 400: say('timeout', key); break
            time.sleep(0.25)
        g.call('stop_video_recording')
        say('voice', key, 'recorded %.1f s' % (time.time() - ts), 'at %.0f s' % (time.time() - t0))
        g.call('toggle_fast_forward', enabled=True); last_tap = time.time()
        continue
    if time.time() - last_tap > 0.6:
        g.call('controller_macro', commands=[{'tap': 'run' if time.time() - t0 < 25 else 'I'}]); last_tap = time.time()
        if not idle_states or time.time() - idle_states[-1][0] > 2:
            fn = f'{OUT}/idle{nidle % 4}.state'; nidle += 1
            g.call('debug_pause'); g.call('save_state_file', file_path=fn); g.call('debug_continue')
            idle_states = [s for s in idle_states if s[1] != fn] + [(time.time(), fn)]
    time.sleep(0.05)
g.call('debug_pause'); g.call('remove_breakpoint', address=V); g.call('toggle_fast_forward', enabled=False)
shot(g, f'{OUT}/end.png'); say('done', len(seen), 'voices:', sorted(seen))
