"""Vol. 1 movie subtitles: line times fitted to the speech (user 2026-12-24: timing of Vol. 1 not good).
Before, build_v1 used the raw Whisper row times; a row's start was often the end of the row before, up to 20 s early.
Here every line's Japanese text is matched, letter by letter and in order, with the word times of several speech models
(work/v1_align/<model>.json from tools/align1.py): per model a global alignment of all lines of the movie with all
words heard; a line's start / end = its first / last matched letters, moved out by the letters not matched. Models are
then combined (median of those that agree).
  python -X utf8 tools/retime1.py          -> work/v1_align/match.json + a report (rows to check by hand)
times() = final times, used by build_v1.movie_cues."""
import os, sys, json, unicodedata, statistics as S
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(P, 'script'))
MODELS = ['large-v3-turbo', 'large-v2', 'medium']

def norm(s):
    s = unicodedata.normalize('NFKC', s); out = []
    for c in s:
        if 'ァ' <= c <= 'ヶ': c = chr(ord(c) - 0x60)
        if c.isalnum() or c == 'ー': out.append(c.lower())
    return out

def lines(rows, D):
    """-> {movie: [(key, ja, old start, old end)]}"""
    out = {}
    for i, r in enumerate(rows):
        v = D.get(i)
        if not v: continue
        if len(v) > 3 and v[3]:
            for k, (a, b, en) in enumerate(v[3]): out.setdefault(r['mov'], []).append((f'{i}.{k}', None, a, b, en))
        elif v[1]: out.setdefault(r['mov'], []).append((str(i), v[0], r['start'], r['end'], v[1]))
    for m in out: out[m].sort(key=lambda x: x[2])
    return out

def align(a, b):
    """Global alignment (match +2, mismatch -1, gap -0.6); returns [(i, j)] of equal letters."""
    n, m = len(a), len(b); G = -0.6
    H = [[0.0] * (m + 1) for _ in range(n + 1)]; T = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1): H[i][0] = i * G; T[i][0] = 1
    for j in range(1, m + 1): H[0][j] = j * G; T[0][j] = 2
    for i in range(1, n + 1):
        ai = a[i - 1]; hp = H[i - 1]; hc = H[i]; tc = T[i]
        for j in range(1, m + 1):
            d = hp[j - 1] + (2 if ai == b[j - 1] else -1); u = hp[j] + G; l = hc[j - 1] + G
            if d >= u and d >= l: hc[j] = d
            elif u >= l: hc[j] = u; tc[j] = 1
            else: hc[j] = l; tc[j] = 2
    i, j = n, m; out = []
    while i or j:
        t = T[i][j]
        if i and j and t == 0:
            if a[i - 1] == b[j - 1]: out.append((i - 1, j - 1))
            i -= 1; j -= 1
        elif i and (t == 1 or not j): i -= 1
        else: j -= 1
    return out[::-1]

def match(movie_lines, words):
    a = []; own = []
    for k, (key, ja, *_) in enumerate(movie_lines):
        for p, c in enumerate(norm(ja or '')): a.append(c); own.append((k, p))
    b = []; tm = []
    for s, e, w in words:
        cs = norm(w)
        for p, c in enumerate(cs): b.append(c); tm.append((s + (e - s) * p / len(cs), s + (e - s) * (p + 1) / len(cs)))
    hit = {}; used = set()
    for i, j in align(a, b): hit.setdefault(own[i][0], []).append((own[i][1], j)); used.add(j)
    res = {}
    for k, h in hit.items():
        n = len(norm(movie_lines[k][1])); 
        # drop stray far letters: keep the biggest group with no gap > 2.5 s
        gr = [[h[0]]]
        for x, y in zip(h, h[1:]):
            if tm[y[1]][0] - tm[x[1]][1] > 2.5: gr.append([])
            gr[-1].append(y)
        g = max(gr, key=len)
        res[k] = dict(cov=round(len(g) / n, 2), s=round(tm[g[0][1]][0], 2), e=round(tm[g[-1][1]][1], 2), head=g[0][0], tail=n - 1 - g[-1][0], n=n)
    return res

def main():
    import v1_voice_draft as V
    rows = json.load(open(os.path.join(P, 'work', 'v1_voice_rows.json'), encoding='utf-8')); L = lines(rows, V.D)
    W = {}
    for md in MODELS:
        f = os.path.join(P, 'work', 'v1_align', md + '.json')
        if os.path.exists(f): W[md] = json.load(open(f, encoding='utf-8'))
    out = {}; bad = []
    for m, ls in sorted(L.items()):
        R = {md: match(ls, W[md].get(str(m), [])) for md in W}
        for k, (key, ja, a, b, en) in enumerate(ls):
            c = [(md, R[md][k]) for md in R if k in R[md] and R[md][k]['cov'] >= 0.45]
            out[key] = dict(mov=m, ja=ja, en=en, old=[a, b], ev={md: [r['s'], r['e'], r['cov'], r['head'], r['tail']] for md, r in c})
            if ja is None: out[key]['sub'] = True
            st = [r['s'] for _, r in c]
            if ja and (len(c) < 2 or max(st) - min(st) > 0.7): bad.append(key)
    json.dump(out, open(os.path.join(P, 'work', 'v1_align', 'match.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(out), 'lines;', len(bad), 'need a look:', ' '.join(bad)); d = []
    for k, o in out.items():
        if o['ev'] and k not in bad: d.append((S.median(e[0] for e in o['ev'].values()) - o['old'][0], k))
    d.sort(); print('old start early by >0.4 s:', sum(x > .4 for x, _ in d), ' late by >0.4 s:', sum(x < -.4 for x, _ in d), 'of', len(d)); print('worst', d[-12:], d[:6])

def times():
    """-> {movie: [(start, end, English)]}: automatic times (two best models; medium runs ~0.2 s late, used only alone),
    then the hand-checked lines of script/v1_retime.py."""
    import v1_retime as H
    M = json.load(open(os.path.join(P, 'work', 'v1_align', 'match.json'), encoding='utf-8')); out = {}; auto = {}
    for key, o in M.items():
        if int(key.split('.')[0]) in H.FIX: continue
        ev = [o['ev'][md] for md in MODELS[:2] if md in o['ev']]; lag = 0.0
        if not ev and 'medium' in o['ev']: ev = [o['ev']['medium']]; lag = 0.2
        if not ev: s, e = o['old']; UNSURE.append((key, o['mov'], o['en']))
        else:
            s = S.mean(x[0] for x in ev) - lag - 0.12 * min(4, min(x[3] for x in ev)); e = S.mean(x[1] for x in ev) - lag + 0.12 * min(4, min(x[4] for x in ev))
        auto[key] = 1; out.setdefault(o['mov'], []).append([max(0.0, s), e, o['en']])
    rows = json.load(open(os.path.join(P, 'work', 'v1_voice_rows.json'), encoding='utf-8'))
    for i, v in H.FIX.items():
        for x in v or []: out.setdefault(rows[i]['mov'], []).append(list(x))
    for m, v in H.NEW.items(): out.setdefault(m, []).extend(list(x) for x in v)
    for m, v in out.items():
        v.sort()
        for a, b in zip(v, v[1:]): a[1] = min(a[1], b[0])
        for x in v: assert x[1] - x[0] > 0.2, (m, x, v)
    return out
UNSURE = []

if __name__ == '__main__': main()
