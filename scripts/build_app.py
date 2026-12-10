"""Pack Sunting with Python into a program: Sunting.app on a Mac, Sunting\\Sunting.exe on Windows.

    pip install pyinstaller pywebview
    python scripts/build_app.py [--ffmpeg FOLDER | --ffmpeg-carried] [--out FOLDER] [--dmg] [--zip]

--ffmpeg FOLDER  a folder holding ffmpeg and ffprobe to pack inside the app, so it needs no download and no
                 Python on the computer that runs it. Without it the app fetches ffmpeg on its first start
                 (Windows) or uses the one on PATH.
--ffmpeg-carried on an Intel Mac: pack the ffmpeg and ffprobe of the earlier Intel disk image named in CARRIED
                 below, unchanged and with their papers. Homebrew stopped making ready-made packages for Intel
                 Macs, so there `brew install ffmpeg-full` builds 84 packages from source (seen on GitHub's Intel
                 Mac in December 2026: not done after 27 minutes).
--dmg            on a Mac, also write the disk image next to the app: Sunting-macOS-AppleSilicon.dmg or
                 Sunting-macOS-Intel.dmg, after the kind of Mac that builds it (the release downloads).
--zip            on Windows, also write Sunting-Windows-App.zip next to the folder (the release download).

The build is for the kind of computer it runs on (an Intel Mac makes an Intel app). It is not signed with a
developer certificate: on another Mac, try to open it once, then System Settings, Privacy & Security, Open Anyway.

An ffmpeg packed inside is passed on to whoever gets the app, so its papers go in with it
(Contents/Resources/ffmpeg-licences): its licence, its build settings and, for a Homebrew build, every library
it was linked with: version, licence, where the source is, and the licence files Homebrew keeps for it (taken
from the library's source where Homebrew keeps none).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sunting import __version__  # noqa: E402

# What ends up inside the program besides Sunting and Python. Their licence files are packed with them.
PACKED = ["numpy", "opencv-python", "faster-whisper", "ctranslate2", "onnxruntime", "av", "tokenizers", "huggingface-hub",
          "yt-dlp", "certifi", "pywebview", "pythonnet", "clr-loader", "bottle", "proxy-tools", "pyyaml", "tqdm"]


def mac_icon(work: Path) -> Path:
    """Sunting.icns from the 512 px icon (sips and iconutil are part of macOS)."""
    source = ROOT / "phone" / "icon-512.png"
    iconset = work / "Sunting.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            pixels = size * scale
            if pixels > 512:
                continue
            name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
            subprocess.run(["sips", "-z", str(pixels), str(pixels), str(source), "--out", str(iconset / name)],
                           check=True, capture_output=True)
    target = work / "Sunting.icns"
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(target)], check=True)
    return target


DMG = {"arm64": "Sunting-macOS-AppleSilicon.dmg", "x86_64": "Sunting-macOS-Intel.dmg"}
PAPERS = ("LICEN", "COPYING", "NOTICE", "COPYRIGHT")  # what the names of the licence files in a Homebrew package hold
# The earlier disk image whose ffmpeg an Intel build carries forward (--ffmpeg-carried), with the SHA-256 it has on
# its release. It is the last Intel image that Homebrew's ready-made packages went into (ffmpeg-full 9.0.1).
CARRIED = {"x86_64": {"tag": "v0.11.4", "file": "Sunting-macOS-Intel.dmg",
                      "sha256": "4317014e4b08ce1d77a53025a61ba2c255aa544f216e63210b639d6a31f5d49e"}}


def papers_from_source(link: str, into: Path) -> list[str]:
    """The licence files out of a library's source archive, for the few libraries whose Homebrew package brings none
    (Homebrew keeps only files with the usual names: glib has a folder LICENSES, leptonica a leptonica-license.txt).
    Returns what was written, as paths inside `into`; nothing when the link is no archive or cannot be read."""
    import io
    import tarfile
    import urllib.request

    if not link.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2")):
        return []
    found = []
    try:
        with urllib.request.urlopen(link, timeout=120) as answer:
            data = answer.read()
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                parts = Path(member.name).parts[1:]  # without the archive's own top folder
                if not member.isfile() or member.size > 1_000_000 or not parts or len(parts) > 2:
                    continue
                if not any(word in parts[0].upper() for word in PAPERS):  # a licence file at the top, or a file in a licence folder
                    continue
                target = into.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
                found.append("/".join(parts))
    except Exception as problem:  # no network, a link that moved: the sheet then says there are none
        print(f"licence files from {link}: {problem}")
    return sorted(found)


def ffmpeg_papers(app: Path, ffmpeg: Path) -> dict:
    """Put the papers of the packed ffmpeg into the app and say what was found. See the top of this file."""
    folder = app / "Contents" / "Resources" / "ffmpeg-licences"
    folder.mkdir(parents=True, exist_ok=True)

    def said(*words: str) -> str:
        return subprocess.run([str(ffmpeg), "-hide_banner", *words], capture_output=True, text=True).stdout.strip()

    inside = {"ffmpeg": (subprocess.run([str(ffmpeg), "-version"], capture_output=True, text=True).stdout.splitlines() or [""])[0],
              "licence": said("-L"), "settings": said("-buildconf"), "built_on": f"macOS {platform.mac_ver()[0]} {platform.machine()}",
              "needs_macos": "", "libraries": []}
    brew = shutil.which("brew")
    formula = next((parent.name for parent in ffmpeg.resolve().parents if parent.parent.name == "Cellar"), "")
    if brew and formula:
        def brew_says(*words: str) -> str:
            return subprocess.run([brew, *words], capture_output=True, text=True, check=True).stdout

        prefix = Path(brew_says("--prefix").strip())
        names = [formula, *brew_says("deps", formula).split()]
        for entry in json.loads(brew_says("info", "--json=v2", *names))["formulae"]:
            name = entry["name"]
            keg = (prefix / "opt" / name).resolve()
            # A licence file by any of its usual names (leptonica-license.txt), or a folder of them (glib: LICENSES).
            papers = sorted(path for path in keg.iterdir() if any(word in path.name.upper() for word in PAPERS)) if keg.is_dir() else []
            for paper in papers:
                (folder / name).mkdir(exist_ok=True)
                if paper.is_dir():
                    shutil.copytree(paper, folder / name / paper.name, dirs_exist_ok=True)
                else:
                    shutil.copyfile(paper, folder / name / paper.name)
            # The version is the one that is installed (the folder Homebrew keeps it in), which is what went into the app.
            # The source link is Homebrew's for its current recipe; when that is another version, the sheet says so.
            stable = entry["versions"]["stable"]
            version = keg.name if keg.is_dir() and keg.parent.name == name else stable
            source = entry["urls"]["stable"]["url"]
            files, taken = [paper.name for paper in papers], ""
            if not files:
                files = papers_from_source(source, folder / name)
                taken = "source" if files else ""
            inside["libraries"].append({"name": name, "version": version, "licence": entry.get("license") or "",
                                        "homepage": entry.get("homepage") or "", "source": source,
                                        "source_is_for": "" if version.split("_")[0] == stable else stable,
                                        "licence_files": files, "licence_files_from": taken})
        inside["libraries"].sort(key=lambda lib: lib["name"] != formula)  # ffmpeg itself first, the rest as Homebrew names them
        # Homebrew builds its packages for the macOS it runs on, so the libraries inside need that macOS or a newer one.
        inside["needs_macos"] = platform.mac_ver()[0].split(".")[0] + ".0"
    (folder / "inside.json").write_text(json.dumps(inside, indent=1) + "\n", encoding="utf-8")
    lines = ["The ffmpeg and ffprobe inside this app", "", inside["ffmpeg"], "",
             "They are not part of Sunting (MIT licence). Sunting starts them as programs of their own, and they are",
             "passed on here unchanged, under their own licence:", "", inside["licence"], "",
             "The full text of that licence and of the licences of the libraries they were linked with is in the",
             "folders next to this file, one folder for each library.", "",
             "Build settings:", inside["settings"], ""]
    if inside["libraries"]:
        lines += [f"Built on {inside['built_on']} from Homebrew's packages, so it needs macOS {inside['needs_macos']} or newer.",
                  "The recipe each package was built with is in https://github.com/Homebrew/homebrew-core (Formula/).", "",
                  "Where the source of each one is (name, version, licence, source):", ""]
        lines += [f"{lib['name']}  {lib['version']}  {lib['licence'] or 'see its licence files'}  {lib['source']}"
                  + (f"  (this link is for {lib['source_is_for']}; the history of its recipe has the one for {lib['version']})" if lib["source_is_for"] else "")
                  + ("  (Homebrew's package brings no licence file; the ones here are from this source)" if lib["licence_files_from"] else "")
                  + ("  (no licence file in Homebrew's package or at the top of its source)" if not lib["licence_files"] else "")
                  for lib in inside["libraries"]]
        lines += ["", "If one of these links no longer works, write to https://github.com/juw12/sunting/issues."]
    (folder / "README.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return inside


def carried_ffmpeg(work: Path) -> tuple[Path, Path, str]:
    """Fetch the earlier disk image named in CARRIED, check it and open it. Returns the folder in it that holds
    ffmpeg and ffprobe, the folder with their papers, and the release it is from. The image stays open until the
    build is over (its ffmpeg is read from it, together with the libraries next to it)."""
    import hashlib

    entry = CARRIED.get(platform.machine())
    if sys.platform != "darwin" or not entry:
        raise SystemExit(f"--ffmpeg-carried: no earlier disk image is named for {sys.platform} {platform.machine()}")
    image = work / entry["file"]
    link = f"https://github.com/juw12/sunting/releases/download/{entry['tag']}/{entry['file']}"
    subprocess.run(["curl", "--location", "--fail", "--silent", "--show-error", "--retry", "3", "--output", str(image), link], check=True)
    digest = hashlib.sha256()
    with image.open("rb") as data:
        for block in iter(lambda: data.read(1 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != entry["sha256"]:
        raise SystemExit(f"{link} is not the file it was: SHA-256 {digest.hexdigest()}, expected {entry['sha256']}")
    mount = work / "earlier"
    subprocess.run(["hdiutil", "attach", str(image), "-nobrowse", "-readonly", "-mountpoint", str(mount)], check=True, capture_output=True)
    contents = mount / "Sunting.app" / "Contents"
    papers = contents / "Resources" / "ffmpeg-licences"
    for folder, _, names in os.walk(contents):  # the real files, not the links PyInstaller puts in Resources
        tools = [Path(folder) / tool for tool in ("ffmpeg", "ffprobe")]
        if all(tool.name in names and tool.is_file() and not tool.is_symlink() for tool in tools) and not Path(folder).is_symlink():
            if not (papers / "inside.json").is_file():
                raise SystemExit(f"{entry['file']} of {entry['tag']} holds an ffmpeg without its papers")
            print(f"ffmpeg carried forward from {entry['file']} of {entry['tag']}: {folder}")
            return Path(folder), papers, entry["tag"]
    raise SystemExit(f"{entry['file']} of {entry['tag']} holds no ffmpeg and ffprobe")


def carried_papers(app: Path, ffmpeg: Path, papers: Path, tag: str) -> dict:
    """The papers of a carried ffmpeg: the earlier app's own, as they are, with a note where they come from.
    Stops when the ffmpeg is not the one the papers were written for."""
    folder = app / "Contents" / "Resources" / "ffmpeg-licences"
    shutil.copytree(papers, folder, dirs_exist_ok=True)
    inside = json.loads((folder / "inside.json").read_text(encoding="utf-8"))
    now = (subprocess.run([str(ffmpeg), "-version"], capture_output=True, text=True).stdout.splitlines() or [""])[0]
    if not now or now != inside.get("ffmpeg"):
        raise SystemExit(f"the carried ffmpeg says '{now}', its papers are for '{inside.get('ffmpeg')}'")
    if not inside.get("carried_from"):  # carried a second time, it is still from the release that built it
        inside["carried_from"] = tag
        (folder / "inside.json").write_text(json.dumps(inside, indent=1) + "\n", encoding="utf-8")
        with (folder / "README.txt").open("a", encoding="utf-8") as sheet:
            sheet.write(f"\nThis ffmpeg, the libraries it was linked with and these papers are the ones inside Sunting-macOS-Intel.dmg of\n"
                        f"Sunting {tag}, carried into this version unchanged: Homebrew no longer makes ready-made packages for Intel Macs.\n")
    return inside


def disk_image(app: Path, out: Path, work: Path) -> Path:
    """The download: a disk image that holds the app and a shortcut to Applications to drag it onto."""
    dmg = out / DMG.get(platform.machine(), f"Sunting-macOS-{platform.machine()}.dmg")
    stage = work / "image"
    stage.mkdir()
    subprocess.run(["ditto", str(app), str(stage / "Sunting.app")], check=True)
    os.symlink("/Applications", stage / "Applications")
    for attempt in (1, 2, 3):  # hdiutil now and then answers "Resource busy" on a busy machine
        done = subprocess.run(["hdiutil", "create", "-volname", "Sunting", "-srcfolder", str(stage), "-ov",
                               "-format", "UDZO", str(dmg)], capture_output=True, text=True)
        if done.returncode == 0:
            return dmg
        print(f"hdiutil, try {attempt}: {done.stderr.strip()[-300:]}")
    raise SystemExit("the disk image could not be made")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ffmpeg", default="", help="folder with ffmpeg and ffprobe to pack inside the app")
    parser.add_argument("--ffmpeg-carried", action="store_true",
                        help="Intel Mac: pack the ffmpeg of the earlier disk image named in CARRIED, with its papers")
    parser.add_argument("--out", default=str(ROOT / "dist"))
    parser.add_argument("--dmg", action="store_true")
    parser.add_argument("--zip", action="store_true")
    args = parser.parse_args()
    import PyInstaller.__main__

    out = Path(args.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="sunting-build-"))
    mac = sys.platform == "darwin"
    icon = mac_icon(work) if mac else ROOT / "Sunting.ico"
    options = [
        str(ROOT / "scripts" / "sunting_app.py"), "--name", "Sunting", "--windowed", "--noconfirm",
        "--distpath", str(out), "--workpath", str(work / "work"), "--specpath", str(work),
        "--paths", str(ROOT), "--icon", str(icon),
        "--collect-data", "sunting", "--collect-data", "faster_whisper", "--collect-binaries", "ctranslate2",
        "--hidden-import", "sunting.desktop", "--hidden-import", "faster_whisper", "--hidden-import", "yt_dlp",
        "--hidden-import", "certifi",
        "--exclude-module", "tkinter", "--exclude-module", "pytest", "--exclude-module", "playwright",
        "--exclude-module", "PyInstaller",
        "--add-data", f"{ROOT / 'LICENSE'}{os.pathsep}.",
    ]
    for package in PACKED:  # each packed package keeps its own licence file next to it
        try:
            importlib.metadata.distribution(package)
        except importlib.metadata.PackageNotFoundError:
            continue
        options += ["--copy-metadata", package]
    if mac:
        options += ["--osx-bundle-identifier", "io.github.juw12.sunting"]
    papers = tag = None
    if args.ffmpeg_carried:
        if args.ffmpeg:
            parser.error("--ffmpeg and --ffmpeg-carried do not go together")
        folder, papers, tag = carried_ffmpeg(work)
        args.ffmpeg = str(folder)
    if args.ffmpeg:
        suffix = ".exe" if os.name == "nt" else ""
        for tool in ("ffmpeg", "ffprobe"):
            path = Path(args.ffmpeg).resolve() / (tool + suffix)
            if not path.exists():
                parser.error(f"{path} not found")
            options += ["--add-binary", f"{path}{os.pathsep}bin"]
    PyInstaller.__main__.run(options)
    if mac:
        app = out / "Sunting.app"
        plist = app / "Contents" / "Info.plist"
        info = plistlib.loads(plist.read_bytes())
        info.update(CFBundleShortVersionString=__version__, CFBundleVersion=__version__,
                    CFBundleDisplayName="Sunting", LSApplicationCategoryType="public.app-category.video",
                    NSHumanReadableCopyright="MIT licence. ffmpeg keeps its own licence.")
        if args.ffmpeg:
            tool = Path(args.ffmpeg).resolve() / "ffmpeg"
            inside = carried_papers(app, tool, papers, tag) if papers else ffmpeg_papers(app, tool)
            with_files = sum(1 for lib in inside["libraries"] if lib["licence_files"])
            print(f"ffmpeg inside: {inside['ffmpeg']}; papers for {len(inside['libraries'])} libraries, licence files for {with_files}"
                  + (f"; carried from {inside['carried_from']}" if inside.get("carried_from") else ""))
            if inside["needs_macos"]:
                info.update(LSMinimumSystemVersion=inside["needs_macos"])
        plist.write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True, capture_output=True)
        print(f"made {app}")
        if args.dmg:
            dmg = disk_image(app, out, work)
            print(f"made {dmg} ({dmg.stat().st_size // 1_000_000} MB)")
        if papers:  # the earlier disk image is no longer needed
            subprocess.run(["hdiutil", "detach", str(work / "earlier")], capture_output=True)
    else:
        print(f"made {out / 'Sunting'}")
        if args.zip:
            packed = shutil.make_archive(str(out / "Sunting-Windows-App"), "zip", out, "Sunting")
            print(f"made {packed} ({Path(packed).stat().st_size // 1_000_000} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
