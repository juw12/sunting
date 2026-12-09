# Sunting v4 (after round 4) - evidence sheet

Measured on 2026-12-09. Local machine: Windows 11, Python 3.13, ffmpeg 8.0, Microsoft Edge, busy with other jobs. Field checks: GitHub's Windows, macOS and Linux machines, workflow run 48248864713 (all nine jobs green).

## Gates

- G1 Unit tests: 44 passed, 0 failed, locally (0.3.1). 42 passed in CI on windows-latest and macos-latest for 0.3.0 (run 48250345471).
- G2 UI walk-through: 33 of 33 checks, no console errors, no failed requests. Run four times on this version: Edge on this computer, and the unzipped download on GitHub's Windows machine (Chromium) and Mac (Chromium and WebKit, Safari's engine).
- G2b Phone page walk-through: 11 of 11 in Edge at 390 px and in WebKit with an iPhone 14 profile against the live page.
- G3 Frame-exact: unchanged from v3 (814 frames = 32.56 s picture and sound on the sample; 714 frames = 29.75 s on real camera files).
- G4 Security audit: `secure.py audit` public mode clean (67 files, 0 allowed). Repo settings check: ok.
- G5 Local only: unchanged. Footage stays on the computer; the server listens on 127.0.0.1 with a per-run token.

## What changed since v3

Round 4 was about the list of things v3 said were untested. Each one was run, by automation, on a real machine or a real recording.

- Real a6400 S-Log3 files (two 4K 25p clips from an ILCE-6400, other owners' public sample clips): 19 of 19 checks. Camera model and picture profile (S-Log3, S-Gamut3.Cine) read from inside the MP4. Tonal spread 104 -> 204 and 124 -> 224 of 255, saturation 0.05 -> 0.17 and 0.10 -> 0.31, under 0.6 % of pixels clipped, none crushed. I looked at before and after frames once (a flat grey street scene became a normal picture with no colour cast), then deleted them.
- Real a6400 HLG files (two clips, BT.2020): 15 of 15. Under 0.8 % clipped, at most 2.2 % crushed.
- Before that run, the S-Log2, S-Log3 and HLG transforms were rewritten from "approximate curve" to Sony's published formulas and BT.2100, with the camera's gamut matrix and a soft highlight shoulder. Unit tests check the maths against the published grey and white code values and check ffmpeg's output against the maths.
- Real speech (60 s of a public-domain NASA talk): 9 of 9. 155 words heard, 8 talk cuts, 37 caption lines, captions found on the rendered picture by an A/B render. The first run was 7 of 9 and showed a real fault: a talk cut began in the middle of a sentence. The planner now splits a long sentence at its last comma or breath and never uses the end of a sentence without its beginning (4 new unit tests).
- Learn a style from a link: a Creative Commons film on the Internet Archive, 4 of 4. The first run showed a second real fault: a soft cut was counted once per changing frame (456 cuts in 10 minutes, median shot 0.26 s). Fixed; the count (138) now agrees with ffmpeg's own scene detector (123) and the median shot is 2.5 s.
- Mac: the download is built, unzipped and walked through on a GitHub Mac in Chromium and in WebKit, 33 of 33 in both.
- iPhone: WebKit with an iPhone profile 11 of 11 on the live page, and the live page opened in Safari in the iOS Simulator (iPhone 17 Pro); I looked at the screenshot.
- Android: the released APK (checksum checked against SHA256SUMS) installed in an Android 14 emulator, 10 of 10: opens, sample of 18 cuts, mark Good, drop a cut, marks still there after the app is force-stopped and reopened, no crash logged.
- Review Board (C3): a cut can now be played "with look", cropped and graded exactly as the export shows it (the export's own segment renderer, on the proxy). Checked by a unit test (shape, length, browser-playable sound, made once) and by the walk-through on all four browsers.
- Review Board (C3), 0.3.1: frame-accurate scrubbing. Every cut has a slider over every frame of the clip from one second before the cut to one second after it, one-frame step buttons, a time and frame readout, and Start here / End here to move the cut's edge to the frame shown. The walk-through asks for a frame, reads the video's position back (within half a frame), makes it the start, reads the saved cut list, and takes it back with Undo.
- Real S-Log2 (0.3.1): one 4K 24p clip from a Sony a7S II (another owner's public sample, not an a6400), 11 of 11 on this computer. The first run was 8 of 9 and showed a fifth real fault: this body names the camera in the MP4 but leaves the picture profile out, so the clip was treated as a normal one and stayed flat. The profile is now also read from the camera's timed data track. Tonal spread 119 -> 215 of 255, saturation 0.05 -> 0.13, nothing clipped or crushed. I looked at the before and after frame once (flat grey city became a normal picture, blue sky, red brick, no cast), then deleted it.
- Speech (0.3.1): how carefully speech is heard can be chosen in the app (five settings) when starting a project and on the Footage page; the project remembers it. Unit test and walk-through check.

## Known limits (not hidden)

- Juwen's own a6400 clips have still not been through it. No camera clip was found on this computer. The real a6400 files used were other people's test clips of streets, with no speech; the real speech was a NASA narration, not a vlog. Nobody counted how many fixes a real first cut needs before publishing, which is what C1's 10 asks for.
- The S-Log2 clip is from an a7S II, not an a6400, and it is one clip. Only the S-Log2 label was seen in a timed data track; S-Log3 and HLG are read from the XML, as the a6400 writes them.
- A YouTube link in "Learn a style" is still unverified: YouTube asked GitHub's machines to sign in in three runs (three player clients each) and is blocked on the office network. Other sites work.
- Simulator, emulator and GitHub's Mac are the real operating systems, but no person has held the device. The Simulator check is a screenshot of the opened page, not a tap-through; the tap-through ran in WebKit with an iPhone profile.
- Whisper's base model misheard a web address in one of two runs. The more careful settings are now in the app, but nobody has measured how much better they hear.
- The planner is rules, not a language model. It does not understand picture content.
- The style match still compares five numbers; nobody judged a side-by-side by eye. Nothing changed there this round.
- Title engines did not change this round: ffmpeg subtitles, and simple word animations in Remotion and HyperFrames.
- The scrub slider shows the plain clip, not the graded one, and has no sound while scrubbing.
- The Windows and Mac downloads are zips with a launcher and need Python installed.
- No real user has tried to finish a first video from the README alone.
