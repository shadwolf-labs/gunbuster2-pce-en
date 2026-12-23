"""Scene-script bytecode walker (both discs share the VM: Vol. 2 $59BC, Vol. 1 $5950). Script loaded at $8000.
Opcode lengths from the Vol. 2 handlers (see NOTES.md):
 00 return | 01-1D syscalls (LEN table) | 40-48 ops (1) | 60 jmp rel8, 61/62 cond rel8 (2; target = op addr + 1 + d?)
 70 push byte (2), 71-7F push nibble (1) | 80+ var ops: low nibble F -> +byte (2) else 1.
02 lo hi = absolute jump; the game puts text right after a 02 that jumps over it.
usage: vmwalk.py <track02.bin> <sector> <count>"""
import sys
LEN = {0: 1, 1: 5, 2: 3, 3: 5, 4: 1, 5: 2, 6: 4, 7: 4, 8: 3, 9: 2, 0xA: 2, 0xB: 1, 0xC: 2, 0xD: 2, 0xE: 1, 0xF: 1,
       0x10: 2, 0x11: 2, 0x12: 2, 0x13: 1, 0x14: 3, 0x15: 3, 0x16: 2, 0x17: 2, 0x18: 3, 0x19: 3, 0x1A: 1, 0x1B: 1, 0x1C: 2}  # 18,1A,1B: Vol. 1 only
BASE = 0x8000

def oplen(b):
    if b >= 0x80: return 2 if b & 15 == 15 else 1
    if b >= 0x70: return 2 if b == 0x70 else 1
    if 0x60 <= b <= 0x62: return 2
    if 0x40 <= b <= 0x48: return 1
    return LEN.get(b)

def walk(code, start=0, end=None):
    """Linear walk; returns (instructions, data blocks, first bad offset or None)."""
    end = end or len(code); i = start; ins = []; data = []
    while i < end:
        b = code[i]; n = oplen(b)
        if n is None: return ins, data, i
        ins.append((i, code[i:i + n]))
        if b == 2:
            t = int.from_bytes(code[i + 1:i + 3], 'little') - BASE
            if i + 3 < t <= end and t - i < 4096:   # jump over inline data (text / tables)
                data.append((i + 3, t)); i = t; continue
        i += n
    return ins, data, None

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); s = int(sys.argv[2]); c = int(sys.argv[3])
    code = d[s * 2048:(s + c) * 2048]
    ins, data, bad = walk(code)
    print(len(ins), 'instructions,', len(data), 'data blocks, stop at', hex(BASE + bad) if bad is not None else None)
    if bad is not None: print(code[max(0, bad - 16):bad + 16].hex(' '))
