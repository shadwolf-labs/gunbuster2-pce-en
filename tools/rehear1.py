"""Second opinions on the Vol. 1 extras voice lines (tools/clips1.FILES): more speech models, strictly ONE loaded at a
time (project rule; copied from Lodoss PCE tools/l1_rehear.py).
  python -X utf8 tools/rehear1.py cut          -> work/asr_m/wav/bNNN_RR.wav (one per recognised line, as clips1 uses)
  "D:/claude/uchuu senkan yamato/work/asr_env/Scripts/python" -X utf8 tools/rehear1.py run [model ...]
Models (faster-whisper, already downloaded): large-v2, large-v3-turbo, medium, kotoba-tech/kotoba-whisper-v2.0-faster.
Each cut is padded with 0.5 s of silence (short clips are heard better). Writes work/asr_m/<model>/<cut>.txt.
REHEAR_SET=<set> (env) works on work/asr_m/<set>/ instead (cuts from tools/rehear_cut.py).
Refuses to start a model while two Whisper-type processes are already on the graphics card."""
import os, sys, glob, json, subprocess, gc, wave
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MODELS = ['large-v2', 'large-v3-turbo', 'medium', 'kotoba-tech/kotoba-whisper-v2.0-faster']

def cut():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import clips1
    root = os.path.join(P, 'work', 'v1_bvoice'); out = os.path.join(P, 'work', 'asr_m', 'wav')
    for f in sorted(clips1.FILES):
        fn = os.path.join(root, f'b{f:03d}.wav.novad.asr.json')
        if not os.path.exists(fn): fn = os.path.join(root, f'b{f:03d}.wav.asr.json')
        j = json.load(open(fn, encoding='utf-8')); segs = j['segments'] if isinstance(j, dict) else j
        w = wave.open(os.path.join(root, f'b{f:03d}.wav')); r = w.getframerate(); a = w.readframes(w.getnframes())
        bps = w.getsampwidth() * w.getnchannels()
        for i, s in enumerate(segs):
            a0 = max(0, int((s['start'] - 0.15) * r)); a1 = int((s['end'] + 0.15) * r)
            o = wave.open(os.path.join(out, f'b{f:03d}_{i:02d}.wav'), 'wb'); o.setparams(w.getparams())
            o.writeframes(a[a0 * bps:a1 * bps]); o.close()
    print(len(glob.glob(os.path.join(out, '*.wav'))), 'cuts')

def others():
    o = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,process_name', '--format=csv,noheader'],
                       capture_output=True, text=True).stdout
    return [l for l in o.splitlines() if 'python' in l.lower() and str(os.getpid()) not in l]

def run(models):
    import site
    for sp in site.getsitepackages():
        for b in glob.glob(os.path.join(sp, 'nvidia', '*', 'bin')): os.add_dll_directory(b); os.environ['PATH'] = b + os.pathsep + os.environ['PATH']
    from faster_whisper import WhisperModel
    import numpy as np
    for name in models:
        if len(others()) > 1: sys.exit('two models already loaded elsewhere - not starting ' + name)
        base = os.path.join(P, 'work', 'asr_m', os.environ.get('REHEAR_SET', ''))
        out = os.path.join(base, name.split('/')[-1]); os.makedirs(out, exist_ok=True)
        m = WhisperModel(name, device='cuda', compute_type='float16')
        for f in sorted(glob.glob(os.path.join(base, 'wav', '*.wav'))):
            dst = os.path.join(out, os.path.basename(f)[:-4] + '.txt')
            if os.path.exists(dst): continue
            w = wave.open(f); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
            z = np.zeros(8000, np.float32)
            segs, _ = m.transcribe(np.concatenate([z, a, z]), language='ja', beam_size=5, vad_filter=False,
                                   condition_on_previous_text=False)
            t = ''.join(s.text for s in segs).strip()
            open(dst, 'w', encoding='utf-8').write(t + '\n'); print(name, os.path.basename(f), t, flush=True)
        del m; gc.collect()

if __name__ == '__main__':
    if sys.argv[1] == 'cut': cut()
    else: run(sys.argv[2:] or MODELS)
