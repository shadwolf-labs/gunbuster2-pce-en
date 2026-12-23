"""Exec'd inside ggserve. bplog(g, addrs, frames_total): run with execute breakpoints on the given CPU addresses,
recording ZP $F8-$FF, PC, MPRs and the frame count at each hit. Returns list of dicts."""
import json, time
def _hex(x): return bytes.fromhex(x.replace(' ', '')) if isinstance(x, str) else bytes(x)
def bplog(g, addrs, seconds=120, max_hits=500, taps=None):
    for a in addrs: g.call('set_breakpoint', address=f'{a:04X}', execute=True)
    hits = []; t0 = time.time(); last = 0
    g.call('debug_continue')
    while time.time() - t0 < seconds and len(hits) < max_hits:
        st = json.loads(text(g.call('debug_get_status')))
        if st.get('paused'):
            z = _hex(json.loads(text(g.call('read_memory', area=1, offset='F8', size=8)))['data'] if False else
                     (lambda j: j.get('data') or j.get('bytes') or j.get('hex'))(json.loads(text(g.call('read_memory', area=1, offset='F8', size=8)))))
            cpu = json.loads(text(g.call('get_huc6280_status')))
            stk = json.loads(text(g.call('get_call_stack'))).get('stack', [])
            hits.append(dict(t=round(time.time() - t0, 2), pc=cpu['PC'], zp=z.hex(' '),
                             mpr=[m['value'] for m in cpu['MPR']], caller=stk[0]['source'] if stk else None))
            g.call('debug_continue'); continue
        if taps and time.time() - last > taps[1]:
            g.call('controller_macro', commands=[{'tap': taps[0]}]); last = time.time()
        time.sleep(0.03)
    g.call('debug_pause')
    for a in addrs: g.call('remove_breakpoint', address=f'{a:04X}')
    return hits
