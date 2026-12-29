# Top o Nerae! GunBuster Vol. 2 (PC Engine Super CD-ROM²) - English translation

English fan translation of *Top o Nerae! GunBuster* Vol. 2 (トップをねらえ！ＧｕｎＢｕｓｔｅｒ, Riverhill Soft, RHCD-3005)
by shadwolf-labs. Version 1.3. Vol. 1 has its own repository:
[gunbuster1-pce-en](https://github.com/shadwolf-labs/gunbuster1-pce-en).

**Also known as:** Aim for the Top! Gunbuster, Top wo Nerae!. **Platform:** PC Engine CD (TurboGrafx-CD / TurboGrafx-16 CD).

![Title](screenshots/01_title.png)

| | | |
|---|---|---|
| ![Contents](screenshots/02_contents.png) | ![Story](screenshots/03_story.png) | ![Story](screenshots/04_story.png) |
| ![Mecha](screenshots/05_mecha.png) | ![Menu](screenshots/06_menu.png) | ![Characters](screenshots/07_profile.png) |

## What is translated
- Noriko's on-screen monologues and the story choices.
- English subtitles for the spoken lines of the story scenes, both game-over endings and the ending (the songs
  are not subtitled).
- The title logo captions, the Contents menu and all of its extras: Characters (profile cards and spoken
  answers), Mecha, Sound Collection, Outtake Lines (the answering-machine messages and outtakes, subtitled while
  they play), the Radio Drama (its introduction and all eleven dramas) and Battle of Janken.
- The staff credits and the system messages.
- "Translation by shadwolf-labs" is on the Contents screen.
- Names follow the English release of the anime: Noriko Takaya, Kazumi Amano, Jung Freud, Coach Ohta ...

## Patching
Download the patches from the [v1.3 release](https://github.com/shadwolf-labs/gunbuster2-pce-en/releases/tag/v1.3)
and apply them with an xdelta patcher (Delta Patcher, xdelta3, xdeltaUI or Rom Patcher JS):

- **Redump set** "Top o Nerae! GunBuster Vol. 2 (Japan)" ([redump 2630](http://redump.org/disc/2630/),
  42 tracks): apply the Track 02 patch to Track 02 and the Track 42 patch to Track 42 (the game's backup copy of
  the data track). Originals: Track 02 CRC32 `012dcaa9`, Track 42 CRC32 `e9cee1af`.
- **Single .bin** of all 42 tracks (511,872,816 bytes, CRC32 `78914103`, e.g. from `chdman extractcd` or
  binmerge): apply the single-file patch.

Full instructions and all checksums (original and patched) are in `README.txt` in the release; the zip in the
release has every file with its full name. Needs the Super CD-ROM² System Card 3.0.

## Changes
- **1.3** (2026-12-28): Fixed a garbled subtitle in one battle scene, followed by garbage graphics that stayed on screen. Also fixed: long
  story choices ran into the next choice, and the Radio Drama introduction could be cut off on the left. Added the missing subtitles of the
  Coach's talk after you beat Noriko in Battle of Janken.
- **1.2** (2026-12-27): Fixed the freeze at the save menu. Also fixed: no subtitles in the extras after the "Backup RAM is full"
  screen, and subtitles on the Contents menu, Characters and Mecha screens that could have the wrong colour.
- **1.1** (2026-12-24): Subtitles re-timed throughout: they now start and stop with the voice. Added short lines that had no
  subtitle, and corrected some lines and names.
- **1.0** (2026-12-22): first release.

## This repository
The tools used to make the translation (Python): ADPCM voice subtitle engines for the story scenes and the extras
(`tools/subs2.py`, `tools/clips2.py`, `tools/janken2.py`), CD-audio subtitles (`tools/clips2.py`), picture and
menu patches (`tools/menu2.py`, `tools/v2logo.py`), disc builder (`tools/build_v2.py`), emulator test automation
(`tools/gg.py`), release patch maker (`tools/make_release.py`). Technical notes in `NOTES.md`, translation
decisions in `docs/DECISIONS.md`, names in `docs/GLOSSARY.md`. No game data or game text is included.
