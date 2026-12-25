"""Vol. 2 extras (clips + CD tracks): silence between a cue's start and the voice, from the speech detector. Read-only.
  python -X utf8 tools/check2x.py NAME"""
import os, sys, json
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(P); sys.path[:0] = ['tools', 'script']
import clips2
V = json.load(open('work/v2_align/x_vad.json')); C = json.load(open(f'work/test/{sys.argv[1]}_clipcues.json')); H = .032
def go(tag, src):
    r = []
    for key, fps, cues in src:
        v = V.get(key)
        if not v: continue
        for s, e, t in cues:
            i = int(s / fps / H); on = lambda j: 0 <= j < len(v) and v[j] > .5
            if on(i): 
                j = i
                while on(j - 1): j -= 1
                d = (i - j) * H                       # voice already going: how long (upper bound for 'late')
                r.append((0 if d < .35 else None, d, key, t)); continue
            j = i
            while j < len(v) and not on(j): j += 1
            r.append((-(j - i) * H if j < len(v) else -99, 0, key, t))
    w = [x for x in r if x[0] is not None]
    print(tag, 'cues', len(r), 'start in running speech (cannot tell)', len(r) - len(w), '| within .35:', sum(x[0] >= -.35 for x in w),
          '.35-.8:', sum(-.8 <= x[0] < -.35 for x in w), 'early >.8:', sum(x[0] < -.8 for x in w))
    for x in sorted(w, key=lambda x: x[0])[:14]: print('  ', round(x[0], 2), x[2], ' '.join(x[3])[:60])
go('clips', [('c' + f, clips2.FPS, v[1]) for f, v in C.items() if 'c' + f in V])
go('CD', [('t%02d' % t, 60, cs) for t, _, g, cs in clips2.cd_cues()])
S = json.load(open(f'work/test/{sys.argv[1]}_cues.json')); V = json.load(open('work/v2_align/vad.json'))
go('story (same method, for comparison)', [(f, 59.68, c) for f, c in S.items()])
