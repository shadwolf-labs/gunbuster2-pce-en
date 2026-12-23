"""Reference corpus from the finished Gunbuster PS2 translation (read-only: D:\\claude\\Gunbuster PS2\\script).
Same story (OVA retelling), so many PCE voice lines have a matching PS2 line: use it to correct speech-recognition
errors and keep the English consistent.

    import ps2ref; R = ps2ref.load(); ps2ref.best(R, 'ジャパニーズ', n=3) -> [(score, ja, en), ...]
usage: ps2ref.py <asr.json or text> ...   prints the best PS2 match for each line"""
import os, json, glob, re, difflib, sys

PS2 = r'D:\claude\Gunbuster PS2\script'
CACHE = os.path.join(os.path.dirname(__file__), '..', 'work', 'ps2ref.json')

def norm(s):
    s = re.sub(r'`\d+', '', s)
    s = re.sub(r'[\s　、。！？!?…‥・「」『』（）()\-ー～〜/／,.]', '', s)
    return s

def load():
    if os.path.exists(CACHE):
        return json.load(open(CACHE, encoding='utf8'))
    out = []
    for tsv in sorted(glob.glob(os.path.join(PS2, 'batches', '*.tsv'))):
        en = os.path.join(PS2, 'en', os.path.basename(tsv)[:-4] + '.json')
        if not os.path.exists(en): continue
        E = json.load(open(en, encoding='utf8'))
        for line in open(tsv, encoding='utf8').read().splitlines()[1:]:
            p = line.split('\t')
            if len(p) >= 3 and p[0] in E:
                for ja, e in zip(p[2].split(' / '), [E[p[0]]] * 9):
                    pass
                out.append([p[2], E[p[0]], p[1]])
    M = json.load(open(os.path.join(PS2, 'movies.json'), encoding='utf8'))
    for k, v in M.items():
        if k.startswith('_'): continue
        for c in v:
            if isinstance(c, list) and len(c) >= 4 and isinstance(c[3], dict) and c[3].get('jp'):
                out.append([c[3]['jp'], c[2], k])
    S = json.load(open(os.path.join(PS2, 'scenes.json'), encoding='utf8'))
    for k, v in S.items():
        if isinstance(v, str): out.append([k, v, 'scenes'])
    json.dump(out, open(CACHE, 'w', encoding='utf8'), ensure_ascii=False)
    return out

def best(R, q, n=3):
    qn = norm(q)
    if len(qn) < 2: return []
    sm = difflib.SequenceMatcher(autojunk=False)
    sm.set_seq2(qn)
    res = []
    for ja, en, src in R:
        jn = norm(ja)
        if not jn or abs(len(jn) - len(qn)) > max(len(qn), 8) * 3: continue
        sm.set_seq1(jn)
        if sm.real_quick_ratio() < 0.4 or sm.quick_ratio() < 0.4: continue
        # score: best partial match of the query inside the PS2 line
        m = sum(b.size for b in sm.get_matching_blocks())
        sc = m / len(qn)
        if sc >= 0.5: res.append((round(sc, 2), ja, en, src))
    res.sort(key=lambda x: (-x[0], len(x[1])))
    return res[:n]

if __name__ == '__main__':
    R = load(); print(len(R), 'PS2 lines', file=sys.stderr)
    for f in sys.argv[1:]:
        L = [s['text'] for s in json.load(open(f, encoding='utf8'))] if f.endswith('.json') else open(f, encoding='utf8').read().splitlines()
        for q in L:
            b = best(R, q, 1)
            print(q, '=>', b[0] if b else '-')
