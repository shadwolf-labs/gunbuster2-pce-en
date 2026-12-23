# Plan - Gunbuster Vol. 1 & 2 (PC Engine) English translation

## What has to be translated (as found 2026-12-17)
| | Vol. 1 | Vol. 2 |
|---|---|---|
| On-screen story text | small: choices + Noriko's thoughts in ~10 scene files | small: Noriko's monologues (first scene file, ~3,400 chars) + choices |
| Voiced story without text | ~150 animated "movies", ~52 min of sound (ADPCM inside the movie stream) | ADPCM voice streams (AD_CPLAY, 16 kHz) - list being logged |
| Bonus audio (CD tracks) | - | radio dramas ~25 min (tracks 27-37, 39), answering-machine messages (11-26), short call-outs |
| Graphics with Japanese | main menu, cast roll (names), title, staff cards | same kind + "目次 CONTENTS", mecha profile pages |
| Menus (character/mecha profiles) | 人物紹介 (character intro pages) | 人物紹介 + メカ紹介 |

## Milestones
1. (done) Formats: text, script engine, movie format, voice, CD-audio content. Tools to drive the emulator.
2. Script: full Japanese voice script (Whisper + PS2 reference + correction), English draft, spreadsheet.
3. Text engine: bytecode walker, script rebuild with English (narrow 8x16 font hook at EX_GETFNT as in Yamato).
4. Subtitles for Vol. 1 movies, Vol. 2 voice streams, Vol. 2 CD-audio extras (black-screen rule enforced).
5. Graphics: menus, title logos (keep "Aim for the Top! GunBuster" English logo idea from PS2), cast/staff.
6. Test from jump states / debug room, user reviews, release patches.

## Decisions for the user (recommendations first)
1. **Where subtitles go in Vol. 1 movies.** The movie screen has its own text box under the picture that stays
   empty while movies play. Recommended: print the subtitles there with the game's own text routine - no
   sprites over the picture, no risk of covering art, and much simpler than Yamato's sprite engine.
   Alternative: sprite subtitles over the picture like Yamato.
2. **Bonus CD-audio extras (radio dramas, answering machine).** Recommended: subtitle them (they are long and
   funny, and the PS2 project subtitled all unscripted speech). Alternative: leave untranslated.
3. **Tongue twister (生麦生米生卵)**: English tongue twister ("red leather, yellow leather") instead of a literal
   rendering. Recommended.
4. Honorifics: "Onee-sama" kept as in the PS2 translation (assumed; already the house rule).
