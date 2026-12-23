# Gunbuster PCE translation - project guide

English fan translation of *Top o Nerae! GunBuster* Vol. 1 and Vol. 2 (トップをねらえ！ＧｕｎＢｕｓｔｅｒ, Riverhill Soft,
PC Engine Super CD-ROM²) by shadwolf-labs. Translation only; released as xdelta patches against the Redump discs.
Done the same way as the finished PCE projects `D:\claude\Uchuu Senkan Yamato` (NOTES.md, REVIEW_LOG.md, tools/ -
ADPCM voice subtitles, narrow font) and `D:\claude\macross eternal love song` (tools/ docstrings - CD-audio voice
subtitles, release tools). Names/terms: `D:\claude\Gunbuster PS2\docs\GLOSSARY.md` (finished PS2 translation of
the same story). Do NOT modify those projects; copy what we need.

## The user
- Not a programmer. Plain English, explain jargon. Short reports; say clearly what you need from them.
- Decisions: options, what each means for the game, a recommendation with reasons.
- Never claim something works without proof (screenshots, test runs); say what is a guess.
- Ask before anything that can't be undone, publishing, or installing programs. Extra Whisper models may be
  downloaded when speech can't be made out.
- Working unattended: don't stop to ask; take the option most consistent with earlier decisions, log it in
  docs/DECISIONS.md with how to reverse it, note what only the user can decide in docs/progress.md.

## Ground rules
- Never modify the .chd files or work/orig/. Test discs are copies.
- Must work on real hardware (Super System Card 3.0): no emulator-only tricks.
- **Subtitles never touch a black screen / fade / CD load**: a cue ends before the fade and the next starts after it
  (split at a sensible word break). No cue may be prepared, shown or cleared during a black - this froze Yamato many
  times. The build tool must refuse such cues; test every scene from its own jump state.
- Subtitle all voiced speech without on-screen text; not songs. "Translation by shadwolf-labs" on the title screen.
- Speech recognition: at most ONE Whisper job from this project at a time (another project may run its own).
- Script in script/Gunbuster_PCE_script.xlsx (Japanese, English, where used) - game text, not for git.
- Git only when the translation is finished; never commit game data.
- Release: xdelta per changed Redump track (+ single-file variant), README with checksums.

## Discs (verified against Redump over http://redump.org - https is refused)
- Vol. 1: redump 37039 (Rev 1, RHCD-2003), 5 tracks; data track 2 (+ copy on track 5).
- Vol. 2: redump 2630 (RHCD-3005), 42 tracks; data track 2 (+ copy on track 42).
- Extracted: work/orig/volN.bin/.cue (chdman), work/orig/volN_track02.bin (2048-byte user data).

## Tools
- chdman: chdman.exe (MAME 0.205); Geargrafx 1.8.7:
  Geargrafx 1.8.7 folder; System Card: see tools/gg.py BIOS.
- tools/gg.py drives Geargrafx through its MCP mode (debugger, memory, breakpoints, screenshots, pad, states).
  tools/ggserve.py keeps one emulator open in the background; tools/ggrun.py sends it Python snippets.
- Python: `python -I -X utf8 tools/X.py`; tools needing Pillow/numpy run without -I.
- At the end of every task update docs/progress.md.
