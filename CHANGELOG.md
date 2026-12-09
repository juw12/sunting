# Changelog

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
