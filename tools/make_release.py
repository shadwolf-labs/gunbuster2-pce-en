"""Make the release patches for one volume from the original image (work/orig/volN.bin) and a translated image.
usage: python -I -X utf8 tools/make_release.py <N> <translated .bin> <outdir>
The images are single files holding all tracks back to back = the Redump track files joined (checked: the track
sizes in docs/redump_volN.json add up to the image, and every original track's SHA-1 must match Redump).
Writes into <outdir>:
  "<title> (Track NN).xdelta"     one per Redump track the translation changes (VCDIFF, applies with xdelta3 /
                                    Delta Patcher / xdelta UI to the Redump track file of the same name)
  "<title> (single file).xdelta"  for a single .bin holding all tracks (e.g. made from the Redump set with binmerge)
  checksums_volN.txt              CRC32 / MD5 / SHA-1 / size of every original and patched file
Every patch is applied back in memory and compared before it is written.
--dp <scratch dir>: make the patches with the real Delta Patcher instead (tools/dp_create.ps1, default settings, as
the user's other projects do; description = DESC). Those are checked by applying them with Delta Patcher
(tools/dp_check.py), not in memory."""
import sys, os, json, zlib, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcdiff
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DP = sys.argv[sys.argv.index('--dp') + 1] if '--dp' in sys.argv else None
if DP: sys.argv[sys.argv.index('--dp'):sys.argv.index('--dp') + 2] = []
DESC = {1: 'Top o Nerae! GunBuster Vol. 1 - English translation by shadwolf-labs',
        2: 'Top o Nerae! GunBuster Vol. 2 - English translation by shadwolf-labs'}

def patch(vol, a, b):
    if not DP:
        p = vcdiff.make(a, b); assert vcdiff.apply(a, p) == b; return p
    import subprocess
    os.makedirs(DP, exist_ok=True); fa, fb, fp = (os.path.abspath(os.path.join(DP, x)) for x in ('a.bin', 'b.bin', 'p.xdelta'))
    open(fa, 'wb').write(a); open(fb, 'wb').write(b)
    if os.path.exists(fp): os.remove(fp)
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        os.path.join(ROOT, 'tools', 'dp_create.ps1'), fa, fb, fp, DESC[vol]], capture_output=True, text=True)
    assert os.path.exists(fp) and os.path.getsize(fp) > 0, r.stdout + r.stderr
    print('  Delta Patcher:', r.stdout.strip().splitlines()[-1] if r.stdout.strip() else '?')
    p = open(fp, 'rb').read()
    for f in (fa, fb, fp): os.remove(f)
    return p

def ck(b): return dict(size=len(b), crc32='%08x' % zlib.crc32(b), md5=hashlib.md5(b).hexdigest(), sha1=hashlib.sha1(b).hexdigest())

def main(vol, new, out):
    R = json.load(open(os.path.join(ROOT, 'docs', f'redump_vol{vol}.json')))
    o = open(os.path.join(ROOT, 'work', 'orig', f'vol{vol}.bin'), 'rb').read(); n = open(new, 'rb').read()
    assert len(o) == len(n) == sum(t['size'] for t in R['tracks']), 'image size differs from the Redump set'
    os.makedirs(out, exist_ok=True); lines = [f"{R['title']} - redump {R['url']}", '']
    pos = 0; made = []
    for t in R['tracks']:
        a, b = o[pos:pos + t['size']], n[pos:pos + t['size']]; pos += t['size']
        assert hashlib.sha1(a).hexdigest() == t['sha1'], f"original track {t['track']} does not match Redump"
        if a == b: continue
        name = f"{R['title']} (Track {t['track']:0{2 if len(R['tracks']) > 9 else 1}d})"   # Redump: "Track 1" / "Track 01"
        p = patch(vol, a, b)
        open(os.path.join(out, name + '.xdelta'), 'wb').write(p); made.append(name)
        c0, c1 = ck(a), ck(b)
        lines += [f'{name}.bin', '  original: size %(size)d crc32 %(crc32)s md5 %(md5)s sha1 %(sha1)s' % c0,
                  '  patched:  size %(size)d crc32 %(crc32)s md5 %(md5)s sha1 %(sha1)s' % c1,
                  f'  patch {name}.xdelta ({len(p)} bytes)', '']
        print(name, 'patch', len(p), 'bytes, round trip ok' if not DP else 'made by Delta Patcher')
    name = f"{R['title']} (single file)"
    p = patch(vol, o, n)
    open(os.path.join(out, name + '.xdelta'), 'wb').write(p)
    c0, c1 = ck(o), ck(n)
    lines += ['Single .bin of all tracks (Redump tracks joined in order)',
              '  original: size %(size)d crc32 %(crc32)s md5 %(md5)s sha1 %(sha1)s' % c0,
              '  patched:  size %(size)d crc32 %(crc32)s md5 %(md5)s sha1 %(sha1)s' % c1,
              f'  patch {name}.xdelta ({len(p)} bytes)', '']
    print(name, 'patch', len(p), 'bytes, round trip ok' if not DP else 'made by Delta Patcher')
    open(os.path.join(out, f'checksums_vol{vol}.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
    return made

if __name__ == '__main__':
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3])
