"""Put the English screen text into the script files (needs the narrow-font hook, tools/fonthook.py).

English is drafted in script/screen_draft.py (S[file][japanese] = english; F091_PAGES for Vol. 2 monologues).
encode(): English with markup -> game bytes. Letters are 1 byte each, drawn 2 per 12x12 cell, so every run of letters
between control bytes must have even length (padded with a space). Markup: \\n (0D new line), {w} (09 slow typing),
{1} (01 normal), {a} (0A wait for button), {c} (0C clear box), {XX} (byte XX), ＠X (colour code, 4 bytes kept).
Lines are word-wrapped at WIDTH letters (story box = 18 cells = 36 letters; the engine accepts a full line + 0D).
place(): each text goes back where the Japanese was if it fits (+ its 00 end byte), else into free space after the
last used byte of the file (file may grow up to MAXSEC sectors; the directory count is updated); the pointers that
refer to it are patched: messages via their `08 lo hi` instructions, choices via `00|80 lo hi` menu records.
LISTS: blocks of back-to-back 00-terminated strings that the game walks by counting (no pointer to each entry):
these are rewritten as one packed block in the same space (zero-filled to its end; must fit) - never moved apart.
build(vol, data) -> patched data-track bytes + report."""
import os, re, sys, json
ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'script'))
import screen_draft as SD

WIDTH = 36
CODES = {'{w}': 0x09, '{1}': 0x01, '{a}': 0x0A, '{c}': 0x0C}
TOK = re.compile(r'(\{w\}|\{1\}|\{a\}|\{c\}|\{[0-9A-F]{2}\}|\\n|\n|＠.)')
DIRSEC = {1: 128, 2: 64}
# file -> (directory index, sector, max sectors once loaded at $8000)
FILES = {1: {'C10': (10, 480, 2), 'C11': (11, 512, 2), 'C12': (12, 544, 2), 'C13': (13, 576, 2),   # Vol. 1: at most 2 sectors (= C10-C12, proven script space)
             'C19': (19, 768, 6)},              # C19 is 6 sectors already; a 7th would reach the font at $B600
         2: {'F091': (91, 3008, 8), 'F004': (4, 224, 8), 'F007': (7, 320, 8),
             'F008': (8, 352, 8), 'F094': (94, 3104, 8)}}   # Vol. 2 scripts: banks $82/$83 = 8 sectors
# Characters program (F004) lists, found by counting: sound-effect names (2 copies), Outtake titles, Radio Drama titles
LISTS = {(2, 'F004'): [0xACA6, 0xB0C8, 0xB31F, 0xB4A6]}
# Vol. 2 F002 (opening cast cards) is done by tools/cast2.py: its 16x16 sprite text cannot take ASCII pairs

class Enc:
    def __init__(self, width, prefix=b''):
        self.w = width; self.prefix = prefix; self.out = bytearray(); self.run = ''; self.col = 0
        self.nl = False; self.skip1 = False
    def flush(self):
        if len(self.run) % 2: self.run += ' '; self.col += 1
        self.out += self.run.encode('ascii'); self.run = ''
    def start(self):                     # line prefix is written lazily, only if more follows the new line
        if self.nl: self.out += self.prefix; self.nl = False
    def code(self, b): self.flush(); self.start(); self.out += b
    def newline(self): self.flush(); self.start(); self.out += b'\x0D'; self.col = 0; self.nl = True
    def text(self, t):
        for word in re.findall(r'\s+|\S+', t):
            if word.isspace():
                if self.col: self.run += ' '; self.col += 1
                continue
            if self.col and self.col + len(word) > self.w:
                self.run = self.run.rstrip(); self.col -= 1 if self.col and not self.run else 0
                self.newline()
            self.start(); self.run += word; self.col += len(word)
    def feed(self, s):
        for t in TOK.split(s):
            if not t: continue
            if t in ('\\n', '\n'): self.newline()
            elif t == '{w}' and len(self.run) % 2: self.skip1 = True      # would leave a gap: drop slow typing here
            elif t == '{1}' and self.skip1: self.skip1 = False
            elif t in CODES:
                self.code(bytes([CODES[t]]))
                if t == '{c}': self.col = 0
            elif re.fullmatch(r'\{[0-9A-F]{2}\}', t): self.code(bytes([int(t[1:3], 16)]))
            elif t.startswith('＠'): self.code(t.encode('cp932'))
            else: self.text(t)
        self.flush()
        if self.nl and self.prefix: pass                                    # message ends after its last 0D
        return bytes(self.out)

def encode(s, width=WIDTH, prefix=b''):
    s = s.replace('…', '...').replace('’', "'").replace('“', '"').replace('”', '"').replace('—', '-').replace('–', '-')
    bad = [c for c in TOK.sub('', s) if ord(c) > 0x7E]
    assert not bad, (s, bad)
    return Enc(width, prefix).feed(s)

def f091_markup(pages):
    """F091 monologue pages -> markup as the Japanese uses it: ＠青 (thought colour) starts every line (added by the
    encoder after each new line), pages end ＠赤{a} and the next starts {c}, the message ends ＠赤 + new line."""
    def dots(line): return re.sub(r'(?:(?<=\s)|^)\.{3,}', lambda m: '{w}' + m.group(0) + '{1}', line)   # free-standing only
    return '＠青' + '＠赤{a}\n{c}'.join(' '.join(dots(l) for l in page) for page in pages) + '＠赤\n'

def english_for(e):
    if e['file'] == 'F091' and e['kind'] == 'msg':
        order = json.load(open(os.path.join(ROOT, 'work', 'f091_msgs_ja.json'), encoding='utf-8'))
        return f091_markup(SD.F091_PAGES[order.index(e['ja'])]) if e['ja'] in order else None
    en = SD.S.get(e['file'], {}).get(e['ja'])
    if en is None and e['file'] == 'F091': en = SD.S.get('F091', {}).get(e['ja'])
    return en

def covered(vol, data):
    """Set of data sectors some directory entry points at (files start at slot boundaries)."""
    cov = set()
    if vol == 1:
        d = data[DIRSEC[1] * 2048:DIRSEC[1] * 2048 + 768]       # = CD RAM $FD00: C counts, B counts ($FE00), A ($FF00)
        for y in range(256): cov.update(range((y + 5) * 32, (y + 5) * 32 + d[y]) if d[y] != 255 else ())   # 255 = marker (C06-C09), not a size
        for n in range(256): cov.update(range((n + 519) * 32, (n + 519) * 32 + d[256 + n]))
        for n in range(256): cov.update(range((n + 262) * 32, (n + 262) * 32 + d[512 + n]))
    else:
        d = data[DIRSEC[2] * 2048:DIRSEC[2] * 2048 + 768]
        for n in range(768): cov.update(range((n + 3) * 32, (n + 3) * 32 + d[n]))
        D = 131 * 2048 + 0x337; prev = -1                      # stream directory (same end test as tools/v2voice.py)
        for i in range(0, 4000, 4):
            n = int.from_bytes(data[D + i:D + i + 2], 'little'); c = int.from_bytes(data[D + i + 2:D + i + 4], 'little')
            if not (0 < c < 2000) or n <= prev or (n + 3) * 32 * 2048 >= len(data): break
            cov.update(range((n + 3) * 32, (n + 3) * 32 + c)); prev = n
    return cov

def build(vol, data, files=None, log=print):
    data = bytearray(data); entries = json.load(open(os.path.join(ROOT, 'work', 'screen_text.json'), encoding='utf-8'))
    report = {}
    for name, (idx, sec, maxsec) in (files or FILES[vol]).items():
        dpos = DIRSEC[vol] * 2048 + idx; cnt = data[dpos]
        f = bytearray(data[sec * 2048:(sec + cnt) * 2048]); orig = bytes(f)
        es = [e for e in entries if e['vol'] == vol and e['file'] == name]
        end = len(f.rstrip(b'\0')) + 1 if vol == 1 else len(f)        # first free byte after the data
        inplace = moved = missing = shared = 0; todo = []; holes = []; placed = {}; listed = set()
        for st in LISTS.get((vol, name), []):
            o = st - 0x8000; run = []
            for e in sorted(es, key=lambda e: e['off']):
                if e['kind'] == 'str' and e['off'] == o: run.append(e); o += len(bytes.fromhex(e['raw'])) + 1
            span = o - (st - 0x8000); blob = b''
            for e in run:
                en = english_for(e); raw = bytes.fromhex(e['raw'])
                assert orig[e['off']:e['off'] + len(raw)] == raw
                b = encode(en, 34) if en is not None else raw
                assert len(b) <= 24, (name, en, 'list window shows 24 letters (12 cells)')
                if en is not None:                         # pair-first 'G' = picture code $47 in this printer: write
                    b = bytearray(b)                       # $7F instead (the glue's H12/H16 draw it as G)
                    for i in range(0, len(b), 2):
                        if b[i] == 0x47: b[i] = 0x7F
                    b = bytes(b)
                blob += b + b'\0'; listed.add(e['off'])
            assert len(blob) <= span and b'\r' not in blob, (name, hex(st), 'list needs', len(blob), 'has', span)
            f[st - 0x8000:st - 0x8000 + span] = blob + bytes(span - len(blob)); inplace += len(run)
        import credits2                                   # game-over endings: done by tools/credits2.py
        lo, hi = credits2.SKIP.get(name, (0, 0)) if vol == 2 else (0, 0)
        for e in es:
            if e['off'] in listed or lo <= 0x8000 + e['off'] < hi: continue
            en = english_for(e)
            if en is None: missing += 1; continue
            prefix = '＠青'.encode('cp932') if name == 'F091' and e['kind'] == 'msg' else b''
            new = encode(en, WIDTH if e['kind'] == 'msg' else 34, prefix) + b'\0'
            # a menu gives each choice one line of 17 cells: a wrapped rest is overwritten by the next choice (v1.0-v1.2)
            assert e['kind'] == 'msg' or b'\r' not in new, (name, en, len(en), 'choice longer than its line (34 letters)')
            raw = bytes.fromhex(e['raw']); o = e['off']
            assert orig[o:o + len(raw)] == raw, (name, e['ja'])
            if len(new) <= len(raw) + 1: f[o:o + len(new)] = new; inplace += 1; placed.setdefault(new, 0x8000 + o)
            else: todo.append((e, new)); holes.append([o, o + len(raw) + 1])
        holes.append([end, maxsec * 2048])
        for e, new in sorted(todo, key=lambda x: -len(x[1])):
            if new in placed: addr = placed[new]; shared += 1
            else:
                h = next((h for h in sorted(holes, key=lambda h: h[1] - h[0]) if h[1] - h[0] >= len(new)), None)
                if h is None: raise RuntimeError(f'{name}: no room for {e["ja"]!r} ({len(new)} bytes)')
                if h[0] + len(new) > len(f): f += bytes(((h[0] + len(new) - len(f) + 2047) // 2048) * 2048)
                f[h[0]:h[0] + len(new)] = new; addr = 0x8000 + h[0]; h[0] += len(new); placed[new] = addr
            for r in e['refs']:
                if e['kind'] == 'msg':
                    assert f[r] == 0x08 and int.from_bytes(f[r + 1:r + 3], 'little') == e['addr']; p = r + 1
                else:
                    if r == 0 or f[r - 1] not in (0x00, 0x80): continue     # not a menu record
                    p = r
                f[p:p + 2] = addr.to_bytes(2, 'little')
            moved += 1
        end = max(end, holes[-1][0])
        newcnt = (len(f) + 2047) // 2048
        assert newcnt <= maxsec
        if newcnt != cnt:
            clash = covered(vol, data) & set(range(sec + cnt, sec + newcnt))
            assert not clash, (name, 'grows onto sectors used by another file', sorted(clash)[:5])
            data[dpos] = newcnt
        data[sec * 2048:sec * 2048 + len(f)] = f
        report[name] = dict(inplace=inplace, moved=moved, shared=shared, missing=missing, sectors=f'{cnt}->{newcnt}', used=end)
        log(name, report[name])
    return bytes(data), report

if __name__ == '__main__':
    print(encode("Kimiko's looking up.\\n"))
    print(encode(f091_markup(SD.F091_PAGES[0]), prefix='＠青'.encode('cp932')))
