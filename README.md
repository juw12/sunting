# Sunting

A local AI video editor for Sony a6400 and iPhone 15 Pro footage. You give it a folder of camera or phone clips; it reads them, picks the good parts, cuts a short founder-diary style video with titles and captions, and shows every cut on a review board so you can fix it before the final render. Nothing is uploaded and no API key is needed.

"Sunting" is Indonesian for "to edit".

## The five steps in the app

1. **Footage** - point at the folder from the card. Each clip gets a small proxy, a picture score (sharpness, light, shake) and a Whisper transcript. How carefully speech is heard is a choice (quick, careful, most careful, rough, off); the careful settings download a larger model the first time and take longer. Repeated lines keep only the last take. Soft or dark shots are left out and marked.
2. **Style Lab** - pick a look, move the sliders and see the grade on a frame of your own footage. Choose how titles are drawn (**Rise**, **Plate** or **Typed**) and how captions are shown (the whole phrase, or the phrase with the **word being said** in the accent colour); a small sketch shows the design moving. Save it as your own style, or learn pace and colour from a reference video (a file, or a link through yt-dlp). A learned style is then matched on your own footage: Sunting grades your frames, measures them against the reference, corrects the sliders (exposure, contrast, colour, warmth, split toning, fade, highlight roll-off, vignette) and shows the reference frames above frames of your own footage with the style on, both sets of numbers and a score out of 100. The reference video is deleted after measuring; the numbers and three small frames are kept.
3. **Template** - Day X diary, Week recap, Montage or Talking point. Fill in the day number, title and length.
4. **Review Board** - every cut with the reason it was picked. Mark good, flag to fix, drop, reorder, trim (Shift+click moves one frame), swap the shot, edit captions and titles. Each cut plays in place, plain or **with look** (cropped and graded as the export will show it), and has a slider that stops on any single frame of the clip, as the camera's own picture or with the **look** on, with a short piece of the **sound** at each stop; the frame shown can be made the cut's start or end. Undo and Redo cover every change. Changes save on their own. The board keeps the editor's own first cut and counts what you changed after it (dropped, added, swapped, trimmed, reworded, moved; one cut counts once), so every edit ends with a number for how good the first cut was. The same review can be done on a phone (see below).
5. **Export** - quick preview from the proxies or the final render from the camera files. Titles by the built-in engine, Remotion or HyperFrames. Every render is kept as a version, with the number of changes it had from the first cut.

## Start

Windows, with no Python on the computer: download `Sunting-Windows-App.zip` from the [latest release](https://github.com/juw12/sunting/releases/latest), unzip it, open the `Sunting` folder and double-click `Sunting.exe` (see [As an app with its own window](#as-an-app-with-its-own-window) for what it asks the first time).

Mac, with no Python on the computer: download `Sunting-macOS-AppleSilicon.dmg` (M1 and later) or `Sunting-macOS-Intel.dmg` from the [latest release](https://github.com/juw12/sunting/releases/latest), open it and drag Sunting to Applications. It needs macOS 15 or newer and is not signed with an Apple certificate, so macOS has to be told once to open it (how is in the same section).

Windows, with Python: double-click `Sunting.bat` (or the desktop shortcut). Any system:

```
pip install -r requirements.txt
python -m sunting doctor --fix     # checks ffmpeg, whisper, node; downloads ffmpeg if missing
python -m sunting serve            # opens http://127.0.0.1:8787
```

No camera at hand: press **Try with sample clips** on the start page.

Command line, without the app:

```
python -m sunting edit D:\DCIM\100MSDCF --template day-diary --day 12 --title "Ship day"
python -m sunting edit <folder> --final --engine remotion
python -m sunting engines --install remotion      # or hyperframes
python -m sunting demo                            # writes sample footage
```

Projects, proxies, models and renders live in `E:\Sunting` (or `~/Sunting`; set `SUNTING_HOME` to move it). A project is plain JSON (`project.json` with the cut list under `edl`), so an AI agent can edit the cut list directly and render again.

## What "AI" means here

- Speech to text: faster-whisper, on this computer.
- Picture scoring: OpenCV measures of sharpness, exposure and shake.
- The planner is rules, not a language model: hook from the strongest lines and shots, day card, talk over cutaways, outro. Each cut carries its reason. Since 0.10.0 shots go between thoughts (where the speaker changes clip or stops for more than 1.5 s), never between a sentence and the one that follows straight on, and a shot already seen comes back once between two thoughts at most. The length you ask for is a ceiling: with few shots on the card the video comes out shorter rather than padded.

It does not understand what is in the picture and it does not write a script. The review board exists because the first cut is a draft.

## Styles

Four built-in looks: Founder POV (default), Clean daily, Night city, Mono documentary. Founder POV is my own reading of the fast founder-diary vlog format (quick hook, day counter card, talk over cutaways, big word-by-word captions). It is a starting point, not a copy of anyone's preset.

Sony picture profiles: the clip's sidecar file (`C0001M01.XML`) says which gamma was used. When only the MP4 was copied off the card, the same data is read from inside the MP4. Some older Sony bodies name the camera there but leave the picture profile out; for those the profile is read from the camera's timed data track (seen and tested for S-Log2 from an a7S II). Rec.709 clips are used as they are. S-Log2, S-Log3 and HLG clips are converted to a normal picture with the published formulas (Sony's S-Log technical summaries, BT.2100 for HLG) and the camera's colour gamut (S-Gamut for S-Log2, S-Gamut3.Cine for S-Log3, BT.2020 for HLG, or what the clip's metadata says), with a soft shoulder so highlights roll off instead of clipping. This is a technical transform, not Sony's own creative LUT; if you want that look, put a `.cube` LUT path in the project (`"lut"`) and it is used instead.

## Title engines

| Engine | Needs | Notes |
| --- | --- | --- |
| Built-in | ffmpeg only | Subtitles burned in by ffmpeg. Always available. Draws every design as a plainer version: the plate wipes in, the letters are typed, the word being said changes colour; no rolling number, no cursor, no spring. |
| Remotion | Node.js, about 500 MB | React compositions with spring motion. Remotion has its own licence: free for individuals and small teams, larger companies need a paid one. Read it at remotion.dev before commercial use. |
| HyperFrames | Node.js | HTML and GSAP timelines. Telemetry is switched off. |

Title designs (picked in the Style Lab, saved with the style, drawn by all three engines):

| Design | What it does |
| --- | --- |
| Rise | Each word rises out of its own line, an accent bar draws under it. |
| Plate | The words sit on a block of the accent colour that wipes in from the left; the text is dark or light, whichever reads better on that colour. The sub line is a small tag under it. |
| Typed | The letters appear one by one, with a blinking cursor. |

On a day card that ends in a number (DAY 12) the number rolls up from the one before it (Rise and Plate, in Remotion and HyperFrames). Captions are either the whole phrase at once or the phrase with the word being said in the accent colour, timed from the speech recognition.

![The three title designs and the word caption, drawn by each engine](tests/ui/titles-sheet.png)

The sheet is made by the field check: one row for each engine, one column for each design, settled frames.

Both optional engines render a transparent overlay that ffmpeg lays over the cut. They install into `E:\Sunting\engines` on first use. An engine installed by an older version draws the new designs on its next render.

## Behind an office proxy

- npm packages come from `registry.npmmirror.com` when `registry.npmjs.org` is blocked.
- Whisper models come from the ModelScope copy when `huggingface.co` is blocked.
- Where the network checks traffic with its own certificate, downloads (ffmpeg, the npm registry) try the system's certificate list, then the list that comes with Sunting. Certificate and site name are checked every time; nothing is switched off. Since 0.8.1.
- Proxy variables are removed for the engines' local browser, otherwise it cannot reach its own page.
- Learning from a link needs the site to be reachable. On a network that blocks YouTube the link form fails with a clear message; a local file works.

## Limits

- Music: only your own file. Nothing is downloaded or generated.
- yt-dlp is for measuring a reference you are allowed to download. Sunting stores numbers and three small frames, never the video.
- The style match score compares nine numbers (contrast, colour, warmth, brightness, black and white level, warm highlights over cool shadows, corners against the middle, colour apart from the tint). It does not judge taste, framing or music.
- How close a learned style comes is known only for the best case: a look made with Sunting's own sliders, on the same clips, comes back within a colour difference of 2 to 4 (Delta E; about 2 is just visible; see the field checks). A real reference is other footage graded in another tool and will come back less well. Matching is a starting point for the sliders, not a copy of a grade.
- The title designs are three I made for this format. They are checked by measuring frames (is the plate there, do the letters arrive in order, does the number roll, does the accent word move) and by me looking at one sheet per engine; no designer has judged them, and they have not been compared side by side with a hand-made motion piece.
- Word-by-word captions use the times Whisper heard. A caption you reword on the board no longer has those times, so its words are spread over the caption by their length, which is close but not exact.
- The server listens on 127.0.0.1 only, with a per-run token. It is a single-user tool.

## Tested on real camera files

Besides the synthetic test clips, 0.2.0 was run on eight real Sony 4K clips straight off the card (ILCE-6100: the same sensor and XAVC S 4K 23.976p format as the a6400, about 65 Mbit/s, PCM sound, no sidecar files) on a busy Windows laptop:

| Run | Result |
| --- | --- |
| 6 clips to a 30 s preview (540x960) | 96 s in total: proxies, picture scores, Whisper, plan, render |
| 8 clips to a 30 s final from the 4K files (1080x1920) | 385 s in total; 714 frames at 24 fps, picture and sound both 29.75 s |
| Camera data | model, picture profile and shoot time read from inside every MP4 |

Two faults showed up only on the real clips and are fixed: with few clips the montage sliced one clip into back-to-back 0.7 s pieces (37 cuts, now 25 longer ones), and film grain pushed the final to 74 Mbit/s (278 MB for 30 s, now capped at 20 Mbit/s for 1080x1920: 76 MB).

### Field checks (0.3.0 to 0.10.0)

Things the synthetic tests cannot show are run by a separate workflow, [`field.yml`](.github/workflows/field.yml), on GitHub's machines with `scripts/field.py`. Results of the run on the released 0.7.1 (9 Dec 2026, run 48369018346 on main; the packed-program row is from runs on the 0.8.0 branch). 0.8.0 changes how the packed program starts, how the sample clips get their voice, the build script and the workflows; the editor is the one of 0.7.1, so the other rows were not run again for it. The whole run was made again on the released 0.8.0 (run 48400954383 on main): all thirteen jobs green, the iPhone job on its second attempt because no Mac machine took the first. And again on the released 0.8.1 (run 48417146853 on main): all thirteen jobs green on the first attempt, the packed program 14 of 14 on Windows (window in 6.3 s) and on the Mac (6.8 s). And on the released 0.8.2 (run 48424580172 on main): all thirteen green on the first attempt, the packed program 14 of 14 on Windows (7.7 s) and on the Mac (8.4 s). 0.9.0 puts the Mac program on the release; the packed program was checked on its branch (run 48458785270): 14 of 14 on Windows, 15 of 15 on an Apple-silicon Mac and on an Intel Mac. 0.10.0 was run on its branch before the merge (run 48459024151): all thirteen jobs green, the click-through 45 of 45 in three browsers, the packed program 15 of 15 on Windows (with the new check of a window whose engine cannot start) and 14 of 14 on the Mac; the whole card again after the last change to the planner (run 48463388187, 28 of 28). The numbers in the table are still the ones of the 0.7.1 run; the rows about the packed program say which run they are from. The iPhone footage of 0.7.0 has no field check: no real iPhone clip has been through it.

| Check | Result |
| --- | --- |
| a6400 S-Log3 (two 4K 25p clips, `ILCE-6400`, PP with S-Log3 and S-Gamut3.Cine) | 21 of 21. Camera and picture profile read from inside the MP4. After the transform the tonal spread went from 104 to 204 and from 124 to 224 (of 255), saturation from 0.05 to 0.17 and from 0.10 to 0.31, under 0.6 % of pixels clipped, none crushed. |
| Style match round trip on those S-Log3 clips (a known look put on, learned back from the video alone, matched) | Colour difference to the known look (Delta E, about 2 is just visible): warm and faded 4.65 with no look, 3.29 after matching; cool and hard 10.76 with no look, 4.23 after matching. Over six runs of the same code the second figure was 4.2 to 4.7. |
| S-Log2 (one 4K 24p clip from an a7S II, `ILCE-7SM2`; run on the build computer on 0.3.1, not on GitHub) | 11 of 11. Camera read from the XML inside the MP4, picture profile from the camera's timed data track. Tonal spread from 119 to 215, saturation from 0.05 to 0.13, nothing clipped or crushed. |
| a6400 HLG (two 4K 25p clips, BT.2020) | 17 of 17. Under 0.8 % clipped, at most 2.2 % crushed, middle grey at 53 to 59. Round trip: warm and faded 4.62 to 2.56, cool and hard 10.79 to 2.85 (2.6 to 2.9 over six runs). |
| Real speech (60 s of a public-domain NASA talk) | 10 of 10 with the quick setting (153 words heard) and 10 of 10 with the careful one (154 words). Every talk cut starts at the start of a sentence, captions follow the words and are found on the rendered picture, and every caption knows when each of its words is said (34 of 34 and 34 of 35 phrases use the heard times). Since 0.7.1 the ends of these two runs are held against a longer cut as well: no word at the end that is not said, in either. Over twelve runs the quick setting heard 153 words eight times, 154 once, 164 once and 159 twice, and the careful one 153 to 155. Each time the extra words were not better hearing: they are not in the recording (the seventh and tenth faults below the table). These runs do not show the careful setting to be better on this clear recording, but all three made-up endings came from the quick one. |
| The end of a clip (the same talk cut at twelve lengths from 52 to 64 s, stored as AAC and read back, both speech settings) | 29 of 29. Each of the 24 cuts and both whole-talk runs are compared with a longer cut heard with the careful setting (231 words in 89 s): no cut ends in more than one word that is not said. Five last words were left out as unsure and cut by the end of the recording. Three are not said there: "for scientists." at the end of the 60.2 s cut with the quick setting, which is the wrong ending of the eighth fault coming back and being caught as it happens, and "unders..." with the careful one. Two are the real word understanding, which those cuts stop on, so a real word was lost twice. No words were left out as written faster than anyone talks: the rule for a short made-up ending added in 0.7.1 had nothing to catch in this run. Earlier runs: 0.5.2 (48327754701) 27 of 27 and a made-up ending the check did not look at (the tenth fault); 0.5.1 (48313874199) 27 of 27, seven words left out, four of them not said. |
| A whole card (the same talk in two clips, its second half said again in the second clip as a second take; three a6400 S-Log3 sample files as shots; two shots spoiled on purpose, one out of focus and one far too dark) | 26 of 26. The edit opens on three shots, then the DAY card, then four talk cuts with nine shots between them, then one closing shot, and every cut says why it is there. No two cuts in a row are pieces of the same shot. Both spoiled shots get a lower picture score (49 and 52 against 91 to 94), are left out and are not offered as a swap. The lines said again are taken from the second take only and no line is said twice. 975 frames planned and 975 in the file; sound and picture are both 39.00 s for a target of 40 s. Under eight captions the finished video plays the sound of that caption's own words, 0.00 s off each time (searched in steps of 1 ms; likeness 0.67 or more of 1). The run on the released 0.5.2 (48327754701) gave the same 26 of 26 with the same 975 frames. The released 0.5.1 gave 25 of 26 (run 48322999635): see the ninth fault below. |
| Learn a style from a link (a Creative Commons film on the Internet Archive) | 4 of 4, and the measured cut count agrees with ffmpeg's own scene detector (138 against 123 over 10 minutes). |
| Title designs (every design in every engine on a GitHub Windows machine, 5 s at 540x960 each) | 46 of 46. All three engines install and draw all 125 frames of every design. Plate: 10 to 11 % of the title band is the accent colour (under 0.5 % in the other designs). Typed: a quarter of the letters' area after two letters. Rolling number: Remotion and HyperFrames differ from the same title without a roll before it turns and not after; the built-in engine has no roll, as the app says. Word caption: the accent colour moves 231 to 233 px to the right from the first word to the last (194 to 233 over the earlier runs). |
| Windows and Mac downloads (unzipped and used on GitHub's Windows and Mac machines; on the Mac in Chromium and in Safari's engine) | 42 of 42 in all three; the version history inside the app shows 0.7.1. The Mac job with Safari's engine ran on the fourth attempt of the run: in the first three no GitHub Mac machine took it within 15 minutes and GitHub cancelled it before anything ran. The scrub sound is reported as played at the frame asked for in all three. |
| iPhone (Safari's engine with an iPhone 14 profile, and Safari in the iOS Simulator) | 11 of 11 on the first attempt; the live page opens in Safari on a simulated iPhone 17 Pro. On the 0.5.2 run it took four attempts: in the first three no GitHub Mac machine took the job within the 15 minutes GitHub waits, so nothing ran. |
| Android (the released 0.7.1 APK, checksum checked, in an Android 14 emulator) | 10 of 10 on the first attempt: installs, reports version 0.7.1, opens, marks a cut, drops a cut, keeps the marks after the app is closed. |
| The packed program (built on GitHub's Windows machine and on its Apple-silicon Mac, since 0.9.0 also on its Intel Mac and taken out of the disk image first; then started with no Python on its PATH: by itself, and with `doctor`, `demo` and `edit` after its name; runs on the 0.8.0, 0.8.1 and 0.9.0 branches) | 0.9.0 (run 48458785270): Windows 14 of 14, window in 7.1 s. Apple-silicon Mac (macOS 15.8) 15 of 15: `Sunting-macOS-AppleSilicon.dmg` is 147 MB, the app in it 595 MB in 763 files, ffmpeg 9.1 inside with papers for 103 libraries, window loaded and closed again in 4.7 s on each of three starts, speech in 3 of 8 clips, a 34.36 s video. Intel Mac (macOS 15.7) 15 of 15: `Sunting-macOS-Intel.dmg` is 189 MB, the app 978 MB in 774 files, ffmpeg 9.0.1 inside, three starts in 13.4 s, 4.8 s and 4.8 s, a 30.16 s video. On both the app's seal was whole after the trip through the disk image and macOS's own check said `rejected` (no Apple certificate). Three runs before it were green on the Macs with a window that took about 40 s: the sixteenth fault below. 0.8.1: 14 of 14 on both (run 48412648586; Windows window in 7.9 s, ffmpeg fetched, the start page told that it is ready, speech in 3 of 8 clips, a 38.16 s video; Mac window in 4.7 s, speech in 3 of 8 clips, a 28.96 s video). 0.8.0: 13 of 13 on both (run 48381947245). Windows: `Sunting-Windows-App.zip` is 156 MB, 404 MB and 371 files unzipped, with 33 licence files for 16 packed packages. The window loaded the editor in 6.1 s in Edge WebView2 and the program ended with code 0 when the window closed. It fetched ffmpeg itself, made the sample clips, heard speech in 3 of 8 of them and wrote a 38.16 s video with picture and sound at 540x960. Mac: `Sunting.app` is 589 MB with ffmpeg inside; Homebrew was moved away for the check, so the app had only what is packed in it: window in 4.6 s, speech in 3 of 8 clips, a 32.16 s video. Two runs before it failed and found the eleventh and twelfth faults below (48373812941: 10 of 12 on Windows; 48379308135: 12 of 12 on Windows, 11 of 12 on the Mac). |
| The Windows program on a second real computer (one office PC behind a proxy that checks traffic with its own certificate; Windows 11, no Python on the program's PATH) | Released 0.8.0: 5 of 13. The window opened, but the program could not download ffmpeg, so `demo` and `edit` had nothing to work with: the thirteenth and fourteenth faults below. 0.8.1, the build of the branch (artifact of run 48411044038, 156 MB): 14 of 14. Window up and ffmpeg fetched through the proxy in 54.0 s; the start page asked for the state 8 times and was last told that everything is ready; `doctor` all ok; sample clips in 43 s; edit in 89.5 s; speech heard in 3 of 8 clips (the model came through the mirror); a 31.52 s video with picture and sound at 540x960. Released 0.8.1 (the zip from the release, same checksum as `SHA256SUMS.txt`): 12 of 14. ffmpeg arrived, although its first download came in damaged and the program had to start over; `doctor` all ok; sample clips in 50.8 s; edit in 92.7 s; speech in 3 of 8 clips; a 34.72 s video with picture and sound. The two that failed are one thing: the window opened and its page never loaded in the 350 s the program ran (the fifteenth fault below). The same program started four more times there loaded every time (6.4 s with ffmpeg in place; 26.7 s and 47.5 s into new data folders). Released 0.8.2 (the zip from the release, same checksum): 14 of 14. Window up and ffmpeg fetched in 61.3 s, the window loaded its page by itself (no second load, no browser), the page asked 12 times and was last told that everything is ready; sample clips in 55.7 s; edit in 111.3 s; speech in 3 of 8 clips; a 33.12 s video with picture and sound. The released 0.8.2 was then started 12 more times, each into a new data folder: 12 of 12 loaded the editor in the window, eleven in 6.4 to 13.9 s and one in 126.8 s, with about two minutes of nothing on the screen (cause not known; since 0.10.0 the log times each step of the start). And once with the window's engine cut off from everything: loaded again after 25 s, then the editor opened in the default browser and the browser's page called it, 56.3 s in all. One computer, one network; a different proxy may behave differently. |


The a6400 and a7S II clips are sample files other owners shared publicly. They were used for the measurement and not kept; I looked at the before and after frames once and deleted them.

These checks found sixteen faults so far. The first four were fixed in 0.3.0: a talk cut could start in the middle of a sentence; a soft cut in a reference video was counted as several cuts; a web address in speech was split across caption lines; and on iPhone **Save notes** goes to the share sheet, which the phone test did not expect. The fifth was fixed in 0.3.1: an S-Log2 clip from an older Sony body was not recognised as log and stayed flat.

The round trip added in 0.4.0 found a sixth: the style match of 0.3.1 could leave the picture further from the look than no look at all (10.66 against 5.94 on real 4K clips), because film grain was read as colour and five numbers left exposure and split toning unmatched. Fixed in 0.4.0; the same clips now come back at 2.15 and 2.07.

The speech check found a seventh and an eighth, both at the end of a clip, fixed in 0.5.1. In run 48296453898 the quick setting wrote ten words after the end of the talk that nobody says ("and it's going to be a big part of it"), and captions are made from that transcript (whether one of them was drawn in that run was not recorded). It happened in one of seven runs of that setting and the times of those words were not recorded. Words written faster than anyone can talk, seven or more in a row, are now left out. To see the end of a clip properly the talk is now cut at twelve lengths, and that caught the eighth in its first run (48301729856): with the cut inside the word understanding the quick setting wrote "research for scientists." where the talk goes on "research, or understanding data". The recognition gave those two words a probability of 0.3 and 0.0. A last word that ends within 0.35 s of the end of the recording and has a probability under 0.5 is now left out. Both kinds of left-out words are kept in the clip's analysis file (`unsaid`, `cut_off`). On the released 0.5.1 the same check left out a made-up "What?" at the end of the 60 s cut.

The whole-card check found a ninth, fixed in 0.5.2. On three real camera files the released 0.5.1 put pieces of one clip back to back four times in a 39 s video: the same traffic light three times in a row, which looks like a jump. The planner kept shots in the order they were shot, so pieces of one clip landed next to each other. Now another shot of the same day goes between them where one is free (run 48324191634: no such join left). The cost: shots of one day are no longer always in shooting order. It is the same kind of fault as the back-to-back pieces fixed after the first real clips in 0.2.0. The same check found nothing wrong with the second take (both lines said again came from the second clip), the two spoiled shots (left out) or the sound under the captions; but the second take was the same sound cut again and the shots were spoiled with a filter, so those are the easy cases.

The run on the released 0.5.2 found a tenth, fixed in 0.7.1, and it is the seventh again in a shorter form. With the quick setting the 60 s talk came back ending "used in research, and that's what you can do." The talk goes on "research, or understanding data". The six made-up words were written into 0.44 s and the recognition gave them a probability of 0.00 to 0.44. 0.5.2 left out only "do.": its rule for fast words needs seven in a row, and its rule for the last word looks at the last 0.35 s. The README of 0.5.1 listed as not caught a made-up ending of fewer than seven words that Whisper is sure of. This one was not even sure, and it was still not caught: the limit was the count of seven, not how sure Whisper was. Now the last words of a recording are left out when there are three or more, every one is unsure, they end within a second of the end and they are written faster than anyone talks. The speech check had passed, 10 of 10, with the fault in it: it held the ends of the twelve cuts against a longer cut but not the ends of its own two whole-talk runs. It does now, and on the 0.5.2 result it finds the five words. Whether one of them was drawn as a caption in that run was not recorded. Run over the last words of 96 cuts written down by four earlier runs, the new rule removes nothing.

The packed-program check found an eleventh and a twelfth, both fixed in 0.8.0 before the program was put on a release. Eleventh, on Windows (48373812941): started the way a double-click starts it, with only the system folders on its PATH, `Sunting.exe demo` stopped half way. It could not start PowerShell for the voice of the sample clips, and a packed program with a window shows such a fault in a box and waits; nobody could see the box, and the check stopped the program after 900 s. PowerShell is now started by its full path, the sample clips fall back to tones when no voice can be started, and a fault in a packed command goes to the log and ends the program with code 1. Twelfth, on the Mac (48379308135): the app had ffmpeg packed inside and did not use it. `doctor` named Homebrew's ffmpeg, because on a Mac Sunting looks in Homebrew's folder before PATH, and the packed one was only put on PATH. So on a Mac with Homebrew's ffmpeg, which is any Mac the app is built on this way, the app used that one, and nothing had shown that it works on a Mac without it. The packed one now comes first, the check names the ffmpeg in use, and Homebrew is moved away while the Mac app is checked. The same run showed that the sample clips had no voice on a Mac (tones, so no talk cut and no caption in the sample); they now use the Mac's own voice.

Starting the released 0.8.0 program on an office PC found a thirteenth and a fourteenth, both fixed in 0.8.1. Thirteenth: the program could not download anything. The network there checks traffic with its own certificate, and that certificate is in the Windows list without the root above it. The Python packed in the program (3.12) refuses such a chain; the Python the launcher zip was tested with on the same PC (3.13) accepts it, which is why the launcher had worked there. Downloads now try the system list in a way that accepts a certificate the system itself trusts, then the list that comes with the program; both still check the certificate and the name of the site, and nothing is switched off. A first version of the fix sent the same request twice and the second answer was "Tunnel connection failed: 502": a request that went through a proxy has been rewritten, so each try now gets its own copy. Fourteenth: while ffmpeg was missing, the start page of the program told the user to run a `python` command, which a packed program does not have, and it stayed that way after the download had finished. The page now says that ffmpeg is being fetched, follows it, and says when it is there or why it failed. The check for this (the 14th) was wrong twice on GitHub's machine before it was right, and both were the check, not the app: it first counted how often the page asked (run 48406784278, 13 of 14, a race with the download), then wrote its report before the page had its first answer (run 48411044038, 13 of 14). It now waits for what the page was last told (run 48412648586, 14 of 14 on both).

The released 0.8.1 on the same office PC found a fifteenth, fixed in 0.8.2 as far as it can be without knowing its cause. Once in five starts the window opened and its page never loaded, and the program did nothing about it: no second try, no word in the log, an empty window for as long as it stayed open. I could not make it happen again (not with a new data folder, not with a damaged download put there on purpose), so why the browser engine of the window did not come up that once is not known. Since 0.8.2 the program watches its own window: no call from the page after 25 s and the window is told to load it again; none after 25 s more and the editor is opened in the browser, with the window's title saying so. Both steps were tried with a real window on that PC (an empty window got the editor on the second load; a window that refuses to load led to the browser step), though not by the fault itself. The step that really opens the browser was run later with the released 0.8.2 on that PC (the window's engine cut off from everything; the default browser opened and its page called the editor), and since 0.10.0 the Windows check of the packed program starts it with a browser engine that cannot start and finds the editor in the browser, on GitHub's machine and on that PC. What pywebview reports now goes to `sunting-app.log`, so the next empty window leaves a trace.

The packed-program check found a sixteenth while the Mac program was made ready for the release, fixed in 0.9.0 before anyone downloaded it. On GitHub's macOS 15 machines the app took about 40 s to open its window, on every start, on the Apple-silicon machine and on the Intel one (runs 48449129984, 48451732499 and 48453854777 were green with it; the check has no limit on the time). The check was taught to say where the time goes, and 35 s of it passed before the app's first word in its log. It was not the disk image, not the minimum macOS written into the app and not Homebrew being away: the app as built took as long with each of them changed (run 48456488007). A sample of the waiting program showed where it stood: Python's own web server asks the system for the name behind 127.0.0.1 when it starts, and on those machines the answer took 35.0 s. Nothing uses that name, so the editor's server no longer asks; a test fails if it does. After that the app's own code runs after 0.8 s and the window is loaded and closed again after 4.7 s on the Apple-silicon machine and 4.8 s on the Intel one, whose first start took 13.4 s (run 48458785270). Earlier versions had opened the window in 4.6 to 8.4 s on GitHub's Macs with the same server, and in run 48451732499 one start on the Intel machine took 8.8 s and the next 38.1 s. So the answer is not always slow there; what makes it slow I did not find out, and whether a Mac at home ever waits like this I do not know.

The Android job of run 48296453898 (on 0.5.0) failed 8 of 10, and that was the check, not the app: it waited for the word Drop, which is also inside AirDrop on the first page, and read the first page as an empty list. It now waits for the buttons themselves (run 48297894398, 10 of 10 on the same APK).

Still not verified:

- Learning a style from a **YouTube** link. YouTube asked GitHub's machines to sign in (three different player clients tried), and the office network this was built on blocks YouTube. It should work on a home connection; that has not been seen. A downloaded file always works.
- The scrub sound and the title designs as a person hears and sees them. A test can read that a piece of sound played at a frame and can measure a plate, typed letters, a rolling number and a moving accent word; it cannot say whether the sound helps to place a cut or whether the titles look good in a real video. I looked at one sheet of settled frames and one of moving frames.
- The style match on a real reference. The round trip is the best case (the same clips, a look made with these sliders, two frames per look) and its result moves by up to half a Delta E from run to run. Nobody has compared a matched video with its reference side by side.
- The change count on a real edit. Since 0.10.0 the editor counts what is changed after its first cut, and the tests check the count. No person has edited real footage with it yet, so there is still no number for how many fixes a first cut needs. The stand-in so far is two language models looking at the cut list, the words and one still per cut of one test card: they would change 4 and 3 of its 10 cuts (9 and 11 of 18 before the planner changes of 0.10.0). They cannot hear it or watch it move, and their counts move by one or two between runs.
- One slow start. In 12 more starts of the released 0.8.2 on the office PC one took 126.8 s, about 122 s of it before the window engine made its folder. A first run of a newly written ffmpeg took 1.1 to 5.2 s in 24 tries there, so that is not all of it. The cause is not known; the log of 0.10.0 says when each step of the start happened.
- A physical iPhone, Android phone or Mac in someone's hands. The simulator, emulator and GitHub Mac are the real operating systems, but nobody has held the device.
- Whisper's `base` model mishears some words (it heard "science.nasa.gov" as "science.nacid.gov" in one run). Since 0.3.1 the app lets you choose a more careful setting (`small` or `medium`, also `--whisper` on the command line); they are slower. The field runs used `small` on the same talk; it heard one word more than `base` in one run and eleven fewer in the next, so whether it hears better, here or on harder sound (wind, a second voice, another language), has not been measured.
- The rules for made-up endings. The rule for the last word was seen catching a case as it happens: in the run on the released 0.7.1 it left out "for scientists." at the end of the 60.2 s cut, the wrong ending of the eighth fault. The other two were not. The ten made-up words came up once, before the seven-word rule existed, and the six came up in both attempts of one run, before the three-word rule existed; each rule is tested on the words of its own run (the first on made-up times) and on the real fast talk around them, and the three-word rule on the last words of 96 recorded cuts. In the three runs of the new code (48335007432, 48337230899 and 48369018346) the six words did not come back, so that rule had nothing to catch; what Whisper writes at the end changes from run to run and machine to machine. Made-up endings came up in three of twelve whole-talk runs of the quick setting, so more kinds are likely. Not caught: a made-up ending that Whisper is sure of, one of only one or two words that ends more than 0.35 s before the end, one that is given enough time, and made-up words in the middle of a clip. The rule for the last word also leaves out a real word when the recording stops within 0.35 s of it and Whisper is unsure (twice in the last run). What is "said" is decided by another recognition run on a longer cut, not by a person's transcript. All of this was measured on one English talk.

## Phone version

The phone does the part that travels: reviewing the cut list away from the computer.

1. On the Review Board press **Make phone file**. It writes a small `-review.json` with one small picture per cut (no video).
2. Send it to the phone and open it in the Sunting phone page: <https://juw12.github.io/sunting/>
3. Mark cuts good or to fix, drop them, reorder, reword titles and cards, write a note per cut. **Save notes**.
4. Back on the computer: **Import notes** (or **Paste notes**). One Undo takes them off again.

The phone page does not hold footage, play video, trim, grade or render, and it uploads nothing: the review file and your marks stay on the phone. It works without a connection once opened.

## iPhone 15 Pro footage

Copy the clips off the phone as files (AirDrop, Image Capture, Finder or a cable; a messenger copy or a screen
recording is re-encoded) and point Sunting at the folder. Camera and phone clips can be in the same folder.

| The phone records | What Sunting does |
| --- | --- |
| HDR video: HEVC 10-bit, HLG in BT.2020, Dolby Vision on top | Toned down to normal Rec.709 video with the same exact colour table as a camera's HLG. Dolby Vision's own per-scene data is not used. |
| Normal video (HDR off) | Used as it is. |
| ProRes in Apple Log | Apple's published log curve and the BT.2020 colour conversion, as a table like the S-Log ones. |
| An upright clip as a lying picture plus a rotation flag | Turned upright. |
| A frame rate that wobbles | Made steady in the proxy, so cuts land on whole frames. |
| Data tracks, the place and the phone's name in the file | Left out. Proxies and renders carry none of the source's tags. |

Apple Log has no tag of its own in the file, so it is inferred (Apple ProRes in BT.2020 that is not HDR). If a clip
is read wrong, change **shot in** on its card on the Footage page.

Tested on clips built with ffmpeg to carry these properties (`python -m sunting demo --phone`,
`tests/test_iphone.py`, 13 tests). **Not tested on clips from a real iPhone 15 Pro yet**: how real HDR and Apple
Log footage looks after the conversion is unchecked. Slow motion plays at normal speed. Cinematic mode's depth,
Spatial video's second eye and Live Photos are not used.

## As an app with its own window

```
pip install pywebview
python -m sunting app              # the editor in its own window: no browser tab, closing it stops the editor
```

Packed as a program that needs no Python on the computer that runs it:

```
pip install pyinstaller pywebview
python scripts/build_app.py --ffmpeg <folder with ffmpeg and ffprobe> --dmg    # Sunting.app and its disk image on a Mac
python scripts/build_app.py --zip                                             # Sunting\Sunting.exe and the release zip on Windows
```

State on 2026-12-10 (0.10.0):

- **Windows: on the release.** `Sunting-Windows-App.zip` (156 MB) holds the `Sunting` folder (404 MB, 371 files); `Sunting.exe` in it is the program. The release workflow builds it, unzips it, starts it with no Python on its PATH and runs 15 checks (`scripts/app_field.py`; the fifteenth, since 0.10.0, starts it with a browser engine that cannot start and looks for the editor in the browser) before anything is published. It is not signed, so Windows SmartScreen asks once: **More info**, **Run anyway**. It needs Edge WebView2 (part of Windows 11) for its window and downloads ffmpeg (about 100 MB) into its data folder on the first start; the start page says so while it happens (since 0.8.1). With words after its name it is the command line (`Sunting.exe doctor`, `Sunting.exe edit <folder>`); what it says is in `sunting-app.log` in the data folder.
- **Mac: on the release, since 0.9.0.** `Sunting-macOS-AppleSilicon.dmg` (147 MB, for M1 and later) and `Sunting-macOS-Intel.dmg` (189 MB) each hold `Sunting.app` with Python and ffmpeg inside (595 MB and 978 MB once copied out). The release workflow builds each on a GitHub Mac of its kind, opens the disk image, copies the app out, moves Homebrew away and runs 15 checks (`scripts/app_field.py`) before the image is added to the release; an image that fails is left out and the release notes say so. Both need macOS 15 or newer, because the libraries inside are Homebrew's builds for macOS 15. The app is not signed with an Apple developer certificate, so macOS stops it the first time: try to open it once, then **System Settings**, **Privacy & Security**, **Open Anyway**. The ffmpeg inside is Homebrew's `ffmpeg-full` build (9.1 in the Apple-silicon image, 9.0.1 in the Intel one), under the GNU General Public License version 3 or later, passed on unchanged as a program of its own. Its papers are in `Sunting.app/Contents/Resources/ffmpeg-licences`: the licence, the build settings, and for each of the 103 libraries it was linked with the version, the licence, where the source is and the licence files (102 of them; a list of certificates has none). That is my reading of what the licence asks, not a lawyer's. The app was first built and opened on one Intel MacBook Pro (macOS 15.8, Python 3.14) in 0.6.0; the released images have not been opened there yet.
- What the checks do not show: the program was started on GitHub's machines and on one office PC, and both have Python installed. The program is started without it on its PATH and brings its own, but a computer with no Python at all was not tried. Nobody clicked through the window: the check sees that the window's page called the editor, and uses the command line for the rest. The packed packages keep their own licences and their licence files are inside; I did not go through what each of them asks of someone who passes the program on. For the Mac images: each was opened only on the machine that had built it, so what macOS says to an image that came through a browser was not seen, and nobody has opened one on a Mac of their own.
- If the window stays empty (seen once on an office PC, cause not known), the program tells it to load the editor again after 25 s and opens the editor in the browser after 25 s more; the window's title then says so, and closing the window still stops the editor. Since 0.8.2.
- The window is still the same local editor: the footage stays on the computer, and Remotion and HyperFrames still need Node.js installed.

## Six versions

| Version | How to get it | State |
| --- | --- | --- |
| Windows program | `Sunting-Windows-App.zip` from the [latest release](https://github.com/juw12/sunting/releases/latest), unzip, open the `Sunting` folder, double-click `Sunting.exe` | The full editor in its own window, with Python inside. Built by the release and started there before it is published (15 checks on GitHub's Windows machine since 0.10.0). Not signed, needs Edge WebView2, downloads ffmpeg on its first start. The released 0.8.0 could not make that download on one office PC behind a proxy; 0.8.1 can (the released zip there: ffmpeg, sample clips, speech and a video, but in one of five starts the window stayed empty). Since 0.8.2 an empty window is loaded again and then opened in the browser. The released 0.8.2 passed all 14 checks on that PC. Not yet clicked through by a person, and not tried on a computer with no Python at all. Since 0.8.0. |
| Mac program | `Sunting-macOS-AppleSilicon.dmg` (M1 and later) or `Sunting-macOS-Intel.dmg` from the latest release, open it, drag Sunting to Applications, open it (macOS asks once: System Settings, Privacy & Security, Open Anyway) | The full editor in its own window, with Python and ffmpeg inside. Needs macOS 15 or newer. Built by the release on GitHub's Apple-silicon and Intel Macs and started there out of the disk image before it is published (15 checks each). Not signed with an Apple certificate. Not yet opened by a person on a Mac of their own. Since 0.9.0. |
| Windows, with Python | `Sunting-Windows.zip` from the latest release, open `Sunting.bat` | The full editor in the browser. Built and tested here (Windows 11, Python 3.13, ffmpeg 8.0, Edge); tests also run on GitHub's Windows machines. Needs Python 3.10 or newer. |
| Mac, with Python | `Sunting-macOS.zip` from the latest release, open `Sunting.command` | The full editor in the browser. The tests run on GitHub's macOS machines for every change, and the download itself is unzipped and walked through there in Chromium and in Safari's engine (45 checks each). Those machines are Apple-silicon Macs with Python 3.12. The first version (0.1.0) was also run once on an Intel MacBook Pro with Python 3.14: there `pip install` could not install the speech part, because onnxruntime had no build for that pair. Since 0.6.0 speech recognition works without onnxruntime (the whole clip is transcribed instead of only the parts with a voice); that came from that Mac and has not been run on GitHub's machines, which have onnxruntime. Not yet used by a person on another Mac. Needs Python 3.10 or newer and `brew install ffmpeg-full` (Homebrew's plain `ffmpeg` has no libass, which the titles need; `doctor` says so). |
| iPhone | Open <https://juw12.github.io/sunting/> in Safari, Share, **Add to Home Screen** | The phone review page as a home-screen app. Checked in Safari's engine with an iPhone profile and opened in Safari in the iOS Simulator; not yet on a physical iPhone. |
| Android | `Sunting-android.apk` from the latest release (Android 8 or newer): open the file and allow installing it. Or open the page in Chrome, menu, **Install app** | The same review page wrapped as an app. Built and signed in CI. The released APK is installed and used in an Android 14 emulator (10 checks); not on Google Play and not yet on a physical phone. |

All downloads are built by GitHub Actions from the release tag; `SHA256SUMS.txt` in the release lists their checksums.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest -q                 # 103 tests on synthetic clips, a minute or two
python -m sunting serve --no-browser --port 8791
python tests/ui_flow.py             # walks the whole app in Edge, 45 checks
python tests/phone_flow.py          # walks the phone page at 390 px, 11 checks
python tests/first_start_flow.py    # the start page while ffmpeg is fetched, 9 checks
```

Both walks use Edge by default; `SUNTING_BROWSER=webkit` (or `chromium`, `firefox`) picks another Playwright browser. `python scripts/field.py` holds the field checks above (`speech`, `tail`, `footage`, `learn`, `cuts`) and `python scripts/app_field.py <folder>` the check of the packed program; they need the network and a few minutes, so they run from the field workflow and not on every change.

## Licence

MIT for this code. ffmpeg, faster-whisper, yt-dlp, Remotion and HyperFrames keep their own licences.
