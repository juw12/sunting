# Sunting v1 (after round 1) - evidence sheet

All numbers below were measured on 2026-12-08 on Windows 11, Python 3.13, ffmpeg 8.0, Microsoft Edge.

## Gates

- G1 Unit tests: 24 passed, 0 failed (`python -m pytest -q`).
- G2 UI walk-through in Edge: 20 of 20 checks passed, no console errors, no failed requests (`python tests/ui_flow.py`). It makes the sample project, moves a Style Lab slider and sees the still redraw, saves a style of its own, builds the edit (18 cuts), marks good, drops, trims, retitles and reorders cuts and reads each change back from disk, renders a preview from the board, plays it in the browser, opens Export, and checks 390 px width on three pages.
- G3 Frame-exact: sample render is 814 frames at 25 fps = 32.56 s; sound is 32.56 s. Same result on repeat renders.
- G4 Security audit: see refine_log.md (run after this sheet was written).
- G5 Local only: the server binds to 127.0.0.1, checks the Host header and a per-run token; no footage leaves the computer; no API key anywhere.

## What changed since v0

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
- Review board has no undo and no per-cut playback; preview is a render of the whole edit (about as long as the video itself).
- Built-in titles are ffmpeg subtitles (fade and scale only). Remotion and HyperFrames titles are simple word animations, not hand-made motion design.
- Windows only was run. Mac untested; no phone app.
