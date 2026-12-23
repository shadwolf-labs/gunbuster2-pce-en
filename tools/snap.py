"""Fit extras subtitle timing to the voice itself (user 2026-12-21: lines in the Mecha talks came up too early /
late). Whisper's segment times are often 0.3-1 s off, and a sentence split into two boxes was split by text length,
not where the speaker pauses. Here: speech/silence from the clip's own audio (energy per 1/100 s), then

  fit_row(start, end, lo, hi): a Whisper row's start moved to the first speech at or after start - 0.35 s, its end to
      the last speech at or before end + 0.35 s (both kept inside lo..hi, the neighbouring rows' time, and only if
      speech is found there; else the row is kept);
  split(start, end, weights): the cut points between a row's boxes at the speaker's pauses nearest the
      text-length split (a pause of 0.12 s+ within 0.8 s of it), else the text-length split.

speech(path) -> Speech; Speech.fit_row / Speech.split work in seconds. Used by clips2.cues_for, clips1.split_cues,
clips2.cd_cues (CD tracks). Pure analysis: if the audio file is missing the times are used as before."""
import os, wave
import numpy as np

HOP = 0.01

def _load(path):
    if path.lower().endswith('.wav'):
        with wave.open(path) as w:
            sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype={1: np.uint8, 2: np.int16}[sw]).astype(np.float32)
            if sw == 1: x = (x - 128) * 256
    else:                                              # (FLAC: decoded once by ffmpeg to 16 kHz mono, cached)
        import subprocess, shutil
        cache = os.path.join(os.path.dirname(path), 'snapwav'); os.makedirs(cache, exist_ok=True)
        wv = os.path.join(cache, os.path.basename(path) + '.wav')
        if not os.path.exists(wv):
            subprocess.run([shutil.which('ffmpeg') or 'ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', '16000', wv],
                           check=True)
        return _load(wv)
    if ch > 1: x = x.reshape(-1, ch).mean(1)
    return x, sr

class Speech:
    def __init__(self, path):
        x, sr = _load(path); hop = int(sr * HOP); n = len(x) // hop
        e = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-9)
        db = 20 * np.log10(e + 1e-9)
        floor = np.percentile(db, 10); peak = np.percentile(db, 99)
        th = max(floor + 0.30 * (peak - floor), peak - 38)
        v = db > th
        # close short dips (inside words), drop blips
        out = v.copy(); i = 0
        while i < n:
            if not v[i]:
                j = i
                while j < n and not v[j]: j += 1
                if i > 0 and j < n and j - i < 8: out[i:j] = True
                i = j
            else: i += 1
        i = 0
        while i < n:
            if out[i]:
                j = i
                while j < n and out[j]: j += 1
                if j - i < 5: out[i:j] = False
                i = j
            else: i += 1
        self.v = out; self.n = n

    def _idx(self, t): return max(0, min(self.n, int(round(t / HOP))))

    def fit_row(self, start, end, lo=0.0, hi=1e9):
        a = self._idx(max(lo, start - 0.35)); b = self._idx(min(hi, end + 0.35))
        idx = np.nonzero(self.v[a:b])[0]
        if not len(idx): return start, end
        s = (a + idx[0]) * HOP; e = (a + idx[-1] + 1) * HOP
        if e - s < 0.15: return start, end
        if s > start + 1.2: s = start + 1.2 if start + 1.2 < e else s  # (a late find: trust Whisper a bit)
        return s, e

    def split(self, start, end, weights):
        """-> [(s, e)] per piece; cuts at pauses near the text-length split."""
        tot = float(sum(weights)); cuts = []; acc = 0
        for w in weights[:-1]:
            acc += w; t = start + (end - start) * acc / tot
            a = self._idx(max(start + 0.2, t - 0.8)); b = self._idx(min(end - 0.2, t + 0.8))
            best = None; i = a
            while i < b:                                   # pauses (silence runs) inside the window
                if not self.v[i]:
                    j = i
                    while j < b and not self.v[j]: j += 1
                    if j - i >= 12:
                        mid = (i + j) / 2 * HOP; d = abs(mid - t)
                        if best is None or d < best[0]: best = (d, i * HOP, j * HOP)
                    i = j
                else: i += 1
            cuts.append((best[1], best[2]) if best else (t, t))
        out = []; s = start
        for c0, c1 in cuts: out.append((s, c0)); s = c1
        out.append((s, end))
        return out

_cache = {}
def speech(path):
    if not path or not os.path.exists(path): return None
    if path not in _cache: _cache[path] = Speech(path)
    return _cache[path]
