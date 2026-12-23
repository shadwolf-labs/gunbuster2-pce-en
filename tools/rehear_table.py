"""Side-by-side hearings for a re-heard set (tools/rehear_cut.py): draft Japanese/English, large-v3 (original),
large-v2, large-v3-turbo, medium, kotoba, anime-whisper -> work/asr_m/<set>/table.txt.
'!!' = the models' text differs much from the draft Japanese (median similarity < 0.6), or the draft is marked CHECK.
  python -X utf8 tools/rehear_table.py [set ...]"""
import os, sys, json, glob, difflib, re, importlib
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(P, 'script'))
MS = ['large-v2', 'large-v3-turbo', 'medium', 'kotoba-whisper-v2.0-faster', 'anime-whisper']
def norm(t): return re.sub(r'[\s、。…！？!?,.・「」『』〜ー~]', '', t or '')

def lines(s):
    """yield name, (start, end, source), large-v3 text, draft ja, draft en, note"""
    if s == 'v2cdda':
        T = importlib.import_module('v2_cdda_draft').T
        for fn in sorted(glob.glob(os.path.join(P, 'work', 'v2_cdda', 'track*.flac.asr.json'))):
            t = int(os.path.basename(fn)[5:7]); j = json.load(open(fn, encoding='utf-8'))
            for i, g in enumerate(j['segments'] if isinstance(j, dict) else j):
                en = T.get(t, [None] * 999)[i] if i < len(T.get(t, [])) else None
                yield (f't{t:02d}_{i:02d}', f'track {t} {g["start"]:.1f}-{g["end"]:.1f}s', g['text'].strip(),
                       g['text'].strip(), en, 'CHECK' if en and en.startswith('?') else '')
        return
    src, key, mod = dict(v1mov=('v1_voice_rows.json', 'mov', 'v1_voice_draft'),
                         v2voice=('v2_voice_rows.json', 'file', 'v2_voice_draft'),
                         v2clip=('v2_clip_rows.json', 'file', 'v2_clip_draft'))[s]
    D = importlib.import_module(mod).D
    for i, r in enumerate(json.load(open(os.path.join(P, 'work', src), encoding='utf-8'))):
        d = D.get(i); ja, en, note = (d if d else (None, None, 'dropped'))
        yield f'r{i:04d}', f'{key} {r[key]} {r["start"]:.1f}-{r["end"]:.1f}s', r['ja'], ja, en, note

for s in sys.argv[1:] or ['v1mov', 'v2voice', 'v2clip', 'v2cdda']:
    out = []; base = os.path.join(P, 'work', 'asr_m', s)
    for c, where, v3, ja, en, note in lines(s):
        hs = [('large-v3', v3)]
        for m in MS:
            p = os.path.join(base, m, c + '.txt')
            hs.append((m, open(p, encoding='utf-8').read().strip() if os.path.exists(p) else '-'))
        got = [h for _, h in hs[1:] if h != '-']
        sims = sorted(difflib.SequenceMatcher(None, norm(ja), norm(h)).ratio() for h in got) if ja else []
        sim = sims[len(sims) // 2] if sims else 1          # median model: most models disagree with the draft
        flag = '!!' if (ja and sim < 0.6) or 'CHECK' in (note or '') else '  '
        out.append(f"{flag} {s}:{c}  {where}  {note or ''}\n   draft: {ja}\n   EN:    {en}\n" +
                   ''.join(f"   {m[:15]:<16}{h}\n" for m, h in hs))
    open(os.path.join(base, 'table.txt'), 'w', encoding='utf-8').write('\n'.join(out))
    print(s, sum(o.startswith('!!') for o in out), 'flagged of', len(out))
