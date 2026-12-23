"""Log every CD_READ ($E009) the game makes: run inside ggserve (exec'd with g in scope).
Set START_STATE / PRESS / NREADS before exec; appends lines to captures/cdlog.txt."""
import json, time
def zp(g):
    j = json.loads(text(g.call('read_memory', area=1, offset='F8', size=8)))
    h = j.get('data') or j.get('bytes') or j.get('hex')
    return h
def cdlog(g, n, press_btn=None, out='captures/cdlog.txt', max_s=600):
    g.call('set_breakpoint', address='E009', execute=True)
    if press_btn: g.call('controller_button', player=1, button=press_btn, action='press')
    log = []; t0 = time.time()
    while len(log) < n and time.time() - t0 < max_s:
        g.call('debug_continue')
        while True:
            st = json.loads(text(g.call('debug_get_status')))
            if st.get('paused'): break
            time.sleep(0.05)
            if time.time() - t0 > max_s: break
        if press_btn and len(log) == 2: g.call('controller_button', player=1, button=press_btn, action='release')
        z = zp(g); cpu = json.loads(text(g.call('get_huc6280_status')))
        stack = text(g.call('get_call_stack'))[:300]
        log.append((z, cpu['PC'])); print(z, cpu['PC'], ' '.join(stack.split())[:200])
    g.call('remove_breakpoint', address='E009')
    open(out, 'a').write('\n'.join(str(x) for x in log) + '\n')
    return log
