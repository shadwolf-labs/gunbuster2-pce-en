"""Run tools/testmov1.py on all subtitled movies of a build, split over N emulators. python -X utf8 tools/testmovall.py NAME [N] [movies...]
Starts its own ggserve servers (GGREQ=mvA..), closes them at the end, prints the failures."""
import json, os, subprocess, sys, time
name = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 5; P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(P)
C = json.load(open(f'work/test/{name}_cues.json')); L = json.load(open('work/v1_loads.json'))
mv = [int(x) for x in sys.argv[3:]] or [int(k) for k in C]; mv.sort(key=lambda m: -(L[str(m)]['frames'] or 0))
parts = [[0, []] for _ in range(N)]
for m in mv: p = min(parts); p[0] += (L[str(m)]['frames'] or 0) + 300; p[1].append(m)
rf = f'captures/movies/{name}/results.jsonl'
if os.path.exists(rf): os.replace(rf, rf + '.old')
S = []; R = []
for i, (_, ms) in enumerate(parts):
    env = dict(os.environ, GGREQ=f'mv{i}'); d = f'captures/mv{i}'; os.makedirs(d, exist_ok=True)
    S.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggserve.py'], env=env, stdout=open(d + '/server.log', 'w'), stderr=subprocess.STDOUT)); time.sleep(1)
    src = f"ARGS=dict(name={name!r},movies={ms},tag={i})\ntry:\n    g.call('set_fast_forward_speed',speed=4); g.call('toggle_fast_forward',enabled=True)\nexcept Exception as e: print(e)\nexec(open('tools/testmov1.py',encoding='utf-8').read())\n"
    R.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggrun.py'], env=env, stdin=subprocess.PIPE, stdout=open(d + '/run.log', 'w', encoding='utf-8')))
    R[-1].stdin.write(src.encode()); R[-1].stdin.close()
for r in R: r.wait()
for i in range(N): open(f'captures/mv{i}/zz.py', 'w').write('raise SystemExit')
for s in S:
    try: s.wait(20)
    except Exception: s.kill()
res = [json.loads(l) for l in open(rf)] if os.path.exists(rf) else []
bad = [r for r in res if r.get('error') or r['cue_without_text'] or r['text_before_dark'] or not r['ended'] or r['same_box']]
print(name, 'tested', len(res), 'of', len(mv), 'bad', len(bad)); [print(b) for b in bad]
print('missing', sorted(set(mv) - {r['movie'] for r in res}), 'sec/movie', [r.get('sec') for r in res][:10])
for i in range(N): t = open(f'captures/mv{i}/run.log', encoding='utf-8').read(); print(t[t.find('Traceback'):][:800]) if 'Traceback' in t else None
