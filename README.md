# Sunting

A local AI video editor for Sony a6400 footage. You give it a folder of camera clips; it reads them, picks the good parts, cuts a short founder-diary style video with titles and captions, and shows every cut on a review board so you can fix it before the final render. Nothing is uploaded and no API key is needed.

"Sunting" is Indonesian for "to edit".

## The five steps in the app

1. **Footage** - point at the folder from the card. Each clip gets a small proxy, a picture score (sharpness, light, shake) and a Whisper transcript. Repeated lines keep only the last take. Soft or dark shots are left out and marked.
2. **Style Lab** - pick a look, move the sliders and see the grade on a frame of your own footage. Save it as your own style, or learn pace and colour from a reference video (a file, or a link through yt-dlp). A learned style is then matched on your own footage: Sunting grades your frames, measures them against the reference, corrects the sliders and shows the reference frames, both sets of numbers and a score out of 100. The reference video is deleted after measuring; the numbers and three small frames are kept.
3. **Template** - Day X diary, Week recap, Montage or Talking point. Fill in the day number, title and length.
4. **Review Board** - every cut with the reason it was picked. Mark good, flag to fix, drop, reorder, trim (Shift+click moves one frame), swap the shot, edit captions and titles. Undo and Redo cover every change. Changes save on their own. The same review can be done on a phone (see below).
5. **Export** - quick preview from the proxies or the final render from the camera files. Titles by the built-in engine, Remotion or HyperFrames. Every render is kept as a version.

## Start

Windows: double-click `Sunting.bat` (or the desktop shortcut). Any system:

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
- The planner is rules, not a language model: hook from the strongest lines and shots, day card, talk over cutaways, outro. Each cut carries its reason.

It does not understand what is in the picture and it does not write a script. The review board exists because the first cut is a draft.

## Styles

Four built-in looks: Founder POV (default), Clean daily, Night city, Mono documentary. Founder POV is my own reading of the fast founder-diary vlog format (quick hook, day counter card, talk over cutaways, big word-by-word captions). It is a starting point, not a copy of anyone's preset.

Sony picture profiles: the clip's sidecar file (`C0001M01.XML`) says which gamma was used. When only the MP4 was copied off the card, the same data is read from inside the MP4. Rec.709 clips are used as they are. S-Log2, S-Log3 and HLG clips are converted to a normal picture with the published formulas (Sony's S-Log technical summaries, BT.2100 for HLG) and the camera's colour gamut (S-Gamut for S-Log2, S-Gamut3.Cine for S-Log3, BT.2020 for HLG, or what the clip's metadata says), with a soft shoulder so highlights roll off instead of clipping. This is a technical transform, not Sony's own creative LUT; if you want that look, put a `.cube` LUT path in the project (`"lut"`) and it is used instead.

## Title engines

| Engine | Needs | Notes |
| --- | --- | --- |
| Built-in | ffmpeg only | Subtitles burned in by ffmpeg. Always available. |
| Remotion | Node.js, about 500 MB | Words spring in, accent bar. Remotion has its own licence: free for individuals and small teams, larger companies need a paid one. Read it at remotion.dev before commercial use. |
| HyperFrames | Node.js | HTML and GSAP titles, word mask wipe. Telemetry is switched off. |

Both optional engines render a transparent overlay that ffmpeg lays over the cut. They install into `E:\Sunting\engines` on first use.

## Behind an office proxy

- npm packages come from `registry.npmmirror.com` when `registry.npmjs.org` is blocked.
- Whisper models come from the ModelScope copy when `huggingface.co` is blocked.
- Proxy variables are removed for the engines' local browser, otherwise it cannot reach its own page.
- Learning from a link needs the site to be reachable. On a network that blocks YouTube the link form fails with a clear message; a local file works.

## Limits

- Music: only your own file. Nothing is downloaded or generated.
- yt-dlp is for measuring a reference you are allowed to download. Sunting stores numbers and three small frames, never the video.
- The style match score compares numbers (contrast, colour, warmth, black and white level). It does not judge taste, framing or music.
- The server listens on 127.0.0.1 only, with a per-run token. It is a single-user tool.

## Tested on real camera files

Besides the synthetic test clips, 0.2.0 was run on eight real Sony 4K clips straight off the card (ILCE-6100: the same sensor and XAVC S 4K 23.976p format as the a6400, about 65 Mbit/s, PCM sound, no sidecar files) on a busy Windows laptop:

| Run | Result |
| --- | --- |
| 6 clips to a 30 s preview (540x960) | 96 s in total: proxies, picture scores, Whisper, plan, render |
| 8 clips to a 30 s final from the 4K files (1080x1920) | 385 s in total; 714 frames at 24 fps, picture and sound both 29.75 s |
| Camera data | model, picture profile and shoot time read from inside every MP4 |

Two faults showed up only on the real clips and are fixed: with few clips the montage sliced one clip into back-to-back 0.7 s pieces (37 cuts, now 25 longer ones), and film grain pushed the final to 74 Mbit/s (278 MB for 30 s, now capped at 20 Mbit/s for 1080x1920: 76 MB).

Not tested: S-Log and HLG clips from a real camera (those curves are checked on synthetic clips only), and learning a style from a YouTube link on an open network.

## Phone version

The phone does the part that travels: reviewing the cut list away from the computer.

1. On the Review Board press **Make phone file**. It writes a small `-review.json` with one small picture per cut (no video).
2. Send it to the phone and open it in the Sunting phone page: <https://juw12.github.io/sunting/>
3. Mark cuts good or to fix, drop them, reorder, reword titles and cards, write a note per cut. **Save notes**.
4. Back on the computer: **Import notes** (or **Paste notes**). One Undo takes them off again.

The phone page does not hold footage, play video, trim, grade or render, and it uploads nothing: the review file and your marks stay on the phone. It works without a connection once opened.

## Four versions

| Version | How to get it | State |
| --- | --- | --- |
| Windows | `Sunting-Windows.zip` from the [latest release](https://github.com/juw12/sunting/releases/latest), open `Sunting.bat` | The full editor. Built and tested here (Windows 11, Python 3.13, ffmpeg 8.0, Edge); tests also run on GitHub's Windows machines. Needs Python 3.10 or newer. |
| Mac | `Sunting-macOS.zip` from the latest release, open `Sunting.command` | The full editor. The tests run on GitHub's macOS machines for every change; nobody has clicked through it on a real Mac yet. Needs Python 3.10 or newer and `brew install ffmpeg-full` (Homebrew's plain `ffmpeg` has no libass, which the titles need; `doctor` says so). |
| iPhone | Open <https://juw12.github.io/sunting/> in Safari, Share, **Add to Home Screen** | The phone review page as a home-screen app. Checked in a desktop browser at phone size, not on an iPhone yet. |
| Android | `Sunting-android.apk` from the latest release (Android 8 or newer): open the file and allow installing it. Or open the page in Chrome, menu, **Install app** | The same review page wrapped as an app. Built and signed in CI; not on Google Play and not run on a real phone yet. |

All downloads are built by GitHub Actions from the release tag; `SHA256SUMS.txt` in the release lists their checksums.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest -q                 # 31 tests on synthetic clips, about a minute
python -m sunting serve --no-browser --port 8791
python tests/ui_flow.py             # walks the whole app in Edge, 32 checks
python tests/phone_flow.py          # walks the phone page at 390 px, 11 checks
```

## Licence

MIT for this code. ffmpeg, faster-whisper, yt-dlp, Remotion and HyperFrames keep their own licences.
