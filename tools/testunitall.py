"""Run tools/testunit2.py on Vol. 2 scenes of a build, split over N emulators.
  python -X utf8 tools/testunitall.py NAME [N] [scenes...]      (needs work/test/unit_entry.state; default scenes 0-83)
Starts its own ggserve servers (GGREQ=un0..), closes them at the end, prints the failures."""
import json, os, subprocess, sys, time
name = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 6; P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); os.chdir(P)
C = json.load(open(f'work/test/{name}_cues.json')); mv = [int(x) for x in sys.argv[3:]] or list(range(84)); N = min(N, len(mv))
parts = [[0, mv[i::N]] for i in range(N)]; rf = f'captures/units/{name}/results.jsonl'
if os.path.exists(rf): os.replace(rf, rf + '.old')
S = []; R = []
for i, (_, ms) in enumerate(parts):
    env = dict(os.environ, GGREQ=f'un{i}'); d = f'captures/un{i}'; os.makedirs(d, exist_ok=True)
    S.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggserve.py'], env=env, stdout=open(d + '/server.log', 'w'), stderr=subprocess.STDOUT)); time.sleep(1)
    src = f"ARGS=dict(name={name!r},disc={P!r}+'/work/test/{name}.cue',entry={P!r}+'/work/test/unit_entry.state',units={ms},tag={i})\ntry:\n    g.call('set_fast_forward_speed',speed=4); g.call('toggle_fast_forward',enabled=True)\nexcept Exception as e: print(e)\nexec(open('tools/testunit2.py',encoding='utf-8').read())\n"
    R.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggrun.py'], env=env, stdin=subprocess.PIPE, stdout=open(d + '/run.log', 'w', encoding='utf-8')))
    R[-1].stdin.write(src.encode()); R[-1].stdin.close()
for i, r in enumerate(R):                                          # (an emulator that did not start would leave its run waiting for ever)
    while r.poll() is None:
        if S[i].poll() is not None: r.kill(); print('EMULATOR', i, 'STOPPED - scenes to run again:', parts[i][1]); break
        time.sleep(.5)
for i in range(N): open(f'captures/un{i}/zz.py', 'w').write('raise SystemExit')
for s in S:
    try: s.wait(20)
    except Exception: s.kill()
res = [json.loads(l) for l in open(rf)] if os.path.exists(rf) else []
done = {r['unit'] for r in res if r.get('returned')}; V = [r for r in res if 'voice' in r]
bad = [r for r in V if not r['act'] and r['cues'] or r['wrong_length'] or r['cue_without_text'] or r['text_before_dark'] or r['same_box']]
print(name, 'scenes ended', len(done), 'of', len(mv), '| voices', len({r['voice'] for r in V}), 'cues', sum(r['cues'] for r in V), 'bad', len(bad)); [print(b) for b in bad]
print('not ended', sorted(set(mv) - done), 'subtitled voices not seen', sorted({int(k) for k in C} - {r['voice'] for r in V}))
for i in range(N): t = open(f'captures/un{i}/run.log', encoding='utf-8').read(); print(t[t.find('Traceback'):][:800]) if 'Traceback' in t else None
