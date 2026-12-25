"""Like rehear_seg.py for Vol. 1 movies, but with the constant offset of the decoded ADPCM removed (it drowns quiet voices) and a 90 Hz high-pass.
<asr_env python> -X utf8 tools/rehear_dc.py mov:start-end ...      hear stretches with 4 models (vNNN = Vol. 2 voice file)
<asr_env python> -X utf8 tools/rehear_dc.py --vad                  speech detector over all movies, cleaned audio -> work/v1_align/vad_dc.json"""
import os, sys, json, glob
s = open('tools/rehear_seg.py', encoding='utf-8').read(); s = s[:s.index('segs = []')].replace("os.path.dirname(os.path.dirname(os.path.abspath(__file__)))", "os.path.abspath('.')")
exec(s)
def clean(m):
    w = wave.open(f'work/v2_voice/voice{int(m[1:]):03d}.wav' if str(m)[0] == 'v' else f'work/v1_movies/mov{int(m):03d}.wav'); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    k = int(sr / 90); c = np.cumsum(np.insert(np.pad(x, (k // 2, k - k // 2 - 1), 'edge'), 0, 0.0, axis=0).astype(np.float64)); x = x - ((c[k:] - c[:-k]) / k)[:len(x)]
    n = int(len(x) * 16000 / sr); return np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)
if __name__ == '__main__' and sys.argv[1] == '--vad':
    from faster_whisper.vad import get_vad_model
    M = get_vad_model(); out = {}
    for f in sorted(glob.glob('work/v1_movies/mov*.wav')):
        m = int(os.path.basename(f)[3:6]); x = clean(m); x *= .7 / max(1, np.abs(x).max()); x = np.pad(x, (0, 512 - len(x) % 512)); out[m] = [round(float(p), 2) for p in np.asarray(M(x)).ravel()]
    json.dump(out, open('work/v1_align/vad_dc.json', 'w')); print('movies', len(out))
elif __name__ == '__main__':
    segs = []
    for a in (open(sys.argv[1][1:]).read().split() if sys.argv[1][0] == '@' else sys.argv[1:]):
        m, r = a.split(':'); b, e = map(float, r.split('-')); x = clean(m)[int(max(0, b) * 16000):int(e * 16000)]; z = np.zeros(8000, np.float32); segs.append((a, np.concatenate([z, x * .7 / max(1, np.abs(x).max()), z])))
    res = {a: [] for a, _ in segs}
    for name in ('large-v3', 'large-v2', 'kotoba-tech/kotoba-whisper-v2.0-faster', 'large-v3-turbo'):
        M = WhisperModel(name, device='cuda', compute_type='float16')
        for a, x in segs: s, _ = M.transcribe(x, language='ja', beam_size=5, condition_on_previous_text=False, vad_filter=False); res[a].append(name.split('/')[-1][:9] + ': ' + ' '.join(t.text.strip() for t in s))
        del M
    for a, r in res.items(): print(a, ' | '.join(r))
