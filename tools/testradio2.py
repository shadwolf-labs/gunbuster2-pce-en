"""Vol. 2 radio dramas (CD tracks 5, 27-37) in the running game: is every subtitle on the radio's display while its cue runs?
  python -X utf8 tools/testradio2.py NAME [N emulators] [tracks...]
Needs work/test/v2_radio.state (radio screen, first drama chosen; made on vol2_subT). For each drama: choose it, press I, then
follow the engine's own clock (CLK = the disc's time into the track) and take a picture in the middle of every cue.
Checks: SHOW set and letters in the display; prints failures; sheets in captures/radio/<NAME>/tNN.jpg."""
import os, sys, json, time, subprocess
P = os.path.dirname(os.path.dirname(os.path.abspath(globals().get('__file__', 'tools/x')))).replace('\\', '/')
if 'g' not in globals():
    os.chdir(P); name = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 6; tr = [int(x) for x in sys.argv[3:]] or list(range(27, 38))
    N = min(N, len(tr)); S = []; R = []; os.makedirs(f'captures/radio/{name}', exist_ok=True)
    for i in range(N):
        env = dict(os.environ, GGREQ=f'ra{i}'); d = f'captures/ra{i}'; os.makedirs(d, exist_ok=True)
        S.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggserve.py'], env=env, stdout=open(d + '/server.log', 'w'), stderr=subprocess.STDOUT)); time.sleep(1)
        R.append(subprocess.Popen([sys.executable, '-X', 'utf8', 'tools/ggrun.py'], env=env, stdin=subprocess.PIPE, stdout=open(d + '/run.log', 'w', encoding='utf-8')))
        R[-1].stdin.write(f"NAME={name!r}; TR={tr[i::N]}\nexec(open('tools/testradio2.py',encoding='utf-8').read())\n".encode()); R[-1].stdin.close()
    for r in R: r.wait()
    for i in range(N): open(f'captures/ra{i}/zz.py', 'w').write('raise SystemExit')
    for s in S:
        try: s.wait(20)
        except Exception: s.kill()
    for i in range(N): print(open(f'captures/ra{i}/run.log', encoding='utf-8').read(), end='')
else:
    P = os.path.abspath('.').replace('\\', '/'); sys.path.insert(0, 'tools')
    import clips2; from PIL import Image
    g.call('load_media', file_path=f'{P}/work/test/{NAME}.cue')
    try: g.call('set_fast_forward_speed', speed=4); g.call('toggle_fast_forward', enabled=True)
    except Exception as e: print(e)
    C = json.load(open(f'work/test/{NAME}_clipcues.json')); off = 0x17 * 0x2000; hd = len(clips2.MAGIC) + 27
    for t in TR:
        r = text(g.call('load_state_file', file_path=(os.environ.get('RADIOSTATE') or P + '/work/test/v2_radio.state'))); assert 'error' not in r, r
        f = open(f'work/test/{NAME}.bin', 'rb'); ms = b''                       # the state holds the master / index of its own build
        for k in range(2): f.seek((47 * 75 + 65 + clips2.MSEC + k) * 2352 + 16); ms += f.read(2048)
        cues = C[str(110 + clips2.CDID0 + int(str(t), 16))][1]
        area = next((a for a in range(20) if isinstance(m := mem(g, a, off, 8), bytes) and m[:len(clips2.MAGIC)] == clips2.MAGIC), None) if t == TR[0] else area
        if area is None: print('master not found', text(g.call('list_memory_areas'))[:1500]); break
        for i in range(0, 4096, 256): g.call('write_memory', area=area, offset='%X' % (off + i), bytes=' '.join('%02X' % b for b in ms[i:i + 256]))
        import subs2; R = subs2.build(); f.seek((47 * 75 + 65 + subs2.GSEC) * 2352 + 16); gl = f.read(subs2.BASE - clips2.GLUE)   # ... and the resident code
        for ar, o, b in ((2, 5 * 0x2000 + clips2.GLUE - 0xC000, gl), (2, 5 * 0x2000 + subs2.BASE - 0xC000, R['blob']), (14, *R['stub'])):
            for i in range(0, len(b), 256): g.call('write_memory', area=ar, offset='%X' % (o + i), bytes=' '.join('%02X' % x for x in b[i:i + 256]))
        def clk(): m = mem(g, area, off + hd, 8); return m[6] | m[7] << 8, m[4], m[0]
        for _ in range(t - int(os.environ.get('RADIOSKIP', 24))): press(g, 'down', 16, 50)                        # the first 3 presses are ignored (spoken greeting; measured 2026-12-24)
        press(g, 'I', 16, 60); w = 0
        while not clk()[2] and w < 60: frames(g, 5); w += 1
        nl = mem(g, area, off + hd + 8, 1)[0]
        if nl != len(cues): print('track', t, 'WRONG DRAMA PLAYING: its lines', nl, 'expected', len(cues)); continue
        shots = []; bad = []; late = []
        for s, e, lines in cues:
            mid = (s + e) // 2
            for _ in range(60):
                c = clk()[0]
                if c >= mid: break
                frames(g, max(1, min(mid - c, 300)))
            c, show, act = clk(); p = f'{P}/captures/radio/{NAME}/tmp{t}.png'; shot(g, p); im = Image.open(p).convert('RGB').resize((256, 242)); os.remove(p); shots.append(im)
            box = im.crop((24, 78, 226, 98)); white = sum(1 for q in box.getdata() if min(q) > 150)
            if not s <= c <= e: late.append((s, e, c))
            if not show or white < 20: bad.append((s, c, show, white, ' '.join(lines)))
        W = 8; sh = Image.new('RGB', (128 * W, 30 * ((len(shots) + W - 1) // W)))
        for i, im in enumerate(shots): sh.paste(im.crop((0, 70, 256, 130)).resize((128, 30)), (i % W * 128, i // W * 30))
        sh.save(f'{P}/captures/radio/{NAME}/t{t}.jpg', quality=90); print('track', t, 'cues', len(cues), 'without text', bad, 'clock missed', late)
