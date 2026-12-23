"""anime-whisper (litagin/anime-whisper, trained on anime voice acting) over the cuts of tools/rehear1.py, CPU, ONE
model (copied from Lodoss PCE tools/l1_rehear_hf.py). Run only when no other model of this project is loaded:
  work/hf_env/Scripts/python -X utf8 tools/rehear1_hf.py [litagin/anime-whisper]
Writes work/asr_m/<model>/<cut>.txt; model cached in work/hf (delete work/hf_env + work/hf to remove)."""
import glob, os, sys, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["HF_HOME"] = os.path.join(ROOT, "work", "hf")
import torch, librosa, numpy as np
from transformers import pipeline
torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
model = sys.argv[1] if len(sys.argv) > 1 else "litagin/anime-whisper"
base = os.path.join(ROOT, "work", "asr_m", os.environ.get("REHEAR_SET", ""))
out = os.path.join(base, model.split("/")[-1]); os.makedirs(out, exist_ok=True)
kw = dict(language="Japanese", do_sample=False, num_beams=5, no_repeat_ngram_size=5, max_new_tokens=64)
p = pipeline("automatic-speech-recognition", model=model, device="cpu", dtype=torch.float32)
for f in sorted(glob.glob(os.path.join(base, "wav", "*.wav"))):
    dst = os.path.join(out, os.path.basename(f)[:-4] + ".txt")
    if os.path.exists(dst): continue
    y, _ = librosa.load(f, sr=16000, mono=True)
    y = np.concatenate([np.zeros(8000, np.float32), y, np.zeros(8000, np.float32)])
    t = p(y, generate_kwargs=kw)["text"].strip()
    open(dst, "w", encoding="utf-8").write(t + "\n")
    print(os.path.basename(f), t, flush=True)
