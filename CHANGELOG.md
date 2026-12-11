# Changelog

## 0.12.0 - 2026-12-11

Windows gets an installer: Sunting-Setup.exe.

- Why: Juwen said it again: an app, not something local. On his Windows PC the desktop icon still started the source code: a terminal, then a tab in the browser at 127.0.0.1. The program with its own window (since 0.8.0) was only a zip to unpack. The other programs on that PC are installed: a Setup, a Start menu entry, a line under Installed apps.
- New download: `Sunting-Setup.exe`. Run it and Sunting is installed as a program of its own (Python is inside): in the Start menu, on the desktop, under Installed apps. It goes into the user's own programs folder (`%LOCALAPPDATA%\Programs\Sunting`) and asks for no administrator rights. A newer Setup replaces the older program in place. Taking it off removes the program and its two icons; the data folder (projects, styles, models) stays. It is made with Inno Setup from the same packed folder as the zip (`scripts/windows/Sunting.iss`, `scripts/setup_windows.py`). `Sunting-Windows-App.zip` stays for whoever wants no installer.
- The release and the field workflow now do on GitHub's Windows machine what a user does: build the Setup, install with it (without the clicks), compare what it installed file for file with the zip, look for the Start menu entry, the desktop icon and the line under Installed apps, run the 15 checks of the packed program on the installed one, then uninstall and look that everything is gone and the data folder is not. Field run 48689505031 on the branch: the Setup (108,623,648 bytes) was built in 84 s and installed in 12 s, 5 of 5; the installed program passed 15 of 15 with its window after 5.8 s; the uninstaller took it away and left the 282 entries of the data folder, 2 of 2.
- Tried on one office PC with the program of 0.11.6: the Setup is 108,624,179 bytes (the zip is 156 MB) and took 137 s to build; it installed in 19 s, 371 files, each the same as in the zip; both icons pointed at the installed `Sunting.exe`; Installed apps listed it; 5 of 5. The uninstaller took all of it away again, 1 of 1. After the release: the released Setup (checksum as listed) installed on that PC in 20 s, 4 of 4; started from its Start menu entry, the editor was loaded in its window 6.9 s after the start and, the second time, 27.0 s after it. The program's own first line came 2 to 3 s after the start; the unzipped folder of 0.11.6 took 56.1 s to get there on the same PC. Two starts, one PC, and why is not known.
- Not shown: nobody has clicked through the Setup's own pages; every install here was the silent one. The Setup is not signed, so Windows asks once (More info, Run anyway), like the zip's program. A newer Setup over an older install has not been tried. The editor itself is still local in one sense: it runs on the computer and the footage does not leave it; there is no online version.
- Nothing in the editor changed. 119 tests, as before.

## 0.11.6 - 2026-12-10

The disk image for Intel Macs is built again.

- Why: the release of 0.11.5 has no `Sunting-macOS-Intel.dmg`. GitHub hands out two different Intel Macs under one name. On the newer one (macOS 15.8.3) Homebrew prints "Homebrew no longer builds bottles for this configuration" and builds ffmpeg-full and 83 more packages from source. I stopped two tries, the first after 27 minutes with 5 of the 84 built, the second after 21 minutes. This is the cause that the entries of 0.11.3 and 0.11.5 below say was not found out. It was seen on 0.11.5; the log of the 0.11.3 try is no longer served, so for that one it is assumed.
- The Intel build no longer asks Homebrew. It fetches `Sunting-macOS-Intel.dmg` of release v0.11.4, checks the file against its SHA-256, and packs the ffmpeg, the ffprobe and the libraries next to them into the new app as they are, with the papers that came with them (licence, build settings, the 103 libraries and where their source is). The papers get two lines saying where they were carried from. So the ffmpeg in the Intel image stays at 9.0.1 until someone builds a newer one for Intel. The Apple-silicon build is as before (Homebrew's ffmpeg-full).
- Checked on GitHub's Intel Mac (field run 48601231973, the packed-program job): the image was built this way in a pack step of four and a half minutes (188,664,624 bytes), the app was taken out of it with its seal whole, Homebrew was moved away, and 15 of 15 checks passed: window with the editor after 9.0 s, `doctor` all ok with titles, the ffmpeg used is the one inside the app, a video of 17.36 s with picture and sound.
- Not shown: that job drew the older of the two Intel machines (macOS 15.7.9), the one where Homebrew still had its packages. The new way never calls Homebrew, but it had not run on the newer machine when this was written. Nobody has opened this image on a Mac of their own. After the release, field run 48614434087 on main drew the newer machine (image 20261207.0896.2, macOS 15.8.3), the one where Homebrew builds from source: the Intel image was built with the carried ffmpeg and passed 15 of 15 there too.
- Nothing in the editor changed. The Windows program, the Android app and the phone page are 0.11.5 with a new number. 119 tests, as before.

## 0.11.5 - 2026-12-10

A card's project has a name.

- Why: found by reading a made-up a6400 card behind a drive letter through the whole app on the office PC. With the name field left empty the project was called "CLIP". That is the name of the folder, and it is the same on every a6400 card, so every card would have been "CLIP" in the list of projects.
- A project read from a camera's own folder (CLIP, STREAM, 100ANV01, 100APPLE and the like) with no name given is now called "Card" and the day of its newest clip, for example "Card 2026-12-10". A second one of the same day gets "(2)". Any other folder still gives its own name, and a name typed in the field is used as it is. The command line (edit <folder>) does the same.
- Tests: two more unit tests (119 in all).
- The walk that found it, on the office PC in Edge with the card at S:\PRIVATE\M4ROOT\CLIP (a folder mapped to a drive letter): card found by itself, one click takes it, 8 clips read, the camera's sheet read (ILCE-6400, S-Log2 on one clip), an edit of 9 cuts, a preview of 18.72 s with picture and sound, nothing written to the card. With 0.11.3 the project was "CLIP"; with this version "Card 2026-12-10".
- About the release of 0.11.3: it was first published without the disk image for Intel Macs. On GitHub's Intel Mac, Homebrew built ffmpeg's libraries from source that time and the job hit its 75-minute limit. The same job started again seven minutes after it was stopped took 12 minutes and put the image on the release. Nothing in Sunting changed between the two, and why Homebrew built from source the first time was not found out.
- Not shown: a real card in a real reader, still. The drive letter was made with subst, which Windows reports as a fixed drive.

## 0.11.4 - 2026-12-10

A clip's picture stays up while its colour is corrected.

- Footage page: when you correct the colour a clip was 'shot in', its picture stays up until the new one is drawn. Before, the old picture was removed first, and a page that looked in that moment got none.
- Checked on a real Intel MacBook Pro with the released Mac program (0.11.2) installed from its .dmg: the walk-through passed 47 of 47, a style was learned from a YouTube link, and the phone footage page showed this fault.

## 0.11.3 - 2026-12-10

The camera card is found.

- Why: the one thing this editor has not had is Juwen's own a6400 card, and the app pointed at the wrong folder for it. The example on the start page and the command in the README said D:\DCIM\100MSDCF. On an a6400 card that folder holds the photos. The video is in PRIVATE\M4ROOT\CLIP (Sony's Help Guide for the ILCE-6400).
- A card that is in the computer is offered on the start page: the folder with the video, how many clips, the time of the newest, and a button that puts the folder in the field. Looked for: Sony XAVC S (PRIVATE\M4ROOT\CLIP), Sony AVCHD, Sony's plain MP4 folder, and DCIM one folder deep for phones and other cameras. With no card in, a button looks again and says where an a6400 keeps its video.
- Where it looks: removable and fixed drives on Windows, /Volumes on a Mac, /media and /run/media on Linux. Network drives are left alone. Nothing is read from the card until Read my footage is pressed.
- The example on the start page and in the README is now F:\PRIVATE\M4ROOT\CLIP.
- Tests: four unit tests (116 in all) and three checks of the start page in a real browser with a made-up card (18 in that script now).
- Corrected text: the entries of 0.11.1 and 0.11.2 said that two earlier first starts on GitHub's Windows machine had the same report. One had, the release run of 0.11.0. The one before 0.10.0 was another fault with another report. The downloads of 0.11.2 still carry the old sentences.
- Not shown: a real card. None was in the computer this was made on; the card in the tests is a folder with the right names and files that are not video. The Mac and Linux places were not tried with a card either.

## 0.11.2 - 2026-12-10

One answer about ffmpeg is from one moment.

- Why: the released 0.11.1 Windows program was started on one office PC, and it showed the fault that 0.11.1 was made for: 14 of 15 checks, the start page was last told "not ready, nothing being fetched". This time the report also said that ffmpeg had answered. So the cause that 0.11.1 assumed, a new ffmpeg that does not answer, was not the cause.
- The cause, seen on that PC by asking the editor without a pause while it fetched ffmpeg: the fetch puts ffmpeg.exe in place, then ffprobe.exe. A question that comes between the two finds ffmpeg, does not find ffprobe, and then asks the new ffmpeg what it can do, which took 2.8 s. The fetch ended inside those seconds. The answer then said "ffprobe missing" from before the end and "nothing being fetched" from after it. That was true of no moment, and the page stopped asking on it, with its buttons off. By the page's code it then shows "ffmpeg is missing" and a Python command; the page itself was not seen.
- What changed: the editor reads how the fetch stands before it looks at the tools, not after. A question that came while ffmpeg was being fetched is answered "being fetched", and the page asks again two seconds later. Asked the same way after the change: a question that took 1.3 s with the end of the fetch inside it was answered "being fetched", and the next one "ready".
- Checks: one new test (112) with the fetch ending while the tools are looked at; it fails on the 0.11.1 code. What 0.11.1 added stays: it covers an ffmpeg that does not answer, which has not been seen to happen.
- Not shown: that the earlier case on GitHub's Windows machine (the release run of 0.11.0) had this cause. Its report says the same "not ready, nothing being fetched" and nothing more. With the page's own rhythm of one question every two seconds the mixed answer comes by chance: one run of that kind on the office PC did not have it.

## 0.11.1 - 2026-12-10

The start page keeps asking when a new ffmpeg has not answered yet.

- Why: the release of 0.11.0 stopped itself, so 0.11.0 has no downloads and this version carries its changes. On GitHub's Windows machine the packed program fetched ffmpeg on its first start, and the start page was last told "not ready, nothing being fetched" (14 of 15 checks, run 48496346729). The last run before 0.10.0 had also left the start page behind on a first start, with another report: there the page's first question got no answer at all. (Corrected on 10 Dec: this line first called the two one fault.) 0.10.0 made the editor answer "not yet" instead of failing when a new ffmpeg cannot be started for a moment, but after the fetch the page asked only once, and with that answer it stayed where it was, buttons off.
- What changed: the editor now tells the page when ffmpeg is on the disk and has not answered yet. The page says "Checking ffmpeg. The buttons switch on when it answers." and asks again every two seconds. After a minute without an answer it says that ffmpeg is here but does not start, and to close Sunting and start it again. Before, it said that this ffmpeg cannot draw titles, which nobody knew at that point.
- The same holds for a page that is opened just after the fetch has ended.
- Checks: two new tests (111). One tells the three cases apart: ffmpeg did not answer, ffmpeg answered and has no title filter, ffmpeg is not there. The other asks that the program's own report waits while the page is still being told that ffmpeg has not answered. The start page in a real browser (`tests/first_start_flow.py`, 15 checks) has the new case and now runs in the click-through jobs of the field workflow; before it was run by hand.
- Not shown: why the new ffmpeg did not answer. The page on GitHub's machine was not seen; the report of the run says what it was last told. A virus scanner holding the new file for a moment would explain it and is covered by the change. The fault came once in the runs of this check on that kind of machine and not in the others, so a run that passes does not show the fix at work; the browser check with a made-up answer does.

## 0.11.0 - 2026-12-10

A shot you have seen before lies over the join of two takes, and the talk goes on under it.

- Why: after 0.10.0 two language models, asked to act as an editor on the first cut of the test card, both still named the shot that stood between the two takes: the viewer had seen it in the opening, and it stopped the talk a second time.
- What changed: where two takes meet and no new shot is left for the gap, a shot seen before no longer stands between them. It lies over the join: up to one second over the end of the first take and the same over the start of the next, cut on a whole frame, while the talk runs on under it. Each of the two takes keeps at least one second of the speaker. Where a take is too short for that, or after the last take, nothing changes.
- On a thin card, where no piece as long as the other shots is left, the join gets a shorter piece (1.2 to 2 seconds). The opening and the close choose their shots first, so the join never takes theirs.
- A talking clip's own silent part can still stand between two takes when the clip is mostly silence (under four tenths talk): that is counted as a new shot, as before.
- On the Review Board every take lists the shots that lie over it ("C0003.MP4 over the join with cut 6 · 1.0 s") with a × to take the shot off. Taking a shot off a join takes both halves. In the count of what you changed this is "uncovered". First cuts kept before 0.11.0 do not say what lay over a take, so for them it stays 0.
- The pace number (cuts per minute) on the board and in the plan now counts picture changes: a shot over the middle of a take is two, one over an end is one, and a join that a shot lies across is none.
- Export: a shot over the end of a take holds to the last frame before the join, so the speaker cannot flash for one frame between the two halves. The end of a take can be trimmed and the shot stays on it.
- Speech: the field run on the released 0.10.0 ended the 60 s talk on eight made-up words, "and you're going to have to do that." Whisper was sure of two of them, so the rule for unsure last words stopped there and six stayed in the transcript. Six of the eight had no length at all. An ending like that is now left out too: it starts on an unsure word, is written faster than anyone talks, two thirds of it or more is unsure and half of its words or more have no length. Tested on the words of that one run. A wrong ending that Whisper is sure of, with times that could be said, still gets through.
- Four new tests (109), one new check in the click-through of the editor (47) and one new check of the whole card (29).
- Not known: if a person likes it. The rule comes from the remarks of two models that saw stills and words, not from an editor who watched it play. Tested on made-up takes and one sample card.

## 0.10.0 - 2026-12-10

The editor counts what you change after its first cut, and puts shots between thoughts.

- Why: the rubric's top mark for the first cut is "an editor would change three things or fewer". Nothing ever counted that. Now the editor keeps its own first cut of every edit and counts what you change after it: beats dropped, added, swapped for another take, trimmed, reworded and moved. One cut counts once, however many things you did to it. Marks and notes are not changes.
- Where you see it: the Review Board has a "changed by you" number that follows every save, the Export page says how far the edit is from the first cut in one line, and each finished video in the list says how many changes it had. The same numbers are in `changes` of `GET /api/project/<id>` and in `fixes` of each render record. Edits made before 0.10.0 have no first cut kept, so they show nothing.
- It is a count, not a judgement. It does not know if a change was a fix or a taste. No person's edit has been counted with it yet; it is there so that the first real edit from an a6400 card gives a number.
- Until a person does that, a stand-in: the first cut of the test card (two takes of a talk, three a6400 shots, two spoiled shots; sample files, not mine) was put before two language models that were asked to act as an editor and to name the cuts they would change. They get the cut list, the words and one still per cut. They cannot hear it or watch it move, and their counts move by one or two from one run to the next. They named 9 and 11 of the 18 cuts, and the same fault: three shots stood between a question and its answer, three more in the middle of the answer and three more after the talk had ended, all of them pieces of the same three clips.
- So the planner puts shots between thoughts now: where the speaker changes clip or stops for more than 1.5 s, never between a sentence and the one that follows straight on. And the length you ask for is a ceiling, not a number to fill. A shot the video has not shown yet is shown once; one it has shown already (in the opening, at the close or earlier) comes back once between two thoughts at most, the one seen least often first. A card with few shots therefore gives a shorter video than its target: the test card comes out at 26.2 s in 10 cuts for a target of 40 s (it was 38.96 s in 18 cuts).
- The same two models on the new first cut of that card: 8 and 6 cuts to change after the first rule alone, 4 and 3 after both. Both still want the one shot between the two takes gone, and both find street shots a poor opening for a talk about science, which is how the test card was put together. This is one card and two models, not an editor.
- The step that opens the browser, which 0.8.2 left untried, was run with the released 0.8.2 on the office PC: the window was started so that its engine could reach nothing, the program loaded it again after 25 s, then opened the editor in the default browser, the browser's page called the editor, and the report said `browser`. 56.3 s from start to end.
- The Windows check of the packed program has a 15th check for that step. It gives the window an engine folder with nothing in it, so the engine cannot start: the program writes the engine's error to the log, loads again after 25 s and then opens the editor in the browser. Seen on GitHub's machine and on the office PC (112.8 s there, while the PC was busy with other work). Cutting the window off from the network, which is what emptied it on the office PC, did not empty it on GitHub's machine; why is not known.
- The released 0.8.2 was started 12 more times on that PC, each into a new data folder: 12 of 12 loaded the editor in the window, with no reload and no browser. Eleven took 6.4 to 13.9 s. One took 126.8 s, with about 122 s between the program's first log line and the window engine making its folder, so nothing was on the screen for two minutes. The cause is not known. A first run of a newly written ffmpeg took 1.1 to 5.2 s in 24 tries, so that alone is not it.
- So the log now says when each step of the start happened, in seconds since the start (`+3.2 s: starting the window`): the tools were looked at, the window was started, the window is on the screen, the window's page called the editor. The next slow start will say where the time went.
- Found by that check on the last run before the release, the seventeenth fault: on GitHub's Windows machine the start page asked its first question 3.2 s after the start, while the program was still writing `ffmpeg.exe`. The program tried to start the half-written file, Windows refused, and the page got an error for an answer. It never asked again, so it would have stayed on "Starting Sunting…" until the program was closed. 14 of 15 (run 48465664601); the same check had passed on every run before, so it takes the page asking in the second or two the file is written in. Three changes: ffmpeg is written under another name and gets its own when it is whole; a tool that cannot be started this moment is an answer (not ready), not an error; and the page asks its first question again, six times in 7.5 s, and then says what is wrong instead of staying empty. What the page showed on that machine was not seen: it is read from the program's report (one call, nothing told) and from starting a program that is still being written on this PC, which Windows refuses.
- Five new tests (105), four new checks in the click-through of the editor (46) and one new check of the whole card (28).

## 0.9.0 - 2026-12-10

The Mac program is a release download, for both kinds of Mac.

- Two new downloads: `Sunting-macOS-AppleSilicon.dmg` (M1 and later) and `Sunting-macOS-Intel.dmg`. Open the disk image and drag Sunting to Applications. It is the editor in its own window with Python and ffmpeg inside, so the Mac needs neither. It needs macOS 15 or newer.
- The release builds each one on a GitHub Mac of its kind, opens the disk image, copies the app out the way a user does, moves Homebrew away and runs the 15 checks of the packed program on it. A disk image that fails is left out, and the release notes say so. The other downloads do not wait for the Macs.
- It is not signed with an Apple developer certificate, so macOS stops it the first time: try to open it once, then System Settings, Privacy & Security, Open Anyway. The build checks that the app's own seal is whole after the trip through the disk image (macOS calls an app with a broken seal damaged and offers no way to open it) and records that macOS's own check answers `rejected`, as it does for every app without a certificate.
- The ffmpeg inside is Homebrew's `ffmpeg-full` build, under the GNU General Public License, version 3 or later. It is passed on unchanged, as a program of its own that Sunting starts. Its papers are in `Sunting.app/Contents/Resources/ffmpeg-licences`: its licence, its build settings, and for each of the 103 libraries it was linked with the version, the licence, where the source is and the licence files. Homebrew's packages bring no licence file for glib and leptonica, so theirs are taken from the library's source; `ca-certificates`, a list of certificates, has none. Where Homebrew's source link is for another version than the one inside, the sheet says so (one library in the Intel image). This is my reading of what the licence asks of someone who passes the program on, not a lawyer's.
- Found while checking: on GitHub's macOS 15 machines the app took about 40 s to start, every time, and 35 s of that passed before its first word in the log. A sample of the waiting program showed Python's own web server asking the system for the name behind 127.0.0.1, an answer nothing uses. The editor's server no longer asks. After that the app's own code ran after 0.8 s and the window was loaded and closed again after 4.7 s on the Apple-silicon machine, and after 1.2 s and 4.8 s on the Intel one (13.4 s on its first start there). `python -m sunting` uses the same server, so it no longer waits there either. Whether a Mac at home ever waited like this is not known.
- The check of the packed program now says where the time of a start goes (its own code runs, the page is loaded, the program is gone), starts the Mac app three times and checks the papers of the ffmpeg inside. One new test (100).
- Not shown: nobody has opened either disk image on a Mac of their own, so what macOS says to one that came through a browser was not seen (the machine that checked it had built it). The Intel image was started on GitHub's Intel Mac, not yet on the Intel MacBook Pro the app was first made on. The Intel image carries ffmpeg 9.0.1 and the Apple-silicon one 9.1: that is what Homebrew had for each.

## 0.8.2 - 2026-12-09

A window that stays empty is not left that way.

- The released 0.8.1 program was downloaded on the office PC, compared with `SHA256SUMS.txt` and put through the 14 checks: 12 of 14. What 0.8.1 was made for worked: ffmpeg arrived (the first download came in damaged and the program started over by itself), `doctor` was all ok, the sample clips were made, speech was heard in 3 of 8 of them and a 34.72 s video was written. But the window opened and its page never loaded, for the whole 350 s the program ran, and nothing said why.
- I could not make it happen again. The same program was started four more times on that PC: once more with ffmpeg already there (window in 6.4 s), twice into a new data folder (26.7 s and 47.5 s, one of them with a damaged download put there on purpose), and the build of the branch had loaded there an hour earlier. So the cause is not known. What is known is what the program did about it: nothing.
- Now the program watches its own window. If the page has not called the editor 25 s after the start, the window is told to load it again. If it is still empty 25 s later, the editor is opened in the browser, where it works the same, and the window's title says so and that closing it stops the editor. Each step is written to `sunting-app.log`.
- What pywebview itself reports (a browser engine that did not start, for instance) is written to `sunting-app.log` too. Before, it went nowhere in a packed program, which is why the empty window left no trace.
- Tried with a real window on that PC: a window opened on an empty page had the editor in it after being told to load it again, and a window that refuses to load anything led to the browser step and got the new title. The step that really opens the browser was not run there, to keep tabs from opening on a computer in use; it is the same call the launcher zip has always used.
- The window report says how the window got its page (`window`, `reloaded`, `browser`), and the check of the packed program does not count an editor that had to be opened in the browser as a window that loaded. Five new tests (99).

## 0.8.1 - 2026-12-09

The Windows program gets its ffmpeg on an office PC.

- The released 0.8.0 program was started on a second real Windows computer, an office PC, with the same 13 checks: 5 of 13. The window opened and loaded the editor, but ffmpeg never arrived, so nothing could be edited. Two faults, both fixed here.
- Thirteenth fault: every download was refused over a certificate. The Python inside the program (3.12) does not accept the Windows certificate list when it holds an in-between certificate without the one that signed it; Python 3.13, which the tests and the launcher zip run on, does. A refused download is now tried again against the system's list read the way 3.13 reads it, then against certifi's list. The certificate and the name of the site are still checked every time. ffmpeg and the list of title-engine packages now go through that same download; before they had their own.
- Found while proving that fix with a real Python 3.12 on that PC: a request that was sent once through a proxy cannot be sent again (urllib rewrites it for the proxy, and the second try came back 502). Every try now gets its own copy.
- Fourteenth fault: on its first start the program's start page said `ffmpeg is missing. Close this, run: python -m sunting doctor --fix`, a Python command in a program that has no Python, with both buttons off, and it stayed like that after ffmpeg had arrived. The page now says that ffmpeg is being fetched, asks again every 2 s, and switches its buttons on by itself. If the fetch fails it says why and where to put `ffmpeg.exe` and `ffprobe.exe` by hand.
- The check of the packed program has a 14th check for this: after a first start the page is not left saying that ffmpeg is missing (what the page was last told is written down by the program). `tests/first_start_flow.py` walks the same thing in a real browser (9 checks, run by hand).
- 94 tests (was 84): eight for the first start and the certificate lists, two for the window (it fetches ffmpeg while the page follows; its report waits for the answer to the page's first question).

## 0.8.0 - 2026-12-09

The editor as a Windows program that needs no Python.

- New download: `Sunting-Windows-App.zip` (156 MB; 404 MB and 371 files unzipped). Unzip it, open the `Sunting` folder, double-click `Sunting.exe`. Python and everything the editor is made of are inside, with the licence files of the packed packages. It is not signed, so Windows asks once (More info, Run anyway). It needs Edge WebView2, which is part of Windows 11, and it downloads ffmpeg (about 100 MB) on its first start, as the zip with the launcher does.
- The release builds the program, unzips it, starts it and checks it before anything is published: 13 checks in `scripts/app_field.py`. The program is started with no Python on its PATH, by itself (the window loads the editor and closes: exit code 0) and with words after its name. On GitHub's Windows machine (run 48381947245): 13 of 13, the window loaded the editor in 6 s in Edge WebView2, and `doctor`, `demo` and `edit` went from sample clips to a 38 s video with picture and sound, with speech heard in 3 of 8 clips.
- The packed program is also the command line: `Sunting.exe doctor`, `Sunting.exe demo`, `Sunting.exe edit <folder>`. A program with a window has no terminal, so what it says goes to `sunting-app.log` in the data folder.
- Eleventh fault, found by that check on its first run (48373812941, 10 of 12): started from a short PATH, `demo` stopped half way because it could not start PowerShell for the voice, and the program then waited in an error box nobody could see until the check stopped it after 900 s. Now PowerShell is started by its full path, sample clips fall back to tones when no voice can be started, and a fault in a packed command is written to the log and ends the program with code 1.
- Twelfth fault, found by the same check on a Mac (48379308135, 11 of 12): the packed app did not use the ffmpeg packed inside it when Homebrew's ffmpeg was installed, because on a Mac that folder was looked at first. The packed one now comes first, and the check names the ffmpeg in use. On GitHub's Apple-silicon Mac with Homebrew taken away for the check (48381947245): 13 of 13.
- Sample clips on a Mac now use the Mac's own voice (`say`). Before, the talking clips had tones, so the sample showed no talk cut and no caption on a Mac.
- Limits: the Windows program was checked on GitHub's Windows machine only, which has Python installed (the program was started without it on its PATH; a computer with no Python at all was not tried). Nobody clicked through the window. There is no Mac app on the release: the build on GitHub is for Apple silicon, it is not signed with a developer certificate, and whether Homebrew's ffmpeg may be passed on inside it was not checked. Remotion and HyperFrames titles still need Node.js. The editor itself is the one of 0.7.1, and three tests were added (84).

## 0.7.1 - 2026-12-09

A short made-up ending is left out.

- Speech: the field run on the released 0.5.2 (run 48327754701) heard "used in research, and that's what you can do." at the end of the 60 s talk with the quick setting. The talk goes on "research, or understanding data". The six made-up words were written into 0.44 s and the recognition gave them a probability of 0.00 to 0.44. 0.5.2 left out only the last one ("do."): the rule for fast words needs seven in a row and the rule for the last word looks at the last 0.35 s. Now the last words of a recording are left out when there are three or more of them, every one is unsure (under 0.5), they end within a second of the end of the recording and they are written faster than anyone talks. They are kept in the clip's analysis file under `unsaid`.
- The field check had passed with that fault in it (10 of 10). It held the ends of the twelve cuts against a longer cut, but not the ends of the two whole-talk runs, which are other sound files. It now does both. On the 0.5.2 result the new check finds five words at the end that are not said. The speech result now also keeps the last four captions, and the job prints which processor it ran on, because the same talk comes out differently on different machines.
- The new rule was run over the last words of 96 cuts written down by four earlier field runs: it removes nothing there. Two new tests use the words of the faulty run.
- Limits: whether one of the five words was drawn as a caption in that run was not recorded (the result kept the first twelve captions only). The rule has one real ending behind it. A made-up ending that the recognition is sure of, one of only one or two words that ends more than 0.35 s before the end, or one that is given enough time is still not caught. All of this was measured on one English talk.

## 0.7.0 - 2026-12-09

iPhone 15 Pro footage.

- iPhone 15 Pro footage: .MOV clips are read next to camera clips, with the phone's name and its local time.
- HDR video (HEVC 10-bit, HLG in BT.2020, Dolby Vision) is toned down to normal video by the same exact colour table as a camera's HLG.
- ProRes in Apple Log is recognised (Apple, ProRes, BT.2020, no HDR tag) and gets Apple's published log curve and the BT.2020 colour conversion.
- Upright clips stay upright, the phone's wobbling frame rate is made steady in the proxy, and its data tracks are left out.
- Where a clip was shot never leaves the clip: proxies and renders carry none of the source's tags.
- Footage page: HDR and portrait tags, every camera named, and a 'shot in' picker to correct a clip's colour by hand.
- `python -m sunting demo --phone` writes clips built like an iPhone 15 Pro's files.

## 0.6.0 - 2026-12-09

An app with its own window.

- Sunting is a program of its own: `python -m sunting app` opens the editor in its own window instead of a browser tab, and closing the window stops it.
- `scripts/build_app.py` packs it with Python and ffmpeg into Sunting.app (Mac) or Sunting.exe (Windows), so the computer that runs it needs no Python.
- In the app, 'choose a folder' is the system's own window, owned by the app.
- Speech recognition also works where onnxruntime has no build (an Intel Mac on Python 3.14): the whole clip is transcribed instead of only the parts with a voice.

## 0.5.2 - 2026-12-09

Pieces of one clip are not put back to back.

- Planner: on a card with few shots the edit put pieces of the same clip one after the other. A field run on a6400 sample files showed the same traffic light three times in a row, and four such joins in a 39 s video. It looks like a jump. Where another shot of the same day can go between two pieces of one clip, the planner now puts it there. Only the plain shots between the talk change places. The opening shots, the closing shot, a shot that carries a title, the talk and the cards stay where they are.
- New field check, a whole card: a real talk in two clips (the second half said again in a second clip, as a second take), three a6400 camera files as shots, and two shots spoiled on purpose (one out of focus, one far too dark). It checks the order of the edit (three shots, the DAY card, talk with shots between the lines, one closing shot), that the spoiled shots are left out and not offered as a swap, that the lines said again come from the second take only, the frame count, the length of the sound, and, on the finished video, that the sound under each caption is the sound of that caption's words.
- Result on the branch: 26 of 26 (run 48324191634). The released 0.5.1 gave 25 of 26 on the same check (run 48322999635); the one that failed is the fault above.
- Limits: shots of one day are no longer always in the order they were shot. Two pieces of one clip can still meet when no other plain shot of that day is left to go between them. The second take in the check is the same sound cut again, the easiest kind of retake. The two spoiled shots were made with a blur and a darkening filter, not by a camera.

## 0.5.1 - 2026-12-09

No captions for words nobody said.

- Speech: when a clip stops in the middle of a word, the speech recognition guesses the rest. The field check that cuts a real talk at twelve lengths caught it: with the cut inside the word understanding, the quick setting wrote "research for scientists." where the talk goes on "research, or understanding data". The recognition gave those two words a probability of 0.3 and 0.0. A last word that ends within 0.35 s of the end of the recording and has a probability under 0.5 is now left out, and the word before it by the same rule.
- Speech: in one earlier field run the quick setting added ten words to the end of the same talk ("and it's going to be a big part of it") that are not in the recording, and captions are made from that transcript. Words written faster than anyone can say them, seven or more in a row, are left out of the transcript and the captions.
- The words left out are kept in the clip's analysis file under `cut_off` and `unsaid` and printed while the footage is read, so nothing disappears without a trace.
- Limits: an unsure last word that is really said is left out too when the recording stops within 0.35 s of it (seen in the field check: the word understanding, with the cut 0.03 s after it). A wrong guess the recognition is sure of stays. The ten-word ending came up in one of seven runs and its word times were not recorded, so that rule is built from where the words had to fit, and it has not been seen catching a real case.
- Field checks: the talk is cut at twelve lengths with both speech settings and each cut is compared with a longer one, so words at the end that are not said are counted. The Android check waited for the word Drop, which is also inside AirDrop on the first page; it now waits for the buttons. The iOS Simulator step fails when Safari never opened the page.

## 0.5.0 - 2026-12-09

Title designs and captions that follow the voice.

- Style Lab: three title designs to choose from. Rise (words rise out of a line, as before), Plate (dark or light words on a block of the accent colour that wipes in) and Typed (letters appear one by one, with a cursor in Remotion and HyperFrames). A sketch next to the choice shows the design moving.
- Style Lab: two caption designs. Whole phrase (as before) or Word being said: the whole phrase stays on screen and the word being spoken is in the accent colour. The times come from the speech recognition; a caption you reword on the board is spread over its time by the length of the words.
- Day cards: on a card that ends in a number (DAY 12) the number rolls up from the one before it. Remotion and HyperFrames only; the built-in engine shows the number without the roll.
- All three title engines draw every design. The built-in engine does it with ffmpeg alone, as a plainer version.
- Founder POV now uses Plate with Word being said, Night city uses Typed. Styles saved before 0.5.0 keep Rise and Whole phrase.
- A Remotion engine installed by an older version gets the new designs on the next render, without installing again.
- Field checks: a new job renders every design in every engine on a GitHub Windows machine and measures the frames (the plate, the typing, the rolling number, the accent word moving along the caption).

## 0.4.0 - 2026-12-09

Scrub with the look and the sound, a style match that is checked.

- Review Board: the frame slider can show each frame with its look, cropped and graded as the export will show it, and not only the camera's own picture. Press look next to the slider. The graded stretch is made on the first ask and kept until the cut or the look changes; one step of the slider is one frame of it.
- Review Board: the slider plays a short piece of the sound, about a tenth of a second, at each frame it stops on, so a cut can be placed on a word or a beat. Press sound to turn it off.
- Style Lab: Match my footage now compares nine numbers, not five. Added: brightness, warm highlights over cool shadows, corners against the middle, and colour apart from the tint. The matching moves exposure, split toning and the vignette as well as contrast, colour and warmth. A style learned before 0.4.0 keeps its five numbers and still works.
- Style Lab: frames of your own footage with the style on are shown under the frames of the reference, so the match can be judged by eye and not only by its score.
- Style Lab: the match is now checked by a round trip. A known look is put on real clips, learned back from that video alone, matched, and the result compared with the known look picture by picture (Delta E, where about 2 is just visible). This showed that the matching in 0.3.1 could leave the picture further from the look than no look at all: 10.66 against 5.94 on real 4K clips. Two causes were found and fixed. Five numbers left exposure and split toning unmatched, and film grain was read as colour that no slider could remove, so the matching drained the real colour (the saturation slider went to 0.08 for a true 0.85 on S-Log3 clips). Grain is now left off and frames are averaged while colour is measured. After the fixes the same clips come back at 2.15 (warm and faded) and 2.07 (cool and hard); a6400 S-Log3 clips at 3.29 and 4.23, HLG clips at 2.57 and 2.56.
- The round trip is the best case: the same footage, and a look made with these same sliders. A real reference is other footage graded in another tool and will come back less well.

## 0.3.1 - 2026-12-09

Scrub to a frame, choose how carefully speech is heard, S-Log2 from older bodies.

- Review Board: every cut has a slider that stops on any single frame of the clip, from one second before the cut to one second after it, with one-frame step buttons. Start here and End here move the cut's edge to the frame shown. Before this a cut could only be played from its start.
- Footage: how carefully speech is heard can now be chosen in the app (quick, careful, most careful, rough, or off), when you start a project and later on the Footage page. Before this only the command line could change it. The project remembers the choice, and reading the folder again keeps it. Asked for because the quick model misheard a web address in a field check.
- Colour: some older Sony bodies name the camera inside the MP4 but leave the picture profile out, so an S-Log2 clip was treated as a normal one and stayed flat and grey. The profile is now also read from the camera's timed data track. Found with a real S-Log2 clip from an a7S II; after the fix its tonal spread went from 119 to 215 of 255 with nothing clipped or crushed.

## 0.3.0 - 2026-12-09

Exact Sony colour, whole sentences, field checks.

- Colour: S-Log2, S-Log3 and HLG clips are now converted with Sony's and the BT.2100 published formulas and the camera's own colour gamut (S-Gamut, S-Gamut3.Cine, BT.2020), with a soft highlight shoulder. Before this it was an approximate curve. The maths is checked against the published grey and white levels, and ffmpeg's output is checked against the maths.
- Log clips are scored, and shown on the Footage page, as they will look after the transform, not as the flat grey picture the camera wrote.
- Talk: a sentence that is longer than the style allows is now split at its last comma or breath, not at the word where the time ran out. The end of a sentence is never used without its beginning, and no cutaway shot is put between the two halves. Found by running a real one-minute talk through the editor.
- Captions: a web address is written as one word (science.nasa.gov), not spaced out.
- Review Board: a cut can be played with its look, cropped and graded as the export will show it, not only as the plain clip. The small file is made on the first ask and kept until the cut or the look changes.
- Style Lab: a soft cut or a fade in a reference video is counted once, not once per changing frame. On a ten-minute film the count now agrees with ffmpeg's own scene detector (138 against 123).
- Learning from a YouTube link tries three player clients before giving up, and the message says when the site asked for a sign-in.
- Phone test: on Safari's engine Save notes goes to the share sheet, and the test now checks the file handed to it.
- Field checks: a second set of checks that runs on real machines and real recordings (the download unzipped and used on Windows and on a Mac, the phone page in Safari's engine and the iOS Simulator, the Android app in an emulator, a6400 S-Log3 and HLG camera files, real speech, a style learned from a video link). See the README for what each one found.
- The browser walk-throughs run in Edge, Chromium or WebKit (SUNTING_BROWSER), so they work on a Mac too.

## 0.2.0 - 2026-12-09

Real camera files, style match, phone review.

- Real camera files: tested on Sony 4K XAVC S clips straight off the card. Camera model, picture profile and date are now read from inside the MP4 when the XML sidecar was not copied.
- Thin footage: with only a few clips the montage uses fewer, longer shots instead of slicing one clip into back-to-back pieces.
- Style Lab: a learned style is matched on your own footage. Sunting grades your frames, measures them against the reference and corrects the sliders, then shows the reference frames, both sets of numbers and a score out of 100.
- Learning a style now keeps three small frames of the reference next to the numbers. The reference video is still deleted.
- Review Board: Redo (button, Ctrl+Y), and Shift+click on a trim button moves the edge exactly one frame.
- Phone version: make a small review file, open it in the Sunting phone page (iPhone and Android), mark, reword, reorder and note the cuts, and bring the notes back with one Undo-able import.
- Downloads for Windows, macOS and Android are built from the release tag; tests run on Windows and macOS.
- Mac: the first test run on a Mac found that Homebrew's plain ffmpeg has no libass, so titles could not be drawn. Sunting now looks for `ffmpeg-full` first, and the start page and `doctor` say what to install.

## 0.1.0 - 2026-12-08

First version.

- Footage: reads a folder of camera clips; Sony a6400 sidecar files tell the editor which colour profile was used.
- AI pass: every clip is scored for sharpness, light and shake; speech is transcribed with Whisper; repeated lines keep only the last take.
- Style Lab: four looks, live sliders on your own frame, save your own style, learn pace and colour from a reference video.
- Templates: Day X diary, Week recap, Montage, Talking point.
- Review Board: every cut with the reason it was picked; keep, drop, reorder, trim, swap, fix captions, approve or flag.
- Undo on the Review Board (button and Ctrl+Z).
- Export: quick preview or full-resolution render; titles by the built-in engine, Remotion or HyperFrames.
- Renders are frame-exact: every cut is a whole number of frames and picture and sound end together.
- Version history inside the app (What's new).
