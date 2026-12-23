"""Timed segments for long voice lines whose first hearing kept only part of the speech (found by the six-model
second listen, work/asr_m/<set>/table.txt). ONE model (faster-whisper, GPU), run only when no other speech model of
this project is running:
  "D:/claude/uchuu senkan yamato/work/asr_env/Scripts/python" -X utf8 tools/resegment.py [model]
Reads the cuts work/asr_m/<set>/wav/<row>.wav (row start - 0.15 s), writes work/asr_m/reseg.json:
{"set:row": [[start s, end s, text], ...]} with times in seconds of the whole voice file (as the draft rows use)."""
import os, sys, json, glob, wave
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROWS = {'v1mov': [11, 41, 70, 229, 248, 265, 267, 317],
        'v2voice': [33, 275, 310, 340, 371, 478, 499]}
SRC = {'v1mov': 'v1_voice_rows.json', 'v2voice': 'v2_voice_rows.json'}

def main(model='large-v2'):
    import site
    for sp in site.getsitepackages():
        for b in glob.glob(os.path.join(sp, 'nvidia', '*', 'bin')): os.add_dll_directory(b); os.environ['PATH'] = b + os.pathsep + os.environ['PATH']
    from faster_whisper import WhisperModel
    import numpy as np
    m = WhisperModel(model, device='cuda', compute_type='float16')
    out = {}; only = os.environ.get('RESEG_ROWS')                    # e.g. RESEG_ROWS=v1mov:70 (else all of ROWS)
    todo = {k: [int(r)] for k, r in (x.split(':') for x in only.split(','))} if only else ROWS
    name = 'reseg_' + only.replace(':', '_').replace(',', '-') + '.json' if only else 'reseg.json'
    for s, rows in todo.items():
        R = json.load(open(os.path.join(P, 'work', SRC[s]), encoding='utf-8'))
        for i in rows:
            f = os.path.join(P, 'work', 'asr_m', s, 'wav', f'r{i:04d}.wav')
            w = wave.open(f); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
            z = np.zeros(8000, np.float32); t0 = max(0, R[i]['start'] - 0.15) - 0.5
            segs, _ = m.transcribe(np.concatenate([z, a, z]), language='ja', beam_size=5, vad_filter=False,
                                   condition_on_previous_text=False, word_timestamps=True)
            out[f'{s}:{i}'] = [[round(t0 + g.start, 2), round(t0 + g.end, 2), g.text.strip()] for g in segs]
            print(s, i, R[i]['start'], R[i]['end'], out[f'{s}:{i}'], flush=True)
    json.dump(out, open(os.path.join(P, 'work', 'asr_m', name), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

if __name__ == '__main__':
    main(*sys.argv[1:])
