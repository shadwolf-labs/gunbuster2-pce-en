"""Re-stamp Geargrafx save states for another test disc (test-only; never touches work/orig).
Geargrafx 1.8.7 refuses a state unless its stored CRC matches the loaded CD's: CRC32 of the 2048-byte user data
of data-track sectors 1-64 (the boot area), kept twice in the state file (offset 1 and 48 bytes before the end).
Our builds change those sectors (boot loader, file table), so states made on an older build stop loading.
The CRC is the only thing changed: the RAM in the state stays as it was (fine for our tests, which poke the
current subtitle engine in after loading).
  python -X utf8 tools/restamp.py <disc.cue> <out folder> <state files...>"""
import os, re, sys, zlib

def disc_crc(cue):
    txt = open(cue, encoding='utf-8').read(); d = os.path.dirname(cue)
    fn = re.search(r'FILE "([^"]+)"', txt).group(1)
    m = re.search(r'TRACK 02 MODE1/2352\s+(?:INDEX 00 [\d:]+\s+)?INDEX 01 (\d+):(\d+):(\d+)', txt)
    lba = (int(m.group(1)) * 60 + int(m.group(2))) * 75 + int(m.group(3))
    c = 0
    with open(os.path.join(d, fn), 'rb') as f:
        for s in range(1, 65):
            f.seek((lba + s) * 2352 + 16); c = zlib.crc32(f.read(2048), c)
    return c.to_bytes(4, 'little')

def restamp(state, crc):
    x = bytearray(open(state, 'rb').read()); old = bytes(x[1:5]); e = len(x) - 48
    assert x[e:e + 4] == old, ('second CRC copy not where expected', state)
    x[1:5] = crc; x[e:e + 4] = crc
    return bytes(x)

if __name__ == '__main__':
    cue, out, *states = sys.argv[1:]
    crc = disc_crc(cue); os.makedirs(out, exist_ok=True)
    for s in states:
        open(os.path.join(out, os.path.basename(s)), 'wb').write(restamp(s, crc))
    print(len(states), 'states re-stamped for', os.path.basename(cue), crc.hex())
