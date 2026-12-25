"""Vol. 2 story voices: sounds under no subtitle line (as tools/unsubbed1.py) -> work/v2_align/unsubbed.json"""
import json, sys, wave, os, glob, numpy as np
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = ['tools', 'script']
import retime2
N = retime2.times(); out = []; nol = []
for f in sorted(glob.glob('work/v2_voice/voice*.wav')):
    m = int(os.path.basename(f)[5:8]); w = wave.open(f); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float); s = int(.05 * sr); k = len(x) // s
    if k < 6: continue
    r = x[:k * s].reshape(k, s).std(1); q = np.percentile(r, 95); on = r > max(150, .1 * q); sp = []
    if not N.get(m): nol.append((m, round(len(x) / sr, 1)))
    for i in range(k):
        if on[i]:
            if sp and i * .05 - sp[-1][1] < .12: sp[-1][1] = i * .05 + .05
            else: sp.append([i * .05, i * .05 + .05])
    for a, b in sp:
        if b - a < .2: continue
        cov = sum(max(0, min(b, l[1] + .1) - max(a, l[0] - .1)) for l in N.get(m, []))
        if (b - a) - cov >= .25 and cov < .45 * (b - a): out.append((m, round(a, 2), round(b, 2)))
print(len(out), 'uncovered sounds in', len({o[0] for o in out}), 'voices, total', round(sum(b - a for _, a, b in out)), 's; voices without lines:', nol)
json.dump(out, open('work/v2_align/unsubbed.json', 'w')); print(out)
