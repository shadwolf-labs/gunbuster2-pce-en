"""Exec'd inside ggserve: auto-play (tap buttons) at fast-forward while logging every CD_READ.
autoplay(g, seconds, buttons, out) -> list of (sector, count, dest-mode, bank/addr); also screenshots."""
import json, time, random
def _zp(g):
    j = json.loads(text(g.call('read_memory', area=1, offset='F8', size=8)))
    return j.get('data') or j.get('bytes') or j.get('hex')
def autoplay(g, seconds, buttons=('I',), out='captures/reads.jsonl', shots='captures/ap', every=20):
    g.call('set_breakpoint', address='E009', execute=True)
    g.call('set_fast_forward_speed', speed=4); g.call('toggle_fast_forward', enabled=True)
    t0 = time.time(); last_tap = 0; n = 0; reads = []
    f = open(out, 'a')
    g.call('debug_continue')
    while time.time() - t0 < seconds:
        st = json.loads(text(g.call('debug_get_status')))
        if st.get('paused'):
            z = _zp(g); z = bytes.fromhex(z.replace(' ', '')) if isinstance(z, str) else bytes(z)
            al, ah, bl, bh, cl, ch, dl, dh = z
            r = dict(t=round(time.time() - t0, 1), sector=(cl << 16) | (ch << 8) | dl, count=al, mode=dh,
                     bx=(bh << 8) | bl)
            reads.append(r); f.write(json.dumps(r) + '\n'); f.flush()
            g.call('debug_continue'); continue
        if time.time() - last_tap > 0.7:
            g.call('controller_macro', commands=[{'tap': random.choice(buttons)}, {'wait': 2}, {'tap': 'I'}])
            last_tap = time.time(); n += 1
            if n % every == 0: shot(g, f'{shots}_{n:04d}.png')
        time.sleep(0.05)
    g.call('debug_pause'); g.call('remove_breakpoint', address='E009'); g.call('toggle_fast_forward', enabled=False)
    return reads
