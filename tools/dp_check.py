"""Release check with the real Delta Patcher (tools/dp_apply.ps1): every .xdelta in release/volN is applied to a
fresh copy of the matching ORIGINAL Redump file (cut from work/orig/volN.bin into a scratch folder, never in place)
and the result is compared with the translated test disc. Also checks that a patch is REFUSED on the wrong file.
usage: python -I -X utf8 tools/dp_check.py <scratch dir> vol1_subL vol2_subN"""
import sys, os, json, hashlib, subprocess, shutil
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
S = sys.argv[1]; NAMES = sys.argv[2:]
os.makedirs(S, exist_ok=True)
def md5f(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()
def dp(orig, patch):
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        os.path.join(ROOT, 'tools', 'dp_apply.ps1'), os.path.abspath(orig), os.path.abspath(patch)],
                       capture_output=True, text=True)
    return ([l for l in r.stdout.splitlines() if l.startswith('RESULT:')] or [r.stdout + r.stderr])[-1]
ok = True
for vol, name in enumerate(NAMES, 1):
    R = json.load(open(os.path.join(ROOT, 'docs', f'redump_vol{vol}.json')))
    orig = os.path.join(ROOT, 'work', 'orig', f'vol{vol}.bin'); new = os.path.join(ROOT, 'work', 'test', f'{name}.bin')
    rel = os.path.join(ROOT, 'release', f'vol{vol}'); w = 2 if len(R['tracks']) > 9 else 1
    pos = 0; spans = {}
    for t in R['tracks']: spans[t['track']] = (pos, t['size']); pos += t['size']
    for f in sorted(os.listdir(rel)):
        if not f.endswith('.xdelta'): continue
        tgt = os.path.join(S, 'target.bin')
        if '(single file)' in f:
            shutil.copyfile(orig, tgt); want = md5f(new)
        else:
            tr = int(f.split('(Track ')[1].split(')')[0]); a, n = spans[tr]
            with open(orig, 'rb') as o: o.seek(a); open(tgt, 'wb').write(o.read(n))
            with open(new, 'rb') as o: o.seek(a); want = hashlib.md5(o.read(n)).hexdigest()
        msg = dp(tgt, os.path.join(rel, f)); got = md5f(tgt)
        good = got == want and 'success' in msg.lower(); ok &= good
        print(('PASS' if good else 'FAIL'), f, '|', msg, '| md5', got, flush=True)
    # wrong file: this volume's first track patch on the original track 1 (must be refused, file unchanged)
    p0 = [f for f in sorted(os.listdir(rel)) if f.endswith('.xdelta') and '(Track' in f][0]
    a, n = spans[1]; tgt = os.path.join(S, 'target.bin')
    with open(orig, 'rb') as o: o.seek(a); open(tgt, 'wb').write(o.read(n))
    before = md5f(tgt); msg = dp(tgt, os.path.join(rel, p0)); after = md5f(tgt)
    good = before == after and 'success' not in msg.lower(); ok &= good
    print(('PASS' if good else 'FAIL'), 'wrong file refused:', p0, 'on Track 1 |', msg, '| unchanged', before == after, flush=True)
os.remove(os.path.join(S, 'target.bin'))
print('ALL PASS' if ok else 'SOME FAILED')
