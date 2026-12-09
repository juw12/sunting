# Sunting - /hone run log

Goal (Juwen, 2026-12-08): an AI video editor for my Sony a6400 clips that cuts founder-diary style videos in my own style, with templates to pick, an AI workflow, Style Lab, Edit Review Board, Remotion, HyperFrames, ffmpeg, Whisper and yt-dlp.

## Run queue

- [x] Engine: ingest, proxies, Sony metadata (sidecar or inside the MP4), picture scoring, Whisper transcript, retake removal
- [x] Planner with four templates and a reason on every cut
- [x] Style Lab: four looks, live sliders on own frames, save own style, learn from a reference (file or link), match it on own footage with a score
- [x] Review Board: good / fix / drop, reorder, trim (0.2 s or one frame), swap, captions and titles, autosave, play a cut in place, undo and redo
- [x] Export: preview and final, three title engines, versions kept
- [x] Tests (31), the UI walk-through in Edge (32 checks), the phone page walk-through (11 checks)
- [x] Docs, changelog, in-app version history, launcher, icon, skill
- [x] Real camera files through the whole pipeline (Sony a6100 4K sample files; see Round 3)
- [x] Phone version: review page for iPhone and Android, Android APK built in CI
- [x] Public: repo, release with four downloads, phone page, profile, portfolio (see Ship)
- [ ] Juwen's own a6400 clips, with speech, through the whole pipeline (needs his clips)
- [ ] Real S-Log2 / S-Log3 / HLG footage
- [ ] Learn from a YouTube link (YouTube is blocked on the network used; works on a reachable link)
- [ ] Someone opens the app on a Mac and the phone app on a real phone
- [ ] Graded per-cut playback; richer Remotion / HyperFrames title designs

## Assumptions

- Assumed: product name Sunting (Indonesian for "edit"), repo juw12/sunting. Default style is called "Founder POV": the builder's own reading of the fast founder-diary vlog format. No creator's name is used on any public surface.
- Assumed: local-first and free, no API keys. "AI" = Whisper transcript + OpenCV picture scoring + a rule-based planner. The project and cut list are plain JSON so an agent can edit them.
- Assumed: "a6400 raws" means the camera's clips (XAVC S MP4 plus the C0001M01.XML sidecar). The sidecar's gamma picks the input transform: Rec.709 as is; S-Log2, S-Log3 and HLG approximate; a .cube LUT can be set per project.
- Assumed: the built-in title engine is ffmpeg subtitles (always works); Remotion and HyperFrames are optional overlay engines installed on demand into E:\Sunting\engines.
- Assumed: theme handoff-lamp (near-black ground does not tint how a grade is judged; amber matches the default title accent).
- Assumed: Whisper models from the ModelScope copy and npm packages from registry.npmmirror.com when the default hosts are blocked.
- Assumed: soft or dark shots (score under 0.6 of the median) are left out even when the video then ends shorter than asked; the board says so.
- Assumed: HyperFrames telemetry off and its global AI-skills install skipped; proxy variables removed for the engines' child processes.
- Assumed: picture and sound are rendered in separate ffmpeg passes (a little slower) because one pass dropped frames with ffmpeg 8.0.
- Assumed: a title may run across following cuts but stops where the next title or card starts.
- Assumed: a reference video downloaded for learning is deleted after measuring; only numbers are kept.
- Assumed: no sample project is left in E:\Sunting\projects; "Try with sample clips" on the start page makes one in under a minute.
- Assumed: the Windows and Mac downloads are zips of the source with a launcher (`Sunting.bat`, `Sunting.command`); they need Python installed. A one-file installer is not built. The Mac zip is published but has not been run on a Mac.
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
- Assumed: the Dependabot pull request that bumps nine GitHub Actions (#4) stays open. Its tests pass on both systems, but pull-request checks do not run the release or phone-page workflows, so it should be merged together with the next release.
- Assumed: the portfolio card and the landing page show the Review Board of the made-up sample project, not real footage.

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

v3 scores lower than v2 on the absolute scale (6.59 mean of two runs against 7.20). Head to head (`council.py pair`, v2 sheet against v3 sheet, text only) 3 of 3 judges picked v3. The v3 sheet is the first one that reports a real-footage run, and it says what that run did not cover (no speech, nobody counted fixes) and that the style match scored 37/100 on the sample; the judges marked C1, C2 and C4 down for that. No feature was removed and every gate passes. v3 is kept on the head-to-head vote. The number to quote is 6.59, not 7.20.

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

## Security

`secure.py audit --dir . --name juw12/sunting` (public mode): clean, 2026-12-09.

## Ship

Done on 2026-12-09, each line checked after the push:

- Repo: https://github.com/juw12/sunting is public. History was squashed before going public (`a7e40c6` Sunting 0.2.0, `56f9122` Mac ffmpeg-full and Capacitor 9, `71ab1f1` Dependabot config). The old private history is kept only in a local backup.
- Tests in CI: 31 tests pass on windows-latest and macos-latest (release run 48213553434).
- Release v0.2.0 holds `Sunting-Windows.zip`, `Sunting-macOS.zip`, `Sunting-android.apk` and `SHA256SUMS.txt`.
- Phone page: https://juw12.github.io/sunting/ answers 200, installs to the home screen, opens the sample file.
- Four-versions gate (`platforms.py`): pass. All four are published and named in the README; none was run on a second machine.
- Repo settings (`secure.py settings`): secret scanning, push protection, private vulnerability reporting and the main-branch rule (no force-push, no delete) are on. Dependabot alerts: 0 open.
- Profile README (juw12/juw12): Sunting listed under "Creator tools, media and research" (commit `a38d255`). The profile's own Featured check fails for a reason that has nothing to do with Sunting (it wants Talos swapped in for Twin).
- Portfolio: card art `91badc2` (juw12/portfolio), catalogue entry `9ddfbde` (juw12/projects), one sync-cards run (48215769196) succeeded; the card is on https://juwenlie.pages.dev/. That run opens a Substack draft issue as it always does.
- Landing page: https://juw12.github.io/p/sunting/ is live (commit `df79a18` in juw12/juw12.github.io), design and page gates pass.
- Local copy for daily use: `E:\Projects\sunting`, started from the desktop shortcut.

Not done: no Product Hunt or other launch post, no demo video.

## Stop

Stopped: all done that can be done without Juwen's own footage, a Mac and a phone. The queue is not empty; see Handoff.

## Handoff

Open items, in the order I would do them:

1. Run Juwen's own a6400 clips with speech through the whole pipeline. The real files used so far were Sony a6100 4K samples with no speech, so the Whisper path has only been checked on made-up clips.
2. Real S-Log2, S-Log3 and HLG footage. The colour transforms are approximations and have not met real log footage.
3. Learn a style from a YouTube link. YouTube is blocked on the network this was built on; the same code works on a link that is reachable.
4. Open the app on a real Mac, install the APK on a real Android phone and add the phone page to an iPhone home screen. CI ran the Mac tests (and found the missing libass), but nobody has used the app there.
5. Graded per-cut playback on the board, and richer Remotion and HyperFrames title designs.
6. Merge Dependabot pull request #4 together with the next release.
7. The cut planner is a set of rules, not a language model. A model-backed planner is a possible next step, not a promise.

Things to know: the absolute council score went down from 7.20 (v2) to 6.59 (v3) because the v3 evidence sheet is more candid, while all three judges picked v3 head to head. The judges read evidence sheets and screenshots, not the running app. The Android signing key is kept outside the repo on Juwen's own disk; losing it means future APKs cannot update the installed one. The squashed-away private commits may stay reachable on GitHub by their full hash until GitHub cleans them up.
