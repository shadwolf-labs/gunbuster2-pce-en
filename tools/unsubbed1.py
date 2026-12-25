"""Vol. 1 movies: sounds (by loudness, offset removed) that lie under no subtitle line -> candidates for missed words / gasps.
  python -X utf8 tools/unsubbed1.py   -> prints movie start-end (s), peak loudness, share of the movie that is silent"""
import json, sys, wave, os, numpy as np
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = ['tools', 'script']
import retime1
N = retime1.times(); L = json.load(open('work/v1_loads.json')); out = []; noisy = []
for m in range(150):
    f = f'work/v1_movies/mov{m:03d}.wav'
    if not os.path.exists(f): continue
    w = wave.open(f); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float); s = int(.05 * sr); k = len(x) // s
    r = x[:k * s].reshape(k, s).std(1); q = np.percentile(r, 95); sil = (r < .06 * q).mean()
    if sil < .04: noisy.append(m)
    on = r > max(150, .1 * q); sp = []
    for i in range(k):
        if on[i]:
            if sp and i * .05 - sp[-1][1] < .12: sp[-1][1] = i * .05 + .05
            else: sp.append([i * .05, i * .05 + .05])
    end = (L.get(str(m)) or {}).get('frames') or 9e9
    for a, b in sp:
        if b - a < .2 or a > end / 59.68 - .2: continue
        t = N.get(m, []); cov = sum(max(0, min(b, l[1] + .1) - max(a, l[0] - .1)) for l in t)
        if (b - a) - cov >= .25 and cov < .45 * (b - a): out.append((m, round(a, 2), round(b, 2), int(r[int(a / .05):int(b / .05)].max()), round(sil, 2)))
print(len(out), 'uncovered sounds in', len({o[0] for o in out}), 'movies; no silence at all (music/noise under everything):', noisy)
if __name__ == '__main__': [print(*o) for o in out]; json.dump(out, open('work/v1_align/unsubbed.json', 'w'))
