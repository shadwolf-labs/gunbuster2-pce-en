"""Do subtitles STOP with the voice? cue ends vs the fitted line ends, both volumes (user's rule 2026-12-24: starts and stops with the voice;
a line that would flash by is held to 1.5 s).   python -X utf8 tools/checkend.py V1NAME V2NAME"""
import json, sys, os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = ['tools', 'script']
import retime1, retime2, clips2
def norm(t): return ' '.join(t.split())
def rep(name, sets):
    r = []; short = 0; n = 0
    for key, cues, lines, fps in sets:
        for c in cues:
            if c[1] >= 0xFF00: continue
            n += 1; t = norm(' '.join(c[2])); s, e = c[0] / fps, c[1] / fps
            m = [l for l in lines if abs(l[0] - s) < 4 and (norm(l[2]) in t or t in norm(l[2]))]
            if not m: continue
            v = max(l[1] for l in m if norm(l[2]) in t or len(m) == 1) if any(norm(l[2]) in t for l in m) else m[0][1]
            r.append((e - v, key, round(s, 1), round(e - s, 2), t[:60]))
    late = [x for x in r if x[0] > .35 and x[3] > 1.55]; early = [x for x in r if x[0] < -.35]; held = [x for x in r if x[0] > .35 and x[3] <= 1.55]
    print(f'{name}: {n} cues, {len(r)} compared | stop within .35 s: {len(r) - len(late) - len(early) - len(held)} | held to 1.5 s (short): {len(held)} | stays too long: {len(late)} | stops early: {len(early)} | under 1.2 s: {sum(x[3] < 1.2 for x in r)}')
    for x in sorted(late, reverse=True)[:8]: print('   long ', '%.2f' % x[0], *x[1:])
    for x in sorted(early)[:8]: print('   early', '%.2f' % x[0], *x[1:])
a, b = sys.argv[1:3]
C = json.load(open(f'work/test/{a}_cues.json')); T = retime1.times(); rep('V1 movies', [(m, C[m], T[int(m)], 59.68) for m in C])
C = json.load(open(f'work/test/{b}_cues.json')); T = retime2.times(); rep('V2 story', [(m, C[m], T[int(m)], 59.68) for m in C])
C = json.load(open(f'work/test/{b}_clipcues.json')); T = retime2.cd_times()
rep('V2 dramas', [(t, C[str(110 + clips2.CDID0 + int(str(t), 16))][1], T[t], 60) for t in T])
