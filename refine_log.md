# Sunting - /hone run log

Goal (Juwen, 2026-12-08): an AI video editor for my Sony a6400 clips that cuts founder-diary style videos in my own style, with templates to pick, an AI workflow, Style Lab, Edit Review Board, Remotion, HyperFrames, ffmpeg, Whisper and yt-dlp.

## Run queue

- [x] Engine: ingest, proxies, Sony metadata (sidecar or inside the MP4), picture scoring, Whisper transcript, retake removal
- [x] Planner with four templates and a reason on every cut
- [x] Style Lab: four looks, live sliders on own frames, save own style, learn from a reference (file or link), match it on own footage with a score
- [x] Review Board: good / fix / drop, reorder, trim (0.2 s or one frame), swap, captions and titles, autosave, play a cut in place, undo and redo
- [x] Export: preview and final, three title engines, versions kept
- [x] Tests (84 by 0.8.0; 58 at the first release), the UI walk-through (42 checks), the phone page walk-through (11 checks)
- [x] Docs, changelog, in-app version history, launcher, icon, skill
- [x] Real camera files through the whole pipeline (Sony a6100 4K sample files; see Round 3)
- [x] Phone version: review page for iPhone and Android, Android APK built in CI
- [x] Public: repo, release with four downloads, phone page, profile, portfolio (see Ship)
- [x] Real S-Log3 and HLG footage from an a6400, and a real S-Log2 clip from an a7S II (round 4)
- [x] Real speech through the whole pipeline, with the quick and the careful setting (round 4)
- [x] Learn a style from a video link (a Creative Commons film on the Internet Archive; round 4)
- [x] The Windows and Mac downloads, the phone page on iPhone and the Android app, used by automation on GitHub's machines, a simulator and an emulator (round 4)
- [x] Per-cut playback with the look, and a frame scrub with Start here / End here (round 4)
- [x] How carefully speech is heard can be chosen in the app (round 4)
- [x] Dependabot pull request #4 merged together with 0.3.1
- [ ] Juwen's own a6400 clips, with his own speech, through the whole pipeline (needs his card: no a6400 clip of his is on this computer)
- [ ] Learn from a YouTube link (YouTube asked GitHub's machines to sign in on every field run; it is blocked on the office network)
- [ ] A person holding a Mac, an iPhone or an Android phone (only automation has used them)
- [x] The look and the sound while scrubbing a cut (round 5, 0.4.0)
- [x] Style match on nine numbers, shown by eye under the reference, and checked by a round trip with a known look (round 5, 0.4.0)
- [x] Richer title designs: Rise, Plate, Typed, a rolling day number and captions that follow the voice, in all three title engines (round 5, 0.5.0)
- [x] No captions for words nobody said at the end of a clip: two guards and a field check that cuts a real talk at twelve lengths (round 6, 0.5.1)
- [x] A short made-up ending is left out, and the check looks at the whole-talk runs too (round 10, 0.7.1)
- [x] The editor as a Windows program with Python inside, built, started and checked by the release (round 11, 0.8.0)
- [ ] A Mac app on the release (built and checked on GitHub's Apple-silicon Mac; not signed, ffmpeg redistribution not checked, his MacBook is Intel)
- [ ] A real iPhone 15 Pro clip through 0.7.0's phone footage path

## Assumptions

- Assumed: product name Sunting (Indonesian for "edit"), repo juw12/sunting. Default style is called "Founder POV": the builder's own reading of the fast founder-diary vlog format. No creator's name is used on any public surface.
- Assumed: local-first and free, no API keys. "AI" = Whisper transcript + OpenCV picture scoring + a rule-based planner. The project and cut list are plain JSON so an agent can edit them.
- Assumed: "a6400 raws" means the camera's clips (XAVC S MP4 plus the C0001M01.XML sidecar). The sidecar's gamma picks the input transform: Rec.709 as is; S-Log2, S-Log3 and HLG with Sony's and the BT.2100 published formulas since 0.3.0 (an approximate curve before that); a .cube LUT can be set per project.
- Assumed: the built-in title engine is ffmpeg subtitles (always works); Remotion and HyperFrames are optional overlay engines installed on demand into E:\Sunting\engines.
- Assumed: theme handoff-lamp (near-black ground does not tint how a grade is judged; amber matches the default title accent).
- Assumed: Whisper models from the ModelScope copy and npm packages from registry.npmmirror.com when the default hosts are blocked.
- Assumed: soft or dark shots (score under 0.6 of the median) are left out even when the video then ends shorter than asked; the board says so.
- Assumed: HyperFrames telemetry off and its global AI-skills install skipped; proxy variables removed for the engines' child processes.
- Assumed: picture and sound are rendered in separate ffmpeg passes (a little slower) because one pass dropped frames with ffmpeg 8.0.
- Assumed: a title may run across following cuts but stops where the next title or card starts.
- Assumed: a reference video downloaded for learning is deleted after measuring; only numbers are kept.
- Assumed: no sample project is left in E:\Sunting\projects; "Try with sample clips" on the start page makes one in under a minute.
- Assumed: the Windows and Mac downloads are zips of the source with a launcher (`Sunting.bat`, `Sunting.command`); they need Python installed. A one-file installer is not built. Since round 4 the Mac zip is unzipped and used on GitHub's Mac machines by the field workflow; no person has run it on a Mac.
- Assumed (round 3, replaces the round 2 line that said no phone version): the phone version is a review page, not an editor. It opens a small review file made on the board, marks cuts, and sends a notes file back. No server, no footage on the phone.
- Assumed: the real-footage test used public Sony a6100 4K sample files from archive.org (same sensor and file format as the a6400). They have no stated licence, so they stay on the test computer: no frame of them is in the repo, the phone page or any screenshot.
- Assumed: "Learn a style" keeps three small frames of the reference next to the numbers, so the match can be looked at. The video itself is still deleted.
- Assumed: thin footage means fewer, longer shots. When there is more than three times as much room as there are source shots, shot length stretches up to 3.0 s instead of repeating shots.
- Assumed: the final render has a bit-rate ceiling of 20 Mbit/s at 1080x1920 (scaled by pixel count). Without it a 30 s final was 278 MB.
- Assumed: the Android APK is signed in CI with a key made for this app; the key is kept on Juwen's computer (`E:\Sunting\keys`) and as repository secrets. It is not on Google Play.
- Assumed: the public repo starts from one commit. The private history named the creator the default style was inspired by and a private e-mail address, so it was squashed; a bundle of the old history is kept locally.
- Assumed: the old private release v0.1.0 is removed; v0.2.0 is the first public release.
- Assumed: the UI check "a cut plays in place" waits up to 10 s for the clip to load instead of a fixed 1.5 s. Same assertion; the fixed wait failed on a machine at full load.
- Assumed: keep-best between v2 and v3 is decided by the head-to-head vote, because the two absolute scores come from evidence sheets of different candour (see Scores).
- Assumed: the Android app targets Android 8 and newer (Capacitor 9, minSdk 26). Older phones can use the phone page in a browser.
- Assumed: on a Mac, titles need Homebrew `ffmpeg-full` (the plain `ffmpeg` formula has no libass). `doctor` says so when titles cannot be drawn.
- Assumed: the phone page button reads "Keep" where the desktop board reads "Good"; both write the same mark.
- Assumed: the sample review file on the phone page ships with no marks, so a first-time visitor starts from a clean list.
- Assumed: the Dependabot pull request that bumps nine GitHub Actions (#4) was merged right before the 0.3.1 tag (`0d38b05`), so the release, test and phone-page workflows all ran with the new action versions on that tag. All three were green.
- Assumed: the portfolio card and the landing page show the Review Board of the made-up sample project, not real footage.
- Assumed (round 4): an S-Log2 clip is in S-Gamut and an S-Log3 clip in S-Gamut3.Cine unless the metadata names another gamut. The highlight shoulder starts at 0.5.
- Assumed: of the picture-profile labels in the camera's timed data track, only the one seen on a real file is mapped (S-Log2). Other labels are left alone until a real clip shows them.
- Assumed: the iOS Simulator, Safari's engine (WebKit), an Android 14 emulator and GitHub's Mac machines stand in for physical devices. They are the real operating systems; nobody held the device.
- Assumed: the learn-from-a-link check uses a Creative Commons film on the Internet Archive, and the speech check a public-domain NASA talk from Wikimedia Commons. The YouTube step may fail without failing the run; it is reported as not verified.
- Assumed: the a6400 S-Log3 and HLG clips and the a7S II S-Log2 clip are sample files other owners shared publicly. They were used for the measurement only. I looked at the before and after frames once, then deleted the frames, the local copies and the workflow artifacts that held them. Only the measured numbers are kept.
- Assumed: in the iPhone test the share sheet is replaced by a stand-in that records the file handed to it, because a test cannot press the system sheet.
- Assumed: a style tag refused by the screenshot tool's own page rules is counted apart from the app's console errors.
- Assumed: "with look" playback keeps at most 40 small files per project; the oldest are removed.
- Assumed: the speech settings are labelled quick, careful and most careful with no speed figures, because none were measured.
- Assumed: the frame scrub shows the plain clip, without the look and without sound. The "with look" player is the one that shows the grade.
- Assumed: the landing page was not republished for 0.3.1. Its content file changed in a list the page does not show, so the built page is the same as the live one.
- Assumed: the scrub "with look" is one small graded file per cut at the clip's own frame rate, without cutaways, so one step of the slider is one frame of it.
- Assumed: the sound heard at a scrub stop is about 90 ms long. Shorter was hard to place as a word, longer blurred which frame it belongs to. Nobody listened to it; the test reads that the piece played and at which frame.
- Assumed: from round 5 on, the heavy checks run on GitHub's machines and not on the build computer, which was at 100 % CPU with other jobs. The full unit tests and the walk-through were not run locally on 0.4.0 or 0.5.0.
- Assumed: the vignette is matched from one number, the corners against the middle. Film grain is left off and frames are averaged while colour is measured.
- Assumed: the two "known looks" of the round trip (warm and faded, cool and hard) were chosen by me. They are made with Sunting's own sliders, so the round trip is the best case.
- Assumed: the Intel Mac with Python 3.14 that could not install the speech part is left to the Mac-only branch; the public repo says so in the README.
- Assumed: the three title designs (Rise, Plate, Typed) and the word caption are my own designs for the fast founder-diary format, not copies of anyone's titles. Founder POV now defaults to Plate with the word being said; Night city to Typed. Styles saved before 0.5.0 keep Rise and the whole phrase.
- Assumed: the day number rolls only on a card that ends in a number, and only in Remotion and HyperFrames. The built-in engine draws a plainer version of each design.
- Assumed: a caption reworded on the board has lost the times of its words, so they are spread over the caption by the length of each word.
- Assumed: the title field check uses a plain grey background and the words DAY 12, so its pictures are synthetic and can be kept in the repo.
- Assumed: "faster than anyone talks" is seven words in a row inside 7/7.5 s with every one of them shorter than 2/7.5 s (14 a second for languages written without spaces). The fastest real talk in the same recording is about 6 words a second (six words in 0.96 s), so the limit sits only a little above it. The numbers come from one talk.
- Assumed: a last word is left out when it ends within 0.35 s of the end of the recording and Whisper gives it under 0.5. Losing a real word the recording stops on is the smaller harm next to a caption nobody said; the word is kept in the analysis file under `cut_off`.
- Assumed: what is "said" in the end-of-a-clip check is what the careful setting hears in a cut 25 s longer. It is another run of the same recogniser, not a person's transcript.

## Rubric

Frozen in `hone/rubric.md` on 2026-12-08 before any scoring. Gates G1-G5, criteria C1-C5 (weights 0.25, 0.20, 0.20, 0.20, 0.15).

Judge: council.py, three different models, median per criterion. The council read an evidence sheet written by the builder plus three screenshots. It did not run the app. Treat the scores as a check of the evidence, not as an independent test.

## Scores

| Version | Gates | C1 | C2 | C3 | C4 | C5 | Score | Judge |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v0 baseline | G3 fail, G1 G2 not runnable | 3 | 4 | 2 | 2 | 0 | 2.35 | council, 3 judges, `hone/evidence-v0.md` |
| v1 after round 1 | all pass | 7 | 7 | 7 | 7 | 7 | 7.00 | council, 3 judges, `hone/evidence-v1.md` + 3 images |
| v2 after round 2 | all pass | 7 | 7 | 8 | 7 | 7 | 7.20 | council, 3 judges, `hone/evidence-v2.md` + 3 images |
| v3 after round 3, run 1 | all pass | 5.5 | 6.5 | 7.5 | 6.5 | 7 | 6.53 | council, 2 of 3 judges answered, `hone/evidence-v3.md` + 3 images |
| v3 after round 3, run 2 | all pass | 6 | 6.5 | 8 | 6 | 7 | 6.65 | council, 2 of 3 judges answered, same sheet |
| v4 after round 4, run 1 | all pass | 7 | 7 | 7 | 7 | 6 | 6.85 | council, 2 of 3 judges answered, `hone/evidence-v4.md` before the 0.3.1 additions |
| v4 after round 4, final (0.3.1) | all pass | 7 | 7 | 9 | 7 | 7 | 7.40 | council, 3 judges, `hone/evidence-v4.md` + the board screenshot |
| v5 after round 5, run 1 | all pass | 5 | 7 | 8.5 | 7 | 6.5 | 6.73 | council, 3 judges, `hone/evidence-v5.md` + the board screenshot + the titles sheet |
| v5 after round 5, run 2 | all pass | 5 | 7 | 9 | 7 | 7 | 6.90 | council, 3 judges, same sheet |
| v5 after round 5, run 3 | all pass | 6.5 | 6.5 | 8.5 | 7 | 6.5 | 7.00 | council, 3 judges, the sheet with the section "Still true from earlier rounds" added |
| v6 after round 11, run 1 | all pass | 7 | 7 | 9 | 7 | 7 | 7.40 | council, 3 judges, `hone/evidence-v6.md` + the board screenshot + the titles sheet |
| v6 after round 11, run 2 | all pass | 7 | 7 | 9 | 7 | 7 | 7.40 | council, 3 judges, same sheet |
| v6 after round 11, run 3 | all pass | 7 | 6 | 9 | 7 | 7 | 7.20 | council, 3 judges, same sheet |

v3 scores lower than v2 on the absolute scale (6.59 mean of two runs against 7.20). Head to head (`council.py pair`, v2 sheet against v3 sheet, text only) 3 of 3 judges picked v3. The v3 sheet is the first one that reports a real-footage run, and it says what that run did not cover (no speech, nobody counted fixes) and that the style match scored 37/100 on the sample; the judges marked C1, C2 and C4 down for that. No feature was removed and every gate passes. v3 is kept on the head-to-head vote. The number to quote is 6.59, not 7.20.

v4 is kept: 7.40 on the final run, and head to head against v3 all 3 judges picked v4 (the earlier pair run, before the 0.3.1 additions, was 2 for v4 and 1 tie). The number to quote is 7.40. It is under the 9.0 the rubric asks for, so the run does not end as "done". What the judges still want: Juwen's own a6400 footage with the fixes counted (C1), a real user following only the README (C5), a style match judged by eye and on more than five numbers (C2), the look and the sound while scrubbing (C3).

v5 scores lower than v4 on the absolute scale: 6.73, 6.90 and 7.00 on three runs, mean 6.88, against 7.40. Head to head (`council.py pair`, v4 sheet against v5 sheet) every judge picked v5: 3 of 3 in both orders on the first pair run, 3 of 3 on the second. The first two runs marked C1 down to 5 because the v5 sheet listed only what changed and repeats that nobody has counted fixes on real footage; after a section was added that restates what earlier rounds showed and this round's field run repeated, run 3 gave C1 6.5. No feature was removed, every gate passes, and round 5 added scrubbing with the look and the sound, a nine-number style match with a round-trip check, and three title designs in three engines. v5 is kept on the head-to-head votes. The number to quote is 6.88, not 7.40. It is under the 9.0 the rubric asks for, so the run does not end as "done". The judges' top fixes in all three runs need a person: Juwen's own a6400 footage with the fixes counted (C1), a style match on a real reference judged by eye (C2), a designer comparing the title designs with a hand-made piece (C4), a real user following only the README (C5).

v6 (0.5.1 to 0.8.0 in one sheet) scored 7.40, 7.40 and 7.20 on three runs, mean 7.33, against 6.88 for v5. Head to head (`council.py pair`, v5 sheet against v6 sheet) 3 of 3 judges picked v6, in both orders. v6 is kept. The number to quote is 7.33. It is under the 9.0 the rubric asks for, so the run does not end as "done". The sheet the judges read said the Mac job with Safari's engine had not run on 0.7.1; it passed 42 of 42 on a later attempt and the sheet was corrected after the scoring, so the score was given without it. The judges' top fixes again need a person or something only Juwen has: his own a6400 footage with the fixes counted (C1), a style match on a real reference judged by eye (C2), a person hearing the scrub sound (C3), a designer on the title designs (C4), a real user following only the README and a signed Mac program (C5).

## Rounds

### Round 1 - make it correct

- Dropped frames in every render: cuts are now whole frames; picture, sound and join are three ffmpeg passes. 814 of 814 frames, picture 32.56 s, sound 32.56 s, same on repeat.
- Remotion browser timeout: caused by the office proxy; proxy variables are removed for engine processes. All three engines rendered the same edit; frames looked at.
- First real-browser run of the page; fixed the template length showing 0 and the logo used as a placeholder still.
- 23 unit tests and a 20-check UI walk-through written.
- Found by looking at frames of the final render: a 2.5 s hook title ran into the Day card. Fixed in `render.timeline`, with a test (24 tests).
- A project whose style was deleted now falls back to the default look (found while cleaning test data).
- Learn from a link: reference is deleted after measuring; a blocked site gives a plain message.
- Typing a name for a tuned preset keeps that name.
- Kept: v1 (2.35 -> 7.00).

### Round 2 - the judges' top fix that can be done without Juwen's footage

- All three judges asked for undo and per-cut playback on the board. Per-cut playback was already there (the evidence sheet was wrong about it; corrected in `hone/evidence-v2.md`). Added Undo (button and Ctrl+Z, 50 steps, autosaved) and three UI checks: undo, Ctrl+Z, a cut plays in place.
- Checked: 24 unit tests passed; UI walk-through 23 of 23 in Edge, no console errors.
- Kept: v2 (7.00 -> 7.20; C3 went 7 -> 8, nothing went down).

### Round 3 - real camera files, style match, phone version, public

- Real camera files: eight Sony ILCE-6100 4K XAVC S clips (3840x2160, 23.976p). Six clips: 30 s preview (540x960) in 96 s. Eight clips: 30 s final (1080x1920 from the 4K originals) in 385 s, 714 frames at 24 fps, picture and sound both 29.75 s. Camera model, gamma and date are now read from the metadata inside the MP4 when there is no sidecar file.
- Two faults only real footage showed: 37 cuts in 30 s from six clips (now 25, thin-footage rule) and a 278 MB final (now 76.4 MB, bit-rate ceiling). Both have tests.
- Style match: reference frames kept, grade tuned toward the reference numbers on own clips, score shown (17 -> 37 of 100 on the sample; a numbers match, not a look-alike).
- Review Board: Redo (button, Ctrl+Y, Ctrl+Shift+Z), Shift+click trims one frame, phone file out and notes in with one Undo.
- Phone page (`phone/`), Android wrap (`android/`), CI, release and Pages workflows.
- A started cut that the board redraws before it plays no longer raises a page error (found by the UI walk-through under load).
- Checked: 30 unit tests, UI walk-through 32 of 32, phone walk-through 11 of 11, security audit clean in public mode.
- Not done this round: Juwen's own a6400 clips, real S-Log footage, a YouTube link, graded per-cut playback, richer title designs.
- Kept: v3, on the head-to-head vote (see Scores).

### Round 4 - everything round 3 called untested, run by automation

- A second workflow, `.github/workflows/field.yml` with `scripts/field.py`, runs what unit tests cannot show on GitHub's Windows, Mac and Linux machines: the download unzipped and used like a user would, the phone page in Safari's engine and the iOS Simulator, the Android app from the release page in an emulator, real camera files, real speech, a style learned from a link.
- Last full run, on 0.3.1 (48253089028), nine jobs green: Windows download 36 of 36, Mac download 36 of 36 in Chromium and 36 of 36 in Safari's engine, iPhone 11 of 11, Android 10 of 10, a6400 S-Log3 19 of 19, a6400 HLG 15 of 15, speech 9 of 9 with the quick setting (153 words) and 9 of 9 with the careful one (154 words), learn from a link 4 of 4 and the cut count 1 of 1. The Android job of that run first tested the 0.3.0 APK (0.3.1 was released minutes later); it was run again and the 0.3.1 APK passed 10 of 10 with the checksum from the release page and the version read back as 0.3.1.
- S-Log2 on the build computer: one 4K 24p clip from an a7S II, 11 of 11 after the fix below.
- Five faults that only real machines and real recordings showed, all fixed with tests:
  1. A talk cut could start in the middle of a sentence. A long sentence is now split at its last comma or breath, and the end of a sentence is never used without its beginning.
  2. A soft cut in a reference video was counted once per changing frame (456 cuts in ten minutes). Now 138, against 123 from ffmpeg's own scene detector.
  3. A web address in speech was split across caption lines. It is now one word.
  4. On iPhone, Save notes goes to the share sheet, which the phone test did not expect.
  5. An S-Log2 clip from an older Sony body was treated as a normal clip and stayed flat, because that body leaves the picture profile out of the XML. It is now also read from the camera's timed data track (tonal spread 119 -> 215 of 255, nothing clipped or crushed).
- Colour: the S-Log2, S-Log3 and HLG transforms were rewritten from an approximate curve to Sony's and the BT.2100 published formulas with the camera's own gamut. The maths is tested against the published grey and white levels, and ffmpeg's output against the maths.
- Review Board: a cut plays with its look (cropped and graded as the export shows it); a slider stops on any single frame from one second before the cut to one second after it, with one-frame steps and Start here / End here.
- Footage: how carefully speech is heard is chosen in the app (quick, careful, most careful, rough, off) and remembered by the project.
- Measured after the run: the quick and the careful transcript of the 60 s talk differ by one word. On that clear recording the careful setting was not better; harder sound was not tried.
- Checked: 44 unit tests locally and in CI on Windows and macOS; UI walk-through 36 of 36 in Edge; phone walk-through 11 of 11; the board screenshot `tests/ui/flow-3-board.png` looked at; security audit clean.
- Still wrong or missing after this round: YouTube refused GitHub's machines in every field run (sign-in wall); Juwen's own a6400 clips have not been through it; no person has held the devices; the style match is five numbers (38 of 100 on the sample) and nobody judged it by eye; the scrub shows the plain clip without sound; the title designs are unchanged.
- Kept: v4 (see Scores).

### Round 5 - what round 4 left open in the app itself (0.4.0 and 0.5.0)

- Review Board: the frame slider shows each frame with its look and plays about a tenth of a second of the sound where it stops (0.4.0). Two faults found by the walk-through and fixed: the page was never told which clips have sound, so the scrub sound did not play at all in the first build; the walk-through's own Undo check read the cut too early.
- Style match on nine numbers, the user's own graded frames shown under the reference, and a round trip that checks the match against a known look (0.4.0). The round trip found a real fault in 0.3.1: matching left the picture further from the look than no look at all (10.66 against 5.94 on real 4K clips), because film grain was read as colour and five numbers left exposure and split toning unmatched.
- Round trip after the fix (Delta E to the known look, no look -> after matching): real a6100 4K on the build computer 5.94 -> 2.15 and 9.92 -> 2.07; a6400 S-Log3 on GitHub 4.65 -> 3.26 to 3.29 and 10.76 -> 4.23 to 4.67; a6400 HLG 4.62 -> 2.56 to 2.57 and 10.79 -> 2.56 to 2.85 (three runs each).
- Titles (0.5.0): three designs (Rise, Plate, Typed), two caption designs (whole phrase, word being said), a day number that rolls on cards. Remotion composition and HyperFrames page rewritten; the built-in engine draws a plainer version of each. Word times from Whisper are kept with the cut list.
- The field workflow got a tenth job, `titles`: both optional engines are installed on a GitHub Windows machine, every design is rendered in every engine and the frames are measured. 46 of 46 on the first run (48285154314) and again in the full run. It can also run one job alone now.
- Full field run on the 0.5.0 code (48286221505): S-Log3 21 of 21, HLG 17 of 17, speech 10 of 10 with the quick and the careful setting, learn from a link 4 of 4, titles 46 of 46, Windows and Mac downloads 42 of 42, iPhone 11 of 11, Android 10 of 10 (the 0.4.0 APK; the 0.5.0 one after the release, see Ship).
- Checked: 53 unit tests in CI on Windows and macOS; the title sheets `tests/ui/titles-sheet.png` and `tests/ui/titles-moving.png` looked at once each; security audit clean. The full tests and the walk-through were not run on the build computer this round (it was at 100 % CPU); the 8 new tests that need no footage were.
- Still wrong or missing after this round: Juwen's own a6400 clips; YouTube; no person on the devices; the round trip is the best case and nobody compared a matched video with its reference by eye; nobody heard the scrub sound; the title designs are simple moves judged by me from two sheets, not by a designer and not next to a hand-made piece.

### Round 6 - the end of a clip (0.5.1)

- The field run on the released 0.5.0 (48296453898) passed everywhere except Android (8 of 10). That was the check, not the app: it waited for the word Drop, which is inside AirDrop on the first page, and read the first page as an empty list. It now waits for the buttons themselves; run 48297894398, 10 of 10 on the released 0.5.0 APK. Another program in the emulator logged a crash in that run, and the last check passed it under the name "no crash was logged"; it is now "no crash of this app was logged" and names the other program's crash.
- In the same run the quick speech setting heard 164 words where other runs heard 153. Reading the last words showed why: ten of them are not in the recording ("and it's going to be a big part of it"). Captions are made from that transcript; whether one of them was drawn in that run was not recorded (the run kept only the first twelve caption lines). One of seven runs of that setting did it; their word times were not recorded.
- First guard: words written faster than anyone talks, seven or more in a row, are left out (`unsayable` in `sunting/analyze.py`). Built from where ten words had to fit, tested on made-up times and on the fast real talk around them. It has not been seen catching a real case: the ending did not come back in 24 cuts.
- New field check `tail`: the talk cut at twelve lengths from 52 to 64 s, stored as AAC and read back, both settings, each compared with a longer cut. Its first run (48301729856) failed 25 of 26 on a second fault of the same family: with the cut inside the word understanding the quick setting wrote "research for scientists." (probability 0.3 and 0.0). The seven-word guard cannot see two words.
- Second guard: an unsure last word (under 0.5) that ends within 0.35 s of the end of the recording is left out (`cut_off`). Run 48303465489: 27 of 27; five words left out in 24 cuts, three not said there ("for scientists.", "unders...") and two that are the real word understanding with the cut 0.03 s after it. The check fails if a left-out word is said earlier than the last 0.35 s of the cut.
- Field run on the released 0.5.1 (48313874199), all ten jobs green: S-Log3 21 of 21, HLG 17 of 17, speech 10 of 10 twice (153 and 154 words), the end of a clip 27 of 27, learn from a link 4 of 4, titles 46 of 46, Windows and Mac downloads 42 of 42 three times, iPhone 11 of 11 with Safari opening the page, Android 10 of 10 on the 0.5.1 APK. In this run the last-word guard left out seven words in 24 cuts: four not said ("What?" at the end of the 60 s cut, "unders...", a lone dash, "that" for that's) and three real words that end in the last 0.35 s (or, and understanding twice). The footage artifacts of the run are deleted.
- Checked: 58 unit tests in CI on Windows and macOS (5 new ones, two of them built on the words and times of the field run); speech 10 of 10 with both settings on the new code (153 and 154 words); security audit clean.
- Still wrong or missing after this round: a wrong ending that Whisper is sure of, or fewer than seven squeezed words away from the end, is not caught; a real unsure word right at the end is lost; one English talk; the first guard never fired on a real case. Juwen's own a6400 clips, YouTube, and a person on the devices are as before.

### Round 7 - a whole card (0.5.2)

- Why: the judges' doubt on C1 was that the order of the edit, the weak shots and the retakes were shown by unit tests only, and the eight-clip run was from 0.2.0. So a new field check (`scripts/field.py card`, job `card` in `field.yml`) builds a card on a runner from real material: a public-domain talk in two clips (the second half said again in the second clip), three a6400 S-Log3 sample files, two shots spoiled on purpose (blur, darken).
- First run 48321117930 (21 of 25): three failures were the check's own. It named the second take C0002.MP4 and the camera file of that name overwrote it; and it listened 0.8 s from the last caption of a cut, past the end of the cut. Both fixed in the check. Not app faults.
- Run 48322999635 on the released planner (25 of 26): the failure is real. Four joins of two pieces of one clip in a row (b6-b7-b8 the same traffic light, b10-b11, b16-b17). I looked at the contact sheet of that run: three traffic lights side by side. Ninth fault.
- Fix: `planner.untangle` moves a plain shot of the same day between two pieces of one clip (nearest shot that lowers the count; hooks, closing shots, titled shots, talk and cards never move). Two new unit tests (60 in all), the first with the order the field run gave.
- Run 48324191634 on the branch: 26 of 26. No join left. 974 frames planned and in the file, sound 38.96 s = picture 38.96 s, sound under eight captions 0.00 s off (1 ms steps), likeness 0.67 to 0.81.
- Assumed: a jump between two pieces of one clip is worse than shots out of shooting order inside one day. No person judged that. Shots never move to another day.
- Not shown by this check: a retake said in other words (the second take is the same sound), a shot spoiled by a camera (the two were made with filters), more than one talk, a card of many days.
- Footage artifacts of the three runs deleted. The contact sheet downloaded to this PC was deleted after one look.

### Round 8 - an app with its own window (0.6.0, made on the MacBook Pro, not pushed)

Asked (Juwen, 2026-12-09, on the Mac): "make it an app, not local file, hone for this".

- Assumed: "an app, not local file" means a program that is opened like any other (its own window and icon, no terminal, no browser tab, no Python to install), not a zip of source files with a launcher. The editor stays local: the footage does not leave the computer.
- Assumed: the window is the system's own web view (pywebview) around the same local editor, and the packed program is made with PyInstaller with ffmpeg inside. A rewrite in a native toolkit would be a new product.
- Assumed: version 0.6.0.
- `sunting/desktop.py`: `python -m sunting app` opens the editor in its own window on a free port; closing the window stops the editor; 'choose a folder' is the window's own system dialog (inside a packed app there is no second Python for the tkinter one); what the editor prints goes to `sunting-app.log` in the data folder.
- `scripts/build_app.py`: Sunting.app (467 MB with Python, OpenCV, Whisper's runtime and ffmpeg; 186 MB as a .dmg) on a Mac, `Sunting\Sunting.exe` on Windows. Ad-hoc signed only.
- The window's smoke test could not ask the page what it shows: the page's content policy refuses injected script. The proof is taken on the server's side instead (only the page's own script knows the run's token).
- Checked on the Intel MacBook Pro (macOS 15.8.3, Python 3.14): the packed app started with an empty environment and a new data folder, drew the page in its window, found its packed ffmpeg and closed (smoke test); then, driven through its own editor: sample clips in 61 s, speech heard on 3 clips, 16 cuts planned, a 29.92 s 540x960 preview with 11 captions rendered in 199 s. Unit tests: 65 (60 of 0.5.2 plus 5 for the app).
- Found on the way: speech recognition failed on this Mac for want of onnxruntime (now optional), and the model mirror failed on certificates inside the packed app (now retried with certifi's list).
- Not done: the app is not built in CI and not on a release (the Mac's push account cannot change workflow files or push here); not built or opened on Windows or on an Apple-silicon Mac; not signed with a developer certificate or notarised; the walk-through (`tests/ui_flow.py`) was not run on this branch; nobody clicked through the window by hand; no council score (self-judged: no criterion of the frozen rubric moves, the score stays where round 7 left it).
- Next: `release.yml` builds `Sunting-macOS.dmg` (macos-latest and an Intel runner) and `Sunting-Windows-Setup.exe` (windows-latest) with `scripts/build_app.py`, starts each with `SUNTING_WINDOW_TEST`, and the README's Four versions table points at them instead of the zips.

### Round 9 - iPhone 15 Pro footage, on the public code (0.7.0, MacBook Pro)

Asked (Juwen, 2026-12-08, on the Mac): "make it also can receive iPhone 15 Pro". First built on 8 Dec on the old private history (branch mac-first-run, never pushed, and not pushable after the history was squashed). Done again here on top of public main.

- Assumed: "receive iPhone 15 Pro" means the editor reads video files recorded by an iPhone 15 Pro next to camera clips, not a phone app and not a wireless transfer.
- Assumed: Apple Log is inferred (Apple + ProRes + BT.2020 + no HDR tag), because no tag for it could be confirmed; the Footage page has a per-clip 'shot in' picker to correct it.
- Assumed: the source's tags (place, phone name) are private and never copied to proxies or renders.
- Assumed: a proxy is conformed to the nearest standard frame rate only when the clip's rate is variable; camera clips are untouched. A phone's colour space is read from the stream; a Sony clip keeps the sidecar's.
- HDR needed no new transform: an iPhone's HDR video is HLG in BT.2020, which `sunting/color.py` already converts exactly. Apple Log is one more decode function there (Apple's published curve) with the BT.2020 matrix.
- Checked on the Intel MacBook Pro (macOS 15.8.3, Python 3.14, ffmpeg 9.1): 79 unit tests (65 + 14 in `tests/test_iphone.py`); walk-through 42 of 42 and the phone Footage page 8 of 8 (`tests/ui_phone.py`), both in Chrome.
- Not shown: no clip from a real iPhone 15 Pro has gone through the editor. The test clips are test patterns carrying the phone's file properties; how real HDR and Apple Log footage looks is unchecked, and so is whether real Apple Log files are tagged the way the inference expects.
- No council score; self-judged, no criterion of the frozen rubric moves (it has none for which cameras are read).

### Round 10 - a short made-up ending (0.7.1; written on the Windows PC as 0.5.3 before 0.6.0 and 0.7.0 reached main)

- Why: the field run on the released 0.5.2 (48327754701 on main) was green on speech, 10 of 10, and its result was wrong. Reading the saved transcript: the quick setting heard 159 words and ended "used in research, and that's what you can do." The talk goes on "research, or understanding data". Tenth fault.
- The six made-up words sit in 0.44 s (59.31 to 59.75 s of 60.007 s) with probabilities 0.00, 0.27, 0.07, 0.14, 0.04 and 0.44. 0.5.2 left out only "do." (the last-word rule). The fast-words rule needs seven in a row; six got through. The second attempt of the same run gave the same 159 words.
- The check had passed with the fault in it. It held the ends of the twelve cuts against a longer cut, but not the ends of its own two whole-talk runs. Whether a made-up word was drawn as a caption was not recorded (the result file kept the first twelve captions only).
- Fix in the app: `analyze.made_up_ending` leaves out the last words of a recording when there are three or more, every one has a probability under 0.5, they end within 1 s of the end and they are written faster than anyone talks. Two new unit tests on the recorded words (62 in all).
- Fix in the check: `field.py tail --heard` holds both whole-talk runs against the longer cut; the result file keeps the speech setting and the last captions; the speech job prints its processor.
- Replay before any run: on the recorded words the new rule leaves out all six. Over the last words of 96 cuts written down by four earlier field runs (48327754701, 48313874199, 48303465489, 48301729856) it removes nothing. The new check finds five not-said words in the saved 0.5.2 quick result and none in the careful one.
- Runs on the branch: 48335007432 (AMD EPYC 7763) 29 of 29, quick 154 words, careful 153; 48337230899 (Intel Xeon Platinum 8370C) 29 of 29, quick 153 words, careful 154 with "or" left out; the twelve cuts left out seven words, six of them not said.
- Not shown: the new rule firing on a live run. The six words did not come back on the branch, so both runs were green without the rule doing anything. What Whisper writes at the end changes with the run and the machine. The proof of the rule is the recorded words and the replay.
- Assumed: three or more unsure words squeezed into the last second are never real talk. On the 96 recorded cut ends that holds. One English talk.
- Still not caught: a made-up ending Whisper is sure of, one of one or two words more than 0.35 s before the end, one given enough time, made-up words in the middle of a clip.

### Round 11 - the program without Python (0.8.0)

- Why: 0.6.0 made the editor an app with its own window, but only on the MacBook it was built on. The handoff listed as open: the packed app on Windows, on an Apple-silicon Mac, and in a release. Every download still needed Python on the computer.
- Built: `scripts/app_field.py` (standard library only) starts the packed program the way a double-click does, with every PYTHON variable removed and only the system folders on PATH, into a new data folder. By itself (the window reports what it loaded and closes) and with `doctor`, `demo`, `edit` after its name. 13 checks. `field.yml` has a job for it on Windows and macOS; `release.yml` builds `Sunting-Windows-App.zip`, runs the same check, and publishes only if it passes.
- In the app: the packed program is also the command line and writes to `sunting-app.log`; a fault in a packed command ends it with code 1 instead of a box; PowerShell by its full path; tones when no voice can be started; `core.PACKED_TOOLS` puts the packed ffmpeg before any other; `say` gives the sample clips a voice on a Mac. Three new tests (84).
- Run 48373812941 (Windows only; no Mac machine took the job): 10 of 12. Eleventh fault: `demo` stopped half way (no `powershell` on the short PATH) and the program waited 900 s in an error box. Speech 0 of 5 clips as a result.
- Run 48379308135: Windows 12 of 12. Mac 11 of 12: talk heard in 0 of 8 clips, because the sample clips never had a voice on a Mac (`speak` was Windows only; the Mac download's sample had the same gap and its field job did not look). Reading that job's `doctor` output showed the twelfth fault: ffmpeg was Homebrew's, not the one packed inside.
- Run 48381947245: 13 of 13 on both. Windows: zip 156 MB, 404 MB and 371 files unzipped, window in 6.1 s in Edge WebView2, ffmpeg fetched by the program, speech in 3 of 8 clips, 38.16 s video. Mac (macOS 26.7, arm64): 589 MB, Homebrew moved away for the check, ffmpeg from inside the app, window in 4.6 s, speech in 3 of 8 clips, 32.16 s video.
- Assumed: ffmpeg is not packed into the public Windows program. The build the app fetches is a GPL build; the program downloads it on its first start, as the zip with the launcher always has. Costs a download of about 100 MB on first start and means the first start needs the network.
- Assumed: no Mac app on the release. GitHub builds it for Apple silicon and Juwen's MacBook is Intel; it is signed ad hoc only, so a downloaded copy is stopped by Gatekeeper; and I did not check whether Homebrew's ffmpeg-full build may be passed on inside it. It is built and checked in the field workflow instead.
- Assumed: an unsigned Windows program is acceptable for now (SmartScreen: More info, Run anyway). A code-signing certificate costs money and needs Juwen's identity.
- Assumed: the release waits for the packed-program check. If that check fails (it needs the network for ffmpeg and the speech model), no download of that version is published until it is run again.
- Not shown: a computer with no Python at all (GitHub's machines have one; the program was started without it on PATH and brings its own). A person clicking through the window. The licences of the packed packages: their licence files are inside (33 files, 16 packages), but I did not go through what each asks of someone who passes the program on.

### Round 12 - the released program on a second computer (0.8.1)

- Why: the 0.8.0 program had only ever been started on GitHub's Windows machine. The one other Windows computer in reach is an office PC behind a proxy, so the released zip was downloaded there, compared with `SHA256SUMS.txt` and put through the same 13 checks.
- Result on released 0.8.0: 5 of 13. The window opened; ffmpeg never arrived, so `demo` and `edit` had nothing to work with. Thirteenth fault: every download failed with a certificate error. The proxy checks traffic with its own certificate, which is in the Windows list without the root above it; Python 3.12 (packed in the program) refuses that chain, Python 3.13 (what the launcher zip runs on, on this PC) accepts it. Fourteenth fault: the start page told the user to run a `python` command the packed program does not have, and did not change when the state did.
- Built: `core.certificate_lists()` and a retry in `core.open_url` on a certificate error only (system list accepting a certificate the system itself trusts, then the packed list; certificate and site name still checked in both). `doctor` and `engines` download through it. The start page shows "fetching ffmpeg", follows `/api/state` every 2 s and says when it is there or why not. `app_field.py` has a 14th check for that. `field.yml` keeps the branch build of the Windows program for one day so it can be started on another computer before a release. Ten new tests (94) and a browser walk of the start page (`tests/first_start_flow.py`, 9 checks, run by hand).
- Found while proving it with a real Python 3.12 on the office PC: the second try answered "Tunnel connection failed: 502". urllib rewrites a request it has sent through a proxy; each try now gets its own copy. After that: plain `urlopen` fails with the certificate error, `core.open_url` answers, ffmpeg and ffprobe arrive in about 19 s.
- The 14th check was wrong twice, and both times the check, not the app: it counted how often the page asked and raced with the download (run 48406784278, Windows 13 of 14), then the window report was written before the page had its first answer (run 48411044038, Windows 13 of 14). The window report now waits, at most 20 s, for what the page was last told. Run 48412648586: 14 of 14 on Windows (window 7.9 s, 38.16 s video) and on an Apple-silicon Mac (window 4.7 s, 28.96 s video).
- On the office PC with the branch build (artifact of run 48411044038): 14 of 14. Window and ffmpeg in 54.0 s, the page asked 8 times and was last told ready, `doctor` all ok, sample clips in 43 s, edit in 89.5 s, speech in 3 of 8 clips with the model fetched through the mirror, a 31.52 s video with picture and sound.
- Assumed: accepting a chain that ends in a certificate the system list holds, without the root above it, is right for a download helper. It is what Python 3.13 and the browsers on that PC already do, and the name of the site is still checked. Checking is never switched off, and there is no setting to do so.
- Assumed: the retry is for certificate errors only. A refused connection, a 404 or a timeout is reported as before.
- Assumed: one office PC stands for "behind a proxy". Other proxies (sign-in pages, blocked downloads) were not tried and may still stop the first start; the start page now says why.
- Not shown: the released 0.8.1 zip on that PC until it has been released (the proof before the release is the branch build). A computer with no Python at all. A person clicking through the window.

### Round 13 - the released 0.8.1 on the office PC, and a window that stayed empty (0.8.2)

- Why: Round 12 ended with the branch build proven on the office PC, not the released zip. So the released 0.8.1 `Sunting-Windows-App.zip` was downloaded there (156,407,537 bytes, same SHA-256 as `SHA256SUMS.txt`) and put through the 14 checks.
- Result: 12 of 14. Everything 0.8.1 was made for passed: ffmpeg fetched by the program (the first download came in damaged, the program started over by itself), `doctor` all ok, sample clips in 50.8 s, edit in 92.7 s, speech in 3 of 8 clips, a 34.72 s video with picture and sound. The two failures are one event: the window opened and its page never called the editor in the 352.5 s the program ran. The window report said `Main window failed to start`, which is pywebview's wording for a page that did not finish loading within 20 s. Nothing else was in the log, because pywebview's own messages went nowhere in a packed program.
- Tried to make it happen again, same program, same PC: second start with ffmpeg in place, window in 6.4 s. New data folder, window and fetch in 26.7 s, the page asked 9 times and was told ready. New data folder with 30 MB of zeros in place of the partial download (so the first archive is damaged and the fetch starts over, as in the failed run): 47.5 s, the page asked 20 times and was told ready. With the branch build an hour earlier: 54.0 s. One empty window in five starts; cause not found. The server side holds nothing that could keep a page from loading, so it is on the side of the window's browser engine (WebView2) on that PC at that moment.
- Built, because the cause is unknown and the effect is the worst one a first start can have: `desktop.watch_window`. No call from the page 25 s after the start: `window.load_url` again. None after 25 s more: the editor is opened in the browser and the window's title says so. `hear_the_window` sends pywebview's messages to the log. The window report has a `window` field (`window`, `reloaded`, `browser`); `app_field.py` fails its window check when the browser had to stand in, and says when a second load was needed. Five new tests (99).
- Tried with a real WebView2 window on the office PC (`check\watcher_probe.py`, the source run with Python 3.13, patience 6 s): a window opened on an empty page was told to load the editor and did (state `reloaded`, the page called `/api/state`); a window that refuses `load_url` led to the browser step and got the new title. The browser was a stand-in list there, so no tab opened.
- Assumed: 25 s is long enough for a slow first start (the slowest window seen so far took 7.9 s on GitHub's machines and 6.4 s on the office PC without a fetch) and short enough that nobody has closed the program yet. A second load of a page that was about to appear costs a flicker. On a PC that needs more than 50 s to draw the window, a browser tab opens as well; both show the same editor.
- Assumed: opening the browser is right when the window fails, although the program was made so that no browser tab is needed. An editor in a tab is better than an empty window, and the launcher zip has always worked that way.
- Not shown: that the second load or the browser step would have rescued the one real case; it was not seen again. The step that really opens the default browser from the packed program. The cause.

### Round 14 - the Mac program on the release (0.9.0)

- Why: the handoff from the MacBook asked for it, and Handoff item 7 listed "the Mac program in a release" as open. Three things had kept it off: the build ran on one kind of Mac only, it was not signed, and nobody had checked whether Homebrew's ffmpeg may be passed on inside it.
- Both kinds of Mac: GitHub has an Intel Mac machine (`macos-15-intel`), so the release builds `Sunting-macOS-Intel.dmg` there and `Sunting-macOS-AppleSilicon.dmg` on `macos-15`. Not `macos-latest`: the first run built on macOS 26, and an app made of Homebrew's libraries needs the macOS it was built on or newer. Built on 15, both open on 15 and newer; the app's own sheet says so and the check reads it.
- Signing: not done, there is no Apple developer certificate. The app has the seal every app gets when it is built (ad hoc). The check opens the disk image, copies the app out and asks macOS whether the seal is whole (`codesign --verify --deep --strict`: valid), because a broken seal is what makes macOS call a downloaded app damaged. macOS's own check (`spctl`) answers `rejected` on both, as expected without a certificate. On macOS 15 right-click and Open no longer gets past that; the way is System Settings, Privacy & Security, Open Anyway, and the README and the release notes say that.
- ffmpeg inside: Homebrew's `ffmpeg-full`, built with `--enable-gpl --enable-version3`, so the GNU General Public License, version 3 or later. Sunting starts it as a program of its own and does not link it, so Sunting stays MIT; passing the program on asks for its licence text and for its source, or where to get it. `build_app.py` writes that into `Contents/Resources/ffmpeg-licences`: the licence ffmpeg prints, its build settings, and for each of the 103 libraries Homebrew lists the version that is installed, the licence, the source link of Homebrew's recipe and the licence files from Homebrew's package. Three had no licence file there; for glib and leptonica the files are now taken from the source archive, `ca-certificates` (a list of certificates) has none. On the Intel machine one library (`little-cms2`) was installed in another version than the recipe's link is for; the sheet says so. Assumed: naming Homebrew's recipe and the upstream archive is enough as "where the source is". My reading, not a lawyer's.
- The sixteenth fault: runs 48449129984, 48451732499 and 48453854777 were green with a window that took 38 to 43 s on both Macs. A second and a third start were added to tell a first-start cost from an every-start cost: every start. The check was taught to say when the app's log first grows: after 35 to 36 s. Run 48456488007 tried the causes I had guessed (the disk image, the minimum macOS in the app, Homebrew being away): 38 to 40 s with each. The same run sampled the waiting program (`sample`), and the whole 8 s of the sample were in `gethostbyaddr`, called from `socket.getfqdn("127.0.0.1")` in the start of Python's own `HTTPServer`; that call alone took 35.0 s on that machine. `QuietServer.server_bind` now binds without it. Run 48458785270: own code after 0.8 s and gone after 4.7 s on the Apple-silicon machine, three times; 13.4 s, 4.8 s and 4.8 s on the Intel one.
- Result (run 48458785270, the last before the docs): Windows 14 of 14, window in 7.1 s. Apple-silicon Mac, macOS 15.8.2: 15 of 15, disk image 146,869,941 bytes, app 595 MB in 763 files, ffmpeg 9.1, a 34.36 s video. Intel Mac, macOS 15.7.9: 15 of 15, disk image 188,758,355 bytes, app 978 MB in 774 files, ffmpeg 9.0.1, a 30.16 s video. One new test (100).
- The release: a `mac` job for each kind builds, opens the image, runs the 15 checks and hands the image on; a last job adds the images, their checksums and a paragraph of the release notes after the other downloads are out, so a Mac that GitHub is slow to hand out (it has happened in most releases) does not hold back Windows and Android. If one kind fails, the other is still added and the notes name the missing one.
- Not shown: either image on a Mac of someone's own; what macOS says to an image that came through a browser (the build machine made its own, so it carries no mark of a download); the Intel image on the MacBook Pro of Round 8 (asked of that MacBook by handoff); why the lookup is slow on GitHub's machines on some starts and not on others (one start in run 48451732499 took 8.8 s, the next 38.1 s). The tests were run on GitHub's machines only: the Windows PC this was written on was over its load limit, so nothing but one new test was run there.

## Security

`secure.py audit --dir . --name juw12/sunting` (public mode): clean, 69 files, 2026-12-09, run again on 0.3.1, on 0.4.0, on the 0.5.0 tree, on the 0.5.1 tree, on the 0.5.3 tree, on the 0.7.1 tree (75 files there), on the 0.8.0 tree (77 files) and on the 0.8.1, 0.8.2 and 0.9.0 trees (79 files). `secure.py settings`: ok.

## Ship

Done on 2026-12-09, each line checked after the push:

- Repo: https://github.com/juw12/sunting is public. History was squashed before going public (`a7e40c6` Sunting 0.2.0). Later commits: `13f369c` 0.3.0, `62e70e8` (tag v0.3.0), `0d38b05` Dependabot actions bump (#4), `65d5827` (tag v0.3.1). The old private history is kept only in a local backup.
- Tests in CI: 44 tests pass on windows-latest and macos-latest (run 48253073052).
- Release v0.3.1 (run 48253082203) holds `Sunting-Windows.zip`, `Sunting-macOS.zip`, `Sunting-android.apk` and `SHA256SUMS.txt`. v0.2.0 and v0.3.0 are still on the release page.
- Field checks: run 48253089028 on 0.3.1, all nine jobs green; the Android job run again against the 0.3.1 APK, 10 of 10. The earlier run on 0.3.0 was 48248864713.
- Phone page: https://juw12.github.io/sunting/ answers 200, installs to the home screen, opens the sample file (page run 48253072714).
- Four-versions gate (`platforms.py`): pass on v0.3.1. All four are published and named in the README. The gate's own run ledger has no entry for them (it only starts `.exe` files, and the download is a launcher script); the field workflow is what shows each one was run.
- Repo settings (`secure.py settings`): secret scanning, push protection, private vulnerability reporting and the main-branch rule (no force-push, no delete) are on. Dependabot alerts: 0 open.
- Profile README (juw12/juw12): Sunting listed under "Creator tools, media and research" (commit `a38d255`; the line now says 44 tests and names the field checks, commit `074a0e7`). The profile's own Featured check fails for a reason that has nothing to do with Sunting (it wants Talos swapped in for Twin).
- Portfolio: card art `91badc2` (juw12/portfolio), catalogue entry `9ddfbde` (juw12/projects), one sync-cards run (48215769196) succeeded; the card is on https://juwenlie.pages.dev/. That run opens a Substack draft issue as it always does. The catalogue text now says 44 tests (`d2a860c`); the card picks it up on the next scheduled sync, which I did not start by hand.
- Landing page: https://juw12.github.io/p/sunting/ is live (commit `df79a18` in juw12/juw12.github.io), design and page gates pass. Not republished for 0.3.1 (the built page did not change).
- Local copy for daily use: `E:\Projects\sunting` on 0.3.1, `doctor` all ok, started from the desktop shortcut.

After 0.3.1, on 2026-12-09:

- 0.4.0: pull request #5 (branch `round-5`), squashed to `b90fa54`, tag v0.4.0. Tests on both systems: run 48279153984. Phone page: run 48279154110. Release with the Windows and Mac downloads, the APK and `SHA256SUMS.txt`: run 48280180333. Field checks on main: run 48281178815, all nine jobs green, the Android job on the released 0.4.0 APK.
- 0.5.0: pull request #6 (branch `titles`). Title designs alone: field run 48285154314, 46 of 46. Every field job on the branch: run 48286221505. The Android job in that run used the released 0.4.0 APK, because 0.5.0 was not released yet.
- In run 48286221505 the iOS Simulator refused to open the page five times and opened it on the sixth try; the screenshot shows the page in Safari. The step did not check this itself, so a run where Safari never opened would also have been green. It now fails unless Safari reports the page opened.
- 0.5.0 shipped: pull request #6 squashed to `16a9a6a`, tag v0.5.0. Tests on both systems, 53 tests: run 48295226490. Phone page: run 48295226376. Release with the Windows and Mac downloads, the APK and `SHA256SUMS.txt`: run 48295271961. Field checks on main: run 48296453898, nine jobs green and Android 8 of 10 for the reason in Round 6; Android again on the same APK: run 48297894398, 10 of 10. Run 48286221505 on the branch is shown as cancelled although every job reported its result: I started another run on the same branch while its last job was closing down, and a second run on a branch cancels the first.
- 0.5.1: pull request #7 (branch `after-0.5.0`), squashed to `761e786`, tag v0.5.1. Speech and end-of-a-clip checks on the branch: run 48301729856 (25 of 26, the fault described in Round 6) and run 48303465489 (27 of 27); Android on the branch: run 48305231579, 10 of 10. Tests on both systems, 58 tests: run 48309047485. Phone page: run 48309047173. Release with the Windows and Mac downloads, the APK and `SHA256SUMS.txt`: run 48309159563. Its first attempt stopped because no GitHub Mac machine picked up the test job within 15 minutes (GitHub cancelled it, nothing ran); the same job passed when started again. Field checks on main: run 48313874199, all ten jobs green.
- After 0.5.1: profile README says 58 tests (juw12/juw12 `f8d4972`), catalogue text too (juw12/projects `c3896a0`); their workflows succeeded. `E:\Projects\sunting` is on `761e786`, `doctor` all ok. This file and the README were brought up to the released run by a docs-only pull request (#8); it also takes back a sentence of the 0.5.1 changelog that said the made-up words became captions, which was not recorded.
- 0.5.1 docs: pull request #8 squashed to `60ebd55` (tests on the pull request: run 48317659305; on main: run 48318839004).
- 0.5.2: pull request #9 (branch `whole-card`), squashed to `5ff2ad3`, tag v0.5.2. Whole-card check on the branch: runs 48321117930, 48322999635 and 48324191634 (Round 7). Tests on the pull request, 60 tests on both systems: run 48326489115. Tests on main: run 48327608169 (the Mac job was cancelled once for want of a machine and passed when started again). Phone page: run 48327608332. Release: run 48327718357. Field checks on main: run 48327754701. All eleven jobs green over its four attempts; the Android job of the first attempt started before the release had finished and tested the 0.5.1 APK, the second attempt tested 0.5.2 (10 of 10). The iPhone job was not taken by a GitHub Mac machine within 15 minutes in the first three attempts and ran on the fourth (11 of 11). Footage artifacts of the run deleted. The speech job was green with a wrong result (Round 8).
- The made-up-ending fix was first written as 0.5.3 on branch `made-up-ending` (pull request #12): speech and end-of-a-clip checks on the branch, runs 48335007432 and 48337230899 (Round 10); tests on the pull request, 62 tests on both systems, run 48342562225 (the Mac job was cancelled once for want of a machine). While that ran, 0.7.0 reached main from the MacBook, so the same four commits were put on top of 0.7.0 as 0.7.1 (branch `made-up-ending-0.7.1`): only the version files and the two changelogs conflicted; `analyze.py` merged by itself.
- 0.6.0 and 0.7.0 came from Juwen's MacBook, not from this run: pull request #10 (the editor in its own window) was closed and its commit went in with #11 (iPhone 15 Pro footage), squashed to `1a9fa2b` on main at 16:05 UTC. Tests on main, 79 tests on both systems: run 48344589555. Neither was tagged or released when this was written, and no field run had been made on them. I did not write or review that code.
- 0.7.1: pull request #13 (branch `made-up-ending-0.7.1`), squashed to `f654295`, tag v0.7.1. Tests on the pull request, 81 tests on both systems: run 48348280302. Speech and end-of-a-clip checks on the branch: run 48348418069. Tests on main: run 48359158729. Phone page: run 48359158766 (started again once). Release: run 48359223142, green on the third attempt (the Mac test job was cancelled twice for want of a machine). Field checks on main: run 48369018346, all eleven jobs green over four attempts; the Mac job with Safari's engine was taken by a Mac machine only on the fourth. Footage artifacts of the run deleted.
- 0.8.0: pull request #14 (branch `packed-app`). Packed-program check on the branch: run 48373812941 (Windows 10 of 12, the eleventh fault), run 48379308135 (Windows 12 of 12, Mac 11 of 12, the twelfth fault), run 48381947245 (13 of 13 on Windows and on an Apple-silicon Mac). Tests on the pull request: run 48385463923 was cancelled by the next push while its Mac job ran; run 48387835203 failed on the Mac, 83 of 84. The failing test was mine, not the app: it took PowerShell away and expected no voice, and on a Mac the voice is `say` (new in this version), so the Mac spoke. The test now stops whichever voice program the system has from starting, on every system, and still starts a missing PowerShell for real on Windows. Council on the v6 sheet: three score runs and one pair run, see Scores. Tests on the pull request after that, 84 tests on both systems: run 48395311631.
- 0.8.0 shipped: pull request #14 squashed to `f9ae6f3`, tag v0.8.0. Tests on main: run 48398333430. Phone page: run 48398333404. Release: run 48398416158, green on its first attempt, five downloads (`Sunting-Windows-App.zip`, `Sunting-Windows.zip`, `Sunting-macOS.zip`, `Sunting-android.apk`, `SHA256SUMS.txt`). Field checks on main: run 48400954383, all thirteen jobs green; the iPhone job was not taken by a Mac machine on the first attempt and ran on the second. Footage artifacts of the run deleted.
- 0.8.1: pull request #15 (branch `first-start`). Tests on the pull request: run 48406788672 (93 tests then), run 48412651522 (94 on Windows; 93 and 1 skipped on the Mac). Packed-program check on the branch: runs 48406784278, 48411044038 and 48412648586 (Round 12). The branch build on the office PC: 14 of 14. Docs commit `721e081`, tests on the pull request again: run 48414368612.
- 0.8.1 shipped: pull request #15 squashed to `4f950ed`, tag v0.8.1. Tests on main: run 48415511180. Phone page: run 48415511266 (the live `sw.js` says `sunting-phone-0.8.1`). Release: run 48415603461, green on its first attempt, five downloads. Field checks on main: run 48417146853, all thirteen jobs green on the first attempt (packed program 14 of 14 on Windows, window in 6.3 s, and on the Mac, 6.8 s). Footage artifacts of the run deleted. The released zip on the office PC: 12 of 14 (Round 13). Profile README (juw12/juw12 `ac0195e`) and catalogue (juw12/projects `16b1144`) say 94 tests and name the Windows program.
- 0.8.2 shipped: pull request #16 (branch `empty-window`) squashed to `f16a400`, tag v0.8.2. Tests on the pull request: run 48420905307 (99 on Windows; 98 and 1 skipped on the Mac). Packed-program check on the branch: run 48420898127, 14 of 14 on Windows and on the Mac. Tests on main: run 48422475463. Phone page: run 48422475388 (the live `sw.js` says `sunting-phone-0.8.2`). Release: run 48422503028, green on its first attempt, five downloads. The released `Sunting-Windows-App.zip` on the office PC (156,410,123 bytes, same SHA-256 as `SHA256SUMS.txt`): 14 of 14, window and ffmpeg in 61.3 s, window state `window`, sample clips in 55.7 s, edit in 111.3 s, speech in 3 of 8 clips, a 33.12 s video. Field checks on main: run 48424580172, all thirteen jobs green on the first attempt (packed program 14 of 14 on Windows, window in 7.7 s, and on the Mac, 8.4 s). Footage artifacts of the run deleted. Profile README (juw12/juw12 `0a01113`) and catalogue (juw12/projects `cbf7587`) say 99 tests; their workflows succeeded. `E:\Projects\sunting` is on `f16a400`, `doctor` all ok. This paragraph and the README lines about the released 0.8.2 came in with a docs-only pull request (#17).

Not done: no Product Hunt or other launch post, no demo video.

## Stop

Stopped: needs Juwen for his own a6400 card. Everything that automation could reach was run; the score is 7.33 (mean of three council runs on v6, which covers 0.5.1 to 0.8.0; 0.8.1, 0.8.2 and 0.9.0 were not put before the council), under the rubric's 9.0, and the queue is not empty; see Handoff.

## Handoff

Open items, in the order I would do them:

1. Run Juwen's own a6400 clips, with his own speech, through the whole pipeline and count how many cuts he has to fix on the board. No a6400 clip of his is on this computer. This is the judges' top fix for C1.
2. Learn a style from a YouTube link on a home connection. YouTube asked GitHub's machines to sign in on every field run and is blocked at the office. A downloaded file and other video links work.
3. A person opens the app on a Mac, installs the APK on a phone, adds the phone page to an iPhone home screen. Automation has done each of these; nobody has held the device.
4. Someone who has not seen the app installs it from the README alone (the judges' top fix for C5).
5. Style match judged by eye on a real reference. It now uses nine numbers and a round-trip check, but the round trip is the best case (the same clips, the app's own sliders).
6. A person listens to the sound while scrubbing and looks at the three title designs next to a hand-made piece. Both are in the app and checked by automation; nobody has judged them.
7. (Done from the MacBook on 9 Dec as 0.6.0 and 0.7.0, pull request #11, on top of the public main. Since 0.8.0 the packed program is built and checked on Windows and on an Apple-silicon Mac, and the Windows one is a release download. Since 0.8.1 the Windows program was also started on one office PC behind a proxy, where the released 0.8.0 could not fetch ffmpeg. Since 0.9.0 the Mac program is a release download for both kinds of Mac (Round 14). Still open: a real iPhone 15 Pro clip, the released Mac program opened on a real Mac (asked of the MacBook by handoff), signing either program, the Windows program on a PC that has no Python at all, the program behind other proxies, and why its window stayed empty once in five starts on the office PC (since 0.8.2 it loads again, then opens the browser, and pywebview's messages are in the log). The text below is the item as it stood.) Bring over the work that exists only on Juwen's MacBook Pro (a branch made on 8 Dec from the old private history, never pushed): iPhone 15 Pro footage (HDR tone-down, Apple Log, rotation, variable frame rate, place tags stripped), speech recognition without onnxruntime on an Intel Mac with Python 3.14, Mac title fonts. It has to be rebased onto the public main and looked through for private details first; pushing the branch as it is would put the old private history into the public repo. Until then the public download may not install speech recognition on that Mac.
8. The cut planner is a set of rules, not a language model. A model-backed planner is a possible later step, not a promise.
9. Words nobody said: check the two guards on other voices, languages and noisy sound, and on a clip that really ends in a made-up run (it came up in three of eleven whole-talk runs and neither rule has been seen catching one live; the 0.7.1 rule was tested on the recorded words). A wrong ending Whisper is sure of still gets through, and so do made-up words in the middle of a clip.

Things to know: the judges read evidence sheets and screenshots, not the running app. S-Log2 was checked on one a7S II clip, not on an a6400. The careful speech settings work but were not better on the one clear recording tried; the word count of the quick setting moved between 153 and 164 from run to run, and the extra words were made up. `Sunting-Windows.zip` and `Sunting-macOS.zip` need Python installed; `Sunting-Windows-App.zip` (since 0.8.0) does not, but it is unsigned, needs Edge WebView2 and fetches ffmpeg on its first start. The two Mac disk images (since 0.9.0) need macOS 15 or newer, are unsigned, and carry Homebrew's GPL build of ffmpeg with its papers; a newer Homebrew ffmpeg changes what is inside the next release without any change here. The Android signing key is kept outside the repo on Juwen's own disk (`E:\Sunting\keys`); losing it means future APKs cannot update the installed one. The squashed-away private commits may stay reachable on GitHub by their full hash until GitHub cleans them up.
