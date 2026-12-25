"""Vol. 2 story, independent of the speech models' word times: silence after each cue's start (speech detector), old disc vs new.
  python -X utf8 tools/check2v.py OLD NEW   - only voices where the detector hears anything near the cue (within 20 s)."""
import json, sys, os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = json.load(open('work/v2_align/vad.json')); H = .032
for n in sys.argv[1:]:
    C = json.load(open(f'work/test/{n}_cues.json')); r = []
    for f, cs in C.items():
        v = V[f]
        for s, e, t in cs:
            i = j = int(s / 59.68 / H)
            while j < len(v) and v[j] <= .5: j += 1
            if j < len(v) and (j - i) * H < 20: r.append(((j - i) * H, f, round(s / 59.68, 1), ' '.join(t)))
    g = [x[0] for x in r]; print(n, 'cues judged', len(g), '| voice within .35 s:', sum(x <= .35 for x in g), '.35-.8:', sum(.35 < x <= .8 for x in g), '> .8 s of silence first:', sum(x > .8 for x in g), '> 2 s:', sum(x > 2 for x in g))
last = sorted(r, reverse=True)[:45]
for x in last: print('  ', round(x[0], 1), *x[1:])
