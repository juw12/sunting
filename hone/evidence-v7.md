# Sunting v7 (after rounds 12 to 15) - evidence sheet

Measured on 2026-12-09 and 2026-12-10, versions 0.8.1 to 0.10.0. As before, the unit tests run in CI on every change and the field workflow (`field.yml`, fourteen jobs now) runs on GitHub's Windows, macOS and Linux machines. New in these rounds: the released Windows program was also run on a second real computer, an office PC behind a proxy, and that is where three of the five new faults showed. Two images come with this sheet: the Review Board and the sheet of title designs. The board has one new number on it since v6 ("changed by you"); the title designs did not change. 0.9.0 (the Mac program as a download) was written in another session and is in the released code; I did not write it, and what is said about it here is from its own changelog and from the field run below.

## Gates

- G1 Unit tests: 105 passed, 0 failed, in CI on windows-latest; 103 passed and 2 skipped on macos-latest, the two being about the Windows download of ffmpeg (84 on v6). Run 48469215967. Not run in full on the build computer.
- G2 UI walk-through: 46 of 46 checks, no console errors, no failed requests, in Chromium on GitHub's Windows machine and in Chromium and WebKit on its Mac (42 on v6). Run 48469245404.
- G2b Phone page walk-through: 11 of 11 in WebKit with an iPhone profile, and the page opens in Safari in the iOS Simulator.
- G3 Frame-exact, on the whole card of real files: 654 frames planned and 654 in the file, sound and picture both 26.160 s.
- G4 Security audit: `secure.py audit` public mode clean (79 files, 0 allowed) on the 0.10.0 tree.
- G5 Local only: unchanged. Footage stays on the computer; the server listens on 127.0.0.1 with a per-run token.

## What changed since v6

The v6 judges' top fix for C1 was the same in all three runs: nobody has counted how many cuts of a first cut an editor would change. Their top fix for C5 was that the program had been started on GitHub's machines only. Rounds 12 to 15 worked on those two.

### The Windows program on a second real computer (C5), 0.8.1 and 0.8.2

- The released 0.8.0 program on the office PC: 5 of 13 checks. The window loaded, but ffmpeg never arrived, so nothing could be edited. Thirteenth fault: the Python inside the program (3.12) refused every download over a certificate that Python 3.13, which the tests run on, accepts. Fourteenth fault: the start page told the user to run a Python command in a program that has no Python, with both buttons off, and stayed that way. Both fixed in 0.8.1; the released 0.8.1 fetched ffmpeg there, heard speech in 3 of 8 sample clips and wrote a 34.72 s video.
- The released 0.8.1 on that PC: 12 of 14. The window opened and its page never loaded, for the whole 350 s, and nothing said why. Four more starts of the same program loaded (6.4 s, 26.7 s, 47.5 s). The cause is not known. Fixed in 0.8.2 by what the program does about it: if the page has not called the editor after 25 s the window loads it again, after 25 s more the editor is opened in the browser and the window's title says so; what the window engine reports goes to the log.
- The released 0.8.2 on that PC: 14 of 14, then 12 more starts, each into a new data folder: 12 of 12 loaded in the window with no reload and no browser. Eleven took 6.4 to 13.9 s. One took 126.8 s with nothing on the screen for about two minutes; the cause is not known. Since 0.10.0 the log says when each step of the start happened, so the next slow start says where the time went.

### The step that opens the browser, really run (C5), 0.10.0

0.8.2 left that step untried. In 0.10.0 it was run two ways.

- With the released 0.8.2 on the office PC: the window was started so that its engine could reach nothing; the program loaded it again after 25 s, opened the editor in the default browser, the browser's page called the editor and the report said `browser`. 56.3 s.
- A 15th check of the packed program on Windows does it on every field run and every release: the window gets an engine folder with nothing in it, so the engine cannot start. The program writes the engine's error to the log, loads again after 25 s, then opens the editor in the browser. 15 of 15 on GitHub's Windows machine (run 48469245404, 74.2 s) and on the office PC (112.8 s there, while the PC was busy).
- It took three tries to build that check. Cutting the window off from the network, which emptied it on the office PC, did not empty it on GitHub's machine; why is not known.

### A first start that would have stayed on "Starting Sunting…" (C5), 0.10.0

- Seventeenth fault, found by the 14th check on the last full run before the release (run 48465664601: 14 of 15 on GitHub's Windows machine, every other job green). On a first start the program fetches ffmpeg while the window loads. This time the page asked its first question 3.2 s after the start, while `ffmpeg.exe` was being written. The program tried to start the half-written file, Windows refused, the page got an error for an answer and asked nothing after that. A page left like that never draws.
- The check had passed on every run before, on GitHub's machines and on the office PC. It is rare, and it is exactly the first start a new user sees.
- Fixed three ways: ffmpeg is written under another name and gets its own when it is whole; a tool that cannot be started this moment is an answer, not an error; the page asks its first question again, six times in 7.5 s, then says what is wrong instead of staying empty. Two unit tests, and the walk-through now refuses the page's first question twice and wants the start page drawn (the 46th check, green in all three browsers).
- After the fix, run 48469245404: 15 of 15, the page loaded 4.3 s after the start and was last told that everything is ready.
- What the page showed on GitHub's machine was not seen. It is read from the program's report (one call from the page, nothing told to it) and from starting a program that is still being written on the build computer, which Windows refuses. One green run after the fix does not show a rare fault gone; the unit tests and the 46th check hold the three changes.

### The Mac program as a download (C5), 0.9.0, from another session

- The release holds `Sunting-macOS-AppleSilicon.dmg` and `Sunting-macOS-Intel.dmg`: Python and ffmpeg inside, macOS 15 or newer, not signed. Each is built on a GitHub Mac of its kind, copied out of the disk image the way a user does, and put through 15 checks with Homebrew moved away. In run 48469245404: 15 of 15 on the Apple-silicon machine (three starts, page loaded after 3.9 s, 1.9 s and 3.1 s) and 15 of 15 on the Intel one (5.8 s, 2.2 s and 2.2 s).
- Sixteenth fault, found by that session: the app took about 40 s to start on GitHub's macOS 15 machines, 35 s of it in a name lookup for 127.0.0.1 that nothing uses. Fixed; the window then loaded in under 5 s.
- Nobody has opened either disk image on a Mac of their own.

### Counting what is changed after the first cut (C1), 0.10.0

- The editor keeps its own first cut of every edit and counts what is changed after it: beats dropped, added, swapped for another take, trimmed, reworded and moved. One cut counts once. Marks and notes are not changes.
- The number is on the Review Board ("changed by you", follows every save), on the Export page, on each finished video in the list, in `changes` of the project API and in `fixes` of each render record. Three new unit tests and three new checks in the walk-through.
- It is a count, not a judgement, and no person's edit has been counted with it. It exists so that the first real edit from an a6400 card gives the number C1 asks for.

### A stand-in count, and what it changed in the planner (C1), 0.10.0

Until a person does that, the first cut of the whole card (two takes of a public-domain talk, three a6400 S-Log3 sample files, two shots spoiled on purpose) was put before two language models that were asked to act as an editor and to name the cuts they would change. They get the cut list, the words and one still per cut. They cannot hear it or watch it move. A third model timed out every time.

| First cut of the test card | Length, cuts | Model A would change | Model B would change |
| --- | --- | --- | --- |
| 0.9.0 | 38.96 s, 18 | 9 | 11 |
| shots only between thoughts | 29.4 s, 12 | 8 | 6 |
| and a shot seen before comes back once at most (0.10.0) | 26.2 s, 10 | 4 | 3 |

- What both named on the 0.9.0 cut: three shots stood between a question and its answer, three more in the middle of the answer and three more after the talk had ended, all pieces of the same three clips.
- So the planner puts shots between thoughts now (where the speaker changes clip or stops for more than 1.5 s, never between a sentence and the one that follows straight on), the length asked for is a ceiling and not a number to fill, and a shot the video has shown already comes back once between two thoughts at most. A unit test and a check of the whole card hold that.
- The cost: a card with few shots gives a shorter video than its target, 26.2 s for a target of 40 s here.
- What both still name on the 0.10.0 cut: the one shot between the two takes, street shots as the opening of a talk about science (that is how the test card was put together), and a weak closing shot.
- How far to trust it: single runs; counts move by one or two from run to run, and one model gave 7 and then 11 for the same first cut. My first sheets cut the words off at 70 letters and the models read that as cuts in mid-word, so those counts (9 and 7 of 18 before and after) were thrown away and are not in the table. One card, two models, no editor.

### Checks that were wrong themselves, and said so

- The first two tries of the 15th check passed on the office PC and failed on GitHub's machine: the fault they put in did not empty the window there. The check now takes the engine itself away.
- The 14th check waits 20 s for the page to be told something. I had written that wait for a slow first answer; what it caught was an answer that never came. It was right for a reason I had not thought of.
- The sheets for the model count cut words short (above).

## Still true from v6, and run again on 0.10.0

Run 48469245404, all fourteen jobs green on the first attempt:

- Whole card: 28 of 28 (weak shots left out, the second take used, no line said twice, frame-exact; under eight captions the video plays the sound of their own words, furthest off 0.04 s).
- Real a6400 S-Log3 and HLG camera files to a cut: 22 of 22 and 18 of 18.
- Real speech with both settings, and the end of a clip at twelve lengths: 49 of 49.
- Titles: 46 of 46, three designs in three engines.
- Learn a style from a video link: 5 of 5 on a Creative Commons film; the YouTube link asked for a sign-in again and is reported as not verified.
- The released Android APK (0.9.0, the newest one released) 10 of 10 in an emulator; the phone page 11 of 11 in WebKit and opened in Safari in the iOS Simulator.
- Review Board (C3): reason on each cut, good / fix / drop, reorder, trim, swap shot, caption and title editing, autosave, undo, plays each cut in place, frame slider with the look and the sound; now with the count of changes.
- Style match (C2), unchanged since v5: nine numbers learned from a reference; round trip on real a6400 clips, Delta E to the known look S-Log3 4.65 -> 3.29 and 10.76 -> 4.23, HLG 4.62 -> 2.56 and 10.79 -> 2.85.

## Known limits (not hidden)

- Juwen's own a6400 clips have still not been through it; no clip of his is on the build computer. The count of changes has never been run by a person. The model count is a stand-in on one test card and says nothing an editor's count would not say better.
- The thought rule and the ceiling were tried on one made-up case in a unit test and on one card. Nobody who makes videos has judged whether a 26 s video for a 40 s target is the right trade.
- The rules for made-up endings are as in v6; nothing new was done there.
- The style match was not compared with a real reference by eye; the round trip is the best case. Nothing changed in C2 or C4 since v6.
- The title designs are the three from v5. No designer judged them.
- The Windows program is not signed, needs Edge WebView2, downloads ffmpeg on its first start, and was started on GitHub's machines and on one office PC, which both have Python installed though not on the program's PATH. The empty window of 0.8.1 and the 126.8 s start of 0.8.2 are not explained. On a loaded PC about 180 s once passed before the program's first log line, and nothing is on the screen in that time.
- The Mac program is not signed, needs macOS 15, and was not opened by a person.
- A YouTube link in "Learn a style" is still unverified.
- No person has clicked through the window, held a phone with the app or the page, or tried to finish a first video from the README alone.
- iPhone 15 Pro footage has unit tests only.
- The planner is rules, not a language model. It does not understand picture content.
