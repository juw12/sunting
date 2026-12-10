# Sunting v8 (after rounds 16 to 18) - evidence sheet

Measured on 2026-12-10, versions 0.11.0 to 0.11.2. As before, the unit tests run in CI on every change and the field workflow (`field.yml`, fourteen jobs) runs on GitHub's Windows, macOS and Linux machines; the released Windows program is also started on a second real computer, an office PC behind a proxy. Three images come with this sheet: the Review Board, the same board further down where shots lie over takes (new), and the sheet of title designs (unchanged since v5).

Short version, so nobody has to dig for it: these three versions added one planner rule and one speech rule, and spent two of the three versions on one fault of the first start. The planner rule was not confirmed by the stand-in count (below). Nothing a person has to do was done: no clip of Juwen's own, no editor, no new user, no designer.

## Gates

- G1 Unit tests: 112 passed, 0 failed, in CI on windows-latest; 110 passed and 2 skipped on macos-latest, the two being about the Windows download of ffmpeg (105 on v7). Run 48519993745. The whole folder also on the office PC: 112 passed in 32 min 41 s.
- G2 UI walk-through: 47 of 47 checks, no console errors, no failed requests, in Chromium on GitHub's Windows machine and in Chromium and WebKit on its Mac (46 on v7), and the start page in a real browser (`tests/first_start_flow.py`, 15 checks) passed in all three; until 0.11.1 that script was run by hand. Run 48522463787. On its first attempt the two Mac jobs were cancelled before any step ran (no machine); they were run again and passed.
- G2b Phone page walk-through: 11 of 11 in WebKit with an iPhone profile; the job with the iOS Simulator was green.
- G3 Frame-exact, on the whole card of real files: 614 frames planned and 614 in the file, sound and picture both 24.560 s.
- G4 Security audit: `secure.py audit` public mode clean (80 files, 0 allowed) on the 0.11.2 tree.
- G5 Local only: unchanged. Footage stays on the computer; the server listens on 127.0.0.1 with a per-run token.

## What changed since v7

The v7 judges' top fixes were the same in all three runs and all need a person: an editor counts the changes on real a6400 footage (C1), a new user finishes a video from the README alone (C5), a person compares a learned style with its reference (C2), a designer looks at the title designs (C4). None of that happened. What was done is what could be done without a person.

### A shot over the join of two takes (C1), 0.11.0

- Why: on the 0.10.0 first cut of the test card both stand-in models still named the one shot that stood between the two takes: seen before in the opening, and it stopped the talk.
- What it does now: where two takes meet and no new shot is left, a shot seen before does not stand between them. It lies over the join, up to 1.0 s over the end of the first take and the same over the start of the next, cut on a whole frame, and the talk runs on under it. Each take keeps at least 1.0 s of the speaker. On a thin card a shorter piece (1.2 to 2 s) is picked only to cover.
- On the Review Board every take lists the shots over it ("C0003.MP4 over the join with cut 5 · 0.8 s") with a × that takes both halves off; in the count of what the user changed that is "uncovered". The pace number now counts picture changes. The export holds the shot to the last frame before the join, so the speaker cannot flash for one frame.
- Checks: four new unit tests, one new check in the walk-through (47), one new check of the whole card ("1 joins covered; torn: none; half without the other: none; speaker hidden: none").

### The stand-in count again, on the 0.11.2 first cut (C1)

The same two language models as in v7, asked the same way (cut list, words, one still per cut, plus one still of what is on the screen at the join). They cannot hear it or watch it move.

| First cut of the test card | Length, cuts | Model A would change | Model B would change |
| --- | --- | --- | --- |
| 0.9.0 | 38.96 s, 18 | 9 | 11 |
| 0.10.0 | 26.2 s, 10 | 4 | 3 |
| 0.11.2, run 1 | 24.56 s, 9 and the shot over the join | 3 | 3 |
| 0.11.2, run 2 (same sheet) | the same | 5 | 2 |

- It did not confirm the rule. In three of the four answers the shot over the join was itself one of the cuts to change: "hack to hide the join", "a cheat that hides the take change", and once a reason with something in it: it hides the speaker's own picture of the moon at the start of the second take, which fits the word "asteroids" being said. The planner does not know what is in a picture and cannot see that.
- The counts (3, 3, 5, 2 against 4, 3) are inside what the same sheet moves from run to run. So: no worse, not shown better, and the thing built on the models' remark is now the thing they remark on.
- What else they named: the three 0.7 s opening shots (three answers), the closing shot (three answers: twice because it is the same clip as the first shot, once as not fitting the words).
- The rule stays in for now because one × on the board takes a shot off a join, and because whether a covered join looks right is a question for someone who watches it play. It is an open question, not a result.
- To make this sheet the card check was changed to write what lies over each take into `card.json` and to add the still at the join to its picture; before, neither showed it.

### A made-up ending with sure words inside (C1), 0.11.0

- The field run on the released 0.10.0 ended the 60 s talk on eight made-up words, "and you're going to have to do that." Whisper was sure of two of them, so the rule for unsure last words stopped there and six stayed in the transcript. Six of the eight had no length at all.
- New rule: an ending is left out when it starts on an unsure word, is written faster than anyone talks, two thirds or more of it is unsure and half or more of its words have no length. One unit test on the recorded words of that run: takes the eight, keeps the word before; keeps the same words when they have time to be said, or are all sure.
- Over the four whole-talk endings still on the build computer it takes the two that were made up and nothing from the other two. Four is few.
- It has not been seen catching one as it happens: in the two speech runs since, nothing of that kind came up ("0 words left out in 24 cuts" as made up). A wrong ending Whisper is sure of, and made-up words in the middle of a clip, still get through.

### Two faults of the first start, three versions, one wrong cause (C5), 0.10.0 to 0.11.2

This is the part of these rounds that went badly, and it is told in order.

- On a first start the Windows program fetches ffmpeg while its window loads. Two different faults left the start page behind in that time.
- The first, on the last run before 0.10.0 on GitHub's Windows machine (14 of 15): the page's first question got no answer at all (the report: one call, `page_told: {}`). Cause taken from the report and from a stand-in on this PC: a half-written ffmpeg.exe was started and Windows refused. Fixed in 0.10.0; not seen on GitHub's machine itself.
- The second: the page was last told "not ready, nothing being fetched" and stayed there with its buttons off. Seen twice: in the release run of 0.11.0 on GitHub's Windows machine (14 of 15; the release stopped itself as it is built to, so 0.11.0 is a tag without downloads) and with the released 0.11.1 on the office PC.
- 0.11.1 fixed a cause that fitted the report (a new ffmpeg that does not answer for a moment, the page asking only once) and was not seen. It was released. Started on the office PC, the released 0.11.1 showed the fault: 14 of 15, and this time the report said ffmpeg had answered. So 0.11.1 was published with the fault it was made for.
- The cause, seen at last, by running the fetch from the source on that PC and asking the editor without a pause: the fetch puts ffmpeg.exe in place, then ffprobe.exe. A question that comes between the two finds one and not the other, then takes 2.8 s for a first look at the new ffmpeg; the fetch ended inside those seconds. The answer said "ffprobe missing" from before the end and "nothing being fetched" from after it, true of no moment, and the page stopped asking on it.
- 0.11.2: the editor reads how the fetch stands before it looks at the tools. Asked the same way afterwards, a question with the end of the fetch inside it was answered "being fetched" and the next one "ready". One unit test with the fetch ending while the tools are looked at; it fails on the 0.11.1 code.
- The released 0.11.2 on the office PC: 15 of 15, the page was last told "ready". That is one run, and with the page's own rhythm of a question every two seconds the fault comes by chance, so the proof is the test and the run without a pause, not that start.
- Not shown: that the case on GitHub's machine had this cause (its report uses the same words, nothing more). The page in that state was never seen; by its code it shows "ffmpeg is missing" and a Python command, in a program that has no Python.
- A second mistake, in the writing: the changelog, the README and the log of 0.11.1 and 0.11.2 said the two faults were one, and that the "not ready" report had come twice on GitHub's machine. The report of the earlier run says otherwise. The sentences are corrected in the repo, with a note where they stood; the changelog inside the released 0.11.2 download still has the old sentences.
- What it says about the method: the check that found the real cause, a start on a second computer and a question asked without a pause, was cheap and came last, after a release.

### Where a slow first start spends its time (C5)

- v7 said the 126.8 s start on the office PC was not explained. Since 0.10.0 the check says when the program's own first line ran. On GitHub's Windows machine: 1.0 s after the start, the page loaded after 6.2 s. On the office PC: 33.8 s (0.11.2, page loaded after 67.1 s) and 104.9 s (0.11.1, page loaded after 170.2 s). On GitHub's Macs 0.7 s and 0.8 s.
- So most of a slow start passes before any code of Sunting runs, with nothing on the screen. A virus scanner reading the 371 files that were just unzipped would explain it; that was not seen. A start picture drawn by the program's loader could fill the wait; it is not built. The README now says to wait instead of starting it a second time.

### Checks and sheets that were wrong themselves, and said so

- A new join test read picture scores from the files; they differ a little from one ffmpeg to the next, so it failed on GitHub's Windows machine only. It now uses made-up scores.
- While fixing a board check, an edit cut 70 lines of earlier board checks out of the walk-through for one commit; the file still compiled. The next field run failed right after the Style Lab, which is how it was found. Put back.
- A changelog sentence with a count nobody had counted was caught before the push.

## Still true from v7, and run again on 0.11.2

Run 48522463787 (all fourteen jobs green after the two Mac jobs were run again):

- Whole card: 29 of 29 (weak shots left out, the second take used, no line said twice, the join covered and not torn, frame-exact; under eight captions the video plays the sound of their own words; in the card-only run on the branch, run 48533113524, off by 0.00 s under seven and 0.04 s under one).
- Real a6400 S-Log3 and HLG camera files to a cut: 22 of 22 and 18 of 18.
- Real speech with both settings, and the end of a clip at twelve lengths: 49 of 49.
- Titles: 46 of 46, three designs in three engines.
- Learn a style from a video link: 5 of 5 on a Creative Commons film; the YouTube link asked for a sign-in again and is reported as not verified.
- The packed program: 15 of 15 on Windows and on both kinds of Mac. The released Android APK (0.11.2) 10 of 10 in an emulator.
- Review Board (C3): reason on each cut, good / fix / drop, reorder, trim, swap shot, caption and title editing, autosave, undo, plays each cut in place, frame slider with the look and the sound, the count of changes; new: the shots over a take, each with a ×.
- Style match (C2), unchanged since v5: nine numbers learned from a reference; round trip on real a6400 clips, Delta E to the known look S-Log3 4.65 -> 3.29 and 10.76 -> 4.23, HLG 4.62 -> 2.56 and 10.79 -> 2.85.

## Known limits (not hidden)

- Juwen's own a6400 clips have still not been through it; no clip of his is on the build computer. The count of changes has never been run by a person. Nobody has watched a covered join play, and the stand-in models named it as a thing to change in three of four answers.
- The video comes out shorter than its target on a card with few shots: 24.56 s for a target of 40 s here. Nobody who makes videos has said whether that is the right trade.
- The new ending rule rests on the recorded words of one run of one English talk.
- Nothing changed in C2 or C4 since v6. The style match was not compared with a real reference by eye; the title designs are the three from v5 and no designer judged them.
- The Windows program is not signed, needs Edge WebView2, downloads ffmpeg on its first start, can take a minute or two before anything is on the screen on a PC like the office one, and was started on GitHub's machines and on one office PC, which both have Python installed though not on the program's PATH. v0.11.1 is still on the release page with the first-start fault; the latest is v0.11.2. The one empty window of 0.8.1 is not explained.
- The Mac program is not signed, needs macOS 15, and was not opened by a person.
- A YouTube link in "Learn a style" is still unverified.
- No person has clicked through the window, held a phone with the app or the page, or tried to finish a first video from the README alone.
- iPhone 15 Pro footage has unit tests only.
- The planner is rules, not a language model. It does not understand picture content.
