# Sunting v6 (after rounds 6 to 11) - evidence sheet

Measured on 2026-12-09, versions 0.5.1 to 0.8.0. As in v5 the build computer was busy with other jobs, so everything here was run on GitHub's Windows, macOS and Linux machines: the unit tests in CI on every change, and the field workflow (`field.yml`, twelve jobs) on each release. Two images come with this sheet: the Review Board, and the sheet of title designs. Neither screen changed since v5; these rounds changed what the first cut contains and how the editor is installed, not how it looks. 0.6.0 (the editor in its own window) and 0.7.0 (iPhone 15 Pro footage) were written in another session on Juwen's MacBook and are in the released code; the window is checked below, the iPhone footage is covered by unit tests only.

## Gates

- G1 Unit tests: 84 passed, 0 failed, in CI on windows-latest and macos-latest (53 on v5). Not run in full on the build computer.
- G2 UI walk-through: 42 of 42 checks, no console errors, no failed requests, on the unzipped 0.7.1 download on GitHub's Windows machine (Chromium) and Mac (Chromium and WebKit, Safari's engine). The WebKit job ran on the fourth attempt of the run, after the council had read this sheet; the sheet the judges saw said it had not run on 0.7.1.
- G2b Phone page walk-through: 11 of 11 in WebKit with an iPhone 14 profile against the live page, and the page opens in Safari on a simulated iPhone 17 Pro.
- G3 Frame-exact: now also shown on a whole card of real files: 975 frames planned and 975 in the file, sound 39.00 s and picture 39.00 s.
- G4 Security audit: `secure.py audit` public mode clean (76 files, 0 allowed) on the 0.8.0 tree.
- G5 Local only: unchanged. Footage stays on the computer; the server listens on 127.0.0.1 with a per-run token.

## What changed since v5

The v5 judges' main doubt was C1: the order of the edit, the weak shots and the retakes were shown by unit tests only, and nothing looked at what the speech recognition writes at the end of a clip. Rounds 6, 7 and 10 built field checks for exactly those, and the checks found four real faults in the first cut, each fixed and released. Round 11 made the editor a Windows program that needs no Python and built a check that starts it; that check found two more.

### A whole card, on real files (C1), 0.5.2

A new field job builds a card on a GitHub machine from real material and runs the whole pipeline on it: a public-domain talk in two clips, with its second half said again in the second clip as a second take; three a6400 S-Log3 sample files as shots; two shots spoiled on purpose (one out of focus, one far too dark). 26 checks.

- Order: the edit opens on three shots, then the DAY card, then four talk cuts with nine shots between them, then one closing shot. Every cut says why it is there.
- Weak shots: both spoiled shots get a lower picture score (49 and 52 against 91 to 94), are left out, and are not offered as a swap.
- Retakes: the lines said again are taken from the second take only; no line is said twice.
- Frame-exact: 975 frames planned, 975 in the file; sound and picture both 39.00 s for a target of 40 s.
- Captions against sound: under eight captions the finished video plays the sound of that caption's own words, 0.00 s off each time (searched in steps of 1 ms).
- The fault it found (ninth): the released 0.5.1 put pieces of one clip back to back four times in a 39 s video - the same traffic light three times in a row, which looks like a jump. I saw it on the contact sheet of that run. Fixed in 0.5.2: another shot of the same day goes between them. On 0.5.2 and 0.7.1: no such join left, 26 of 26.
- The cost of that fix: shots inside one day are no longer always in shooting order. No person judged whether that trade is right.

### Words nobody said (C1), 0.5.1 and 0.7.1

Captions are made from what the speech recognition writes, so a made-up word becomes a caption. The speech check found this three times, always at the end of a clip, always with the quick setting:

- Seventh fault: ten words after the end of the talk that nobody says. Fixed in 0.5.1: seven or more words in a row written faster than anyone can talk are left out.
- Eighth fault: with the recording cut inside a word, two wrong words at the end with probabilities 0.3 and 0.0. Fixed in 0.5.1: an unsure last word that ends within 0.35 s of the end is left out. To see this at all, the talk is now cut at twelve lengths and each cut is held against a longer one (24 cuts with both settings, 27 checks).
- Tenth fault: on the released 0.5.2 the 60 s talk came back ending "and that's what you can do." where the talk goes on "or understanding data": six words in 0.44 s with probabilities 0.00 to 0.44. Six is under seven, so 0.5.1's rule let them through. And the check passed, 10 of 10, with the fault in it: it looked at the ends of the twelve cuts but not at the ends of its own two whole-talk runs. I found it by reading the saved transcript. Fixed in 0.7.1 in both places: three or more unsure words squeezed into the last second are left out, and the check now holds the whole-talk runs against a longer cut too.
- Left-out words are kept in the clip's analysis file, so nothing disappears silently.
- Evidence for the 0.7.1 rule: on the recorded words it leaves out all six; replayed over the last words of 96 cuts written down by four earlier field runs it removes nothing.

### The run on the released 0.7.1 (48369018346)

- Speech, whole talk: quick setting 153 words, careful 154; 10 of 10 each; the ends of both runs are now held against a longer cut: no word at the end that is not said.
- The end of a clip: 29 of 29 over 24 cuts and the two whole-talk runs. Five last words were left out by the last-word rule. Three are not said there, among them "for scientists." at the end of the 60.2 s cut with the quick setting: the wrong ending of the eighth fault came back and was caught as it happened. Two are the real word the cut stops on, so a real word was lost twice.
- The three-word rule of 0.7.1 had nothing to catch: the six words did not come back in this run or in the two runs on the branch.
- Over twelve whole-talk runs the quick setting heard 153 words eight times, 154 once, 164 once, 159 twice. The extra words were made up each time.
- Whole card 26 of 26 (975 of 975 frames, sound and picture 39.00 s, eight captions 0.00 s off); S-Log3 21 of 21; HLG 17 of 17; titles 46 of 46; learn from a link 4 of 4; Android APK 0.7.1 10 of 10 and iPhone page 11 of 11, both on the first attempt.

### The editor as a program that needs no Python (C5), 0.8.0

Until 0.8.0 every download needed Python on the computer. The release now also holds `Sunting-Windows-App.zip` (156 MB; 404 MB and 371 files unzipped): unzip, double-click `Sunting.exe`.

- The release workflow builds it, unzips it, and starts it the way a double-click does: every PYTHON variable removed, only the system folders on PATH, a new data folder. 13 checks; nothing is published if one fails.
- Run 48381947245 on GitHub's Windows machine: 13 of 13. The window loaded the editor in 6.1 s in Edge WebView2 and the program ended with code 0 when the window closed. It fetched ffmpeg by itself. With `doctor`, `demo` and `edit` after its name it went from sample clips to a 38.16 s video with picture and sound at 540x960, and speech was heard in 3 of 8 clips.
- The same check on GitHub's Apple-silicon Mac, with Homebrew moved away so the app had only what is packed inside it: 13 of 13 (589 MB app, window in 4.6 s, speech in 3 of 8 clips, 32.16 s video). The Mac app is not on the release.
- Eleventh fault, found on the check's first run (10 of 12): started from a short PATH, `demo` stopped half way because it could not start PowerShell for the voice, and the program then waited in an error box nobody could see, 900 s, until the check stopped it. Fixed: full path, tones when no voice can be started, and a fault in a packed command ends the program with code 1 and its story in the log.
- Twelfth fault, found on the Mac (11 of 12): the app had ffmpeg packed inside and used Homebrew's instead. Nothing had shown it works on a Mac without Homebrew. Fixed, and the check now names the ffmpeg in use.
- Also found: on a Mac the sample clips had tones where the talk is, so the sample showed no talk cut and no caption. They now use the Mac's own voice.
- What this does not show: a computer with no Python at all; a person clicking through the window; the program is not signed.

### Checks that were wrong themselves, and said so

- The Android check once failed 8 of 10 because it waited for the word Drop, which is also inside AirDrop on the first page. Fixed in the check; the app was right.
- The first whole-card run failed three checks through its own file naming and timing. Fixed in the check.
- The Android job of the 0.5.2 run started before the release had finished and tested the 0.5.1 APK; it was run again and the README says so.
- The speech check passed with a wrong result (above). The README says that too.
- The packed-program check passed its ffmpeg check on the Mac while the app was using Homebrew's ffmpeg: it looked for the file inside the app, not at which one was used. It now reads the path the program names, and Homebrew is moved away for the run.

## Still true from v5, and run again on the released 0.7.1

These were shown in rounds 3 to 5 and are run again by every field run. The numbers are from the run on the released 0.7.1 (48369018346).

- First cut on real camera files (C1): two real a6400 S-Log3 4K clips and two HLG clips go from the card files to a cut, 21 of 21 and 17 of 17. Camera and picture profile are read from inside the MP4, the log picture is turned into a normal one (tonal spread 104 -> 204 and 124 -> 224 of 255, under 0.6 % clipped, none crushed), and a cut is planned and rendered from them.
- First cut on real speech (C1): 60 s of a real talk; every talk cut starts at the start of a sentence, captions follow the words and are found on the rendered picture, and every caption knows when each of its words is said.
- First cut end to end on eight real Sony 4K clips from an a6100 (same sensor and file format as the a6400), on the build computer on 0.2.0, not run again since: 30 s final at 1080x1920 from the 4K files in 385 s, 714 frames, picture and sound both 29.75 s, every cut with a reason.
- Style match (C2): nine numbers learned from a reference; round trip on real a6400 clips (a known look put on, learned back from the video alone, matched), Delta E to the known look: S-Log3 4.65 -> 3.29 and 10.76 -> 4.23, HLG 4.62 -> 2.56 and 10.79 -> 2.85 (about 2 is just visible). Learning from a video link: 4 of 4, cut count 138 against ffmpeg's own 123.
- Review Board (C3): reason on each cut, good / fix / drop, reorder, trim, swap shot, caption and title editing, autosave, undo, plays each cut in place, frame slider with the look and the sound. Walked through on the unzipped 0.7.1 download on Windows (Chromium) and on a Mac (Chromium and WebKit): 42 of 42 in all three (WebKit after the council read this sheet, see G2).
- Titles (C4): three designs in three engines, 46 of 46 on a GitHub Windows machine, all 125 frames of each.
- Phone and Android: phone page 11 of 11 and opened in Safari in the iOS Simulator; the released APK 10 of 10 in an Android 14 emulator.
- Docs (C5): the README's steps are what the walk-through follows on a clean Windows machine and a clean Mac, starting from `pip install -r requirements.txt` and the launcher's own ffmpeg fix. The README has a field-check table, the twelve faults the checks found, a list of what is not verified, limits, and a changelog that the app shows as its version history.

## Known limits (not hidden)

- Juwen's own a6400 clips have still not been through it. No camera clip of his is on the build computer. Nobody counted how many fixes a real first cut needs before publishing, which is what C1's 10 asks for. The whole-card check is the nearest automation gets: real camera files and real speech, but put together by a script, one talk, one day.
- In the whole-card check the second take is the same sound cut again, and the two shots were spoiled with a filter. A retake said in other words, or a shot spoiled by a real camera, are harder and were not tried.
- Of the three rules for made-up endings only the last-word rule has been seen catching a case as it happens ("for scientists." in the run on 0.7.1). The other two were tested on the words of the run that showed the fault. Made-up endings came up in three of twelve whole-talk runs of the quick setting and change with the run and the machine, so more kinds are likely. Not caught: a made-up ending the recognition is sure of, one of one or two words more than 0.35 s before the end, one that is given enough time, made-up words in the middle of a clip. A real unsure last word within 0.35 s of the end is also left out. What is "said" was decided by another recognition run on a longer cut, not by a person's transcript. One English talk.
- The round trip of the style match is the best case: the same clips, a look made with Sunting's own sliders. Nobody compared a matched video with a real reference side by side by eye.
- The title designs are three I made. No designer judged them and they were not compared with a hand-made Remotion piece.
- The scrub sound was never heard by a person; the test reads that it played.
- A YouTube link in "Learn a style" is still unverified (sign-in wall on GitHub's machines in every run, blocked on the office network). Other sites work.
- Simulator, emulator and GitHub's Mac are the real operating systems, but no person has held the device.
- The careful speech setting was not shown to be better on this clear recording; harder sound was not tried.
- The planner is rules, not a language model. It does not understand picture content.
- S-Log2 was checked on one clip from an a7S II, on 0.3.1.
- The Windows program is not signed (SmartScreen asks once), needs Edge WebView2, downloads ffmpeg on its first start, and was started on GitHub's machine only, which has Python installed though not on the program's PATH. Nobody clicked through its window. There is no Mac app on the release; the Mac download is a zip with a launcher and needs Python.
- iPhone 15 Pro footage (0.7.0) has unit tests on clips built like an iPhone's files; no real iPhone clip has been through it.
- No real user has tried to finish a first video from the README alone.
