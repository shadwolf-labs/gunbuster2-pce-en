"""Table of the six hearings per line: draft Japanese / English (script/v1_clip_draft.py), large-v3 (the original),
large-v2, large-v3-turbo, medium, kotoba, anime-whisper -> work/asr_m/table.txt. Lines where the models' text
differs much from the draft Japanese are marked '!!' (similarity < 0.6) for a careful listen."""
import os, sys, json, glob, difflib, re
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(P, 'tools')); sys.path.insert(0, os.path.join(P, 'script'))
import v1_clip_draft as V
MS = ['large-v2', 'large-v3-turbo', 'medium', 'kotoba-whisper-v2.0-faster', 'anime-whisper']
def norm(t): return re.sub(r'[\s、。…！？!?,.・「」『』〜ー~]', '', t or '')
out = []
for w in sorted(glob.glob(os.path.join(P, 'work', 'asr_m', 'wav', '*.wav'))):
    c = os.path.basename(w)[:-4]; f = int(c[1:4]); i = int(c[5:7])
    fn = os.path.join(P, 'work', 'v1_bvoice', f'b{f:03d}.wav.novad.asr.json')
    if not os.path.exists(fn): fn = fn.replace('.novad', '')
    j = json.load(open(fn, encoding='utf-8')); segs = j['segments'] if isinstance(j, dict) else j
    d = V.D[f][i] if i < len(V.D[f]) else None
    ja, en = (d or (None, None))
    hs = [('large-v3', segs[i]['text'].strip())]
    for m in MS:
        p = os.path.join(P, 'work', 'asr_m', m, c + '.txt')
        hs.append((m, open(p, encoding='utf-8').read().strip() if os.path.exists(p) else '-'))
    sim = min(difflib.SequenceMatcher(None, norm(ja), norm(h)).ratio() for _, h in hs[1:] if h != '-') if ja else 1
    flag = '!!' if ja and sim < 0.6 else '  '
    out.append(f"{flag} {c}  {segs[i]['start']:.1f}-{segs[i]['end']:.1f}s\n   draft: {ja}\n   EN:    {en}\n" +
               ''.join(f"   {m:<16}{h}\n" for m, h in hs))
open(os.path.join(P, 'work', 'asr_m', 'table.txt'), 'w', encoding='utf-8').write('\n'.join(out))
print(sum(o.startswith('!!') for o in out), 'flagged of', len(out))
