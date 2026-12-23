"""Vol. 2 voice streams (AD_CPLAY, 16 kHz ADPCM) - list and extract.

Directory at data sector 131 + $337: pairs of 16-bit words (file n, sector count); file n is at sector (n+3)*32.
A story unit = picture file (1-sector animation header + pictures, loaded to $9337 / bank $68) followed by a
voice file streamed with AD_CPLAY (rate $0E = 16 kHz, 1 sector = 0.256 s). Voice files are told apart by their data
(ADPCM: almost no zero bytes; pictures/headers: 10-40 % zero bytes).
usage: v2voice.py <vol2_track02.bin> <outdir>  -> voiceNNN.wav (NNN = file number) + voices.json"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import adpcm

DIR = 131 * 2048 + 0x337
RATE = 16000

def directory(d):
    o = DIR; out = []
    while True:
        n = int.from_bytes(d[o:o + 2], 'little'); c = int.from_bytes(d[o + 2:o + 4], 'little')
        if not (0 < c < 2000) or (out and n <= out[-1][0]) or (n + 3) * 32 * 2048 >= len(d): break
        out.append((n, c)); o += 4
    return out

def is_voice(d, sec):
    s = d[sec * 2048:(sec + 2) * 2048]
    return s.count(0) / len(s) < 0.06

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    res = []
    for n, c in directory(d):
        sec = (n + 3) * 32
        v = is_voice(d, sec)
        r = dict(file=n, sector=sec, count=c, voice=v)
        if v:
            raw = d[sec * 2048:(sec + c) * 2048]
            adpcm.wav(os.path.join(out, f'voice{n:03d}.wav'), adpcm.decode(raw), RATE)
            r['seconds'] = round(c * 4096 / RATE, 2)
        res.append(r)
    json.dump(res, open(os.path.join(out, 'voices.json'), 'w'), indent=0)
    V = [r for r in res if r['voice']]
    print(len(res), 'files,', len(V), 'voice files,', round(sum(r['seconds'] for r in V) / 60, 1), 'min')
