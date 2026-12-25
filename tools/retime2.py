"""Vol. 2 story voices and radio dramas: line times fitted to the speech (user 2026-12-24), same method as retime1.py.
  python -X utf8 tools/retime2.py   -> work/v2_align/match.json, match_cd.json + report (lines to check, speech without a line)
times() -> {voice file: [(start, end, English)]}; cd_times() -> {track: {segment: (start, end)}}.
Hand-checked lines: script/v2_retime.py (FIX, NEW, CDFIX, CDNEW)."""
import os, re, sys, json, statistics as S
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(P, 'script'), os.path.join(P, 'tools')]
import retime1 as R
MODELS = R.MODELS
def jl(*a): return json.load(open(os.path.join(P, 'work', *a), encoding='utf-8'))
def words(pre=''):
    return {m: jl('v2_align', pre + m + '.json') for m in MODELS if os.path.exists(os.path.join(P, 'work', 'v2_align', pre + m + '.json'))}
def story_lines():
    import v2_voice_draft as V
    L = R.lines([dict(r, mov=r['file']) for r in jl('v2_voice_rows.json')], V.D)
    for f, ls in L.items():                      # long rows with as many Japanese as English sentences: one line per
        out = []                                 # sentence, each with its own time (key 'row.s0', 'row.s1', ...)
        for key, ja, a, b, en in ls:
            J = [x for x in re.findall(r'[^。!?！？]+[。!?！？…]*', ja or '') if R.norm(x)]; E = re.findall(r'\S.*?(?:[.!?]+(?=\s|$)|$)', en)
            if b - a < 7 or len(J) < 2 or len(J) != len(E): out.append((key, ja, a, b, en)); continue
            n = [len(R.norm(x)) for x in J]; t = a
            for k, (x, y) in enumerate(zip(J, E)): d = (b - a) * n[k] / sum(n); out.append((f'{key}.s{k}', x, t, t + d, y)); t += d
        L[f] = out
    return L
def cd_lines():
    import v2_cdda_draft as CD; out = {}
    for t, L in CD.T.items():
        j = jl('v2_cdda', f'track{t:02d}.flac.asr.json'); sg = j['segments'] if isinstance(j, dict) else j
        out[t] = [(f'{t}.{i}', s.get('text') or s.get('ja'), s['start'], s['end'], en.lstrip('?')) for i, (s, en) in enumerate(zip(sg, L)) if en]
    return out
def evidence(L, W, key):
    out = {}
    for m, ls in sorted(L.items()):
        M = {md: R.match(ls, W[md].get(key(m), [])) for md in W}
        for k, (kk, ja, a, b, en) in enumerate(ls):
            out[kk] = dict(mov=m, ja=ja, en=en, old=[a, b], ev={md: [M[md][k][x] for x in ('s', 'e', 'cov', 'head', 'tail')] for md in W if k in M[md] and M[md][k]['cov'] >= .45})
            if ja is None: out[kk]['sub'] = True
    return out
def onset(v, lo, hi, prev=0.0):
    """first moment in lo..hi (s) where the speech detector goes from quiet to >= 0.13 s of speech, else None"""
    if not v: return None
    i = max(1, int(max(lo, prev) / .032))
    while i < min(len(v) - 4, int(hi / .032) + 1):
        if min(v[i:i + 4]) > .5 and v[i - 1] <= .5: return i * .032
        i += 1
def fit(o, v=None, prev=0.0):
    """(start, end, sure) of one line: mean of the two large models; where they differ (a model often stretches a
    line's first word back over the silence before it) and for the last few tenths, the speech detector v decides."""
    ev = [o['ev'][m] for m in MODELS[:2] if m in o['ev']]; lag = 0.0; md = o['ev'].get('medium')
    if len(ev) == 2 and md and abs(ev[0][1] - ev[1][1]) > .8: ev = [min(ev, key=lambda x: abs(x[1] - md[1]))]   # one matched elsewhere
    if not ev and 'medium' in o['ev']: ev = [o['ev']['medium']]; lag = .2
    if not ev: return o['old'][0], o['old'][1], False
    st = [x[0] - lag - .12 * min(4, x[3]) for x in ev]; s = S.mean(st)
    e = S.mean(x[1] for x in ev) - lag + .12 * min(4, min(x[4] for x in ev))
    if max(st) - min(st) > .35: s = onset(v, min(st) - .2, max(st), prev) or max(st)
    else: s = onset(v, s - .3, s + .5, prev) or s
    return max(0.0, min(s, e - .3)), e, True
def look(o):
    if o.get('sub'): return False
    st = [x[0] - (.2 if m == 'medium' else 0) for m, x in o['ev'].items()]
    return len(st) < 2 or max(st) - min(st) > .7
def times():
    import v2_retime as H; out = {}; VD = jl('v2_align', 'vad.json'); pm, pe = None, 0
    for key, o in jl('v2_align', 'match.json').items():
        if o['mov'] != pm: pm, pe = o['mov'], 0
        s, e, _ = fit(o, VD[str(pm)], pe); pe = e - .15
        if key in H.FIX or key.split('.')[0] in H.FIX: continue
        out.setdefault(o['mov'], []).append([s, e, o['en']])
    rows = jl('v2_voice_rows.json')
    for k, v in H.FIX.items():
        for x in v or []: out.setdefault(rows[int(k.split('.')[0])]['file'], []).append(list(x))
    for f, v in H.NEW.items(): out.setdefault(f, []).extend(list(x) for x in v)
    for f, v in out.items():
        v.sort()
        for a, b in zip(v, v[1:]): a[1] = min(a[1], b[0])
        for x in v: assert x[1] - x[0] > .2, (f, x, v)
    return out
def cd_times():
    """-> {CD track: [(start, end, English)]} for the radio dramas (5, 27-37)."""
    import v2_retime as H; out = {}
    VD = jl('v2_align', 'x_vad.json'); pm, pe = None, 0
    for key, o in jl('v2_align', 'match_cd.json').items():
        t = int(key.split('.')[0])
        if t != 5 and not 27 <= t <= 37: continue
        if t != pm: pm, pe = t, 0
        s, e, _ = fit(o, VD['t%02d' % t], pe); pe = e - .15
        out.setdefault(t, []).extend(list(x) for x in (H.CDFIX[key] or [])) if key in H.CDFIX else out.setdefault(t, []).append([s, e, o['en']])
    for t, v in out.items():
        v.extend(list(x) for x in H.CDNEW.get(t, [])); v.sort()
        for a, b in zip(v, v[1:]): a[1] = min(a[1], b[0])
        for x in v: assert x[1] - x[0] > .1, (t, x)
    return out
def cd_new(t):
    import v2_retime as H; return list(H.CDNEW.get(t, []))
def loose(L, W, key, vad):
    """speech heard by both large models that belongs to no line -> [(m, start, end, text)]"""
    out = []
    for m in sorted(L):
        got = {}
        for md in MODELS[:2]:
            ws = W[md].get(key(m), []); a = [c for l in L[m] for c in R.norm(l[1] or '')]; b = []; own = []
            for i, w in enumerate(ws):
                for c in R.norm(w[2]): b.append(c); own.append(i)
            hit = {own[j] for _, j in R.align(a, b)}; grp = []
            subs = [(l[2], l[3]) for l in L[m] if l[1] is None]
            for i, w in enumerate(ws):
                if i in hit or any(x - .3 <= w[0] <= y + .3 for x, y in subs): continue
                if grp and i - grp[-1][3] <= 1 and w[0] - grp[-1][1] < 1.2: grp[-1][1] = w[1]; grp[-1][2] += w[2]; grp[-1][3] = i
                else: grp.append([w[0], w[1], w[2], i])
            got[md] = [g for g in grp if len(R.norm(g[2])) >= 3]
        A, B = (got.get(x, []) for x in MODELS[:2])
        for g in A:
            o = [h for h in B if h[0] < g[1] + .5 and h[1] > g[0] - .5]
            v = vad[key(m)][int(g[0] / .032):int(g[1] / .032) + 1]; p = sum(x > .5 for x in v) / max(1, len(v))
            if o: out.append((m, g[0], g[1], round(p, 2), g[2], ' || '.join(h[2] for h in o)))
    return out
def main():
    for nm, L, pre, key in (('story', story_lines(), '', str), ('cd', cd_lines(), 'x_', lambda t: 't%02d' % t)):
        W = words(pre); E = evidence(L, W, key)
        json.dump(E, open(os.path.join(P, 'work', 'v2_align', 'match.json' if nm == 'story' else 'match_cd.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        bad = [k for k, o in E.items() if look(o)]
        print('=====', nm, list(W), len(E), 'lines;', len(bad), 'to look at')
        for k in bad: o = E[k]; print(k, 'v', o['mov'], o['old'], o['ja'], '|', o['en'], '|', {m[-5:]: x[:3] for m, x in o['ev'].items()})
        print('--- speech without a line')
        for x in loose(L, W, key, jl('v2_align', pre + 'vad.json')): print(*x)
if __name__ == '__main__': main()
