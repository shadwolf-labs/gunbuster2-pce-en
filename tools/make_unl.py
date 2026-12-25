"""Test-only copy of a Vol. 1 disc with the bonus menu unlocked (STZ $313C -> INC $313C before the menu; NOTES.md): python -X utf8 tools/make_unl.py NAME -> work/test/vol1_unl"""
import sys, os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, 'tools')
import cdsector
d = bytearray(open(f'work/test/{sys.argv[1]}.bin', 'rb').read()); n = 0; i = -1
while (i := d.find(bytes.fromhex('9c3c3120a151200080'), i + 1)) >= 0:
    s = i // 2352 * 2352; d[i] = 0xEE; d[s:s + 2352] = cdsector.fix_mode1(bytearray(d[s:s + 2352])); n += 1
assert n in (1, 2), n
open('work/test/vol1_unl.bin', 'wb').write(d); open('work/test/vol1_unl.cue', 'w').write(open(f'work/test/{sys.argv[1]}.cue').read().replace(sys.argv[1], 'vol1_unl')); print('patched places', n)
