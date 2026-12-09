# Sunting v3 (after round 3) - evidence sheet

All numbers below were measured on 2026-12-08 and 2026-12-09 on Windows 11, Python 3.13, ffmpeg 8.0, Microsoft Edge. The machine was busy with other jobs, so times are on the slow side.

## Gates

- G1 Unit tests: 30 passed, 0 failed (`python -m pytest -q`).
- G2 UI walk-through in Edge: 32 of 32 checks passed, no console errors, no failed requests (`python tests/ui_flow.py`). New since v2: a learned style is matched on my own footage and shown next to three reference frames with its numbers; Shift+click trims exactly one frame (0.040 s at 25 fps); Redo button and Ctrl+Y; a phone review file is made with a picture for every shot; notes from the phone land on the board and one Undo takes them off.
- G2b Phone page walk-through in Edge at 390 px: 11 of 11 checks passed (`python tests/phone_flow.py`): installable (manifest + home-screen icon), sample opens with 18 cuts and pictures, good / fix / drop / move / note, marks survive a reload, Save notes writes a file, and the computer side accepts that file.
- G3 Frame-exact: synthetic sample is 814 frames at 25 fps = 32.56 s, sound 32.56 s. Real camera files: 714 frames at 24 fps = 29.75 s, sound 29.75 s.
- G4 Security audit: `secure.py audit` in public mode clean, 0 findings, 0 allowed.
- G5 Local only: the server binds to 127.0.0.1, checks the Host header and a per-run token; no footage leaves the computer; no API key anywhere. The phone page holds no footage: it reads one small review file (about 95 KB for 18 cuts) and uploads nothing.

## What changed since v2

- First run on real camera files. Eight 4K XAVC S clips (3840x2160, 23.976p, about 65 Mbit/s) from a Sony ILCE-6100, which has the same sensor and file format as the a6400. They are public sample files from archive.org, not Juwen's own a6400 clips. Six clips gave a 30 s preview (540x960) in 96 s; eight clips gave a 30 s final (1080x1920 from the 4K originals) in 385 s. Camera model, gamma and shooting date were read from the metadata inside every MP4, with no sidecar file needed.
- Two faults that only real footage showed, both fixed and covered by tests:
  1. With few clips the planner cut 37 times in 30 s and reused the same shots. It now stretches shots (up to 3.0 s) when footage is thin: 25 cuts.
  2. The final file was 278 MB for 30 s. The final encode now has a bit-rate ceiling (20 Mbit/s at 1080x1920): 76.4 MB.
- Style match (C2): "Learn a style" keeps three small frames of the reference, tunes the grade toward the reference numbers on your own clips, and shows reference frames, your graded frames and a 0-100 closeness score. On the synthetic sample the score went from 17 to 37 after matching. That is a low score: the reference there is colour bars and the footage is fractals and noise, and the match moves five numbers (contrast, colour, warmth, black and white level), not the look of a scene. No one judged a side-by-side by eye.
- Review Board (C3): Redo (button, Ctrl+Y, Ctrl+Shift+Z) next to Undo; Shift+click on a trim button moves one frame; a cut still plays in place from its source clip.
- Phone version: a small installable page (`phone/`, to be served at juw12.github.io/sunting) to mark cuts good / fix / drop, reorder, reword titles and write notes away from the computer. It works from a review file made on the board and sends a notes file back; one Undo on the board removes imported notes. An Android APK wraps the same page (built in CI).
- Packaging: CI workflow (tests on Windows and macOS), release workflow (Windows zip, macOS zip, Android APK, checksums), Pages workflow for the phone page.

## Known limits (not hidden)

- Juwen's own a6400 clips have not been through it. The real test was 8 clips from one a6100 shoot with no speech, so talking-head cuts, captions timed to speech and retake removal were only tested on synthetic spoken lines. Nobody counted how many fixes the real first cut needs before publishing.
- Real S-Log2 / S-Log3 / HLG footage is untested; those transforms are approximate curves. A .cube LUT can replace them.
- The planner is rules (Whisper transcript + OpenCV scores), not a language model. It does not understand picture content.
- A YouTube link in "Learn a style" is untested: YouTube is blocked on the network used. A reachable link worked.
- A single cut plays at once but shows the ungraded source clip; the graded whole-edit preview is a render.
- Built-in titles are ffmpeg subtitles (fade and scale only). Remotion and HyperFrames titles are simple word animations, not hand-made motion design. Nothing changed in the title engines this round.
- Mac: only what CI runs (unit tests on a macOS runner); nobody opened the app on a Mac. The phone page and the Android APK were not run on a real phone; the phone page was run in Edge at phone size.
- The Windows and Mac downloads are zips with a launcher and need Python installed.
