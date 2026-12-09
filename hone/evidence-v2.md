# Sunting v2 (after round 2) - evidence sheet

All numbers below were measured on 2026-12-08 on Windows 11, Python 3.13, ffmpeg 8.0, Microsoft Edge.

## Gates

- G1 Unit tests: 24 passed, 0 failed (`python -m pytest -q`).
- G2 UI walk-through in Edge: 23 of 23 checks passed, no console errors, no failed requests (`python tests/ui_flow.py`). It makes the sample project, moves a Style Lab slider and sees the still redraw, saves a style of its own, builds the edit (18 cuts), marks good, drops, trims, retitles and reorders cuts and reads each change back from disk, takes the reorder back with the Undo button, takes the step before back with Ctrl+Z, plays one cut in place from its own start (player at 4.90 s for a cut that starts at 3.84 s), renders a preview from the board, plays it in the browser, opens Export, and checks 390 px width on three pages.
- G3 Frame-exact: sample render is 814 frames at 25 fps = 32.56 s; sound is 32.56 s. Same result on repeat renders.
- G4 Security audit: `secure.py audit --private` clean, 0 findings, 0 allowed.
- G5 Local only: the server binds to 127.0.0.1, checks the Host header and a per-run token; no footage leaves the computer; no API key anywhere.

## What changed since v1

- Undo on the Review Board: an Undo button and Ctrl+Z, 50 steps back, each undo is saved to disk like any other change. Two new UI checks cover it.
- Correction to the v1 sheet: per-cut playback was already in v1 (a play button on every cut plays that cut in place from its source clip). The v1 sheet said it was missing. A UI check now proves it.
- Looked for real camera clips on this computer (D:, E:, Videos, Pictures, Desktop, Downloads): none found, so the real-footage test is still open and needs Juwen's clips.

## What changed from v0 to v1

- Dropped frames fixed: every cut is a whole number of frames; picture and sound are rendered in separate ffmpeg passes and then joined.
- All three title engines rendered the same sample edit: built-in (9 s to render), Remotion (89 s; words spring in, accent bar), HyperFrames (word mask wipe). Frames of each were looked at.
- A long title no longer runs into the next title card (found by looking at frames of the render; now a test).
- A project whose saved style was deleted falls back to the default look instead of failing.
- Learning a style from a link: worked through yt-dlp on a public test clip hosted on GitHub (19 s); the downloaded video is deleted after measuring. YouTube and Vimeo are blocked on this office network, so a YouTube link was NOT tested; the app then says the network blocks the site and asks for a file.
- Naming a tuned preset keeps the typed name (it used to add "My " in front).
- README (what "AI" means, limits, four-versions table, blocked-network notes), CHANGELOG, licence, SECURITY.md, launcher, in-app version history.

## Known limits (not hidden)

- Tested only on 8 synthetic clips (colour bars, fractal, noise, spoken test lines) with Sony sidecar files. No real a6400 footage has been through it yet, so first-cut quality on real footage is unknown.
- The planner is rules (Whisper transcript + OpenCV scores), not a language model. It does not understand picture content.
- S-Log2 / S-Log3 / HLG transforms are approximate curves, not Sony's exact ones; a .cube LUT can replace them.
- The learned style is numbers (cut pace, contrast, saturation, warmth); no side-by-side match with a reference was measured.
- The sample asked for 40 s and got 32.6 s because weak shots are left out; the board says so.
- Undo has no redo. The whole-edit preview is a render (about as long as the video itself); single cuts play at once without a render but show the ungraded source clip.
- Built-in titles are ffmpeg subtitles (fade and scale only). Remotion and HyperFrames titles are simple word animations, not hand-made motion design.
- Windows only was run. Mac untested; no phone app.
