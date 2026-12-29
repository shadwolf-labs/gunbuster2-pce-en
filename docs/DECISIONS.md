# Decisions made while working unattended
Each entry: what was chosen, why, how to reverse.

- 2026-12-17 **Honorific "Onee-sama" kept**, names in Western order (Noriko Takaya), "Coach", "Space Monsters",
  "Exelion", "Luxion", "Top Squadron", "Machine Weapon" - all as in the PS2 translation / GLOSSARY.
  Reverse: search-and-replace in script/*_draft.py, rebuild the sheet.
- 2026-12-17 **Whisper hallucinations dropped** ("ご視聴ありがとうございました" at clip ends, "BGM"): set to None in the
  drafts. Reverse: give the row a line again in the draft.
- 2026-12-17 **Tongue twister (生麦生米生卵)** rendered as an English tongue twister ("red leather, yellow leather"),
  since the joke is Noriko fumbling it. Reverse: V1 row 103 in script/v1_voice_draft.py.
- 2026-12-17 **Long single Whisper segments** (several sentences) kept as one row marked "split by voice"; they
  will be split into on-screen cues when timing is done.
- 2026-12-18 **English font = Lucida Console, 6x12 pixels, two letters per kanji cell** (tools/font6x12.py, preview
  work/font_preview.png). Picked over Tahoma/Verdana/Arial/Consolas/MS Sans: clearest O vs C and readable "m".
  Reverse: change the font name in tools/font6x12.py and rebuild.
- 2026-12-18 **Second-listen fixes applied** (tools/relisten.py, work/relisten.json): ~60 lines rewritten in the
  voice drafts, marked "relisten". Results that were Whisper looping on the name prompt were ignored.
  Reverse: delete the "Second listen" block at the end of script/v1_voice_draft.py / v2_voice_draft.py.
- 2026-12-18 **Vol. 1 command verb 聞く = "Hear"** (not "Listen"): the command box holds only 4 letters per line.
  Reverse: script/screen_draft.py line with '聞く'.
- 2026-12-18 **Other 4-letter command verbs**: 考え "Muse" (was Think), 叫ぶ "Yell" (Scream), 帰る "Home" (Go home).
  The user may prefer other 4-letter words. Reverse/change: script/screen_draft.py.

## 2026-12-18 - Vol. 1 C19 developer placeholders left in Japanese
C19 holds 52 placeholder messages of the form "ＣＵＴ０８０のアニメだょ～～～ン" (= "CUT 080 animation goes here")
followed by a short line, apparently an unfinished copy of the movie scenes. Its real story lines (shared with C13)
are translated; the placeholders are not, because the finished game shows the movies instead.
Reverse: add the 52 texts to S['C19'] in script/screen_draft.py and rebuild (the inserter picks them up).

## 2026-12-18 - Vol. 2 subtitles: split around black screens automatically
Where a subtitle would still be on screen when the monitor picture goes black, the build tool splits it at the
nearest word break (preferring punctuation): the first part ends 6 frames before the fade, the second starts 6
frames after it. Cues that cannot be placed outside a fade stop the build (rule from the Yamato project).
Reverse: tools/build_v2.py MARGIN / apply_dark().

## 2026-12-18 - Vol. 2 voice 726 ("Got it!" / "Waaah!") not subtitled
Its picture (722) fills all of Super RAM, so there is no safe place for the engine's copy of the text box area.
The five other clips without a free sector keep their subtitles (text in the picture header's free tail, box copy
at Super RAM $7F:$1E00). Reverse: would need another free 448-byte RAM area.

## 2026-12-18 - English font without [ \ ] ^ _ `
These six letters were dropped from the subtitle/text font to make room for the subtitle engine; no English line
uses them (checked over all drafts). They would show as a-f. Reverse: tools/subs2.py FCHARS (needs 54 free bytes).

## 2026-12-18 - Vol. 2: very short blacks (flashes, <= 6 frames) may be spanned by a subtitle
Some animations flash the monitor black for ~4 frames about once a second (e.g. voices 508, 759). A subtitle may
stay on screen through such a flash, but it may not appear, change or disappear within 6 frames of one, so the
engine never acts during a black. Real fades/blacks (longer than 6 frames) always split the subtitle.
Reverse (strict rule everywhere): tools/build_v2.py FLASH = 0.

## 2026-12-18 - Vol. 2 voice 742: 4 lines spoken in a pitch-dark scene left without subtitles
"Oh, I turned off the switch!", "Where's the switch?", "Uuuu, it's pitch-dark and scary!", "Waah!" are spoken while the
monitor is black on purpose (first 11 s of the scene). The black-screen rule forbids subtitles there, so the build
leaves them out (it lists every such line as LEFT OUT). FOR THE USER: these could be shown if a check proves the
game loads nothing from the disc during that darkness. Reverse: python -X utf8 tools/build_v2.py --strict stops
the build instead; allowing them needs an exception in apply_dark().

## 2026-12-18 - Vol. 2: 10-frame safety gap around blacks (was 6)
The engine's clock can lag the voice by up to ~6 frames for a moment (measured during a disc read), so every
subtitle now starts/ends at least 10 frames away from a black or fade. Reverse: tools/build_v2.py MARGIN.

## 2026-12-18 (user) - Vol. 2 voice 742 pitch-dark scene IS subtitled; flashes: subtitles stay on while spoken
User's decision: "If there's a pitch dark scene with audio it needs to be subtitled and checked"; for flashes "keep
the subtitle persistent during the spoken period, and check to see if it introduces an issue". The original rule
was about scene transitions.
- tools/build_v2.py DARK_SCENES = {742: [(0, 667)]}: subtitles may be shown inside that dark; only its edge (the
  picture coming back at frame 667) keeps the split/10-frame rule. "Waah!" (said across the light coming on) is
  shown just after it. Replaces the LEFT OUT entry above.
- Flashes (<= 6 black frames): subtitles follow the speech and stay on through them; only a subtitle's start/end
  is moved off the few black frames themselves (no 10-frame gap any more). Replaces the FLASH entry above.
- Check: tools/cdlog2.py logs every System Card disc/sound call during each voice (work/v2_cdlog.jsonl): scene 52
  (voice 742) makes none during its 40 s. Scene-by-scene test of work/test/vol2_subE (captures/units/vol2_subE/).
Reverse: DARK_SCENES = {} and in apply_dark() give flashes the MARGIN again (as in vol2_subD).

## 2026-12-18 - Vol. 2 opening cast cards: English names, "Vice Capt." abbreviated
- What: the 7 cast cards (character + voice actor) now show English in the subtitle font (tools/cast2.py; drawn by a
  small routine copied to free memory at boot; the cards' letter positions rewritten). Names: Noriko Takaya / Noriko
  Hidaka, Kazumi Amano / Rei Sakuma, Jung Freud / Maria Kawamura, Coach Ohta / Norio Wakamoto, Captain / Tamio
  Ohki, Vice Capt. / Tomomichi Nishimura, Smith Toren / Kazuki Yao.
- Why abbreviated: each card has room for 12 letter blocks of 16 pixels; "Vice Captain" + "Tomomichi Nishimura"
  needs 13. Shortening the title keeps the actor's full name.
- Check: captures/v2x/j_sheet.png (all 7 cards, test disc vol2_subF); at most 16 sprite pieces on a text line
  (hardware limit 16; the Vice Captain card is exactly at it, the original cards reach 15).
- Reverse: CARDS in tools/cast2.py (e.g. 'T. Nishimura' with 'Vice Captain'); to keep the Japanese cards, remove
  the cast2 lines from build_v2.main.

## 2026-12-18 - Vol. 2 main menu, menu page 2 and title credit (tools/menu2.py)
- What: the two menu pages (pictures) now read New Game / Continue / Characters / Mecha / Sound Collection / Quit /
  Next Page and All Stories / Outtake Lines / Radio Drama / Battle of Janken / Previous Page, in the 6x12 English font,
  white like the original. The title (CONTENTS) screen gets "Translation by shadwolf-labs" in CONTENTS' red under it.
  目次 (big blue "contents" kanji) kept: it is a logo with "CONTENTS" already printed under it.
- Names chosen by me: "Outtake Lines" (ボツセリフ集, lines cut from the game), "Battle of Janken" (the mode's own
  logo says "Noriko's Battle of Janken"), "Mecha" (メカ紹介), "Sound Collection" (効果音集, sound-effect collection).
- How: the changed pictures are re-packed and put in the free space at the end of the picture archive (sector 736+),
  the table points at them; the original pictures stay on the disc unused. To reverse: remove the two `menu2` lines
  in tools/build_v2.py and rebuild.

## 2026-12-18 - Vol. 1 cast cards, Vol. 1 menus, Vol. 2 end screen
- Vol. 1 opening cast cards: Noriko Takaya / Noriko Hidaka, Kazumi Amano / Rei Sakuma, Coach Ohta / Norio Wakamoto,
  Jung Freud / Maria Kawamura, Kimiko Higuchi / Junko Hagimori, Reiko Kashihara / Masako Katsuki, Captain Tashiro /
  Tamio Ohki (names from the PS2 glossary; actors romanized by me). Reverse: remove the cast1 lines in build_v1.py.
- Vol. 1 menus: New Game / Continue / Characters / Sound Collection / Quit (+ Outtake Lines / All Stories /
  Side Story (番外編) on the longer menu). Reverse: remove the menu2 line in build_v1.py.
- Vol. 2 end screen お疲れさまでした -> "Thanks for playing!" (literally "good work / you must be tired").
- Vol. 1 credit "Translation by shadwolf-labs": the title picture (Noriko's face + logo) fills the whole screen, so
  the line is under the Riverhill Soft logo, the black screen shown just before the title (tools/menu2.py
  v1_logo_credit). Other choices: a small 3-line credit in the dark bottom-left corner of the title, or the menu.
  Reverse: drop the `v1_logo_credit` line in menu2.build_v1.
- Vol. 2 おしまい (shown after Quit) -> "The End", white with blue outline like the original, drawn into the tiles at
  the left of the old word (the game builds that screen's layout itself; only those tiles form a clean block), so it
  sits left of centre. Reverse: drop the v2_oshimai line in menu2.build.

## 2026-12-18 (user: "try to subtitle these") - Vol. 1: the 14 lines said during a movie's first disc read
- Each is shown from the start of its movie: drawn at the end of the movie set-up (player $62EB, before the sound
  starts, no disc read running), kept on through the first chunk read (nothing is drawn or cleared during it),
  hidden after the read or - when the movie is too short for that - when the movie ends (AD_STOP hook). The text can
  appear up to ~1 s before the line is heard. Tested: all 14 movies play to the end, box restored (captures/movies/
  vol1_subF/early_sheet.png). Reverse: in build_v1.movie_cues drop the `early(...)` line (and the $62EB hook in
  subs1.HOOKS).

## 2026-12-18 (night) - Vol. 2 extras voice clips (Characters/profiles, Mecha, Sound, Outtake Lines, menu greeting)
- Subtitled with a separate small engine (tools/clips2.py) next to the story one; text from script/v2_clip_draft.py.
  A black box with white text per screen, placed where it hides least: Characters / Mecha grid / Sound = bottom
  strip right of the chibi; profile = under the card on the side away from the portrait, sized per character (Noriko/Kazumi/Ohta left,
  Jung/Tashiro/Smith right; the portrait is sprites and covers anything under it - clips2.SCREENS prof*);
  Mecha details = top strip; Outtake Lines = inside the black window; menu greeting = bottom middle, 3 short lines.
- When a line may appear: never while the screen loads or fades in. Lines that play as a screen comes up wait until
  the game's own frame loop has run 40 frames in a row (no disc read); profile answers (height, weight, ...) play
  on a screen that is already up and appear at once. A button press removes the box at once (the game may start a
  fade on that press). Nothing is drawn while the game reads the disc (the engine only runs inside the game's own
  frame waits).
- Where it lives: clip data on Vol. 2 data sectors 80-90 (empty on the original disc); in memory Super RAM bank $7F
  $0000-$0FFF only while a clip WITH subtitles plays (no extras screen except Janken and no story scene uses it -
  write-watch + sampling, work/watch7f.json, work/samp/); box tiles VRAM $7820-$7EFF (never used by any extras screen); the map words under the box are saved right
  after the box tiles where they fit (Characters, profiles, Mecha grid, Sound, Outtakes), else at VRAM $3300-$33FF
  (menu, Mecha details). Profiles 3-7 use $3300 themselves (found by sampling), so the profile box must not. Clips without subtitles (all story clips) behave exactly as before.
- Reverse: in tools/build_v2.py delete the block marked "extras voice clips (tools/clips2.py)" and the three
  PROGWAIT/PROGPOLL patches, and in tools/subs2.py FRAME change `CMP #(MAIN_HOOK+2)` / BEQ back to the
  `CMP #(EXTRA_WAIT+2)` / BNE test; rebuild.
- NOT subtitled (yet): Battle of Janken (title call, rules, chant, win/lose lines, Coach's lecture). During a
  playthrough it uses every part of Super RAM and video memory at some point, so there is no fixed safe place for
  the clip data or the box; writing there could damage the game's pictures. Would need a different approach
  (e.g. a box drawn with spare sprites) - asked in progress.md.
- NOT subtitled (yet): the second set of takes (files 270-295: advert, System Card lecture, CONTENTS greeting,
  backup-full warning, Characters/Sound intros) - not found where they play; and 188 (advert), 195/196, 197
  (System Card lecture - probably only with an old System Card), 204 (backup RAM full), 265-268 (sponsor / track-2
  warning).
- 2026-12-18 user: Battle of Janken SHOULD be subtitled; a black band at the bottom of the screen is fine; free
  memory must be checked during each voice line first (work/samp/jk/).
- 2026-12-19: "The End" (after Quit) says "See you. Bye-bye." (clip 277) - NOT subtitled for now: it is a self-contained
  script unit (data file 1) that neither subtitle engine sees, the screen already shows "The End", and a third hook
  for 3 seconds of speech is not worth the risk yet. Files 265-268 (sponsor lines, track-2 warning) and the other
  second takes are not in the clip table; where/if they play is still unknown (probably script units like file 1).
  Reverse/redo: give data file 1's type-9 voice a cue path (notes: NOTES.md "Clip table").
- 2026-12-19 Battle of Janken design (tools/janken2.py, font tools/font8.py): a black band over BAT rows 26-27
  (screen lines 208-223 - covers the GU / CYOKI / PA labels under the hands while a line is up; kept above the
  bottom 16 lines that some TVs cut off), two centred lines of up to 30 letters, 8x8 letters (mixed case, 45
  shapes). Code + font + text are one 2 KB package on Vol. 2 data sector 79 (empty on the original), read into CD
  RAM bank $85 $0100 at the title call. Letters are skipped if any of their tiles is not empty at that moment.
  Reverse: set clips2.JANKEN = None and rebuild (the 15 Janken frame-wait patches and the package go with it).
  Janken's 15 frame waits call the glue directly (bank $85 $11D6, fixed entry GLUE+6) instead of the resident
  hook: while it loads pictures Janken maps Super RAM over the resident code at $4000, which made the first
  version hang on a black screen (found and fixed in the emulator 2026-12-19). Bank $85 was at $C000 in every
  sample taken inside Janken. The glue now starts with fixed jumps (GLUE = clip start, +3 = frame, +6 = Janken
  wait) so it can grow without moving the addresses other code jumps to.
  UPDATE (same night): Janken text is in CAPITALS. The first version used mixed case in "empty" tiles, but those
  were blank corners of sprite frames and the sprite table - letters went missing and specks appeared. Only 5 truly
  free background tiles exist, so the band now borrows the 24 tiles that appear only under the band itself (the
  GU / CYOKI / PA labels), saving and restoring their pictures; 5 + 24 = 29 shapes = capitals only. Reverse: as above
  (clips2.JANKEN = None); mixed case would need another source of free tiles.
  Janken also has six count-down waits (LDA <$85 / BNE, at $80B1 $819D $8335 $8349 $8382 $83A2) that never call
  the frame wait; the rules line (176) plays inside one. Each is replaced on disc by JSR GLUE+18 / NOP: a glue
  loop that waits a frame at a time (same timing, same A/X/flags on exit) so the subtitles can run there too.

## 2026-12-19 - Characters-program lists rewritten as packed blocks (bug fix)
- Found: the Outtake Lines list showed stray kanji ("宴刀", "塔") instead of titles. The four lists in the
  Characters program (sound-effect names x2, Outtake titles, Radio Drama titles) are found by counting
  00-terminated strings; the inserter had overwritten each title in place (leaving leftover bytes = extra
  "titles") and moved long ones into other titles' space. tools/insert_text.py LISTS now rewrites each list as one
  packed block in its own space (refuses to build if it does not fit).
- To fit, shorter English: "X's voicemail" (was "answering machine"); Radio Drama: Lost Admiral, A Great New Weapon,
  Cooking Queen, Noriko, Heartless Flirt, Endless War, Engines Fall Silent, I Am Koichiro. Reverse: edit
  script/screen_draft.py (each list must stay within its Japanese byte count: Outtake 428, Radio Drama 193).

## 2026-12-19 - Characters-program lists: own font routine (bug fix)
- The list printer in the Characters program ($90A7) calls the System Card font routine ($E060) itself, at
  $9090 (12x12 list letters) and $9120 (16x16). On that screen bank $85 (our code) is not mapped, so those two
  calls now go through the resident stub F, which tells them apart by return address and draws English letter
  pairs from the subtitle font (glue H12 / H16). Reverse: build with NOCF=1 (lists go back to blank in English).

## 2026-12-19 - Outtake Lines + Radio Drama subtitles (CD-audio tracks)
- What: subtitles for the CD-audio extras in the Characters program (file 4): Outtake Lines (tracks 6-26 and 39,
  the list's last entry) and Radio Drama (intro track 5 on entering the screen, dramas 27-37 from its list).
  Track 38 (one sponsor line) is not played by either screen as far as seen; not placed.
- How it plays: the program starts a track through its CD-play routine ($9417 -> resident $4078 -> CD_PLAY) from
  three places - the Outtake list ($83C3), the Radio Drama list ($8438) and a script command ($9414, the intro) -
  then waits with its 'wait N frames' loop ($8874) and (Outtakes only) polls CD_SUBQ ($8471). Each of those five
  spots is a JSR to the resident stub F on disc; the two list hooks pass the track in Y (A and X are lost in the
  stub), the script hook fetches its argument itself.
- Order matters: the hook loads the track's cues FIRST (that may read the disc) and only then starts the music.
  The first version loaded them after CD_PLAY: the disc read silently stopped the music (found by checking the
  emulator's CD-audio status: audible = False). Now verified audible = True with subtitles running.
- Clock: every waited frame (and every Outtake poll) the master asks CD_SUBQ for the position in the track and sets
  the subtitle clock from it, so the text follows the real audio (seek time, pauses). When the CD reports it is not
  playing, the box is cleared; any button press also clears it (as for voice clips).
- Box: on both screens the background layer holds only a scrolling list (everything else is sprites), so the box
  must sit where that layer shows: Outtakes = inside the list window, over list rows 2-3 (screen y 72-103,
  x 60-219); Radio = the radio's display strip, one line (screen y 79/81-94/96, x 22-236). The master places it
  from the program's own scroll copies ($8AA0 vertical, $8AA4 horizontal; map line = screen line + scroll - 7,
  measured by matching VRAM to screenshots), wrapping round the 32-column map where needed (radio dramas).
- These screens never set palette 14 (it holds leftovers - the text came out yellow in some runs), so for them
  (and the Sound Collection / Outtake intro clips) the master sets palette 14 colour 15 to white when it shows a box.
- Room: master code is 2 sectors (80-81, magic GBC2); clip groups on sectors 82-92, 179-191, 200-216 (a second
  area 821-831 / 837-863 is coded - group index $C0+ - but not needed yet); cast-card code moved from the boot
  sectors to sector 93 (the boot code reads it with CD_READ); glue dispatch by table, glue is exactly full.
- Short lines in a CD track: a line under 0.4 s pushes the next line back if that one has time to spare, or else
  joins it on one line ("Right? Right."). ADPCM clip timing is unchanged.
- Verified in the emulator from power-on (captures/v2x/): Outtakes (tracks 24 and 39, list scrolled to the bottom,
  II), Radio intro + dramas 27, 29, 30 (II to stop, next drama), and re-checked Janken, Characters intro, a profile,
  Sound Collection on the same build. Reverse: CD_SCREEN = {} in tools/clips2.py and drop the f4() patches in
  tools/build_v2.py.

## 2026-12-19 - Vol. 2 extras screens: picture text in English (tools/xpics.py)
- Outtake Lines screen (menu archive record 62 + its second tile record 63): title 没セリフ集 -> "Outtake Lines"
  (bold, drawn in the stone-relief style of the original: light fill, dark edge, the ledge line under it redrawn);
  button help Ⅰボタンで実行します / Ⅱボタンで終了します ("press I to run / press II to finish") -> "I: Play" /
  "II: Quit". Tiles were re-allocated inside the picture (cells that became plain stone point at the shared plain
  tile; their slots hold the new letters), so no VRAM outside the picture is used. Size kept exactly.
- Radio Drama (record 66 - the game turns this picture into the radio's sprites): 始める / やめる under the two
  buttons -> "Play" / "Stop" (same words as the Sound Collection screen's PLAY / STOP).
- Characters profile cards (records 18, 23, 28, 33, 38, 43 - sprite pictures): katakana names -> Noriko Takaya,
  Kazumi Amano, Jung Freud, Koichiro Ohta, Tatsumi Tashiro, Smith Toren (English order, glossary spelling);
  身長 / 体重 / 血液型 / ひとこと -> Height / Weight / Blood type / Comment ("A word" looked like "4 word" in the
  small font). Font: Tahoma 11.
- Checked in the emulator from power-on: Outtake screen (intro, list, play, exit), Radio (intro, titles, drama 28
  with subtitles, stop, exit), cards of Noriko, Coach Ohta, Smith. Reverse: drop the `xpics.build` line in
  tools/build_v2.py.

## 2026-12-19: Vol. 1 extras voice subtitles (tools/clips1.py) - made unattended
- Subtitled: Contents menu greeting (Kazumi, file 74), Characters intro (Coach, 76), the three profile pages
  (Coach 79/81/83, then Noriko 85 / Kazumi 87 / Jung 90), Sound Gallery intro (Coach, 114). Script:
  script/v1_clip_draft.py (cue breaks set by hand with '|' and '/', checked by the build to fit the box).
- How: the resident clip player's two BIOS jumps ($5371 / $5391) go through a 40-byte stub at resident $7FC0 that
  only diverts when the extras program (with signature 'G1') is in bank $82; story scenes get exactly the old call
  (checked: New Game opening plays with voice and story subtitles). Code + cues + font = sectors 88-91, read into
  Super RAM bank $7A the first time a subtitled line plays. Same subtitle engine as Vol. 2 (clips2.master).
- Boxes: menu = inside the blue window under Quit (16 x 4 tiles); Characters list = under the names, left of the
  Coach; profiles = right panel under the data, above the Coach (20 letters x 2 lines - lines are short there);
  Sound Gallery = inside the list window (empty while the Coach talks).
- The first words of the menu greeting ("Aim for the Top! Contents!") are said on the 目次 title card, which shows
  those very words, and the card fades to the menu 2 s later: no box position suits both screens, and a cue there
  would sit next to the fade. So that line has no subtitle; it is covered by translating the title card picture
  (still to do). The other menu lines start only after the menu is fully up (the build refuses cues in the fade
  window, clips1.DARK). Reverse: give file 74 row 0 an English text again (it will be refused unless DARK changes).
- "I'm Ohta." (first 0.7 s of the Characters intro) is not shown: the screen is still settling then (same rule as
  Vol. 2: a cue shows only after 40 calm frames).
- Side effect: the first subtitled line of a session (normally the menu greeting) starts ~1.7 s later, because the
  package is read from the disc just before it (the title card stays up that much longer). Later lines: no delay.
  A boot-time preload would avoid it but needs the boot loader moved; not done.
- Not subtitled yet: 093 Outtakes intro and 095/101/107 Side Story gags (8-item menu, needs unlock), 071 backup-RAM
  warning, 179 advert. 064 (System Card lecture) only plays with the wrong System Card, before the game's own code
  is fully set up - left without subtitles.
- Reverse all: run tools/build_v1.py with NOCLIPS=1 (or drop the clips1.apply line).

## 2026-12-19: Vol. 1 extras pictures in English (tools/xpics1.py) - made unattended
- Characters list: title 登場人物紹介 -> "Characters" (Arial Bold, white; the old pink/dark shadow did not fit the
  record's tile data, so none); names under the portraits as two lines (given name over family name: "Noriko /
  Takaya" etc. - one line of 13 letters ran into the next name); button help -> icons "I" / "II" + "Select" /
  "Quit" (the 実行 / 終了 icon kanji erased).
- Profile panels (Noriko / Kazumi / Jung): name in the game's 6x12 English font; "Born Sep 12, 2006",
  "Height 162 cm", "Blood type O" in the small 8x8 font (one tile row per line: in the 6x12 font Noriko's panel
  needs more tile data than its record holds). Labels kept orange, values white.
- 目次 title card -> "Contents" (Times Bold, black). The logo トップをねらえ！ stays (it is the game's title mark);
  an extra "Aim for the Top!" did not fit the record.
- How: the records are re-packed to their exact old total length (map + tiles share the space; unused all-zero
  tile slots used on the profile panels - they are loaded to VRAM as zeros and left alone, checked on the samples).
  tools/pic2.py encode can now also pad with zero bytes inside non-empty groups (only used when the old padding is
  not enough - Vol. 2 output unchanged).
- Checked in the emulator from power-on (captures/v1x/game_sheet.png, g_card*.png, g_jung.png).
- Reverse: drop the `xpics1.build` line in tools/build_v1.py.
- (same day, cont.) Also English now: Sound Gallery title + button help ("I Play" / "II Quit") on both of its
  screens (the Coach's intro background and the list screen made of sprites); Outtake Lines (没セリフ集) the same;
  the 番外編 card -> "Side Story"; Side Story caption 風呂場にて -> "At the Bath" (full-width System Card font,
  fixed 6-per-line field, so two lines "At the / Bath"); おしまい -> "The End"; the "うそ？" bubble -> "No way?";
  またね♥ -> "See you!♥" (word colours kept). The menu still says "Sound Collection" (its Japanese differs from
  the screen title too: 効果音集 vs サウンドギャラリー). The Outtake list items "Ng01".. are left as they are
  (NG = no good, understood in English). All checked in the game except "No way?" / "See you!" (not reached yet).
  Reverse: drop the `xpics1.build` line in tools/build_v1.py.

## 2026-12-19: Vol. 1 unlocked extras subtitled: Side Story drama + Outtake Lines (tools/clips1.py) - made unattended
- Subtitled: the Side Story bath drama (voice 118, 2 min, under the heads on the black screen; no cue during the
  curtain close / black, DARK in clips1), the Outtake Lines intro (93) and all list clips (Ng01-Ng21 = voices
  167-179, 95, 101, 107, 133-137; 168 has no speech to subtitle). Text: script/v1_clip_draft.py (CHECK = unsure hearing).
- Outtake list clips: the box sits INSIDE the list window and covers part of the list while a line shows (the window
  is the only part of that screen that is not sprites); it follows the list's scroll and starts right of the
  cursor girl, 28 letters per line. Reverse: drop the clip numbers from FILES in tools/clips1.py.
- Technical (all in tools/clips1.py, NOTES.md): the glue moved out of the extras program's bank $82 (its $8B4F /
  $8A03 spots were the program's kanji glyph buffer - the Outtake list wiped the glue and the game hung) into bank
  $83 $BF6D (143 of 147 free bytes); the subtitle package is now mapped at $C000 (MPR6), not $A000. The master
  (tools/clips2.py) got an option FOLLOW (Vol. 1 only; Vol. 2's master assembles byte-identical, checked). Cue group 2
  (Side Story + Outtakes) is on sectors 92-93. Patches are now also written to the disc's second copy of the data
  track (Vol. 1 track 5, Vol. 2 track 42; both are sector-for-sector copies of track 2, checked) - the game reads
  some files from there.
- New: tools/bvoice1.py (extract the extras' voice files), tools/asr.py --novad (speech recognition without the
  voice filter - the filter had dropped most of the bath drama).

## 2026-12-19: Vol. 1 extras lines re-heard with six speech models (user request)
- All 114 subtitled extras lines cut out (tools/rehear1.py cut) and heard by large-v3 (original), large-v2,
  large-v3-turbo, medium, kotoba-whisper v2.0 (GPU, one at a time) and anime-whisper (CPU, tools/rehear1_hf.py;
  installed in work/hf_env + work/hf - delete both to remove). Side by side: work/asr_m/table.txt (tools/rehear1_table.py).
- Changed where several models agreed against the old hearing: menu greeting now "Hi, it's Takaya! / And this is
  Amano." (Noriko speaks first; during the card fade, so one cue after it); outtake 95 gains "Yikes! Amano!",
  "How awful...", "It's not fair! / S-stop that!", "Amano! Don't scratch my face!"; 101 "Coach... Coach! / J-Jung?! /
  I just can't forget about you, Coach!", "Don't kiss me like a dog!"; 107 "Actually, I too...", "Spare me..."
  (still CHECK); 133 "I can't go on!" (was "That's right."). Reverse: script/v1_clip_draft.py comments name the
  old text.

## 2026-12-20: "Backup RAM full" and "wrong System Card" screens in English (tools/bkwarn.py) - made unattended
- Both volumes show a Japanese message screen at power-on when the backup memory is full (voice 071 / Vol. 2 voice
  204 reads the same words aloud). Screen text now English: "Backup RAM is full. / Game data can't be / saved." with
  the choices "Start anyway" / "Back to title screen". As the words are on screen, the voice gets no subtitle
  (rule: subtitle speech without on-screen text). Checked in the game (full backup memory made in the emulator):
  captures/v1bk/sheet_v1en.png, sheet_v2en.png; both choices still work.
- The "wrong System Card version" message (only with a card older than 3.00) is translated the same way:
  "This System Card is the / wrong version. Please use / version 3.00 or later." (Vol. 1 sectors 8416 and 1248 -
  the latter in script file C34, probably unused; Vol. 2 sector 3328). NOT seen in a game: no older System Card
  here. C35 (Vol. 1 sector 1280) holds an older backup-full layout in another format - left in Japanese (probably
  unused: the game showed sector 8448's screen).
- Reverse: drop the bkwarn lines in tools/build_v1.py / build_v2.py.
- (same day) Vol. 1 Quit screen 電源を切って終了して下さい。 -> "Please turn off the power." (centred, same tool,
  sector 8544; Vol. 2 has no such screen). Checked in the game: captures/v1q/quit_en.png.
- Searched for where the "No way?" bubble / "See you!" card play: not in Side Story, Quit, the first ~3 minutes of
  All Stories, or the Vol. 2 title idle (a silent picture demo). Still not seen.

## 2026-12-20 (user: "translate the logo items too") - Vol. 2 title captions (tools/v2title.py)
- 空想科学電子動画 -> "Sci-Fi Digital Anime" (literally "fantasy-science electronic moving picture"; only 128 px =
  21 letters of room), 【カラー作品】 -> "[In Color]" (a colour production). Both are sprites in record 4 of the title
  archive (sector 608), redrawn in white with the game's 6x12 font, re-packed in place. The big logo itself
  (トップをねらえ! GunBuster) stays, as on Vol. 1. Checked in the game: captures/v2title/title_en.png.
  Reverse: drop the v2title lines in tools/build_v2.py.

## 2026-12-20 - long lines split by real timing; anime-whisper fixes
- 15 long voice rows (Vol. 1 rows 11 41 70 229 248 265 267 317; Vol. 2 rows 33 275 310 340 371 478 499) now carry
  timed sub-lines (4th field in the draft) from one word-timed model pass (tools/resegment.py, large-v2; Vol. 1
  row 70 with medium, which heard all of it). Speech the drafts had missed is now subtitled: e.g. the Coach's "You
  there, first-year! Get out of that robot!", the Vol. 1 row 70 exchange ("I thought you'd drop out right away..."),
  the bridge calls before "Don't warp out!", "Multiple objects approaching...", the abandon-ship orders.
  Screams/gibberish segments left out. "あら、ノリコは?" moved from row 267 to 268 (where large-v3-turbo hears it).
  Reverse: delete the 4th field of a row -> the old spread-over-the-row timing comes back.
- Anime-whisper second opinion: CD-audio T31#13 "Wow, thank you! - Hmph, can you even cook?", T31#27
  "Jung, let's go home. - Yeah. She won't even notice. Ahaha... - Another way to make it is...", T33#36 "Ahaha...
  A cafe, right, a cafe. A place to drink tea, huh?", T35#26 "Transmitter, okay." (4 models: 発信器);
  Vol. 2 voice row 142 adds "Heavily damaged... No," (大破). Kept: "Type O" (blood-type joke; オー型 sounds like
  大型), the ship name タージオン heard by 4 models is NOT used (not in the glossary) -> "One of our ships".
- Test tool fix: Geargrafx refuses save states when data sectors 1-64 of the disc changed (its CRC check), which
  made the full Vol. 2 test hang on 2026-12-20. tools/restamp.py re-stamps saves; tools/testunit2.py takes a
  states= folder and stops with an error when a save is refused.
- (2026-12-20) Vol. 2 CD track 38 (sponsor line "Brought to you by amusement planning company Riverhill Soft
  Inc.", 6 s): the Radio Drama list plays track = item + 26 with 11 items (27-37 only, program sector 224 $8438,
  count at $868B); the Outtake list's track table ($83EC) is 6-26 + 39; no code passes 38 directly. Looks unused
  (or reachable some way not found) -> left without a hook; the English line stays in script/v2_cdda_draft.py.
- (2026-12-20) Vol. 1 Side Story re-checked from a fresh power-on on vol1_unl: "Side Story" card, "At the Bath",
  subtitles under the heads, "The End" all fine (captures/v1side/sheet5.png). NOTE: saves made before a code
  change keep the old program in memory (the Side Story caption showed Japanese from such a save) - check
  program/extras changes from power-on, not from old saves. The "No way?" bubble is NOT in the Side Story.

## 2026-12-20 (user spotted it) - Vol. 1 story-panel label ストレス -> "STRESS" (tools/stress1.py)
- The small hazard-stripe label right of the monitor on the Vol. 1 story screen (above the red gauge) said ストレス
  ("stress"). It is 4 x 2 tiles stored unpacked in four panel tile sets (sectors 8483, 1315, 1221, 1223); all four
  redrawn: letters erased, stripes refilled, "STRESS" in a 4 x 7 pixel font in the same colours. Checked in the game
  from New Game on vol1_subI: captures/v1panel/ng_sheet.png, stress_ingame.png. Vol. 2's panel has no label.
  Reverse: drop the stress1 lines in tools/build_v1.py.
- Same day: the 4 reworded Vol. 2 radio-drama lines checked in the game (captures/v2rad/t31/t33/t35_sheet.png).
- (same day, user asked "anything else on that panel?") Checked all four panel tile sets tile by tile
  (captures/v1panel/set_*.png): the loaded set (A3, sector 8483) also holds two lines shown only when a disc read
  fails: CDリードエラーリトライします / チェックサムエラーリトライします -> "CD READ ERROR, RETRYING" / "CHECKSUM ERROR,
  RETRYING" (same tool, same small font; preview captures/v1panel/err_preview.png; NOT seen in a game - it needs a
  failed read). The 1221/1223 sets also hold 見る / 聞 / 話す command plates and エクセリオ, but they lie past the
  end of file C33 (5 sectors, 1216-1220) = never loaded, like the Urusei Yatsura leftovers; left as they are
  (their ストレス is patched anyway). Vol. 2 has neither the label nor these lines. Built: vol1_subJ.

## 2026-12-20 - Staff credits in English on both discs (tools/credits1.py, credits2.py) - made unattended
- Found while checking the "No way?" / "See you!" pictures (both seen in English at the very end of Vol. 1 All
  Stories, after the credits): the scrolling staff credits were still Japanese on both discs (drafted on 12-17 in
  script/screen_draft.py but never put on the disc).
- Vol. 1 (data sectors 112-119): fixed 10-cell lines; English up to 20 letters a line (shortened where needed:
  "Lyrics: K. Matsumiya", "Arr.: Kohei Tanaka", "Victor Musical Ind."). Vol. 2 F003 + F006 (two versions of the
  roll): "Role ...... Name" lines of up to 36 letters, names right-aligned; long roles put the name on the blank line
  below. F006's picture glyphs read "Thanks to" (Shigehiko Miyazaki, Katsuya Tomigami), "Special Thanks to"
  (Hideaki Anno) and "BANG HEADS" (sound, with Tee's Music Ltd.).
- How: the credit printers call the System Card font for every 2-byte cell; those calls now go to a small drawer
  (in free space of each credit program) that draws two English letters per 16-pixel cell, one per 8-pixel half,
  from the subtitle font. 'G' is stored as '\' and cell-start spaces as $7F (the printers treat $47 / $21 / $20 as
  control bytes there).
- Song title kept romanized: "Genki de Ne". Staff name readings not in the PS2 glossary are best guesses
  (Shigehiko Miyazaki, Ichiro Tetsuo, Kiyokazu Hara, Kazutoyo Morita, Katsuya Tomigami) - see docs/progress.md.
- Reverse: drop the credits1 lines in tools/build_v1.py / credits2 lines in tools/build_v2.py.

## 2026-12-20 - Staff name romanizations
The user can't confirm the staff names; my readings in tools/credits1.py / credits2.py are final unless someone
supplies corrections. To change one: edit the EN / lines entries there and rebuild.

## 2026-12-20 - Vol. 2 game-over endings (F007 / F008)
Found while trying to reach the credits: the two game-over texts ("Earth was saved... but the Exelion fleet was
lost..." / "...at the great cost of Noriko and Gunbuster... Try again!") were half Japanese in the game: their
printer (same as the credits) draws no ASCII, and 4 longer lines had been moved where the game never reads.
Now done by tools/credits2.py (ENDINGS): English packed in order inside the original block (the game keeps
reading past it, so it must not grow - line breaks were moved to fit, 28 letters max), letter drawer in a 5th
sector at $A000 (directory count 4 -> 5; that sector held leftover bytes no file uses). insert_text skips these
lines (credits2.SKIP). Checked: both in the game (captures/v2go, F008 via a throwaway disc with F008 in F007's place).
Undo: remove ENDINGS from credits2.build and SKIP from insert_text.

## 2026-12-20 - Vol. 2 ending voice 733: 3 missed calls subtitled
The user heard voices over the closing scenes with no subtitles. Voice 733 is 59.6 s; the first listen only found
lines up to 23 s. Re-heard (large-v3 without speech filter + anime-whisper, agree): "Noriko!" 42.7 s, "Onee-sama!"
48.3 s, "Noriko!" 57.8 s. Added as rows 531-533 (appended to work/v2_voice_rows.json - old copy
v2_voice_rows.before733.json; script/v2_voice_draft.py). Checked in the game: unit 51 on vol2_subM, all 9 cues
shown, scene ends normally. Undo: restore the old rows file and drop draft entries 531-533.
Follow-up running: every Vol. 2 voice with a long unsubtitled stretch (43 files) re-heard the same way; then Vol. 1.
Result of the follow-up: 36 more missed lines in 17 Vol. 2 voices (rows 534-569; e.g. 451 battle calls "Enemy! Upper
left!...", 556 "I don't want to go out into space!", 669/955 "Armor plate 4 destroyed!...", 694 "Buster... Beam!",
849 "Enemies?! From where?!"). Screams, gasps and bits neither model could make out were left out. Two lines in 428
("All guns, ready to fire!") and 713 ("Protect us!") are marked CHECK in the draft (unsure hearing/wording).
Undo: restore work/v2_voice_rows.before733.json and drop draft entries 531-569.

## 2026-12-20 (night) - Vol. 1 missed lines also in the six "other sound path" movies; extras re-listen
- Vol. 1 movies 14, 75, 81, 115, 129, 146 do use the normal subtitle hook; only my recorder (tools/movrec1.py) had
  not loaded the current hooks into its save state. Fixed; all 124 subtitled movies now have fade/load maps and
  the black-screen check covers every one. vol1_subL = current Vol. 1 build.
- Vol. 2 Radio Drama track 30: 9 lines over the music (44-77 s, "G-Gunbuster?!", "This week's Big Surprise
  Gunbuster!"...) were missed by the first listen; added (both models agree; "The main reactor is acting up" is
  marked '?' = unsure). Old segment list: work/v2_cdda/track30.flac.asr.before.json.
- Vol. 2 extras: clips 287 / 289 / 292 are second recordings of the menu, Characters and Sound Collection
  greetings (same words); they now get the same English (rows 158-168 of work/v2_clip_rows.json; old file
  v2_clip_rows.before_alt.json). Undo: restore the old files and drop the new draft entries.
- Left without subtitles (decided, can't come up in normal play on a Super CD-ROM2 / Duo): the "wrong System Card"
  lecture voice (197/278 - plays only with an old System Card; its screen text is English), the audio-CD-player
  warning on track 1/clip 268 (heard only in a CD player), the sponsor lines 265-267 and the advert 188/270 (no
  screen found that plays them), the backup-full voice 204/285 (the screen's own text is English and says the
  same), "bye-bye" clips 195/196.

## 2026-12-20 (late) - release patches made with Delta Patcher; six-model check of the last unsure lines
- Release .xdelta files are now made by the real Delta Patcher (D:\Claude\Delta Patcher, default settings,
  checksum in the patch), as the user's other projects do: tools/make_release.py --dp <scratch> (GUI driven by
  tools/dp_create.ps1). Checked by applying every patch with Delta Patcher to fresh original files
  (tools/dp_check.py + dp_apply.ps1): exact result, wrong file refused. Undo: run make_release.py without --dp
  (own VCDIFF writer, also accepted by Delta Patcher - checked).
- Unsure lines re-heard by 6 models (large-v3, large-v2, large-v3-turbo, medium, kotoba-whisper, anime-whisper):
  voice 428 is 位置について、よーい! "On your marks... get set!" (a robot match start), not "All guns, ready to
  fire!"; voice 713 守って! confirmed - now "Protect me!" (Noriko praying to Papa and everyone); radio drama 30
  縮退炉 "degeneracy reactor" (glossary), not "main reactor"; Vol. 1 movies 7, 93, 115 confirmed as they were.
  Checked in the game on vol2_subO (captures/units/vol2_subO, captures/v2rad/O30_sheet.png).

## 2026-12-21 - Title screens and Contents cards: English logo "Aim for the Top!"
- What: the トップをねらえ！ logo on both title screens and on the Contents / Side Story cards redrawn as
  "Aim for the / Top!" (Comic Sans Bold, original colours: Vol. 1 card red / blue / green "!", Vol. 2 card red /
  green, title logos in the title's own colours). "GunBuster" kept as drawn. 目次 -> "Contents", 番外編 ->
  "Side Story". Vol. 2 card: the small red CONTENTS under 目次 removed (it would say Contents twice).
- Why: user asked ("title screens too for both"); "Aim for the Top!" is the English title used in the glossary.
- Reverse: remove the v1logo / v2logo lines in tools/build_v1.py / build_v2.py; in tools/xpics1.py drop the
  CARD_OP / SIDE_OP entries from build() (or restore the old do_card); in tools/menu2.py use title_credit instead
  of title_card in build().

## 2026-12-21 - Riverhill Soft screens: "Riverhill Soft Inc." / "Presented by"
- What: 株式会社リバーヒルソフト -> "Riverhill Soft Inc." (red screen, beside the kept logo icon; blue screen),
  提供 -> "Presented by". Arial Bold, white as the original.
- Reverse: remove the rhsoft lines in tools/build_v2.py.

## 2026-12-21 - Original-game hang left alone
- Pressing Run in one split-second black gap between two opening cast cards hangs the ORIGINAL Vol. 2 (black
  screen). Not caused by the translation; not patched (would mean changing the game's own script engine).
- Reverse / fix later: would need a patch in the cast-card script program (file 2, loop at $83D5).

## 2026-12-21 - Subtitles at least 1 second on screen (user: "less than a second on screen that's too quick")
- What: tools/mindur.py, used by every cue builder (story both volumes, extras both volumes, Janken, CD-audio
  extras). A short line: ends later; else the next line comes up to 2/3 s later; else it comes up to 1/2 s before
  its voice; else it joins its neighbour in one box. The black-screen rule still decides first (never moved into a
  fade / load). Vol. 1 short movies: a line said during the movie's first read is shown from the movie start (as the
  14 lines approved before). Profile answers / Outtake Lines (Vol. 1): the box may stay up to 3/4 s after the voice.
  Result: 0 subtitles under 1 s in both volumes (before: 81 Vol. 1 movie lines, 53 Vol. 2 story lines, ~140 extras).
- Reverse: mindur.MIN = 45 (or remove the mindur calls in build_v2.apply_dark, clips2.cues_for, clips1.split_cues,
  janken2.cues_for and the new branch in build_v1.early).

## 2026-12-21 - A button press no longer ends an extras voice's subtitles
- Why: on the Mecha pages the game ignores buttons while the girls talk; a press switched our subtitles off for the
  rest of the talk (user report: "the subtitles stopped appearing after some time").
- What: a press hides the box at once and holds new ones back 1.5 s; the talk's subtitles then continue. Checked:
  press I / II / Select / Run during menu greeting, Characters intro, profile greeting, profile answer, Mecha intro,
  GunBuster talk: subtitles come back on every screen that stays; II on a profile leaves cleanly (black, no box).
- Reverse: clips2 CFRAME 'F1' branch back to 'button pressed -> F2 (off)'.

## 2026-12-21 - Vol. 2 card -> menu greeting (user: a line flashed on the yellow card, the next one vanished)
- "Aim for the Top! Contents!" (said on the card) is no longer subtitled: the card shows those words in English.
- "Hi! I'm Takaya!" was said as the card fades out; it is now shown with "And I'm Amano!" in one box once the
  menu is up (clips 206 / 287, clips2.CARD_GREET), right as the menu appears (block NOGAP: no settle wait). Checked: nothing on the card or in the fade, the box ~2 s on
  the menu (captures/v2x/cardgreet). Reverse: remove CARD_GREET handling in clips2.build.

## 2026-12-21 (user report) - Vol. 2 menu cursor arrow garbled, and over the first letter
- The subtitle box tiles started at tile $782, but tiles $780-$783 hold the menu / page 2 / profile cursor arrow
  (loaded after the greeting): the greeting box overwrote half of it. Box tiles now start at $784 (clips2.TILE0;
  sprite scan of every extras screen: nothing else in $784-$7EF). Arrow memory now identical to the original.
- The English menu labels started one column left of where the kanji were, so the arrow covered their first letter;
  both pages now start at column 9 like the original (menu2.build start=9). Checked: captures/v2x/arrow/U_*.png.
- Reverse: TILE0 back to 0x782 / drop start=9 in tools/menu2.py.

## 2026-12-21 (user report) - Characters greeting "I'm Ohta." gone too fast (both volumes)
- Vol. 2: the Characters list and profile greetings now show at once (block FAST - the screen is fully up ~1 s
  before the voice starts, traced captures/v2x/charsgreet, profgreet). Was up 16 frames, now 64.
- Vol. 1: the Coach starts speaking while the list fades in: clip 76 has a fade (0-22) and NOGAP; the master no
  longer applies the settle wait to NOGAP blocks (their cues are build-checked clear of the fade). Line now shown
  from just after the fade for ~1 s; the next line comes ~0.4 s later (mindur lag 60 for Vol. 1 extras).
- Extras minimum raised to 68 frames (mindur.CLIPMIN; the box appears ~5 frames after a cue starts), mindur can now
  combine an earlier start with pushing the next line, answer tail 45 -> 50. No extras cue under 68 frames left.
- Reverse: GREETINGS back in clips2 g['fast'], FAST/DARK/NOGAP entries for 76 in clips1, CLIPMIN -> MIN, TAIL 45.

## 2026-12-21 night (user report) - extras subtitles poorly timed (Mecha talks etc.), both volumes
- Line times now fitted to the voice itself (tools/snap.py): each Whisper row's start/end moved to the speech found
  near it in the clip's own audio, and a sentence split over two boxes is cut at the speaker's pause nearest the
  text-length split. Used for Vol. 2 clips + CD tracks (clips2.cues_for) and Vol. 1 clips (clips1.split_cues).
  Measured first: the subtitle clock keeps pace with the voice (0.15 s over 55 s), so the error was the line times.
- Frame rate for clip times 59.68 / 59.94 -> 59.83 (measured).
- No settle wait where the screen is up well before the voice (traced): Vol. 2 Characters, Mecha, Mecha talks,
  Outtake intro, Sound Collection, profiles (FAST_SCREENS). Vol. 1: the voice starts while the page fades in, so
  those clips (76 Characters, 79/81/83 profiles, 114 Sound Gallery, 74 menu) get a fade window (no box before it)
  and NOGAP (shown at once after it).
- Lengthener (mindur): may combine starting earlier with pushing the next line; Vol. 1 extras lag 60 / lead 50.
- Reverse: drop audio= in cues_for/split_cues calls (times as before), FAST_SCREENS -> {'chars'}, NOGAP/DARK entries.

## 2026-12-22 (user) - Vol. 1 credit moved to the Contents card, like Vol. 2
- "Translation by shadwolf-labs" was under the Riverhill Soft logo (chosen 12-18, before the Contents card was in
  English). Now under "Contents" on the Vol. 1 card (both copies: extras + opening), red like "Aim for the"; the
  logo screen is the original again (data checked identical). Reverse: drop the p.text line in xpics1.do_card and
  restore the v1_logo_credit line in menu2.build_v1.

## 2026-12-24 - save / resume / retry menus in English, Vol. 1 movie subtitles re-timed
- Wording: Save and continue / Continue unsaved / Save and quit / Quit unsaved (the picture has room for 19 letters);
  Start from your save / Start from the beginning / Quit; Try again / Quit. The spare copy at 8608 says "continue" twice in
  Japanese (its 4th line); given "Quit unsaved" like the real one. Reverse: drop the savemenu.build blocks in build_v1/build_v2.
- Vol. 1 line times come from the speech (tools/retime1.py + script/v1_retime.py), not the raw Whisper rows. Reverse: movie_cues
  back to the V.D rows.
- A movie's first line that starts early in the first disc read is shown from the start of the movie (before the read) instead of
  ~2 s late: now 97 movies, before 19; same tested method as 2026-12-18. Reverse: the `0.55` rule in build_v1.early.
- A line starting inside a later disc read goes to the nearer side of it; one ending there may end just after it (build_v2._dark_pass, loads
  only exist for Vol. 1). Joined lines are split again where both get 1 s (build_v1.unjoin).
- Corrections after re-hearing: e.g. 135 "Hey! Let's just turn it off!" / "You can't do that!" (was "Eheh! A kiss!"), 92 "Is this what killed
  Papa...?", 95 "Ohta, what do you make of that object?". Movie 7 line "Turn them off!" is a guess (unclear speech).

## 2026-12-24 (night) - Vol. 2 story and radio-drama subtitles re-timed (user's go)
- Line times come from the speech: tools/retime2.py (three speech models + speech detector) + script/v2_retime.py (hand-checked lines, new lines);
  long speeches get one box per sentence / pause. Reverse: build_v2.main back to the V.D rows, clips2.cd_cues back to the segment times.
- Wording changed where four models agree on something else: "Tardion" (ship; voice 417 was "Exelion, thawing complete", 442 "One of our ships");
  "Buster Kite" (drama 29); "Launch gear" (35, was "Transmitter"); "perm" (34, was "freckle face"); "no sense of democracy" (793, her slip for
  "delicacy"); "Don't mock me!" (534); "Plasma Bianchi" (903). Reverse: the entry in script/v2_retime.py.
- Spelling "Tardion" (from the physics word, like Luxion) and the robot name "Great Minshon" (drama 30, グレートミンション as heard) are guesses.
- 417: "Fighters and Top Squadron, launch in 280 seconds!" is one sentence; before it was split in two with a wrong first half.
- Quick lines stay on up to 1.5 s after the voice if nothing follows (build_v2.linger; dramas in clips2.cd_cues): never into a black, load or next line.
- Very short drama lines are no longer joined to the next line across a pause (clips2.cues_for, < 1 s apart only).
- The last words of a scene that were cut off by the end-of-voice guard now start a little early instead of being left out (build_v2.cues_for_voice).
- Voice 726 ("Got it!" / "Waaah!") still has no subtitles (no room on the disc there; decision of 2026-12-18).

## 2026-12-24 (user) - names: ship "Tardyon", Jung's robot "Sizzler Black"
- Voices 417, 442 and radio drama 30 (track 30, 95.9 s; was "Great Minshon!", as the speech models hear it: グレートミンション). In script/v2_retime.py.
  The other three guesses (660 "Linda!", 331 "since I was a deckhand", 548 "Not me... Noriko.") stay: user unsure.

## 2026-12-24 (user: look things up online) - unsure lines checked against references
- "Tardyon" CONFIRMED: ja.wikipedia (トップをねらえ!): heavy cruiser たーじおん, sunk at Leaf 64, named after the tardyon particle; Gunbuster fandom wiki has a page "Tarzion/Tardyon".
- 660 "Linda!" CONFIRMED: PS2 script SCR0039#405 has the same shout. 548 "Not me... Noriko!" CONFIRMED: PS2 script SCR0039#338.
- 331 "deckhand" -> "sailor": Smith was a sailor (水兵) before he became a pilot (ja.wikipedia; PS2 SCR0011#360).
- Drama 30 robot: no reference found. Jung does fly the Sizzler Black, but the audio is グレートミンション / グレートミッション (three models scored; Sizzler Black
  and グレートミーシャ, after her RX-7 "Misha", score far lower). User's "Sizzler Black!" kept until they decide.

## 2026-12-24 (user) - RULE: a subtitle starts AND stops with the voice, both volumes
- User, playing vol1_subQ: "December 20th, 2015." too late, "My father died." too brief; then: no arbitrary time on screen, start and stop with the voice;
  only a line whose voice is very short must not flash by - it stays a little unless another voice comes in.
- Built as: end = end of the voice; a line under 1.5 s is held to 1.5 s, never into the next line / a black / a disc read (build_v2.linger, clips2.read_time).
  This REPLACES the "17 letters a second, up to 1.5 s extra" rule of earlier today. 1.5 s is my number: build_v2.HOLD and the 90 in read_time.
- Vol. 1: boxes kept too long are cleared at the first frame the engine can (build_v1.stop); it can't during a disc read.
- A movie's own first <= 9 black frames no longer block the first line at frame 0 (movies 0 and 93; same drawing step as the ~100 other movies: before the
  movie, no disc read running; nothing is drawn or cleared in the black). Reverse: the `a == 0 and b <= 8` part in build_v1.early.
- Vol. 1 speeches split at the pauses: movies 13, 93, 104. Check tool for ends: tools/checkend.py.
- Known: when a movie's first line has 2+ rows, the text can flicker for one frame in the still black picture window (older behaviour; from drawing it in one go).
- (user, 2026-12-24) Drama 30's robot is "Great Misha!" (Jung's early RX-7 is nicknamed Misha; Sizzler Black comes later in the series). Replaces "Sizzler Black!".
- (user, 2026-12-24: "Amano certainly has talent" too late) Vol. 1: a line said during a disc read may push the line before it down to 0.75 s (was 1 s) to be shown just
  before the read (build_v2._dark_pass, 45); and build_v1.pull moves every late box to the drawable frame nearest its voice (movies 45, 56, 60, 84, 100 were held
  back ~1 s although the read was over). Reverse: 45 -> 60, drop the pull() call.
- (user, 2026-12-24: "hai" at the start of movie 103 had no subtitle) Vol. 1: all sounds under no line searched (tools/unsubbed1.py) and heard with 4 models (tools/rehear_dc.py).
  Added to script/v1_retime.py: 103 "Yes!", 20 "That's it!", 21 "Triangle Punch!" (name as in the PS2 script), 48 "Ummm...", 129 "Oh no!", and movies 74 "Noooo!" (= menu choice),
  80 "Inazuma Hurricane!", 101 "Papa!" that had no subtitle at all; changed: 23 "Inazuma Kiiick!", 38 "Kimiko, what do I do?...". GUESSES: "Hurricane" (menu "Spin attack", then "my head's
  spinning"), "Oh no!". Screams, laughs, gasps without words (26, 47, 51, 69, 72, 121, start of 15) left out. Reverse: delete the entry, rebuild.
- 2026-12-24 Vol. 2 story searched the same way (tools/unsubbed2.py). Added: 694 "Noriko!" + "Noriko's in that?!", 495 "Coach...", 411 "No way..." (iya..., after "An indirect kiss"); times
  corrected: 460 "Smith... / Smiiith!" (now to the end of the shout), 556 "Where...?" (was 4 s early, over silence), 587 "All right, just a little longer." and 708 "It won't last two
  minutes!" (were 1 s late). Reverse: script/v2_retime.py, rebuild. Extras/dramas not searched.
  Voice 495 added to build_v2.HDR_ONLY (its scene never reads the appended subtitle sector, like the battle scenes).

## 2026-12-26 (player report) - Vol. 2 froze at the save point (v1.0 and v1.1)
- Cause: NOTES.md "Save menus overwrite bank $85". Fix (tools/subs2.py FRAME, tools/build_v2.py): while the helper code is wiped the save menu's
  frame wait goes straight to the System Card; when the story comes back ($602E) the helper code is read again from data sector 78 (empty on the
  original). Room made by turning two unrolled compares in FIND into loops. Reverse: restore those parts from the v1.1 repository.
- Extras subtitles: menu greeting, Characters, profiles and Mecha intro now set their own text colour (setcol); before, it was whatever the
  palette held at power-on, possibly unreadable. Reverse: remove setcol on those lines of clips2.SCREENS.
- Same fix for the "Backup RAM is full" screen (found while testing; v1.1 lost all extras subtitles after it): hook at $7C65 (subs2 BOOT_BACK).
  Reverse: take BOOT_BACK / GBOOT out of subs2.py and build_v2.py. Candidate disc: work/test/vol2_subZ6.

## 2026-12-28 (player report on v1.2) - Vol. 2: four fixes, disc work/test/vol2_subZ10
- Garbled subtitle + garbage graphics: voice 635's last text had no end byte (its block filled the picture header exactly). Reworded "Takaya, take
  shelter inside the ship!" -> "Takaya, shelter inside the ship!"; build_v2 now counts the end byte and refuses a block that does not fit.
  Reverse: old line in script/v2_voice_draft.py + work/v2_align/match.json (294) - the build then leaves voice 635 without subtitles.
- Story choices: a choice has ONE line of 17 cells = 34 letters (33 and 34 checked on screen). 16 shortened in screen_draft.S['F091'];
  insert_text refuses a longer one. Reverse: old texts + remove the assert in insert_text.build.
- Radio intro: after Outtake Lines the scroll copy $8AA4 still holds $3C4 while the screen shows 0. clips2 SHOWC uses 0 for track 5 when the
  vertical copy is $100. Reverse: remove the 'if not FOLLOW' block before 'KX2' in clips2.master.
- Janken: the Coach's lecture after the 4th win (clip 186, already translated) was never shown, for two reasons: the game waits for it in its own
  loop at $8069 (now -> glue JLOOP2), and its picture fills tiles $4FB-$4FF, so the line was skipped. The space is now tile $110 and all 28 letters
  borrow label tiles $1ED-$208. Its last line ends at frame 625: the picture changes at 637, before the voice file ends (janken2.LASTFRAME).
  Room in the glue: JCHK is now a loop. Reverse: JANKEN_CFG tiles / nfree, JANKEN_LOOP2, LASTFRAME.
- Vol. 1 is not affected (rebuilt with these tools: identical to vol1_subU).
