# Changelog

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
