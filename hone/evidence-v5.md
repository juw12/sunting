# Sunting v5 (after round 5) - evidence sheet

Measured on 2026-12-09, version 0.5.0. The build computer was at 100 % CPU with other jobs all day, so this round was checked on GitHub's Windows, macOS and Linux machines: the tests in CI on every change, and the field workflow run 48286221505 on the 0.5.0 code. Two images come with this sheet: the Review Board, and a sheet of the title designs (one row for each title engine, one column for each design) made by the field check.

## Gates

- G1 Unit tests: 53 passed, 0 failed, in CI on windows-latest and macos-latest (47 on 0.4.0, 44 on 0.3.1). Not run in full on the build computer this round; the 8 new tests that need no footage were run there and pass.
- G2 UI walk-through: 42 of 42 checks, no console errors, no failed requests, on the unzipped download on GitHub's Windows machine (Chromium) and Mac (Chromium and WebKit, Safari's engine). 36 on 0.3.1.
- G2b Phone page walk-through: 11 of 11 in WebKit with an iPhone 14 profile against the live page.
- G3 Frame-exact: unchanged (814 frames = 32.56 s picture and sound on the sample). New: every title design in every engine has all 125 frames of a 5 s test video.
- G4 Security audit: `secure.py audit` public mode clean on 0.4.0 (68 files, 0 allowed) and again on 0.5.0. Repo settings check: ok.
- G5 Local only: unchanged. Footage stays on the computer; the server listens on 127.0.0.1 with a per-run token.

## What changed since v4

Round 5 took the four things the v4 sheet named as missing in the app itself: the scrub had no look and no sound, the style match was five numbers that nobody could judge by eye, and the titles had not changed since round 1.

### Review Board (C3), 0.4.0

- The frame slider can show each frame with its look, cropped and graded as the export will show it. One graded stretch is made per cut on the first ask and kept until the cut or the look changes; one step of the slider is one frame of it. A unit test asks for a frame by number and checks that the picture that comes back is that frame of the graded file.
- The slider plays about a tenth of a second of the sound at each frame it stops on. The walk-through reads back that a piece played and at which frame ("heard at frame 86" in Chromium and in WebKit on the Mac, and in Chromium on Windows).
- Two faults found by the walk-through on the way and fixed: the page was never told which clips have sound, so the scrub sound did not play at all in the first build; and the walk-through's own Undo check read the cut before the slider had moved back, so it now reads the slider after Undo.

### Style match (C2), 0.4.0

- Nine numbers, not five: brightness, warm highlights over cool shadows, corners against the middle, and colour apart from the tint were added. The matching now also moves exposure, split toning and the vignette.
- Frames of the user's own footage with the style on are shown under the reference frames, so the match can be judged by eye in the app.
- The match is now checked by a round trip: a known look is put on real clips, learned back from that video alone, matched, and the result compared with the known look picture by picture (Delta E, about 2 is just visible).
- The round trip showed a real fault in 0.3.1: after matching, the picture was further from the look than with no look at all (10.66 against 5.94 on real Sony 4K clips). Causes: film grain was read as colour no slider could remove, so the matching drained the real colour (saturation slider at 0.08 for a true 0.85), and five numbers left exposure and split toning unmatched. Fixed.

Round trip after the fix (Delta E to the known look; lower is closer):

| Footage | Look | No look | After matching |
| --- | --- | --- | --- |
| Sony a6100 4K, Rec.709 (build computer) | warm and faded | 5.94 | 2.15 |
| Sony a6100 4K, Rec.709 (build computer) | cool and hard | 9.92 | 2.07 |
| a6400 S-Log3 (GitHub) | warm and faded | 4.65 | 3.26 to 3.29 |
| a6400 S-Log3 (GitHub) | cool and hard | 10.76 | 4.23 to 4.67 over three runs |
| a6400 HLG (GitHub) | warm and faded | 4.62 | 2.56 to 2.57 |
| a6400 HLG (GitHub) | cool and hard | 10.79 | 2.56 to 2.85 over three runs |

The a6400 files: S-Log3 21 of 21 checks, HLG 17 of 17.

### Titles (C4), 0.5.0

- Three title designs, chosen in the Style Lab and saved with the style: Rise (each word rises out of its own line, an accent bar draws under it), Plate (words on a block of the accent colour that wipes in; the text colour is picked dark or light for that colour; the sub line is a small tag) and Typed (letters one by one, blinking cursor). A sketch next to the choice shows the design moving.
- Two caption designs: the whole phrase, or the phrase with the word being said in the accent colour. The word times come from Whisper and are kept with the cut list; a caption reworded on the board is spread by the length of its words.
- On a day card that ends in a number (DAY 12) the number rolls up from the one before it.
- All three engines draw every design. Remotion: React components (Rise, Plate, Typed, Roll, Words) moved by springs. HyperFrames: an HTML page moved by a GSAP timeline with the same designs. The built-in engine does a plainer version with ffmpeg alone: the plate wipes in, the letters are typed, the said word changes colour; it has no rolling number, no cursor and no spring, and the app says so.
- Field check, a GitHub Windows machine installs both optional engines and renders every design in every engine (nine 5 s videos at 540x960), then measures the frames: 46 of 46. Plate: 10 to 11 % of the title band is the accent colour, under 0.5 % in the other designs. Typed: about a quarter of the letters' area is there after two letters. Roll: in Remotion and HyperFrames the card differs from the same title without a roll before the number turns (0.9 to 1.0 % of the band) and not after (0.00 %); none in the built-in engine. Word caption: the accent colour moves 194 to 233 px to the right between the first and the last word.
- Real speech (60 s NASA talk): 10 of 10 with the quick and with the careful setting; 34 of 34 and 34 of 35 captions use the times Whisper heard for their words.
- I looked at the sheet of settled frames and the sheet of moving frames once each. They show what the numbers say. The built-in row is visibly plainer and its text a little smaller than the other two.

### Other

- Android: the released 0.4.0 APK, 10 of 10 in the emulator. Windows and Mac downloads walked through on 0.5.0 code. iPhone 11 of 11.
- The field workflow can run one job alone, and has a tenth job for the titles.

## Still true from earlier rounds, and run again in this round's field run

The sheet above lists changes only. These first-cut and docs facts were shown in rounds 3 and 4 and were run again on the 0.5.0 code (run 48286221505), except where a line says otherwise.

- First cut on real camera files (C1): two real a6400 S-Log3 4K clips and two HLG clips go from the card files to a cut, 21 of 21 and 17 of 17. Camera and picture profile are read from inside the MP4, the log picture is turned into a normal one (tonal spread 104 -> 204 and 124 -> 224 of 255, under 0.6 % clipped, none crushed), and a cut is planned and rendered from them.
- First cut on real speech (C1): 60 s of a real talk, 10 of 10 twice. 153 and 154 words heard, every talk cut starts at the start of a sentence, captions follow the words and are found on the rendered picture. (That a repeated line keeps its last take is a unit test, not part of this run.)
- First cut end to end on eight real Sony 4K clips from an a6100 (same sensor and file format as the a6400), on the build computer on 0.2.0, not run again since: 30 s final at 1080x1920 from the 4K files in 385 s, 714 frames, picture and sound both 29.75 s, every cut with a reason.
- One command, footage folder in, video out, with speech recognition on: run on GitHub's Windows machine and Mac from the unzipped download in every field run.
- Docs (C5): the README's steps are what the walk-through follows on the unzipped download on a clean Windows machine and a clean Mac (42 of 42), starting from `pip install -r requirements.txt` and the launcher's own ffmpeg fix. The README has a field-check table with these numbers, a list of what is not verified, limits, the four versions and how to get each, and a changelog that the app shows as its version history.

## Known limits (not hidden)

- Juwen's own a6400 clips have still not been through it. No camera clip of his is on the build computer. Nobody counted how many fixes a real first cut needs before publishing, which is what C1's 10 asks for. Nothing in round 5 changes C1 except that captions can now follow the voice.
- The round trip is the best case: the same clips, a look made with Sunting's own sliders, two frames per look, and it moves by up to half a Delta E from run to run. A real reference is other footage graded in another tool and will come back less well; that case has no number. Nobody compared a matched video with its reference side by side by eye.
- The title designs are three I made. No designer judged them and they were not compared with a hand-made Remotion piece. They are short, simple moves (rise, wipe, type, roll, colour change); there are no shape layers, no camera moves, no transitions between cuts, no sound design beyond the existing tick. The check proves each design is drawn and moves as described, not that it looks good in a real video.
- The scrub sound was never heard by a person; the test reads that it played.
- A YouTube link in "Learn a style" is still unverified (sign-in wall on GitHub's machines in every run, blocked on the office network). Other sites work.
- Simulator, emulator and GitHub's Mac are the real operating systems, but no person has held the device.
- The careful speech setting heard one word more than the quick one on a clear recording; harder sound was not tried.
- The planner is rules, not a language model. It does not understand picture content.
- S-Log2 was checked on one clip from an a7S II, on 0.3.1.
- The Windows and Mac downloads are zips with a launcher and need Python installed.
- No real user has tried to finish a first video from the README alone.
