"""Vol. 2 story voices: word times for checking the subtitle timing (like tools/align1.py for Vol. 1). ONE model per run:
  <python with faster-whisper> -X utf8 tools/align2.py MODEL
-> work/v2_align/<model>.json {voice file: [[start, end, word], ...]}, work/v2_align/vad.json (speech probability / 32 ms)"""
import os, sys, json, glob, site, wave, time
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sp in site.getsitepackages():
    for b in glob.glob(os.path.join(sp, 'nvidia', '*', 'bin')):
        os.add_dll_directory(b); os.environ['PATH'] = b + os.pathsep + os.environ['PATH']
import numpy as np
from faster_whisper import WhisperModel, vad
def audio(m):
    w = wave.open(os.path.join(P, 'work', 'v2_voice', 'voice%03d.wav' % m)); assert w.getsampwidth() == 2 and w.getnchannels() == 1
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; sr = w.getframerate()
    n = int(len(x) * 16000 / sr); return np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)
name = sys.argv[1]; OUT = os.path.join(P, 'work', 'v2_align'); os.makedirs(OUT, exist_ok=True)
rows = json.load(open(os.path.join(P, 'work', 'v2_voice_rows.json'), encoding='utf-8')); movs = sorted({r['file'] for r in rows})
t0 = time.time(); A = {m: audio(m) for m in movs}
vf = os.path.join(OUT, 'vad.json')
if not os.path.exists(vf):
    vm = vad.get_vad_model(); V = {}
    for m, x in A.items():
        x = np.pad(x, (0, -len(x) % 512)); V[m] = [round(float(p), 3) for p in np.ravel(vm(x))]
    json.dump(V, open(vf, 'w')); print('vad', round(time.time() - t0), 's', flush=True)
model = WhisperModel(name, device='cuda', compute_type='float16'); print('loaded', round(time.time() - t0), flush=True)
R = {}
for m, x in A.items():
    segs, _ = model.transcribe(x, language='ja', word_timestamps=True, beam_size=5, condition_on_previous_text=False,
                               vad_filter=False)
    R[m] = [[round(w.start, 2), round(w.end, 2), w.word] for s in segs for w in s.words]
json.dump(R, open(os.path.join(OUT, os.path.basename(name) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print(name, len(R), 'voices', round(time.time() - t0), 's')
