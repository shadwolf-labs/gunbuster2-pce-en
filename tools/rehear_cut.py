"""Cut the STORY / Vol. 2 voice lines into one short wav per draft row, for the multi-model second listen
(tools/rehear1.py run / tools/rehear1_hf.py with REHEAR_SET=<set>). Needs librosa (run with work/hf_env python):
  work/hf_env/Scripts/python -X utf8 tools/rehear_cut.py [set ...]
Sets (row index = the draft's key / list position):
  v1mov   work/v1_voice_rows.json  -> work/v1_movies/movNNN.wav    (script/v1_voice_draft.py)
  v2voice work/v2_voice_rows.json  -> work/v2_voice/voiceNNN.wav   (script/v2_voice_draft.py)
  v2clip  work/v2_clip_rows.json   -> work/v2_clips/clipNNN.wav    (script/v2_clip_draft.py)
  v2cdda  work/v2_cdda/trackNN.flac.asr.json segments              (script/v2_cdda_draft.py)
Writes work/asr_m/<set>/wav/<name>.wav (16 kHz mono, segment +-0.15 s)."""
import os, sys, json, glob, wave
import numpy as np, librosa
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(P, 'work')

def rows(s):
    if s == 'v2cdda':
        for fn in sorted(glob.glob(os.path.join(W, 'v2_cdda', 'track*.flac.asr.json'))):
            t = int(os.path.basename(fn)[5:7]); j = json.load(open(fn, encoding='utf-8'))
            for i, g in enumerate(j['segments'] if isinstance(j, dict) else j):
                yield f't{t:02d}_{i:02d}', fn[:-9], g['start'], g['end']
        return
    src, key, pat = dict(v1mov=('v1_voice_rows.json', 'mov', 'v1_movies/mov%03d.wav'),
                         v2voice=('v2_voice_rows.json', 'file', 'v2_voice/voice%03d.wav'),
                         v2clip=('v2_clip_rows.json', 'file', 'v2_clips/clip%03d.wav'))[s]
    for i, r in enumerate(json.load(open(os.path.join(W, src), encoding='utf-8'))):
        yield f'r{i:04d}', os.path.join(W, pat % r[key]), r['start'], r['end']

for s in sys.argv[1:] or ['v1mov', 'v2voice', 'v2clip', 'v2cdda']:
    out = os.path.join(W, 'asr_m', s, 'wav'); os.makedirs(out, exist_ok=True)
    cache = {}; n = 0
    for name, f, a, b in rows(s):
        if f not in cache: cache = {f: librosa.load(f, sr=16000, mono=True)[0]}
        y = cache[f][max(0, int((a - 0.15) * 16000)):int((b + 0.15) * 16000)]
        o = wave.open(os.path.join(out, name + '.wav'), 'wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(16000)
        o.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()); o.close(); n += 1
    print(s, n, 'cuts', flush=True)
