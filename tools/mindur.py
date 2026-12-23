"""Minimum time on screen for a subtitle (user 2026-12-21: "if they're less than a second on screen that's too
quick"). lengthen(cues, ...) works on [[start, end, lines]] (frames, sorted, not overlapping) and, for every cue
shorter than MIN frames, tries in this order (each step only if the result is allowed by ok(s, e)):
  1. end later, up to the next cue's start - gap (or lim);
  2. the next cue starts later (by at most LAG frames, it keeps >= MIN itself);
  3. start earlier, after the previous cue (which may give up time it has beyond MIN; at most LEAD frames early);
  4. join the next (or previous) cue into one box when both texts fit (join(a_lines, b_lines) -> lines or None).
Never moves anything across a black / load: ok() is the caller's black-screen rule. Returns the cues; cues still
short are listed in SHORT (for the build report)."""
MIN = 60
CLIPMIN = 68                 # extras clips: the box comes up ~5-7 frames after a cue's start (master polls), so a
                             # clip cue needs 68 to be seen a full second (measured 2026-12-21, captures/v2x/charsgreet)
LAG = 40                     # a following line may come up to 2/3 s after its voice starts
LEAD = 30                    # a line may come up to 1/2 s before its voice starts
SHORT = []

def lengthen(out, lim, gap, ok=lambda s, e: True, join=None, tag=None, minf=MIN, lag=LAG, lead=LEAD):
    out = [list(c) for c in out]
    def okc(c): return ok(c[0], c[1])
    k = 0
    while k < len(out):
        c = out[k]
        if c[1] - c[0] >= minf: k += 1; continue
        nxt = out[k + 1] if k + 1 < len(out) else None
        prv = out[k - 1] if k else None
        # 1. end later
        top = (nxt[0] - gap) if nxt else lim
        want = min(c[0] + minf, top, lim)
        for e in range(want, c[1], -1):
            if ok(c[0], e): c[1] = e; break
        if c[1] - c[0] < minf:                     # (kept on across a disc read: may end a little after it)
            for e in range(want + 1, min(top, c[0] + 3 * minf) + 1):
                if ok(c[0], e): c[1] = e; break
        # 2. next starts later (and may itself run on into the room after it)
        def push_next():
          if c[1] - c[0] < minf and nxt and c[0] + minf <= lim and ok(c[0], c[0] + minf):
              t = c[0] + minf + gap; plan = []; j = k + 1                # (a run of quick lines: each moves on a bit)
              while j < len(out):
                  s_j = max(out[j][0], t); e_j = min(max(out[j][1], s_j + minf), lim)
                  if s_j - out[j][0] > lag or e_j - s_j < minf or not ok(s_j, e_j): plan = None; break
                  plan.append((j, s_j, e_j))
                  if j + 1 >= len(out) or e_j + gap <= out[j + 1][0]: break
                  t = e_j + gap; j += 1
              if plan:
                  c[1] = c[0] + minf
                  for j, s_j, e_j in plan: out[j][0], out[j][1] = s_j, e_j
        push_next()
        # 3. start earlier (the previous cue gives up its spare time)
        if c[1] - c[0] < minf:
            need = minf - (c[1] - c[0]); s = c[0] - min(need, lead)
            lo = (prv[0] + minf + gap) if prv else 0
            s = max(s, lo, 0)
            for s2 in range(s, c[0]):
                if ok(s2, c[1]) and (not prv or prv[1] <= s2 - gap or ok(prv[0], s2 - gap)):
                    if prv and prv[1] > s2 - gap: prv[1] = s2 - gap
                    c[0] = s2; break
        push_next()                                # 2+3 together: earlier start, and the next one later
        # 4. join with a neighbour
        if c[1] - c[0] < minf and join:
            if nxt:
                m = join(c[2], nxt[2])
                if m and ok(c[0], nxt[1]): nxt[0] = c[0]; nxt[2] = m; del out[k]; continue
            if prv:
                m = join(prv[2], c[2])
                if m and ok(prv[0], c[1]): prv[1] = c[1]; prv[2] = m; del out[k]; k -= 1; continue
        if c[1] - c[0] < minf: SHORT.append((tag, c[0], c[1], ' / '.join(c[2])))
        k += 1
    for a, b in zip(out, out[1:]): assert a[1] + gap <= b[0], (tag, a, b)
    return out
