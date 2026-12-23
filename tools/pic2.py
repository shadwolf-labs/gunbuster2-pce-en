"""Vol. 2 picture archive entries (found 2026-12-18 from the loader at $8690 in the menu program, work/v2x_s.py).

Archive (e.g. the menu archive, sector 736, 96 sectors, read whole into Super RAM from bank $68): table of 4-byte
entries (bank, 0, offset lo, offset hi)... as (bank:16 big? no) -> address = bank * $2000 + offset (bytes 0-1 =
bank, 2-3 = offset, little-endian).
Entry: 2 bytes (unused by the loader), flag (0 = tile data: VRAM address from $399D/$399E; else BAT data, its words
get + tile base $8863 added), nblocks, 1 byte, size (2 bytes: pages = hi byte, lo byte), XOR distance (2 bytes),
then nblocks x 64-byte blocks, each: control byte (bit 7 first) for 8 groups of 8 bytes: 0 -> 8 zero bytes,
1 -> a mask byte, bit 7 first: 1 -> literal byte follows, 0 -> zero. Then buf[i] ^= buf[i - dist] for i >= dist
(forward, in place), and size bytes (pages x 256, see loader: X = size hi pages of 256 bytes) go to the VDC.
decode(data, addr) -> dict(flag, nblocks, b4, size, dist, raw=decoded bytes (nblocks*64), end=addr after entry)
encode(raw, flag, b4, size, dist, hdr2) -> entry bytes."""
import sys

def table(arc):
    out = []; o = 0
    first = None
    while True:
        bank, z, off = arc[o], arc[o + 1], int.from_bytes(arc[o + 2:o + 4], 'little')
        a = (bank << 13) + off
        if first is None: first = a
        if o >= first or a >= len(arc) or z != 0: break
        out.append(a); o += 4
    return out

def decode(d, a):
    hdr2 = d[a:a + 2]; flag = d[a + 2]; nb = d[a + 3]; b4 = d[a + 4]
    size = d[a + 5] | d[a + 6] << 8; dist = d[a + 7] | d[a + 8] << 8
    p = a + 9; out = bytearray()
    for _ in range(nb):
        c = d[p]; p += 1
        for g in range(8):
            if c & (0x80 >> g):
                m = d[p]; p += 1
                for k in range(8):
                    if m & (0x80 >> k): out.append(d[p]); p += 1
                    else: out.append(0)
            else: out += bytes(8)
    for i in range(dist, len(out)): out[i] ^= out[i - dist]
    return dict(hdr2=bytes(hdr2), flag=flag, nblocks=nb, b4=b4, size=size, dist=dist, raw=bytes(out), end=p)

def encode(raw, flag, b4, size, dist, hdr2=b'\0\0', length=None):
    """length: exact packed length wanted (spare bytes spent as explicit all-zero groups: control bit 1 + mask 0;
    when those run out, as zero bytes coded as literals inside non-empty groups)."""
    raw = bytearray(raw); assert len(raw) % 64 == 0
    f = bytearray(raw)
    for i in range(len(f) - 1, dist - 1, -1): f[i] ^= f[i - dist]     # undo the forward XOR (from the end)
    out = bytearray(hdr2) + bytes([flag, len(f) // 64, b4]) + size.to_bytes(2, 'little') + dist.to_bytes(2, 'little')
    spare = 0
    if length is not None:
        spare = length - len(encode(raw, flag, b4, size, dist)); assert spare >= 0, ('too long by', -spare)
    zg = sum(1 for i in range(0, len(f), 8) if not any(f[i:i + 8]))
    spare2 = max(0, spare - zg); spare -= spare2                      # rest: zero bytes in non-empty groups coded
    for b in range(0, len(f), 64):                                     # as literal 0 (mask bit 1 + byte 00)
        blk = f[b:b + 64]; c = 0; body = bytearray()
        for g in range(8):
            grp = blk[g * 8:g * 8 + 8]
            if not any(grp) and spare > 0:
                c |= 0x80 >> g; body.append(0); spare -= 1; continue
            if any(grp):
                c |= 0x80 >> g; m = 0; lit = bytearray()
                for k in range(8):
                    if grp[k]: m |= 0x80 >> k; lit.append(grp[k])
                    elif spare2 > 0: m |= 0x80 >> k; lit.append(0); spare2 -= 1
                body += bytes([m]) + lit
        out += bytes([c]) + body
    assert spare == 0 and spare2 == 0, 'not enough zero bytes to pad'
    out[0:2] = (len(out) - 2).to_bytes(2, 'little')                   # first 2 bytes = packed length - 2 (as on both discs; hdr2 ignored)
    return bytes(out)

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); sec = int(sys.argv[2]); n = int(sys.argv[3])
    arc = d[sec * 2048:(sec + n) * 2048]; t = table(arc)
    for i, a in enumerate(t):
        r = decode(arc, a)
        print(i, hex(a), 'flag', r['flag'], 'blocks', r['nblocks'], 'size', hex(r['size']), 'dist', r['dist'],
              'packed', r['end'] - a, 'next', hex(t[i + 1]) if i + 1 < len(t) else '-')
