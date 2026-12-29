# Gunbuster Vol. 1 / Vol. 2 (PC Engine Super CD-ROM², Riverhill Soft) - technical notes

## Discs
- Both are **Super CD-ROM²** games (load into System Card 3.0 RAM banks $68-$7F). IPL: Vol. 1 boot = 16 sectors from
  sector 64 to $4000; Vol. 2 boot = 16 sectors from sector 96 to $4000. Sector numbers below = data-track sectors
  (work/orig/volN_track02.bin, 2048-byte user data).
- Vol. 1 track 2 = 57,718 data sectors; Vol. 2 track 2 = 33,014.
- Sector 1 of Vol. 2 pads the IPL with leftover MS-DOS x86 code; harmless.

## Leftover Urusei Yatsura data (not Gunbuster)
- Both games use one Hudson-style "room" adventure engine (also used by Urusei Yatsura: Stay With You).
  Files sit in 32-sector slots: file n at sector (n+3)*32 (Vol. 2 resident $5227-$528A; Vol. 1 $527A-$52C4 has
  several bases: +$106, +$207 slots). Only the first `count` sectors of a slot are read (count from a directory;
  Vol. 2: CD RAM/$2616 table, on disc at sector 64). The rest of each slot is stale build data, mostly Urusei
  Yatsura script (あたる/ラム...) - ~90,000 characters on Vol. 1. Never loaded: a 9-minute auto-play logging every
  CD_READ never touched it. Do not translate it.
- Developer debug rooms exist on both discs (デバッグルーム, "ＣＵＴ００１～ＣＵＴ００４のアニメだょ～" - movie viewer).
  Possible scene-jump tool for testing; not reached yet.

## Text
- Plain Shift-JIS, drawn with the System Card font (EX_GETFNT $E060; Vol. 1 resident call at $4BB9, 12x12 font,
  glyph buffer $2624). Narrow-font hook as in Yamato should work at that one site (check scene overlays too:
  EX_GETFNT also appears in some overlays).
- Scene script files (bytecode with inline text), loaded to $8000 (CD RAM bank $82/$84):
  - `02 lo hi` = jump over an embedded data block to hi:lo (text strings live in such blocks).
  - `08 lo hi` = show the message at hi:lo. Strings end `0D 00` (0D = line end); choice lists hold
    `80 lo hi` string pointers (e.g. $8A4F キミコと話す).
  - Vol. 2 inline codes: ＠青 / ＠赤 (81 97 90 C2 / 81 97 90 D4) colour, 09 pause, 01 / 0A / 0C layout.
- Vol. 1 first scene: file at sector 480 (2 sectors). Vol. 2 first scene: sector 3008 (5 sectors).
- Vol. 1 on-screen text is small (choices + Noriko's thoughts, a few thousand characters); the story is voiced.
  Vol. 2 shows dialogue text with the voice (green text box).
- Main menu text (はじめから始める...) is graphics, not text.

## Vol. 1 movies (tools/movies.py)
- Movie table: sector 83 + $18C (CPU $998C after the boot loads sectors 80-83 to $8000): 3-byte big-endian start
  sector + 00 each, 151 entries (0x60E0 .. 0xCCB4); a movie runs to the next entry. Entry 81 (4,944 sectors) is a
  gap holding other data, not a movie. The table is preceded by 00 20 00 2C 00 38 00 44 (chunk layout values).
- Movie = 44-sector chunks (~6.14 s) streamed alternately into banks $68/$73 by the player at $70CB (bank $7F at
  $6000). Chunk sectors 0-31 = pictures, 32-43 = ADPCM (24 KB, 8 kHz, AD_PLAY at $71E1 with rate $0C, loop mode,
  64 KB ADPCM ring). A movie's sound = its chunks' ADPCM parts joined -> work/v1_movies/movNNN.wav.
- ~52 minutes of sound; Whisper large-v3 transcripts: work/v1_movies/movNNN.wav.asr.json (raw, unchecked;
  27 clips without speech; known hallucination "ご視聴ありがとうございました").
- Between movies the game shows a still/idle loop with the Talk/Listen/Look menu (話す/聞く/見る).

## Vol. 2 voice
- Scenes stream voice with AD_CPLAY ($E03F), 16 kHz (rate $0E), e.g. first scene: sector $2640, $015A sectors
  (~88 s), called from $9FAD. Same method as Yamato -> Yamato's ADPCM-sync subtitle engine is the model.
- 39 CD-audio tracks (3-41); tracks 27-37 run 1.5-3.5 minutes.

## Emulator automation
- tools/gg.py: Geargrafx 1.8.7 `--mcp-stdio` client (load media/states, breakpoints, memory, screenshots, pad,
  AVI recording). tools/ggserve.py (background) + tools/ggrun.py (send a snippet). tools/bplog.py logs ZP $F8-$FF at
  breakpoints (System Card call arguments); tools/autoplay.py taps buttons at fast-forward while logging CD reads.
- System Card call arguments: ZP $F8 _al, $F9 _ah, $FA _bl, $FB _bh, $FC _cl (sector hi), $FD _ch, $FE _dl
  (sector lo), $FF _dh (mode).
- States: captures/v1_b.state (Vol. 1 main menu), v1_c.state (first choice), v2_a.state (Vol. 2 menu),
  v2_b.state (Vol. 2 first scene).

## Script VM opcode lengths (2026-12-17) - tools/vmwalk.py
Same VM on both discs (Vol. 1 dispatch $5950, syscall table $5ACA; Vol. 2 $59BC, table $5B36).
- 00 return. 01:5 02:3 (abs jump) 03:5 (set table ptrs $43/$55) 04:1 05:2 06:4 07:4 08:3 (show message @word)
  09:2? 0A:2 (load script n) 0B:1 0C:2 0D:2 0E:1 0F:1 10:2 11:2 12:2 13:1 (wait ADPCM) 14:3 15:3 (ADPCM load)
  16:2 17:2 19:3 1C:2; Vol. 1 also 18:3 1A:1 1B:1.
- 40-48: 1 byte. 60 rel jump / 61,62 conditional: 2 bytes, target = opcode address + signed byte.
- 70: push byte (2); 71-7F push nibble (1). 80+: variable op, 2 bytes if low nibble = F else 1.
- Control flow also enters through tables ($43, set by 03), so a straight-line walk is not reliable.
- **Text references**: every story message is shown by `08 lo hi` (address of the message), checked on Vol. 1
  file @480 and Vol. 2 file @3008. Re-insertion plan: put English anywhere in the file and patch that word;
  if the file grows, raise its sector count in the directory (Vol. 2: sector 131 table; Vol. 1: not yet read).
  Choice strings (00-terminated, pooled at the end of the file, e.g. Vol. 1 @480 $87FD-$8A5C) are referenced from
  menu-entry records `80|00 lo hi xx` inside inline data blocks (verified: every choice string has >=1 reference).
  So all text is pointer-referenced: relocate strings and patch the words (check each match is in a menu record
  or after an 08, to avoid coincidental byte pairs).

## Vol. 2 voice streams (2026-12-17) - tools/v2voice.py
Directory at Vol. 2 data sector 131 + $337: word pairs (file n, sector count); file n is at sector (n+3)*32.
(Story files n=300..955.) A story unit = picture/animation file (1-sector timing header read to $9337, rest to
bank $68) then a voice file played with AD_CPLAY (rate $0E = 16 kHz). Confirmed against 27 logged plays.
84 voice files, 64.7 min -> work/v2_voice/voiceNNN.wav.

## Vol. 1 file directory (2026-12-17) - in CD RAM, copy in work/v1_dir_fd00.bin (CD RAM $FD00-$FFFF)
Loader at Vol. 1 $5293/$52C5/$52FC, bank = ($FFF5)+7 mapped at $C000 (= CD RAM bank 7):
- type C (scripts/rooms, $52FC, index Y): sector (Y+5)*32, sector count at CD RAM $FD00+Y ($FF = none).
- type A ($5293, index n): sector (n+262)*32, count $FF00+n. A0 = sector 8384 = the 4-sector movie-chunk header.
- type B ($52C5, index n): sector (n+519)*32, count $FE00+n.
Script text by C file: C10 (480) 566 chars + choices, C11 (512) 421, C12 (544) 552, C13 (576) 316 - the four
interactive school scenes. C15-C18 debug rooms (number lists, "CUTxxx のアニメだよ～ン" labels). C19 (768, script at
+$2000) = debug labels + real Luxion-scene choices (壁をやぶる, コーチに従う, パパを呼ぶ...) - to confirm in play.
C20-C23, C42, C46 hold Urusei Yatsura room text (あたる/ラム) = leftovers even though they are listed. So Vol. 1
screen text is about 2,000 characters of story + ~150 choice strings.

## Screen-text inventory (2026-12-17)
Vol. 1: story scenes C10-C13 (~1,900 chars + ~150 choices), C19 (Luxion choices, script at +$2000), resident
program sectors 102 (cast list: タカヤノリコ 日高のり子 ..., 風呂場にて) and 114-116 (staff credits, title
"トップをねらえ！ GUNBUSTER Vol.1"). Sound-effect menu uses "Se01".."Se26" / "Ng01".. (no Japanese).
Main menu, cast-roll names on the title sequence: graphics (to check).
Vol. 2 (directory = work/v2_dir.bin, file n at (n+3)*32, count at index n): F002 cast list, F003/F006 staff credits,
F004 sound-effect names (134 strings, 効果音集 menu), F007/F008 game-over texts (Earth saved but...),
F091 story monologues + choices (~2,100 bytes), F094 (same text as Vol. 1 C13 - probably a leftover; check).

## English font hook (design, 2026-12-18)
- Boot record (sector 1): both discs load 16 sectors (Vol. 1 from sector 64, Vol. 2 from 96) to $4000, MPR2-6 =
  CD RAM banks $80-$84, start at $4000 (JMP $4236 on both).
- Glyph routine: Vol. 1 $4B9B, Vol. 2 $4BAF (identical code). It flags the full-width space 8140, sets
  $FA/$FB = glyph buffer (Vol. 1 $2624, Vol. 2 $2E1A), $FF = 1 (12x12), JSR $E060, then clears the 2 rows
  above/below (buffer = 16 rows x 2 bytes; the 12x12 glyph is rows 2-13, 12 pixels in each 16-bit row).
  The bytes from "LDA #lo / STA <$FA" to the end of the clearing loop (27 bytes) can be replaced by a trampoline.
- Text printers ($4DBD menu, $4F1B message on Vol. 1) treat every byte >= $20 as the first byte of a 2-byte
  character and pass both bytes to the glyph routine in $F9/$F8 -> pairs of ASCII letters reach the hook
  unchanged. Hook: if $F9 < $80, build the 12 rows from two 6x12 glyphs (tools/font6x12.py, Lucida Console);
  else call $E060 as before.
- Room: Vol. 1 resident has 149 free bytes ($7F6D-$7FFF) and empty disc sectors 84-94; Vol. 2 resident has no
  free bytes, one empty disc sector (128). Candidate RAM for font + code: CD RAM bank $85 offset $1563-$1FFF
  (2717 bytes zero in every saved state of both discs); being checked with a write-watch over 20 min of
  auto-play per disc (work/watch_free.py).
- RESULT (2026-12-18, test disc work/test/vol1_fontA, tools/build_test1.py): bank $85 $1600-$1FFF had no writes in
  20 min auto-play on either disc (the Vol. 1 map writer $45D5 stops at $D563). Vol. 1 boot: boot-record start
  address -> loader at $7F6D (CD_READ mode 0, sector 84 -> $D600 with bank $85 at MPR6, then JMP $4000).
  Booted from power-on in Geargrafx: kanji screens unchanged; English menus/messages in the C10 scene render
  2 letters per cell (captures/fontA_proof.png). The in-place test fill showed a literal "\n" - the real inserter
  must turn the draft's "\n" into byte $0D.
- Vol. 2 still needs a boot loader location (no free bytes in its resident; only 13 spare bytes after the stub).
- RESULT Vol. 2 (2026-12-18, work/test/vol2_fontA, tools/build_test2.py): boot record changed to load 17 sectors
  from sector 95 (empty; 65-95 are all zero) to $3800, start $3800. Sector 95 = copier (map bank $85 at MPR6, TII
  blob -> $D600, MPR6 = $84, JMP $4000) + blob. Program lands at $4000 as before. Booted from power-on: menus
  unchanged, F091 monologue shows English in green with its colour codes and pauses (captures/fontB_proof.png).
  Message box = 19 cells = 38 letters per line. The box under the monitor is empty during voiced scenes.

## Text inserter (tools/insert_text.py, 2026-12-18)
- English markup -> bytes: letters 1 byte (2 per cell; runs between control bytes padded to even length), \n=0D,
  {w}=09 slow typing, {1}=01 normal, {a}=0A wait for button, {c}=0C clear, ＠X colour code (4 bytes). Word wrap at
  36 letters (story boxes are 18 cells on both discs: window record +2 = 28 tiles -> width table -> 18 cells).
  Vol. 1 command box: 4 letters per line. Choices wrapped at 34.
- Placement: in place if it fits, else into holes left by moved texts or free space after the file's data;
  identical English stored once. Pointers patched (08 instructions, 00/80 menu records).
- Growth: Vol. 2 F091 5 -> 6 sectors (its 32-sector slot is referenced by no directory entry; the game's script area
  is $8000-$BFFF = 8 sectors, bank $83 holds leftovers of a 16 KB file). Vol. 1 C13 1 -> 2 sectors (C10-C12 are 2;
  Vol. 1 maps bank $85 - our font - at $A000, so Vol. 1 scripts must stay below $A000 = 4 sectors).
  Vol. 1 directory entries C06-C09 have count 255 = markers, not sizes.
- Directories: Vol. 1 sector 128 (-> CD RAM $FD00), Vol. 2 sector 64 (-> RAM $2616).
- Tested from power-on (work/test/vol1_textA, vol2_textA): Vol. 1 school scene messages + choices, Vol. 2 first
  monologue pages, page waits, slow dots, choices (captures/textA_proof.png, textB_proof.png).

## Vol. 2 subtitle groundwork (2026-12-18)
- Main loop $7C16: JSR $E07B (wait vsync) / JSR $4703 / JSR $48B9 / JSR $7D49 / BRA. Runs once per frame, not during
  blocking CD reads -> candidate per-frame hook (replace JSR $7D49). Our 27-byte area at $4BC1 can hold both the
  glyph stub and a frame stub if they share one bank-$85 call sequence.
- Memory map in play: $8000 = bank $82 (script, with $83 at $A000: script area 16 KB = 8 sectors; the program image's
  banks $82/$83 are only boot leftovers), bank $84 = scene player = directory file 1 (sectors 128-131; sector 128 is
  its zero-filled variables - do NOT use sector 128), mapped at $8000 when it runs (AD_CPLAY call at $9FAD).
- Text box: when closed, BAT rows 18-25 point at shutter tiles (palette 1); opening the window rewrites them to the
  box's own tiles $70D-$7EB (28 x 8, palette 15; text colour 9 on 1). Vertical scroll (BYR) differs in scenes.
- VM syscall 0B (handler $5C68): wait arg x 6 frames. Syscalls 17/19/1A/1C are no-ops ($5B70 RTS) -> free slots for
  a custom "wait until voice position" instruction.
- Options for subtitles: (a) script-level: in each scene script, show the line with the game's own message box and
  wait on the voice clock between cues (custom syscall); (b) frame hook drawing straight into tiles $70D-$7EB and
  switching the BAT rows like the game's open/close. (a) reuses the game's code, no VRAM/IRQ risk.
- Story units are driven by 16-byte command records kept in ADPCM RAM (read with AD_READ $E036 into $2E16; up to 16
  per segment, loop $56A5). Record type ($2E16) dispatch table $56E8: type 8 = $5915 (map bank $84, run scene player
  at $8000 with $2E17-$2E1A), type 9 = $594B (play voice: $2E17/$2E18 = sector, $2E19/$2E1A = length, AD_CPLAY).
- Picture files: sector 0 = header (to $9337-$9B36; 398 bytes free in most), rest read to Super RAM from bank $68
  (MPR6 mode). Every picture is immediately followed by its voice file (84 pairs).
- SUBTITLE DESIGN (Vol. 2), chosen 2026-12-18:
  * cue data per unit = one extra sector appended to the picture file (stream-directory count + 1), so the game's
    own picture read brings it into Super RAM - no extra CD access. Block starts with a signature + the voice
    sector it belongs to; the engine finds it by scanning sector boundaries of banks $68-$7F at voice start.
    Exceptions (no room): picture 722 (97 sectors), 486/659/717/938 (slot full) -> header tail (398 bytes) if it fits.
  * engine in bank $85 (after the font), called from the main loop (replace JSR $7D49 at $7C1F); voice start seen by
    hooking type 9 ($594B); clock = frames since start, corrected from the System Card ADPCM refill state
    ($22A2-$22A4) as in Yamato.
  * display: draw cue text into the box tiles $70D-$7EB, switch BAT rows 18-25 to them (palette 15) like the game's
    own window open, put the shutter BAT entries back after the cue. Skip if the game has the window open.
  * black-screen rule: the build tool gets each unit's fade/black frames from an emulator recording and refuses cues
    that touch them; every cue ends before its voice ends.
- SUBTITLE ENGINE (Vol. 2) BUILT 2026-12-18 - tools/subs2.py (engine), tools/build_v2.py (test disc), tools/
  fadeplay2.py + fademap2.py (fade map). Differences from the design above, found while building:
  * voice start = scene player's `JSR $E03F` (AD_CPLAY) at $9FAD in file 1 (sector 128+, loaded at $8000), not
    record type 9 (that is AD_PLAY of a short sound). Pointed at stub entry V.
  * frame hook: the main loop ($7C1F JSR $7D49) does NOT run during scenes; the scene player waits for vsync via
    vector $4033 -> $7C24 `JSR $E07B`. Both JSRs point at stub entry F; FRAME reads the caller's return address on
    the stack ($2104,X after TSX: low byte $21 = main loop, $26 = scene wait) and runs the original call first.
  * stub (27 bytes at $4BC1): G/V/F entries, C: TMA/PHA/LDA #$85/TAM #$40/JSR $D580/TAX/PLA/TAM #$40/TXA/RTS.
    The TAX/TXA matters: AD_CPLAY returns its status in A; the first build lost it and the scene player retried
    the read forever (hang at "start from the beginning").
  * engine at bank $85 $1580-$1FC8 ($D580 when mapped at MPR6); font stored as 10 rows per letter (rows 10-11 are
    blank for every letter) to make room; glyph cells drawn one row lower. 55 bytes free.
  * boot: 2 empty sectors 94-95 loaded to $3000 by the boot record (18 sectors), copier TIIs the blob, JMP $4000.
  * cue block found by scanning banks $68-$7F at 2 KB steps for 'GBS1' + voice sector (FD/FE at the call).
  * clock: CLK = frames since AD_CPLAY returned; exact resync at the System Card refill edge ($22A4 0->1) like
    Yamato. Voice over / cut short = AD_STAT ($E045) idle -> box restored at once.
  * first proof (emulator, power-on, "start from the beginning"): voice 303 opening monologue - captures/subA4/.
- BLACK SCREENS IN VOL. 2 are inside the monitor picture only (the console frame and the text box stay lit), e.g.
  voice 303 frames 3319-3326 between two pictures. fademap2 measures the picture area x 64-191, y 35-130 only:
  black = brightest pixel < 28, widened over the fade-out/fade-in around it. Recording starts at the instruction
  after the engine's AD_CPLAY call (label VPLAYED) so video frame N = engine clock N.
- 6 voices without a free sector after their picture (630, 635, 660, 708, 726, 939: the slot continues with other
  data). Their cue data (34-378 bytes) fits the 398 free bytes at the end of the picture's header sector (loaded
  to $9337-$9B36 in bank $84). Still needed: a place for the 448-byte BAT copy. Not done yet.
- SCENE JUMP (Vol. 2): $5C02 DEC A / TAX / JSR $5DDA / $5C07 PHX / STX $F8 / INC $F8 / LDA #$8C / LDX #$06 /
  JSR $44C8 (scene record X+1) / PLX / JSR $42B9 (maps bank $84, JSR $8998 = scene player with A = scene).
  work/test/unit_entry.state is paused at $5C07; set X = scene number and continue -> that scene plays.
  Scenes 0-83 each play one voice clip (scene 82: none); 84+ are not real scenes (garbage; 84 hangs in the game's
  own retry loop). Jump states work/units/uNN.state. tools/unitplay2.py (record), tools/testunit2.py (test:
  copies the current engine into RAM after loading the state, screenshots every cue middle and before every dark).
  Voice 726 is played by scene 50.
- Auto-play taking the first answer everywhere reaches the end screen (お疲れさまでした, not stored as plain text -
  probably a picture) but only 21 of the 68 subtitled clips: most scenes sit on other branches.
- ggserve must run WITHOUT -I (tools/subs2 needs Pillow for the font). Killing ggrun does not stop a request
  running inside ggserve: restart the server.
- Black-screen check status (2026-12-18): every subtitled clip has a fade map (work/v2_fades.json); build passes;
  3 lines of voice 742 left out (spoken in a pitch-dark scene) - DECISIONS.md.
- CLOCK FIX (2026-12-18): counting FRAME calls lost up to 55 frames in scene 51 (the game skips the frame hook
  about 1 frame in 4 during some animations). CLK now adds the System Card vsync counter $2241 (+1 per frame in its
  IRQ) difference since the last call. Resync constant 15.28 frames/sector (4096 samples at 16.04 kHz, 59.83 Hz),
  not Yamato's 15.344; build FPS 59.68 frames per second of the 16 kHz voice files. Measured drift now <= 2-3 frames
  (6 briefly during a disc read, fixed at the next refill).

## Vol. 1 movie player at run time (2026-12-18, second emulator; work/v1_player.asm = sectors 80-83 at $6000)
- During movies MPR: 2=$80 3=$7F (player + movie table) 4=$73 5=$74 6=$85 (our font bank). BAT 64x32, the text box is
  rows 18-25 x cols 2-29 like Vol. 2; when the game prints a message the box becomes $F000|tile with tiles $5F5-$6D4
  (row 22 = $665...), palette 15. Movie pictures use tiles $200-$4FF -> box tiles are free during movies.
- The System Card vsync counter $2241 STOPS during movies: the player installs its own vsync interrupt handler
  ($7293-$7320, RTI; it calls $E063 at $72CC and counts frames: INC $7C1A/$7C1B (16-bit) and $7C19 every frame).
  Do NOT draw from that interrupt: the main program uploads pictures to VRAM and the handler only restores $F7.
- Main loop per 44-sector chunk ($601E-$6071): SEI/setup/CLI, JSR $709F (CD_READ next chunk at $70CB), JSR $7125
  (AD_WRITE), JSR $70DB, then WAIT at $6053 `LDA $7BFB / BEQ $6053` until the interrupt flags the chunk done; then
  swap buffers ($7BF0/$7BF1). Main idles in that wait ~2/3 of the time -> subtitle hook goes there (JSR at $6053
  doing work once per new $7C19 value, then LDA $7BFB / RTS so the BEQ still works). VRAM writes there need short
  SEI bursts (the interrupt may change the VDC address).
- Movie identity: first CD_READ sector of the movie = its table entry (table at $798C: 3-byte big-endian sectors).
  Start sequence logged: CD_READ first chunk -> AD_WRITE ($7121) -> CD_READ 4 sectors ($797B) -> AD_PLAY rate $0C
  ($71E1) -> loop. End: AD_STOP ($73AE, $6074).
- Free RAM seen (zero in a movie and a school state; not yet write-watched): bank $85 $1100-$15FF, bank $87
  $1500-$1CFF. Not enough for all subtitle text (~13 KB, max 1.7 KB per movie) -> per-movie cue block needed.

## Vol. 2 opening cast cards (2026-12-18, tools/cast2.py)
- Script file 2 (sector 160 -> $8000, 8 sectors incl. sprite tables to the end; no free bytes) command `0c lo hi`
  -> SJIS string; routine $8BA1: VRAM write address $7C00, each 2-byte char -> EX_GETFNT 16x16 -> one sprite pattern
  ($1F0 + index, written 4x = colour 15); `47 lo hi` = raw 32-byte glyph instead. Sprite list per card inside the
  card's archive entry (archive at sector 608, entries raw; lists at 632+$574, 644+$735, 658+$71C, 666+$7C4,
  672+$63D, 684+$698, 699+$4C1): count + count x (y, x, pattern, attr). Code $7EB1 copies it to the SAT, $7E90
  slides x, $7F1B clears count x 4 words. Patterns $1FC+ = SAT copy at VRAM $7F00 -> 12 patterns max.
- English: string -> 01 card 00; $8BA1 JSR $92A6 -> JMP HOOKF2 (in the old string space $ADCF); CASTR in CD RAM
  bank $85 $1000 ($D000, copied at boot by the build_v2 copier) draws the lines with the subs2 6x12 font.
- Bank $85 $0000-$1562 is zero in all 15 Vol. 2 unit states checked (work/v2x_i.py) -> free on Vol. 2.
- Sprites per line on the text rows: max 16 (Vice Captain card; hardware limit 16), originals up to 15.
- Main menu (はじめから始める ...) and 目次 screen: compressed pictures, not text (tiles in VRAM, not on disc raw).

## Vol. 1 movie player: where the main program spends its time (2026-12-18, work/v1x_p.py)
- Per 44-sector chunk: $604A CD_READ (~45 frames, once 114), $604D JSR $7125 = poll AD_STAT ($7131) until X=4
  (waits for the sound to play far enough; grows from 13 to 133+ frames in long movies, then the windows run
  back to back), ADPCM write $7158, $6050 JSR $70DB, wait loop $6053; after it $605B JSR $7169 = another AD_STAT
  poll ($717A) and ADPCM write $71A7.
- subs1 now also hooks both AD_STAT polls (POLL entry) -> the engine is blocked only during the CD_READ and the
  two ADPCM writes (+ the start until the first poll, ~0-111 frames): movie 7 windows ~60-90 frames per chunk
  instead of up to 200 (per-frame log: work/fade1/winlog_perframe_m7.txt). Windows: tools/winrec1.py.
- Movies end well before their sound data does (the last chunk is padded): cue limit = measured movie length.
- Counter $7C1A = frames since the sound start; matches the sound within 0.1 s over 30 s (AVI audio vs extracted
  wav, movie 0), i.e. the same 59.68 frames per wav-second as Vol. 2.

## Pictures (menus, title, end screen) - both volumes (2026-12-18, tools/pic2.py, tools/menu2.py)
- Packed entry: 2 bytes = packed length - 2 (MUST be right: Vol. 1 hangs otherwise), flag (0 map / 1 tiles /
  2 sprites), blocks of 64 bytes, 1 byte, size lo, pages, XOR distance (2); per block a control byte (bit 7 first)
  for 8 groups of 8 bytes: 0 = zeros, 1 = mask byte + literals for its 1-bits (mask 0 = explicit zeros, 1 byte -
  used to pad a re-packed entry to its old length). Then buf[i] ^= buf[i-dist]. Loader: Vol. 2 $8690, Vol. 1 $833A.
- Record = palette (2-byte count $20 + 16 colours) + map entry + tile entry. Map words are relative to tile $80.
- The games often read the NEXT picture by simply continuing after the previous one (no table lookup): Vol. 2 menu
  page 2 follows page 1, then the menu sprites (record 5); Vol. 1 menus too. So: re-pack in place to the exact old
  length, or move the whole chain together.
- Vol. 2 archive: sector 736, 96 sectors -> Super RAM $68+; table of 128 x (bank, 0, offset) (+$68 / +$C000).
  Records: 0 title/CONTENTS (+1 read straight after), 3/4 menu pages, 5 menu sprites. Moved records go to the free
  space at its end. End screen お疲れさまでした: sectors 930 and 1026 (+$507 map), two copies.
- Vol. 1: table pointer set by script ($876A -> $3137), entries (bank - $68, 0, CPU address). Menu archive sector
  16768 (record +$1839, table $BE79 entry 2), 8-item menu variant at 16824+$6D4. Title chain at sector 2304
  (Riverhill logo record, then title map + 3 tile entries + 2 sprite entries); the title picture has no empty area
  (only a 6x8-tile dark corner bottom left).
- Vol. 1 cast cards: same as Vol. 2 (tools/cast1.py): routine $8CF7, strings sector 102 ($B000), script sector 98
  ($9000) `0c lo hi`, patterns $1E0+ at VRAM $7800, sprite lists in sectors 102-103 (Tashiro's at 103+$1E0, not in
  pattern order; 103+$28E is something else). Bank $85 $1100-$15FF free -> CASTR at $D100 from sector 86.

## Vol. 2 Characters screen (人物紹介) - found 2026-12-18 (work/v2x_c*.py)
- Grid of 8 portraits; d-pad moves the highlight, I opens a profile: picture + green card (graphics, Japanese):
  name (katakana), 身長 height, 体重 weight, 血液型 blood type, Bust/Waist/Hip, ひとこと "a word". A red cursor
  picks an item; I plays a short voice answer: AD_RESET ($E033), AD_TRANS ($E036, F8=08 FA/FB=$2E16 FC-FE=00 00 46,
  FF=0), AD_PLAY ($E03C, F8/F9=$516C ...). No text on screen -> must be subtitled; NOT covered by the subs2 engine
  (it hooks the story's AD_CPLAY streaming). ~8 characters x 5 items. States: work/test/vol2_subG_chars.state,
  vol2_subG_prof.state. Mecha screen (メカ紹介) probably similar - not looked at yet.
- Profile screen background = packed map at sector 750+$108 (GunBuster wallpaper, matches VRAM exactly) -> the
  green card with the labels and the portrait are SPRITES (data probably in the entries after it, 751+$151 /
  753+$2BB, unusual flag bytes - not decoded yet).

## Vol. 2 voice CLIPS (extras / menus) - found 2026-12-18 (work/v2_clips/, work/v2x_p*.py)
- Resident routine $528B (vector JSR $4075): A = clip number -> table $5355 (words, RAM; identity 0-31 then 33,34,...)
  -> file 110 + table[A] (file n at sector (n+3)*32, directory work/v2_dir.bin) -> $51BC loads the file to ADPCM RAM
  $0000 (AD_TRANS), AD_READ its 8-byte header to $2E16: start (2), length (3), sectors, flags. Flags 0: audio at
  $0100, played by AD_PLAY at $52FD (rate $0E = 16 kHz). Flags $80 (long clips, start $0800): branch $52E1 BMI $5300
  (other play path, not yet traced). Story script syscalls 13 (load) / 14 (load + play) / 16 use the same loader.
- Characters program (bank $82, disc sector 224 = $8000) runs a mini-script (pointer $A1/$A2, dispatcher $97B0,
  command table $98B7); command $23 nn = play clip nn ($9385).
- Clips with speech (Whisper, work/v2_clips/clipNNN.wav.asr.json):
  clips 0-41 = profiles, 7 per character (greeting, height, weight, blood type, B/W/H, a word, "don't make me
  repeat"): Noriko 0-6, Kazumi 7-13, Jung 14-20, Coach 21-27, Tashiro 28-34 (31 = long file 141), Smith 35-41
  (35 = long file 146). 47-58 = Battle of Janken (Noriko). Long files: 154 Mecha intro (Kazumi), 156 GunBuster,
  163 Exelion, 168 RX-7 (Mecha dialogues 35-55 s), 173 Outtake Lines intro, 176 Janken rules, 179 Janken chant,
  186 Janken (Coach), 188/270 Vol. 2 advert skit, 197/278 "wrong System Card" lecture, 204/285 backup RAM full,
  206/287 CONTENTS greeting, 208/289 Characters intro (Coach), 211/292 Sound Collection intro (Coach), 268 "track 2
  is computer data" warning, 265-267 "brought to you by Riverhill Soft", 294 お疲れ様でした (end screen - its
  picture already reads "Thanks for playing!"), 295 "GunBuster" (title call). Files 213-264 mostly effects.
- None of these is subtitled yet (the story engine hooks AD_CPLAY only). ~8 minutes of speech.

## Vol. 2 extras: frame waits, memory, navigation (2026-12-18 night, clip subtitles - tools/clips2.py)
- Each extras screen is its own program file loaded at $8000 (bank $82/$83): file 3 (sector 192), 4 (224:
  Characters grid + profiles), 5 (256: Battle of Janken), 6 (288), 7 (320), 8 (352). Files 3/6/7/8 share code.
- Their frame wait is NOT the resident $7E2E (that one is the menu's): files 3/6/7/8 `$8238: LDA #1 / STA $8259 /
  wait until 0` (the program's vsync handler, reached via $2208 -> $4036 -> $7F3C -> JMP ($39B1), counts it down);
  file 4 the same at $886F/$8895. Every caller reloads A and X afterwards. The profile screen waits for a voice
  line with a busy AD_STAT loop at $93F2 (no frame wait; button II = $2228 bit 1 stops it). Janken (file 5) waits
  for a clip at $882A: JSR $E07B / JSR $E045 / CMP #0 / BNE.
- The clip loader returns at once for long clips too (AD_CPLAY streams in the background); the programs then sit
  in the waits above, so subtitles run from those waits.
- When a screen comes up, its intro clip starts after the screen's disc reads; the game ignores buttons while the
  menu greeting plays (~7 s after the menu appears).
- VDC MWR: menu, Characters, profiles, Mecha = $40 (BAT 32 x 64); Sound, Outtakes, Janken = $00 (32 x 32). All
  scroll 0 where the box goes (the BXR/BYR read back on Sound/Outtakes are not what is shown).
- Memory: tiles $782-$7EF and Super RAM bank $7F $0000-$1FFF are unused by every
  extras screen except Janken (sampling: work/samp/); VRAM $3300-$33FF is used by profiles 3-7. Janken uses all of Super RAM and VRAM over a playthrough.
  CD RAM bank $85 $C000-$C03F+ is the extras' memory-manager table (resident $474B / $47D9) - not free.
- Menu cursor: $22E2 = item number (page 1: 1-7, page 2: 1-5; page 2 = All Stories, Outtake Lines, Radio Drama,
  Battle of Janken, Previous Page). Presses of < ~12 frames or while the cursor moves are sometimes dropped.
- Clip table: resident $528B looks up id -> file via the word table at $5355 (114 entries, values = file - 110,
  files 110-264 only). Files 265-295 are NOT in it. The second takes (270-295) are played by script units instead:
  e.g. Quit -> "The End" = data file 1 (sector 128; CD_READ from $51FD) loaded whole into ADPCM RAM: record type 8
  (scene player $5915) then type 9 ($594B: AD_PLAY at $5965, ADPCM addr $5500, length $5CFA = clip 277 "じゃ、また。
  バイバイ。"). Neither subtitle engine sees these (story engine looks for cue blocks in banks $68-$7F; the clip
  engine hooks $52FD/$531D only).

## Vol. 1 extras voice (2026-12-19, work/v1g_*.state on vol1_subG, work/v1_bvoice/; subtitles: tools/clips1.py)
- Voice files = directory type B (sector (n+519)*32): header sector `00 08 LL LL LL 00 SS 80` (LL = byte length,
  SS = sectors), then 16 kHz ADPCM. 19 files, extracted to work/v1_bvoice/bNNN.wav + Whisper (*.asr.json):
  064 System Card lecture (wrong card only), 071 backup RAM full, 074 menu greeting (Kazumi), 076 Characters intro
  (Coach), 079/081/083 Coach on Noriko/Kazumi/Jung, 085/087/090 their self-introductions (profile page plays
  Coach then the girl), 093 Outtake Lines intro, 095/101/107 Side Story bed gags (8-item menu), 114 Sound Gallery
  intro, 179 advert, 118/145/161 no speech.
- Extras program (Contents menu, Characters, Sound Gallery) = CD RAM bank $82 at $8000, disc sectors 96-99
  (MPR: 80 81 82 84 6C; user vsync hook $2208 = $8524, counts $853F / $872D down). CORRECTED 2026-12-19: the voice
  lines are NOT played by $8F7A/$8FDA ($8F7A loads data files by table $8FB2 - index $8F76 stays 3 - and $8FDA/$902C
  is another sound path). Voices go through the resident clip player $532A (API $4075; the extras' script command
  $8FCD calls it): number in zp $73/$74 (loader $52C5), then JMP $E03C (short clip, $5371) or JMP $E03F (long
  clip streamed from the disc, $5391) - the same design as Vol. 2's $52FD/$531D.
- Its waits: $851E (script 'wait n frames', LDA $853F/BNE), $87A5 (list loops, $872D), and two AD_STAT polls with
  no frame wait: $92D5 (script 'while the voice plays, jump') and $903A ($9030 'stop the voice' waits for quiet -
  with a streamed clip that wait lasts to the clip's end: a profile's second line plays inside it).
- Contents menu entry: the 目次 title card is up when voice 74 starts; fade out ~2.2 s into the line, menu full at
  ~3.1 s (work/v1clip_t5.py, captures/v1clip/e*.png).
- Sound Gallery: the background layer is only the list window's 18-column canvas (title, frame, help text,
  texture = sprites); the scroll registers read back ($3D8/$1B6) are not what the window shows (BAT col 0 = x 0,
  row 11 = y ~95, measured).
- Free on every sampled extras / movie state (work/v1samp): resident $7FB2-$7FFF (after the boot loader), bank $82
  $8B4F-$8C7A, Super RAM banks $77-$7F, tiles $6FF-$7EF (no map entry, no sprite pattern).
- Menu cursor $20F9 (0 New Game .. 4 Quit; 2 Characters, 3 Sound Gallery). Screens: 登場人物紹介 title,
  サウンドギャラリー title, button help Ⅰボタンで実行します / Ⅱボタンで終了します with 実行 / 終了 icons.
- Debugger breakpoints in Geargrafx MCP are unreliable on these screens (hits at unrelated PCs; a loop on
  debug_continue hung the server) - find code by dumping CD RAM and searching instead.

## Vol. 1 extras: unlocked Contents menu, picture loading (2026-12-19)
- Unlock flag $313C (system RAM $113C). Normal entry $7D66: STZ $313C, JSR $51A1, JSR $8000 (menu program). Story
  script command 9 (table $5ACA) -> $7DCE: JSR $51C0, JSR $8000, $313C = 1, then the menu - so the long menu
  (+ Outtake Lines / All Stories / Side Story) comes after finishing the story. The menu program checks it at
  bank $82 $8030 (item count $807A 6 -> 9, TII $BF65 -> $BE81).
- Test-only disc: work/make_unl.py <test disc> -> work/test/vol1_unl (STZ -> INC $313C); work/v1x_t7.py boots it
  to the long menu and saves work/v1g_menu8.state.
- The menu program reads sectors 16768-16863 into Super RAM banks $68+ when it starts ($8F58, table at $8FB2: sector
  + count pairs 16608/16640/16672/16768/16864/16896/16992). Pictures come from there, so a save state made at the
  menu keeps the OLD pictures: re-make states from power-on after changing pictures.
- Sound Gallery / Outtake Lines: while the Coach talks the screen is a BG record (16805+$7E6 / 16796+$3C9, tiles
  at tile $80); the list screen is 32 sprites from four 8 KB sprite records (16808.. / 16798..), see xpics1.SprPic.
- Sectors 2276-2483 hold an older copy of the extras pictures (different text) - not used.

## Vol. 1 extras: where the clip-subtitle code lives (2026-12-19)
- Extras programs: bank $82 at MPR4 (sectors 96-99), bank $83 at MPR5 (sectors 100-103) on every extras screen;
  MPR6 = the current Super RAM picture bank (changes). Bank $82 $894B-$8BCA is the kanji glyph buffer (System Card
  EX_GETFNT via $8CCE writes there when list labels are drawn) - "zero in every sampled state" was NOT enough there.
- Glue: bank $83 $BF6D-$BFFB (end of program 2, no references). Package (master + group 0 + font + PKGPLAY) in Super
  RAM bank $7A, mapped at MPR6 ($C000) only inside the glue; the extras' vsync handler never reads $C000-$DFFF
  ($85A1 palette fade uses bank $82 buffers $91B9-$9279). Glue variables: resident $7FF3-$7FFC.
- Wait hooks: $851E / $87A5 'LDA var' replaced by 'JSR WAITA/B' (= frame check + CFRAME, then LDA var).
- Outtake list screen: only the list canvas is background (BAT 32x32, tiles $40-$27F, 18 columns); everything
  else is sprites, the window a hole (x 24-231, y 79-127). Map line = screen y + BYR - 8, map x = screen x + BXR.
  Bank $82 $872B/$872C = list scroll position (= BYR + 1 after a scroll, = BYR at first); bank $83 $BDB0 = $3D8 (BXR).
- Data track copies: Vol. 1 track 5 / Vol. 2 track 42 = track 2 sector for sector; the builders patch both.

## Save menus overwrite bank $85 $1100-$1503 (2026-12-26)
- Both games keep a memory pool in CD RAM bank $85 from $C000 (bitmap $C000-$C03F, allocator Vol. 2 $4761 / $4854, 16-byte units). Story screen
  (system screen 3): up to $10F2. Save menu (screen 6) and "The End" (screen 5, a dead stop: $6056 BRA self): up to $1503. Measured by filling
  the free part with a marker on the original disc.
- "No writes in 20 min of auto-play" (2026-12-18) covered $1600+ only, and that auto-play never opened a save menu.
- Vol. 2: this area holds the cast code ($D000) and the clip glue ($D1D0-$D562). The save menu's button loop ($7D62 -> $7E10 -> $7E2E, hooked to
  stub F) then ran wiped code: endless loop = the freeze in v1.0 and v1.1.
- Vol. 1: the save menu wipes only the opening cast code ($D100...), used before the first menu; its extras glue is in bank $83.
- Vol. 2 save command = script syscall $1B ($5FE1); used once, in F091 at $8E5A. Choices: $600A save+continue, $6017 continue, $6037 save+quit,
  $6044 quit; continuing resumes at $602E once screen 3 is back.
- Test it: stop at $5C07 (a scene starts), set PC = $5FF0 (Vol. 1: stop at $5950, PC = $61A0).
- Palette RAM is random at power-on: a colour the screen does not set itself must be set by us (clips2 setcol).
- Vol. 2's boot screen "Backup RAM is full" wipes the same area. It runs before $7C65 (title / main menu loader), so $7C65 (STZ $39B0) goes to
  stub F as well and the glue is read again there. Checked: the glue is back at the title, greeting and Characters intro subtitled.

## Pitfalls found with the v1.2 player report (2026-12-28)
- Header-mode cue blocks (picture header $680-$7FF, seen at $99B7-$9B36): the byte after them ($9B37) is game memory, so the last text's 00 must be on the disc.
- "Is there green text" does not prove a subtitle is right: vol2_subD-Z6 showed the garbled line in the jump state too. testunit2 now compares the
  engine's LEN with the text and puts junk behind header blocks.
- Jump states hold the script file (F091 at $8000) and helper code of the disc they were made on: write the tested disc's into memory first.
- Janken clip ids: $2F title, $30 rules, $31 chant, $32 first win (181), $36 later wins (185), $33 lose (182), $34 last lose (183), $35 draw (184),
  $37 lecture (186). Zero page: $81 player's hand, $82 Noriko's, $83 player's stars, $84 Noriko's.
- The Radio Drama intro (track 5) is not played again when the radio is opened again after a drama: straight to the list (track 5 not started; seen on
  the translated disc, not compared with the original).
- After $5C07 -> F091, choice texts are read when the menu is drawn; the choice list itself is copied earlier.
