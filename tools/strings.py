"""Survey of the on-screen Japanese text on a Gunbuster data track (plain Shift-JIS, 00-terminated).

usage: strings.py <volN_track02.bin> [out.json]
Prints a per-region summary and, with out.json, writes every string: offset, sector, text, and a tag
'uy' when it names Urusei Yatsura characters (leftover data from another Hudson game, not Gunbuster)."""
import sys, re, json, collections

UY = ('あたる', 'ラム', 'しのぶ', '面堂', 'テン', 'サクラ', '温泉マーク', 'こたつネコ', '錯乱坊', 'ラン')
GB = ('ノリコ', 'カズミ', 'コーチ', 'ユング', 'お姉様', 'キミコ', 'タカヤ', 'ガンバスター', '宇宙怪獣',
      'エクセリヲン', 'スミス', 'レイコ', 'オオタ', '太田')
def kana(c): return '\u3040' <= c <= '\u30ff'
OK = re.compile(r'^[\u3000-\u30ff\u4e00-\u9fff\uff01-\uff9f\u2010-\u266a・ー！？「」『』…、。〜～\x20-\x7e]+$')
TOK = re.compile(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[\x20-\x7e]|[\xa1-\xdf])+')

def scan(d):
    out = []
    for m in TOK.finditer(d):
        b = m.group()
        try: t = b.decode('cp932')
        except UnicodeDecodeError: continue
        core = t.replace('\u3000', '').strip()
        if len(core) < 2 or not OK.match(t): continue
        k = sum(kana(c) for c in core); kj = sum('\u4e00' <= c <= '\u9fff' for c in core)
        if k + kj < max(2, len(core) * 0.5): continue
        if k == 0 and len(core) < 4: continue
        tag = 'uy' if any(n in t for n in UY) else 'gb' if any(n in t for n in GB) else ''
        out.append(dict(off=m.start(), sec=m.start() // 2048, end=d[m.end()] if m.end() < len(d) else -1,
                        text=t, tag=tag))
    return out

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    S = scan(d)
    reg = collections.OrderedDict()
    for s in S:
        r = reg.setdefault(s['sec'] // 8, collections.Counter())
        r['n'] += 1; r['chars'] += len(s['text']); r[s['tag'] or 'other'] += 1
    # merge consecutive 8-sector groups into runs of the same kind
    print('sectors        strings  chars   uy  gb other')
    for g, c in reg.items():
        if c['chars'] >= 40:
            print(f'{g*8:6d}-{g*8+7:<6d} {c["n"]:7d} {c["chars"]:6d} {c["uy"]:4d} {c["gb"]:3d} {c["other"]:5d}')
    tot = collections.Counter(); [tot.update({s['tag'] or 'other': len(s['text'])}) for s in S]
    print('total chars by tag:', dict(tot))
    if len(sys.argv) > 2:
        json.dump(S, open(sys.argv[2], 'w', encoding='utf8'), ensure_ascii=False, indent=0)
