"""Extract Vol. 1 directory type B voice files (NOTES.md "Vol. 1 extras voice": sector (n + 519) * 32, header
sector `00 08 LL LL LL 00 SS ..` (LL = byte length), then 4-bit ADPCM (OKI / MSM5205, 16 kHz) -> work/v1_bvoice/bNNN.wav.
python -X utf8 tools/bvoice1.py N [N ...]   (needs numpy)"""
import os, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = [16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157,
        173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166,
        1282, 1411, 1552]
IDX = [-1, -1, -1, -1, 2, 4, 6, 8]

def decode(data, low_first):
    out = np.empty(len(data) * 2, np.int16); v = 0; si = 0; k = 0
    for b in data:
        for nib in ((b & 15, b >> 4) if low_first else (b >> 4, b & 15)):
            st = STEP[si]; d = st >> 3
            if nib & 1: d += st >> 2
            if nib & 2: d += st >> 1
            if nib & 4: d += st
            v = v - d if nib & 8 else v + d
            v = max(-2048, min(2047, v)); si = max(0, min(48, si + IDX[nib & 7]))
            out[k] = v << 4; k += 1
    return out

def extract(d, n, low_first=False):         # (high nibble first: matches the earlier extraction)
    s = (n + 519) * 32 * 2048
    assert d[s] == 0 and d[s + 1] in (1, 8), (n, d[s:s + 8].hex())     # (00 08 most files; 00 01 the outtake clips)
    ln = d[s + 2] | d[s + 3] << 8 | d[s + 4] << 16
    return decode(d[s + 2048:s + 2048 + ln], low_first)

if __name__ == '__main__':
    d = open(os.path.join(ROOT, 'work', 'orig', 'vol1_track02.bin'), 'rb').read()
    for a in sys.argv[1:]:
        n = int(a); pcm = extract(d, n)
        with wave.open(os.path.join(ROOT, 'work', 'v1_bvoice', f'b{n:03d}.wav'), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm.tobytes())
        print(n, round(len(pcm) / 16000, 1), 's')
