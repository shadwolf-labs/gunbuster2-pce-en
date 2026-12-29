"""Write release/volN/README.txt for one volume (run after tools/make_release.py made the patches there).
usage: python -I -X utf8 tools/make_readme.py <N> <translated .bin> <outdir> [version] [date]
Checksums are computed here from work/orig/volN.bin and the translated image (same split into Redump tracks as
make_release.py), so the README always matches the patches next to it. Layout follows the Macross release README.
Rule (user): no remarks that anything is unseen / not played through."""
import sys, os, json, zlib, hashlib, textwrap
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

SERIAL = {1: 'RHCD-2003, Rev 1', 2: 'RHCD-3005'}
SHORT = {1: 'Top o Nerae! GunBuster Vol. 1', 2: 'Top o Nerae! GunBuster Vol. 2'}
REPO = {1: 'https://github.com/shadwolf-labs/gunbuster1-pce-en', 2: 'https://github.com/shadwolf-labs/gunbuster2-pce-en'}
WHAT = {
1: """All of Noriko's on-screen thoughts and the story choices, English subtitles for the spoken lines of the
animated story scenes (in the text window under the picture), the title screen, the Contents menu and all of its extras
(Characters with the three profile pages, Sound Gallery, Outtake Lines, the Side Story bath drama),
their spoken introductions, the staff credits, the cast cards and the system messages (backup memory full,
wrong System Card, "Please turn off the power").""",
2: """Noriko's on-screen monologues and the story choices, English subtitles for the spoken lines of the story scenes, both
game-over endings and the ending, the staff credits, the title logo captions, the Contents menu and all of its
extras: Characters (the profile cards and spoken answers), Mecha, Sound Collection, Outtake Lines (the
answering-machine messages and outtakes, subtitled while they play), the Radio Drama (its introduction and all
eleven dramas), Battle of Janken, and the system messages (backup memory full, wrong System Card, "The End").""",
}
HISTORY = {
1: ['1.1 (2026-12-24)  Subtitles re-timed throughout: they now start and stop with the voice.',
    '                  Added short lines that had no subtitle (three scenes had none at all), and corrected',
    '                  some lines.',
    '1.0 (2026-12-22)  First release.'],
2: ['1.3 (2026-12-28)  Fixed: a garbled subtitle in one battle scene, followed by garbage graphics that stayed on screen.',
    '                  Fixed: long story choices ran into the next choice (shortened).',
    '                  Fixed: the Radio Drama introduction could be cut off on the left.',
    "                  Added: the Coach's talk after you beat Noriko in Battle of Janken now has its subtitles.",
    '1.2 (2026-12-27)  Fixed: the game froze at the save menu.',
    '                  Fixed: no subtitles in the extras after the "Backup RAM is full" screen, and subtitles on the',
    '                  Contents menu, Characters and Mecha screens that could have the wrong colour.',
    '1.1 (2026-12-24)  Subtitles re-timed throughout: they now start and stop with the voice.',
    '                  Added short lines that had no subtitle, and corrected some lines and names.',
    '1.0 (2026-12-22)  First release.'],
}
NOTSUB = {1: 'Songs are not subtitled.', 2: 'Songs are not subtitled.'}

def ck(b): return dict(size=len(b), crc32='%08x' % zlib.crc32(b), md5=hashlib.md5(b).hexdigest())

def main(vol, new, out, version='1.0', date=''):
    R = json.load(open(os.path.join(ROOT, 'docs', f'redump_vol{vol}.json')))
    o = open(os.path.join(ROOT, 'work', 'orig', f'vol{vol}.bin'), 'rb').read(); n = open(new, 'rb').read()
    assert len(o) == len(n) == sum(t['size'] for t in R['tracks'])
    nt = len(R['tracks']); w = 2 if nt > 9 else 1; title = R['title']
    pos = 0; changed = []
    for t in R['tracks']:
        a, b = o[pos:pos + t['size']], n[pos:pos + t['size']]; pos += t['size']
        if a != b: changed.append((t['track'], ck(a), ck(b)))
    for tr, _, _ in changed:
        assert os.path.exists(os.path.join(out, f'{title} (Track {tr:0{w}d}).xdelta')), 'run make_release.py first'
    single = f'{title} (single file).xdelta'; assert os.path.exists(os.path.join(out, single))
    c0, c1 = ck(o), ck(n)
    L = [f'{SHORT[vol]} (PC Engine Super CD-ROM2) - English translation', 'by shadwolf-labs',
         f'Version {version}' + (f' ({date})' if date else ''), '',
         'There are two ways to patch, depending on how your copy of the game is laid out. Pick the one that matches.',
         'Both give exactly the same translated game.', '',
         'WHAT YOU NEED',
         '- Your copy of the game in one of these two forms (see the checksums below to tell which you have):',
         f'    A) The Redump dump "{title}": {nt} tracks ({nt} .bin files + .cue),',
         f'       serial {SERIAL[vol]} ({R["url"]}).',
         f'    B) A single-file image: one .bin holding the whole disc ({c0["size"]:,} bytes) = the Redump tracks',
         f'       joined in order (for example with binmerge), with a {nt}-track .cue alongside.',
         '- An xdelta patcher: Delta Patcher, xdelta3, xdeltaUI, or Rom Patcher JS (in a web browser).',
         '- To play: an emulator or console with the Super CD-ROM2 System Card 3.0.', '',
         'Every patcher above checks the file before patching. If it says the file is "not the right one" or reports a',
         'checksum error, your file is not the dump that patch is for. Nothing is changed when that happens.', '',
         '-' * 108, f'A) REDUMP SET ({nt} .bin tracks)', '',
         ('The file this patch changes must match:' if len(changed) == 1 else
          f'The {len(changed)} files these patches change must match:')]
    for tr, a, _ in changed:
        L.append(f'    ... (Track {tr:0{w}d}).bin  {a["size"]:,} bytes  CRC32 {a["crc32"]}  MD5 {a["md5"]}')
    L += ['', '1. Copy the whole game folder (keep your original).', '2. In the copy, apply']
    for tr, _, _ in changed:
        L.append(f'     "{title} (Track {tr:0{w}d}).xdelta"  to the Track {tr:0{w}d} .bin')
    L += ['   Delta Patcher patches the file in place, so the result keeps the same name.',
          '   With xdelta3 on the command line, save the result under the SAME name as the track it came from:',
          f'     xdelta3 -d -s "...(Track {changed[0][0]:0{w}d}).bin" "...(Track {changed[0][0]:0{w}d}).xdelta" '
          f'"patched (Track {changed[0][0]:0{w}d}).bin"',
          f'3. Load the game\'s .cue file as usual. The {nt - len(changed)} other tracks are not changed.', '',
          'Patched result:']
    for tr, _, b in changed:
        L.append(f'    Track {tr:0{w}d}  CRC32 {b["crc32"]}  MD5 {b["md5"]}')
    L += ['', '-' * 108, 'B) SINGLE-FILE IMAGE (.bin)', '', 'The .bin must match:',
          f'    {c0["size"]:,} bytes  CRC32 {c0["crc32"]}  MD5 {c0["md5"]}', '',
          '1. Copy the whole game folder (keep your original).',
          f'2. In the copy, apply "{single}" to the .bin file.',
          '   Keep the result under the .bin\'s original name. The .cue is not changed.',
          '3. Load the .cue as usual.', '', 'Patched result:',
          f'    .bin  CRC32 {c1["crc32"]}  MD5 {c1["md5"]}', '',
          'A single-file image with a different size or checksum was made with different settings and will not match.',
          'Converting it to the Redump layout (set A) and using that patch is the reliable way round that.', '',
          '-' * 108, 'WHAT IS TRANSLATED', textwrap.fill(' '.join(WHAT[vol].split()), 108), NOTSUB[vol], '',
          f'Project page: {REPO[vol]}', '',
          'VERSION HISTORY'] + HISTORY[vol] + ['']
    open(os.path.join(out, 'README.txt'), 'w', encoding='utf-8', newline='\r\n').write('\n'.join(L))
    print('README', os.path.join(out, 'README.txt'), len(changed), 'changed tracks')

if __name__ == '__main__':
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3], *sys.argv[4:])
