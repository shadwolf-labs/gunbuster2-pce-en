"""Vol. 1 movie (animated cut-scene) table and voice extraction.

Movie format (found 2026-12-17 from CD_READ/AD_PLAY logs in Geargrafx):
  * table of start sectors at boot data sector 83 + $18D (loaded at CPU $998C): 3-byte big-endian sector + 00.
    A movie runs from its start to the next entry's start.
  * a movie = 44-sector chunks (88 KB, ~6.1 s each) streamed alternately into CD RAM banks $68/$73.
    Sectors 0-31 of a chunk = pictures; sectors 32-43 (24 KB) = ADPCM sound, 8 kHz (AD_PLAY rate $0C),
    played from a looping 64 KB ADPCM RAM ring, so a movie's sound = the chunks' ADPCM parts joined.
usage: movies.py <volN_track02.bin> <outdir>   (writes movNNN.wav + movies.json)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import adpcm

TABLE_SEC, TABLE_OFF = 83, 0x18C
CHUNK, PIC = 44, 32
RATE = 8000

def table(d):
    o = TABLE_SEC * 2048 + TABLE_OFF; out = []
    while True:
        e = d[o:o + 4]
        if e[3] != 0 or e[:3] == b'\0\0\0': break
        s = int.from_bytes(e[:3], 'big')
        if out and s <= out[-1]: break
        out.append(s); o += 4
    return out

def movies(d):
    t = table(d); res = []
    for i, s in enumerate(t):
        end = t[i + 1] if i + 1 < len(t) else None
        res.append(dict(n=i, start=s, end=end, sectors=(end - s) if end else None))
    return res

def sound(d, start, nsec):
    pcm = bytearray()
    for c in range(start, start + nsec - CHUNK + 1, CHUNK):
        pcm += d[(c + PIC) * 2048:(c + CHUNK) * 2048]
    return bytes(pcm)

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    M = movies(d)
    for m in M:
        if m['sectors'] is None: continue
        raw = sound(d, m['start'], m['sectors'])
        m['chunks'] = m['sectors'] / CHUNK; m['seconds'] = round(len(raw) * 2 / RATE, 2)
        adpcm.wav(os.path.join(out, f"mov{m['n']:03d}.wav"), adpcm.decode(raw), RATE)
    json.dump(M, open(os.path.join(out, 'movies.json'), 'w'), indent=0)
    odd = [m['n'] for m in M if m.get('chunks') and m['chunks'] != int(m['chunks'])]
    print(len(M), 'movies;', round(sum(m.get('seconds', 0) for m in M) / 60, 1), 'min of sound; non-whole chunk counts:', odd)
