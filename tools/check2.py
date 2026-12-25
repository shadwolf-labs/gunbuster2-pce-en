"""Vol. 2: how far is each subtitle line's start on a built disc from the speech (final line times of tools/retime2.py)?
  python -X utf8 tools/check2.py NAME [story|cd]   -> summary, the lines far off, short cues. Read-only."""
import os, sys, json, difflib
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(P); sys.path[:0] = ['tools', 'script']
import retime2 as T, build_v2 as B, clips2
n = sys.argv[1]; C = json.load(open(f'work/test/{n}_cues.json')); CC = json.load(open(f'work/test/{n}_clipcues.json'))
def run(tag, L, cues, fps):
    out = []; miss = []; short = []
    for f, ls in L.items():
        cs = cues(f)
        if not cs: miss += [(f, x[2]) for x in ls]; continue
        short += [(f, e - s, ' '.join(t)) for s, e, t in cs if e - s < 60]
        cw = []; ct = []; lw = []; own = []; first = {}
        for s, e, t in cs:
            for w in ' '.join(t).split(): cw.append(w); ct.append(s / fps)
        for k, l in enumerate(ls):
            for i, w in enumerate(' '.join(B.wrap(l[2])).split()): lw.append(w); own.append((k, i))
        for a, b, m in difflib.SequenceMatcher(None, lw, cw, autojunk=False).get_matching_blocks():
            for j in range(m):
                if own[a + j][1] == 0: first[own[a + j][0]] = ct[b + j]
        for k, l in enumerate(ls):
            if k in first: out.append((round(first[k] - l[0], 2), f, round(l[0], 1), l[2]))
            else: miss.append((f, round(l[0], 1), l[2]))
    a = [abs(x[0]) for x in out]
    print(tag, 'lines', len(out), '<=.35', sum(x <= .35 for x in a), '.35-.8', sum(.35 < x <= .8 for x in a), '>.8', sum(x > .8 for x in a), 'under 1 s:', len(short))
    for x in sorted(out, key=lambda x: -abs(x[0])):
        if abs(x[0]) > .6: print('  ', *x)
    print('  not matched:', miss); print('  short:', short)
run('story', T.times(), lambda f: C.get(str(f)), B.FPS)
run('radio', T.cd_times(), lambda t: (CC.get(str(110 + clips2.CDID0 + int(str(t), 16))) or [0, []])[1], 60)
