"""Second listen for CHECK lines: cut each flagged segment (with 1.5 s of context each side), run Whisper large-v3
again with beam 10 and a prompt of the show's names/terms, write work/relisten.json.
Run ONE Whisper job at a time (project rule). usage: <asr_env python> -X utf8 tools/relisten.py"""
import os, sys, glob, json, site
for sp in site.getsitepackages():
    for b in glob.glob(os.path.join(sp, 'nvidia', '*', 'bin')):
        os.add_dll_directory(b); os.environ['PATH'] = b + os.pathsep + os.environ['PATH']
sys.path.insert(0, 'script')
import numpy as np, subprocess
from faster_whisper import WhisperModel
import v1_voice_draft, v2_voice_draft

PROMPT = ('ノリコ、タカヤノリコ、お姉さま、アマノカズミ、ユング、キミコ、コーチ、オオタ、スミス、タシロ艦長、副長、'
          'ヱクセリヲン、ルクシオン、シルバースター、宇宙怪獣、亜空間、亜光速、光速、ガンバスター、マシーン兵器、'
          'トップ部隊、営倉、光子魚雷、バスタービーム、イナズマキック、リーフ64、ワープ。')

def load(f):
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                                        capture_output=True, check=True).stdout, np.float32)

jobs = []
for rows, D, key, wav in (('work/v1_voice_rows.json', v1_voice_draft.D, 'mov', 'work/v1_movies/mov{:03d}.wav'),
                          ('work/v2_voice_rows.json', v2_voice_draft.D, 'file', 'work/v2_voice/voice{:03d}.wav')):
    R = json.load(open(rows, encoding='utf8'))
    for i, r in enumerate(R):
        v = D.get(i)
        if v and 'CHECK' in v[2]: jobs.append((rows, i, wav.format(r[key]), r['start'], r['end'], r['ja']))
print(len(jobs), 'lines to re-listen', flush=True)
m = WhisperModel('large-v3', device='cuda', compute_type='float16')
cache = {}; out = []
for rows, i, f, s, e, old in jobs:
    if f not in cache: cache = {f: load(f)}
    a = cache[f]; lo = max(0, int((s - 1.5) * 16000)); hi = min(len(a), int((e + 1.5) * 16000))
    segs, _ = m.transcribe(a[lo:hi], language='ja', beam_size=10, initial_prompt=PROMPT, condition_on_previous_text=False,
                           temperature=0)
    new = ''.join(x.text for x in segs)
    out.append(dict(rows=rows, i=i, old=old, new=new))
    print(os.path.basename(rows)[:2], i, old, '=>', new, flush=True)
json.dump(out, open('work/relisten.json', 'w', encoding='utf8'), ensure_ascii=False, indent=0)
