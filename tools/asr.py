"""Whisper large-v3 (faster-whisper, GPU, Yamato's venv) on one or more audio/video files -> <file>.asr.json.
Run ONE at a time (project rule). usage: <asr_env python> tools/asr.py [--novad] file [file ...]
--novad: no voice-activity filter (for files where it drops everything); output <file>.novad.asr.json."""
import os, sys, glob, json, site
for sp in site.getsitepackages():
    for b in glob.glob(os.path.join(sp, 'nvidia', '*', 'bin')):
        os.add_dll_directory(b); os.environ['PATH'] = b + os.pathsep + os.environ['PATH']
from faster_whisper import WhisperModel
import subprocess, numpy as np
def load(f):
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                                        capture_output=True, check=True).stdout, np.float32)
m = WhisperModel('large-v3', device='cuda', compute_type='float16')
NOVAD = '--novad' in sys.argv
for f in [a for a in sys.argv[1:] if a != '--novad']:
    segs, info = m.transcribe(load(f), language='ja', word_timestamps=True, beam_size=5,
                              condition_on_previous_text=False, vad_filter=not NOVAD,
                              vad_parameters=dict(min_silence_duration_ms=300, speech_pad_ms=200))
    res = [dict(start=round(s.start, 2), end=round(s.end, 2), text=s.text,
                words=[[round(w.start, 2), round(w.end, 2), w.word] for w in s.words]) for s in segs]
    json.dump(res, open(f + ('.novad' if NOVAD else '') + '.asr.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    for s in res: print(f"{s['start']:7.2f} {s['end']:7.2f} {s['text']}", flush=True)
