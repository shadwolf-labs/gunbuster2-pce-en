"""Black / fade / cut map of every recorded Vol. 2 voice clip (Vol. 1 movies: --vol1, videos work/fade1/mNNN.avi from
tools/movrec1.py, monitor x 82-205 y 37-128 -> work/v1_fades.json) (videos from tools/fadeplay2.py) -> work/v2_fades.json.
Frame N of work/fade/vSSSS.avi = N frames after the voice started (SSSS = voice sector, hex).
Only the monitor picture is measured (x 64-191, y 35-130): in this game only the picture goes black, the console
frame and our subtitle box stay lit.
  black: brightest pixel < 28; each black is widened over the fade-out before it and the fade-in after it (picture
  mean brightness still falling / rising, up to 90 frames each side) -> "dark".
  cut: mean abs difference to the previous frame > 18 (picture change: the game uploads to VRAM there).
Output per voice file number: {"dark": [[f0, f1], ...], "cuts": [f, ...], "frames": n}; build_v2 keeps every cue
start/end MARGIN frames away from dark intervals and CUT_MARGIN from cuts.
Usage: python -X utf8 tools/fademap2.py [--keep-video]"""
import os, sys, json, subprocess, glob, time
import numpy as np
ROOT = os.path.join(os.path.dirname(__file__), '..')
W, H = 256, 242
X0, X1, Y0, Y1 = 64, 192, 35, 131     # the monitor picture (the console frame around it never fades)
BLACK, FADEMAX, CUT = 28, 90, 18

def frames(avi):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', avi, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                       capture_output=True, check=True)
    a = np.frombuffer(p.stdout, np.uint8); return a.reshape(-1, H, W)[:, Y0:Y1, X0:X1]

def intervals(mask):
    out = []; s = None
    for i, m in enumerate(mask):
        if m and s is None: s = i
        if not m and s is not None: out.append([s, i - 1]); s = None
    if s is not None: out.append([s, len(mask) - 1])
    return out

def analyse(avi):
    f = frames(avi).astype(np.int16).reshape(-1, (Y1 - Y0) * (X1 - X0)); n = len(f)
    mx = f.max(1); mean = f.mean(1)
    dark = []
    for a, b in intervals(mx < BLACK):                      # widen over the fade-out before / fade-in after
        k = 0
        while a > 0 and k < FADEMAX and mean[a - 1] > mean[a] + 0.3: a -= 1; k += 1
        k = 0
        while b < n - 1 and k < FADEMAX and mean[b + 1] > mean[b] + 0.3: b += 1; k += 1
        if dark and a <= dark[-1][1] + 1: dark[-1][1] = b
        else: dark.append([int(a), int(b)])
    diff = np.r_[0, np.abs(np.diff(f, axis=0)).mean(1)]
    cuts = [int(i) for i in np.where(diff > CUT)[0]]
    return dict(dark=dark, cuts=cuts, frames=n)

def main(keep=False):
    global X0, X1, Y0, Y1
    if '--vol1' in sys.argv: return main1(keep)
    out_p = os.path.join(ROOT, 'work', 'v2_fades.json')
    res = json.load(open(out_p)) if os.path.exists(out_p) else {}
    for avi in sorted(glob.glob(os.path.join(ROOT, 'work', 'fade', 'v*.avi'))):
        if time.time() - os.path.getmtime(avi) < 20: continue            # still being recorded
        key = int(os.path.basename(avi)[1:5], 16); n = key // 32 - 3
        r = analyse(avi); r['sector'] = key; res[str(n)] = r
        print(n, r['frames'], 'dark', r['dark'][:8], 'cuts', len(r['cuts']))
        if not keep and r['frames'] > 60: os.remove(avi)
        json.dump(res, open(out_p, 'w'), indent=0)

def main1(keep):
    global X0, X1, Y0, Y1
    X0, X1, Y0, Y1 = 82, 206, 37, 129                 # monitor interior x 80-207, y 35-130 (black at movie start)
    out_p = os.path.join(ROOT, 'work', 'v1_fades.json')
    res = json.load(open(out_p)) if os.path.exists(out_p) else {}
    for avi in sorted(glob.glob(os.path.join(ROOT, 'work', 'fade1', 'm*.avi'))):
        if time.time() - os.path.getmtime(avi) < 20: continue
        n = int(os.path.basename(avi)[1:4]); r = analyse(avi); res[str(n)] = r
        print(n, r['frames'], 'dark', r['dark'][:8], 'cuts', len(r['cuts']))
        if not keep and r['frames'] > 60: os.remove(avi)
        json.dump(res, open(out_p, 'w'), indent=0)

if __name__ == '__main__': main('--keep-video' in sys.argv)
