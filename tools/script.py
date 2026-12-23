"""Gunbuster scene-script text extraction (both volumes).

A scene file is loaded at CPU $8000 and run by the resident bytecode interpreter (Vol. 2 $59BC; pointer ZP $53/$54).
Opcode $02 lo hi = jump to hi:lo; the game skips over embedded data with it, and the message text lives in such
skipped blocks. Messages are Shift-JIS with control bytes (< $20) and end with $00 (usually 0D 00).
Code refers to a message by its CPU address (e.g. 08 lo hi = show message; choice lists hold 80 lo hi).

text_blocks(file_bytes) -> list of (block_start, block_end) offsets of skipped data blocks that hold text
messages(file_bytes)    -> list of dict(addr, raw, text) for every message in those blocks
usage: script.py <volN_track02.bin> <sector> <count>   prints the messages of that file"""
import sys, re

BASE = 0x8000
SJ = re.compile(rb'[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]')

def textiness(b):
    if not b: return 0
    return 2 * len(SJ.findall(b)) / len(b)

def text_blocks(f):
    out = []
    for i in range(len(f) - 3):
        if f[i] != 0x02: continue
        tgt = f[i + 1] | f[i + 2] << 8
        j = tgt - BASE
        if not (i + 6 <= j <= len(f)) or f[j - 1] != 0: continue
        body = f[i + 3:j]
        if textiness(body) < 0.55: continue
        out.append((i + 3, j))
    # drop blocks nested in others
    out.sort()
    res = []
    for s, e in out:
        if res and s < res[-1][1]: continue
        res.append((s, e))
    return res

CTRL = {0x0d: '\\n', 0x09: '{w}', 0x01: '{1}', 0x0a: '{a}', 0x0c: '{c}'}
def show(raw):
    s = ''; i = 0
    while i < len(raw):
        c = raw[i]
        if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xea) and i + 1 < len(raw):
            try: s += raw[i:i + 2].decode('cp932')
            except UnicodeDecodeError: s += '{%02X%02X}' % (c, raw[i + 1])
            i += 2; continue
        if 0x20 <= c < 0x7f: s += chr(c)
        elif 0xa1 <= c <= 0xdf: s += bytes([c]).decode('cp932')
        else: s += CTRL.get(c, '{%02X}' % c)
        i += 1
    return s

def messages(f):
    res = []
    for s, e in text_blocks(f):
        p = s
        while p < e:
            q = f.index(0, p, e) if 0 in f[p:e] else e - 1
            raw = f[p:q]
            if raw and raw[-1] == 0x0D and textiness(raw) >= 0.6:
                res.append(dict(addr=BASE + p, raw=raw, text=show(raw)))
            p = q + 1
    return res

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); sec = int(sys.argv[2]); n = int(sys.argv[3])
    f = d[sec * 2048:(sec + n) * 2048]
    for b in text_blocks(f): print('block %04X-%04X' % (BASE + b[0], BASE + b[1]))
    for m in messages(f): print('%04X %s' % (m['addr'], m['text']))
