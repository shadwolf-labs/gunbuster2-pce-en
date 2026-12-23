"""Extract the real on-screen text of both discs with the addresses that point to it -> work/screen_text.json.
Files (NOTES.md "Screen-text inventory"): Vol. 1 C10-C13 (+C19 at +$2000), resident R102 (cast) / R114 (credits;
fixed 22-byte records + 00, custom glyph bytes inside), Vol. 2 F091, F094, F002-F008.
kind: msg = shown by `08 lo hi` (0D-terminated, control codes kept as {xx}); str = 00-terminated string
(choices / menus / credits). refs = file offsets of 2-byte little-endian references (msg: after an 08 opcode;
str: any match - check by hand). Base address $8000 (+$2000 part of Vol. 1 C19 is loaded at $8000 too: base_off)."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(__file__))
import script

V1DIR = open('work/v1_dir_fd00.bin', 'rb').read() if os.path.exists('work/v1_dir_fd00.bin') else None
V2DIR = open('work/v2_dir.bin', 'rb').read()
FILES = [(1, f'C{y}', (y + 5) * 32, V1DIR[y] if V1DIR else 2, 0) for y in (10, 11, 12, 13)] + \
        [(1, 'C19', 24 * 32, 6, 0x2000), (1, 'R102', 102, 1, 0), (1, 'R114', 114, 3, 0)] + \
        [(2, f'F{n:03d}', (n + 3) * 32, V2DIR[n], 0) for n in (91, 94, 2, 3, 4, 6, 7, 8)]
SJ = rb'(?:[\x81-\x9f\xe0-\xef][\x40-\xfc]|[\x20-\x7e\xa1-\xdf])'

def show(b):
    return script.show(b) if b else ''

def refs(code, addr, op=None):
    pat = addr.to_bytes(2, 'little'); out = []; i = code.find(pat)
    while i >= 0:
        if op is None or (i > 0 and code[i - 1] == op): out.append(i - (1 if op else 0))
        i = code.find(pat, i + 1)
    return out

def extract(d, vol, name, sec, cnt, base_off):
    code = d[sec * 2048 + base_off:(sec + cnt) * 2048]; out = []
    # messages: every 08 target
    targets = sorted({int.from_bytes(code[i + 1:i + 3], 'little') - 0x8000 for i in range(len(code) - 2)
                      if code[i] == 8 and 0 <= int.from_bytes(code[i + 1:i + 3], 'little') - 0x8000 < len(code) - 1})
    seen = set()
    for t in targets:
        e = code.find(b'\r\x00', t)          # messages end with 0D then a 00/next
        j = t; end = None
        while j < len(code) and j - t < 1200:
            if code[j] == 0: end = j; break
            if code[j] >= 0x81 and code[j] <= 0xef and code[j] not in range(0xa0, 0xe0): j += 2
            else: j += 1
        if end is None or end == t: continue
        raw = code[t:end]
        if script.textiness(raw) < 0.6: continue
        out.append(dict(vol=vol, file=name, sector=sec, off=base_off + t, addr=0x8000 + t, kind='msg',
                        refs=refs(code, 0x8000 + t, 8), ja=show(raw), raw=raw.hex()))
        seen.update(range(t, end))
    # 00-terminated strings
    for m in re.finditer(rb'(?<=\x00)((?:' + SJ + rb'){2,60})(?=\x00)', code):
        if m.start() in seen: continue
        raw = m.group(1)
        if not re.search(rb'[\x81-\x9f\xe0-\xef]', raw): continue
        try: txt = raw.decode('cp932')
        except UnicodeDecodeError: continue
        if script.textiness(raw) < 0.6: continue
        out.append(dict(vol=vol, file=name, sector=sec, off=base_off + m.start(), addr=0x8000 + m.start(), kind='str',
                        refs=refs(code, 0x8000 + m.start()), ja=txt, raw=raw.hex()))
    return out

if __name__ == '__main__':
    D = {v: open(f'work/orig/vol{v}_track02.bin', 'rb').read() for v in (1, 2)}
    allx = []
    for vol, name, sec, cnt, bo in FILES: allx += extract(D[vol], vol, name, sec, cnt, bo)
    json.dump(allx, open('work/screen_text.json', 'w', encoding='utf8'), ensure_ascii=False, indent=0)
    from collections import Counter
    c = Counter((x['vol'], x['file'], x['kind']) for x in allx)
    for k, v in sorted(c.items()): print(k, v)
    print('no refs:', sum(1 for x in allx if not x['refs']), 'of', len(allx))
