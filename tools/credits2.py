"""Vol. 2 staff credits in English (found 2026-12-20). Two credit programs, each a script file loaded at $8000:
  F003 (sector 192, 4 sectors): lines $963B-$9DE5 (128 strings incl. blank ones), escape byte $47 (raw glyph).
  F006 (sector 288, 5 sectors): lines $9674-$9EAD (227 strings), escape '!' + letter = its own 16x16 glyphs at $9EAE
       (!A (株) !B 鐵 !C (有) !D 邉 !E (c) !F-!I "Thanks to" !J-!L "Special" !M-!Q "BANG HEADS" !R 崎).
(F003 also holds an older centred roll at $A016+, past its 4 sectors = never loaded; left alone.)
The roll walks the lines one after another (pointer $39A5 = end of the previous line; an empty string = a blank
line), so the English is packed in the same order into the same space; the number of strings is kept.
Line printer ($857C): at a cell start, $20 = a narrow 8-pixel blank cell (1 byte; English uses $7F there), the escape = a custom glyph,
else a 2-byte pair -> glyph routine (FF = 0, JSR $E060 into the cell buffer [$99]); at most 20 cells a line, the
whole buffer is cleared before each line. A second printer (F003 $8A31 / F006 $8A60, glyph at $869A) is patched too.
English: every JSR $E060 -> the credit drawer of tools/credits1.py (one letter per 8-pixel half cell, 6x12 font of
the subtitle/font blob tools/subs2.py, bank $85), placed in the space freed by the shorter English text.
build(data, labels) -> [(offset, bytes)]."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from asm import Asm
import credits1

W = 36                                  # letters per line (the Japanese lines are 20 cells = 40; F003 has no room for more)

def two(role, name, w=W):
    dots = w - len(role) - len(name) - 2
    if dots < 3: return role + '\n' + ' ' * (w - len(name)) + name     # name on the (blank) line below
    return role + ' ' + '.' * dots + ' ' + name

def name(n, w=W): return ' ' * (w - len(n)) + n
def mid(t, w=W): return ' ' * ((w - len(t)) // 2) + t
VOC = mid('Vocals: Noriko Hidaka')
def voc(n): return ' ' * VOC.index('N') + n

F003 = dict(sec=192, nsec=4, start=0x963B, end=0x9DE6, esc=0x47, jsrs=(0x89A8, 0x8A43), lines=[
    two('Producer', 'Kazuhiro Okazaki'), two('Planning & Direction', 'Kenichiro Hayashi'),
    two('Programming', 'Toshihiko Ichimaru'), name('Hiroshi Watanabe'),
    two('Graphics Supervisor', 'Kenichiro Hayashi'), two('Graphics', 'Noriyuki Iwata'), name('Akio Onuma'),
    name('Kotaro Mitoma'), name('Shingo Furuta'), name('Hitomi Iikura'),
    two('Sound', "Tee's Music"), two('RMCS Studio', 'Shigehiko Miyazaki'), name('Ichiro Tetsuo'),
    two('Voice Editing', 'Kenichiro Hayashi'), two('Cast', 'Noriko Hidaka'), name('Rei Sakuma'),
    name('Maria Kawamura'), name('Norio Wakamoto'), name('Tamio Ohki'), name('Kazuki Yao'),
    name('Tomomichi Nishimura'), name('Daiki Nakamura'), two('Recording', 'Tavac Studio'),
    two('Special Thanks', 'Hideaki Anno'), two('Publicity', 'Kiyokazu Hara'), name('Yumi Kawasaki'),
    two('Manual Design', 'Kazutoyo Morita'),
    mid('Theme Song'), mid('"Fly High"'), mid('Lyrics: Kyoko Matsumiya'), mid('Music: Kohei Tanaka'),
    mid('Arrangement: Kohei Tanaka'), mid('Vocals: Noriko Hidaka'), voc('Rei Sakuma'),
    mid('Ending Theme'), mid('"Genki de Ne"'), mid('Lyrics: Kyoko Matsumiya'), mid('Music: Kohei Tanaka'),
    mid('Arrangement: Kohei Tanaka'), mid('Vocals: Noriko Hidaka'), voc('Rei Sakuma'),
    voc('Maria Kawamura'), mid('and others'),
    mid('Cooperation'), mid('GAINAX Co., Ltd.'), mid('Hudson Co., Ltd.'), mid('Victor Musical Industries, Inc.'),
    '  (C) 1991 BANDAI', '  (C) 1991 Victor Musical Industries', '  (C) 1991 GAINAX', '  (C) 1992 HUDSON SOFT',
    '  (C) 1992 Riverhill Soft', mid('Produced by Riverhill Soft Inc.')])

F006 = dict(sec=288, nsec=5, start=0x9674, end=0x9EAE, esc=0x21, jsrs=(0x89D7, 0x8A72), lines=[
    two('Producer', 'Kazuhiro Okazaki'), 'Planning, Direction & Voice Editing\n' + name('Kenichiro Hayashi'),
    two('Programming', 'Toshihiko Ichimaru'), name('Hiroshi Watanabe'),
    two('Graphics Supervisor', 'Kenichiro Hayashi'), two('Graphics', 'Noriyuki Iwata'), name('Akio Onuma'),
    name('Kotaro Mitoma'), name('Shingo Furuta'), name('Hitomi Iikura'),
    two('Sound', "Tee's Music Ltd."), name('BANG HEADS'), name('Ichiro Tetsuo'),
    two('Cast', 'Noriko Hidaka'), name('Rei Sakuma'), name('Maria Kawamura'), name('Norio Wakamoto'),
    name('Tamio Ohki'), name('Kazuki Yao'), name('Tomomichi Nishimura'), name('Daiki Nakamura'),
    two('Recording', 'Tavac Studio'), two('Thanks to', 'Shigehiko Miyazaki'), name('Katsuya Tomigami'),
    two('Special Thanks to', 'Hideaki Anno'), two('Publicity', 'Kiyokazu Hara'), name('Yumi Kawasaki'),
    two('Manual Design', 'Kazutoyo Morita'),
    mid('Theme Song'), mid('"Aim for the Top! - Fly High -"'), mid('Lyrics: Kyoko Matsumiya'),
    mid('Music: Kohei Tanaka'), mid('Arrangement: Kohei Tanaka'), mid('Vocals: Noriko Hidaka'),
    voc('Rei Sakuma'),
    mid('Ending Theme'), mid('"Genki de Ne"'), mid('Lyrics: Kyoko Matsumiya'), mid('Music: Kohei Tanaka'),
    mid('Arrangement: Kohei Tanaka'), mid('Vocals: Noriko Hidaka'), voc('Rei Sakuma'),
    voc('Maria Kawamura'), mid('and others'),
    two('Cooperation', 'GAINAX Co., Ltd.'), name('Victor Musical Industries, Inc.'),
    '(C) 1991' + name('BANDAI', W - 8), '(C) 1991' + name('Victor Musical Industries', W - 8),
    '(C) 1991' + name('GAINAX', W - 8), '(C) 1993' + name('Riverhill Soft', W - 8),
    two('Production', 'Riverhill Soft Inc.')])

# Game-over endings: the same scrolling printer (JSR $E060 at $89A8/$8A43), 9 / 7 lines walked in order from a
# fixed start, each followed by an empty string (spacing). The walk does NOT stop after the last line: the zero
# bytes after the block are read as blank lines until the scene ends, so the English must fit the original block
# (room = end) or the code after the zeros scrolls up as garbage (seen in the game, 2026-12-20). The files fill their 4 sectors, so the drawer goes into a 5th
# sector at $A000 (directory count 4 -> 5; that sector holds leftover bytes no file uses - checked in build).
# Lines <= 28 letters: the text starts 24 pixels in, letters are 8 pixels wide, the screen is 256.
F007 = dict(sec=320, nsec=4, start=0x988B, end=0x995B, room=0x995B, esc=0x47, jsrs=(0x89A8, 0x8A43), code=0xA000, dir=7, lines=[
    'Earth was saved...', 'But along with the', 'Space Monsters, the', 'Exelion fleet was lost.',
    'Now no one is left', 'to stop a second or third', 'Space Monster attack.',
    'Your Noriko is a girl of', 'effort and guts...'])
F008 = dict(sec=352, nsec=4, start=0x98A4, end=0x994B, room=0x994B, esc=0x47, jsrs=(0x89A8, 0x8A43), code=0xA000, dir=8, lines=[
    'Earth was saved...', 'at the great cost of', 'Noriko and Gunbuster...', "Without Gunbuster, we can't",
    'fight the attacks to come.', 'Aim for the Top once more -', 'Try again!'])
ENDINGS = (F007, F008)
SKIP = {'F007': (0x988B, 0x9975), 'F008': (0x98A4, 0x9966)}     # tools/insert_text.py leaves these to us

def encode(t, esc):
    """English line -> bytes: always 2 letters a cell (<= 40 letters = 20 cells); a space that would start a cell is
    written as $7F (the drawer's CALC shows it blank) - a $20 there would be read as a narrow cell."""
    t = t.rstrip().replace('G', chr(credits1.GALT))
    if any(c == chr(esc) for c in t[0::2]): t = ' ' + t           # keep the escape character off cell starts
    assert len(t) <= 2 * 20, (t, len(t))
    if len(t) % 2: t += ' '
    b = bytearray(t.encode('ascii'))
    for i in range(0, len(b), 2):
        if b[i] == 0x20: b[i] = 0x7F
        assert b[i] != esc, t
    return bytes(b)

def strings(data, f):
    """The original strings (address, bytes) from start to end."""
    base = f['sec'] * 2048 - 0x8000; p = f['start']; out = []
    while p < f['end']:
        e = data.index(0, base + p) - base
        out.append((p, data[base + p:base + e])); p = e + 1
    assert p == f['end'], hex(p)
    return out

def pack(data, f):
    old = strings(data, f); new = bytearray(); k = 0; carry = []
    for p, s in old:
        if s:
            parts = f['lines'][k].split('\n'); k += 1
            new += encode(parts[0], f['esc']); carry = parts[1:]
        elif carry:                                  # a '\n' in the English uses the blank line after it
            new += encode(carry.pop(0), f['esc'])
        new.append(0)
        assert not (s and carry and old[-1][0] == p), 'no blank line left for the name'
    assert not carry, ('no blank line after', carry)
    assert k == len(f['lines']), (k, len(f['lines']))
    return new, len(old)

def build(data, labels):
    out = []
    for f in (F003, F006):
        base = f['sec'] * 2048 - 0x8000
        text, n = pack(data, f)
        code_at = f['start'] + len(text)
        a = Asm(code_at); credits1.drawer(a, labels['CALC'], only16=True); blob = a.assemble()
        assert code_at + len(blob) <= f['end'], ('no room for the drawer', hex(code_at + len(blob)))
        region = bytes(text) + blob
        region += bytes(f['end'] - f['start'] - len(region))
        out.append((base + f['start'], region))
        for at in f['jsrs']:
            assert data[base + at:base + at + 3] == b'\x20\x60\xE0', hex(at)
            out.append((base + at, bytes([0x20, a.labels['CR16'] & 0xFF, a.labels['CR16'] >> 8])))
    import insert_text
    used = insert_text.covered(2, data)
    for f in ENDINGS:
        base = f['sec'] * 2048 - 0x8000
        text, n = pack(data, f)
        assert len(text) <= f['room'] - f['start'], (hex(f['start']), len(text), f['room'] - f['start'])
        assert not any(data[base + f['end']:base + f['room']]), 'tail not zero'
        out.append((base + f['start'], bytes(text) + bytes(f['room'] - f['start'] - len(text))))
        d = 64 * 2048 + f['dir']; assert data[d] == f['nsec'] == 4
        nsec = f['sec'] + 4; assert nsec not in used, nsec          # leftover bytes, used by no file
        a = Asm(f['code']); credits1.drawer(a, labels['CALC'], only16=True); blob = a.assemble()
        out.append((base + f['code'], blob)); out.append((d, bytes([5])))
        for at in f['jsrs']:
            assert data[base + at:base + at + 3] == b'\x20\x60\xE0', hex(at)
            out.append((base + at, bytes([0x20, a.labels['CR16'] & 0xFF, a.labels['CR16'] >> 8])))
    return out

if __name__ == '__main__':
    for f in (F003, F006) + ENDINGS:
        for t in f['lines']: print('|' + t + '|')
        print()
