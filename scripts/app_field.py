r"""Field check of the packed program (Sunting\Sunting.exe, Sunting.app), started the way a user starts it.

    python scripts/app_field.py <folder that holds Sunting\ or Sunting.app> --home <new data folder> --out field-out

Only the standard library is used here, and the program is started with every PYTHON variable removed and a
PATH of system folders only, so the Python that runs this check cannot help it. It is started three ways:
by itself (the window, which reports what it loaded and closes), on Windows once more with a window whose
browser engine cannot reach anything (so the program has to open the editor in the real browser), and with
words after its name (doctor, demo, edit: the command line inside the same program).
Prints PASS / FAIL lines and a RESULT line, and exits 1 when a check failed.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
notes: list[tuple[str, bool]] = []


def note(name: str, ok: bool, detail="") -> None:
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" - {str(detail)[:260]}" if detail != "" else ""), flush=True)


def version() -> str:
    """The version the source says, read as text: this check must not import Sunting."""
    return re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "sunting" / "__init__.py").read_text(encoding="utf-8")).group(1)


def program(folder: Path) -> tuple[Path, Path]:
    """The file a double-click starts, and the folder that is the whole program."""
    if sys.platform == "darwin":
        return folder / "Sunting.app" / "Contents" / "MacOS" / "Sunting", folder / "Sunting.app"
    return folder / "Sunting" / ("Sunting.exe" if os.name == "nt" else "Sunting"), folder / "Sunting"


def plain_environment(home: Path) -> dict:
    """What a computer without Python gives a program: no PYTHON variables, system folders on PATH only."""
    keep = {key: value for key, value in os.environ.items()
            if not key.upper().startswith(("PYTHON", "PIP_", "VIRTUAL_ENV", "CONDA", "SUNTING_"))
            and key not in ("pythonLocation", "Python_ROOT_DIR", "Python2_ROOT_DIR", "Python3_ROOT_DIR")}
    if os.name == "nt":
        windows = os.environ.get("SystemRoot", r"C:\Windows")
        keep["PATH"] = os.pathsep.join([windows + r"\System32", windows, windows + r"\System32\Wbem",
                                        windows + r"\System32\WindowsPowerShell\v1.0"])  # the PATH of a new Windows
    else:
        keep["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    keep["SUNTING_HOME"] = str(home)
    return keep


def start(exe: Path, words: list[str], environment: dict, wait: float) -> tuple[int | None, float]:
    """Start the program and wait for it to end by itself. None when it had to be stopped."""
    began = time.time()
    try:
        code = subprocess.run([str(exe), *words], env=environment, timeout=wait, cwd=str(exe.parent)).returncode
    except subprocess.TimeoutExpired:
        code = None
    return code, round(time.time() - began, 1)


def start_window(exe: Path, environment: dict, wait: float, report: Path, log: Path) -> tuple[int | None, float, dict]:
    """Start the program by itself and say where the time went: seconds until its log first grew (the program's
    own code runs), until it wrote what its window shows (the page is loaded; it closes the window right after),
    and until the program was gone."""
    began, marks = time.time(), {}
    size = log.stat().st_size if log.exists() else 0
    running = subprocess.Popen([str(exe)], env={**environment, "SUNTING_WINDOW_TEST": str(report)}, cwd=str(exe.parent))
    while running.poll() is None and time.time() - began < wait:
        if "speaks" not in marks and log.exists() and log.stat().st_size > size:
            marks["speaks"] = round(time.time() - began, 1)
        if "page" not in marks and report.exists():
            marks["page"] = round(time.time() - began, 1)
        time.sleep(0.1)
    if running.poll() is None:
        running.kill()
        running.wait()
        return None, round(time.time() - began, 1), marks
    took = round(time.time() - began, 1)
    if "page" not in marks and report.exists():  # written and gone between two looks: the file itself says when
        marks["page"] = min(took, round(max(0.0, report.stat().st_mtime - began), 1))
    return running.returncode, took, marks


def where(marks: dict, took: float) -> str:
    return (f"its own code ran after {marks.get('speaks', '?')} s, the page was loaded after {marks.get('page', '?')} s, "
            f"it was gone after {took} s")


class Log:
    """The program's own log file: a packed app has no terminal, so this is where it speaks."""

    def __init__(self, home: Path):
        self.path, self.read_to = home / "sunting-app.log", 0

    def new(self) -> str:
        text = self.path.read_text(encoding="utf-8", errors="replace") if self.path.exists() else ""
        fresh, self.read_to = text[self.read_to:], len(text)
        return fresh


def probe(tool: Path, video: Path) -> dict:
    done = subprocess.run([str(tool), "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                           "-of", "json", str(video)], capture_output=True, text=True)
    return json.loads(done.stdout or "{}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder")
    parser.add_argument("--home", required=True)
    parser.add_argument("--out", default="field-out")
    parser.add_argument("--whisper", default="base")
    args = parser.parse_args()
    exe, whole = program(Path(args.folder).resolve())
    home, out = Path(args.home).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {"version": version(), "system": sys.platform, "machine": platform.machine(),
                    "macos": platform.mac_ver()[0]}

    files = [path for path in whole.rglob("*") if path.is_file()] if whole.exists() else []
    size = sum(path.stat().st_size for path in files)
    result.update(files=len(files), megabytes=round(size / 1e6))
    note("the packed program is there", exe.exists(), f"{exe.name}, {len(files)} files, {size / 1e6:.0f} MB in {whole.name}")
    if not exe.exists():
        return finish(out, result, Log(home))
    if home.exists() and any(home.iterdir()):
        note("the data folder is new", False, f"{home} is not empty")
        return finish(out, result, Log(home))
    licences = [path for path in files if re.match(r"(LICEN[CS]E|COPYING|NOTICE)", path.name, re.I)]
    packages = sorted({part.split("-")[0].lower() for path in licences for part in path.parts if part.endswith(".dist-info")})
    own = [path for path in licences if path.name == "LICENSE" and not any(part.endswith(".dist-info") for part in path.parts)]
    result.update(licence_files=len(licences), licensed_packages=packages)
    note("Sunting's licence and the licence files of the packed packages are inside", bool(own) and len(packages) >= 5,
         f"{len(licences)} licence files, for {len(packages)} packages: {', '.join(packages)}")

    environment, log = plain_environment(home), Log(home)
    report = out / "window.json"
    code, took, marks = start_window(exe, environment, 900, report, log.path)
    seen = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    result.update(window=seen, window_seconds=took, window_marks=marks, window_log=log.new()[-1500:])
    how = {"window": "", "reloaded": "; it had to be told to load the page a second time",
           "browser": "; THE WINDOW STAYED EMPTY and the editor was opened in the browser instead"}.get(seen.get("window", ""), f"; window state '{seen.get('window')}'")
    note("started by itself it opens its window, and the window loads the editor",
         seen.get("started") is True and any(call.startswith("/api/state") for call in seen.get("page_calls", []))
         and seen.get("window") in ("window", "reloaded"),
         f"{took} s; the window is {seen.get('browser', 'not seen')}{how}")
    print(f"     the first start: {where(marks, took)}", flush=True)
    if sys.platform == "darwin":  # a second and a third start, to tell what only a first start costs from what every start costs
        for number in (2, 3):
            again = out / f"window-{number}.json"
            _, took_again, marks_again = start_window(exe, environment, 900, again, log.path)
            seen_again = json.loads(again.read_text(encoding="utf-8")) if again.exists() else {}
            result[f"window_start_{number}"] = {"seconds": took_again, "marks": marks_again, "window": seen_again.get("window", "")}
            log.new()
            print(f"     start {number}: {where(marks_again, took_again)}, window state '{seen_again.get('window')}'", flush=True)
    note("it is the packed program, in the version of the source", seen.get("packed") is True and seen.get("version") == version(),
         f"packed {seen.get('packed')}, version {seen.get('version')} (source {version()})")
    fetched = sorted(path.name for path in (home / "bin").glob("ff*")) if (home / "bin").exists() else []
    inside = sorted(path.name for path in whole.rglob("ffmpeg*") if path.is_file())
    note("it has ffmpeg without anyone installing one", seen.get("ffmpeg") is True,
         f"fetched by the program into its data folder: {fetched}" if fetched else f"packed inside: {inside}" if inside else "found somewhere on this machine")
    if sys.platform == "darwin" and inside:  # an ffmpeg that is passed on inside the app has to bring its papers
        papers = whole / "Contents" / "Resources" / "ffmpeg-licences"
        sheet = json.loads((papers / "inside.json").read_text(encoding="utf-8")) if (papers / "inside.json").exists() else {}
        libraries = sheet.get("libraries", [])
        with_files = [lib["name"] for lib in libraries if lib.get("licence_files") and all((papers / lib["name"] / name).exists() for name in lib["licence_files"])]
        result["ffmpeg_inside"] = {key: sheet.get(key, "") for key in ("ffmpeg", "built_on", "needs_macos")} | {
            "libraries": len(libraries), "with_licence_files": len(with_files),
            "without_licence_files": sorted(lib["name"] for lib in libraries if lib["name"] not in with_files),
            "source_for_another_version": sorted(lib["name"] for lib in libraries if lib.get("source_is_for"))}
        other = result["ffmpeg_inside"]["source_for_another_version"]
        note("the ffmpeg packed inside brings its licence, its build settings and where its source is",
             "General Public License" in sheet.get("licence", "") and "--enable" in sheet.get("settings", "")
             and (papers / "README.txt").is_file() and all(lib.get("source") for lib in libraries)
             and (not libraries or (libraries[0]["name"] in with_files and not libraries[0].get("source_is_for")
                                    and libraries[0]["version"].split("_")[0] in sheet.get("ffmpeg", ""))),
             f"{sheet.get('ffmpeg', 'no sheet')}; {len(libraries)} libraries named with their source, licence files for {len(with_files)}"
             f"{' (none for ' + ', '.join(result['ffmpeg_inside']['without_licence_files']) + ')' if len(with_files) < len(libraries) else ''}; "
             f"{'source link for another version than the one inside: ' + ', '.join(other) + '; ' if other else ''}"
             f"needs macOS {sheet.get('needs_macos') or 'not said'}")
    first, told = seen.get("first_start", ""), seen.get("page_told", {})
    note("on a first start the start page is not left saying that ffmpeg is missing",
         (first == "fetched" and told.get("ready") is True and told.get("fetch") == "") if fetched else first == "",
         f"ffmpeg {first} by the program; the page was last told: ready {told.get('ready')}, fetch '{told.get('fetch')}'" if first
         else "ffmpeg was there from the start, nothing to wait for")
    note("it ends when its window is closed", code == 0, f"exit code {code}" if code is not None else "still running after 900 s, stopped by the check")

    if os.name == "nt":
        # The window is told to find its browser engine (WebView2) in a folder with nothing in it, so the engine does not
        # start and the window stays empty. Nothing in the program is switched; this is the fault from outside.
        # (A proxy that is not there, given to the engine, leaves the window empty on an office PC but not on GitHub's
        # machine, where the page loaded all the same: runs 48448913666 and 48450397454.)
        empty_report, no_engine = out / "window-empty.json", out / "no-engine"
        no_engine.mkdir(parents=True, exist_ok=True)
        nowhere = {"WEBVIEW2_BROWSER_EXECUTABLE_FOLDER": str(no_engine)}
        code, took = start(exe, [], {**environment, **nowhere, "SUNTING_WINDOW_TEST": str(empty_report)}, 400)
        empty = json.loads(empty_report.read_text(encoding="utf-8")) if empty_report.exists() else {}
        said = log.new()
        result.update(empty_window=empty, empty_window_seconds=took, empty_window_log=said[-3000:])
        why = next((line.strip()[:110] for line in said.splitlines() if "ouldn't find" in line or "initialization failed" in line), "the log does not say why")
        note("a window whose browser engine does not start is not left empty: the editor opens in the browser",
             empty.get("window") == "browser" and empty.get("started") is True and "loading it again" in said and code == 0,
             f"{took} s; window state '{empty.get('window')}', the editor was loaded by {empty.get('browser', 'nothing')[-45:]}, exit code {code}; the log says: {why}")

    code, took = start(exe, ["doctor"], environment, 300)
    said = log.new()
    result["doctor"] = said[-1500:]
    working = {name: bool(re.search(rf"^{name}\s+ok\s*$", said, re.M)) for name in ("titles", "opencv", "whisper", "yt-dlp")}
    note("with 'doctor' after its name it checks itself and finds everything it needs", code == 0 and all(working.values()),
         f"exit code {code}; " + ", ".join(f"{name} {'ok' if ok else 'MISSING'}" for name, ok in working.items()))

    used = re.search(r"^ffmpeg\s+(\S.*?)\s*$", said, re.M)
    used_path = Path(used.group(1)).resolve() if used and "MISSING" not in used.group(1) else None
    own = bool(used_path) and any(str(used_path).lower().startswith(str(folder.resolve()).lower()) for folder in (whole, home))
    result["ffmpeg_used"] = str(used_path or "")
    note("the ffmpeg it uses is its own (packed inside or fetched by it), not one installed on this machine", own,
         f"{used_path}" if used_path else "doctor names no ffmpeg")

    clips = out / "clips"
    code, took = start(exe, ["demo", "--folder", str(clips)], environment, 900)
    log.new()
    made = sorted(path.name for path in clips.glob("*")) if clips.exists() else []
    note("with 'demo' it makes the sample clips", code == 0 and len(made) >= 3, f"exit code {code}, {len(made)} files in {took} s")

    code, took = start(exe, ["edit", str(clips), "--whisper", args.whisper, "--name", "packed"], environment, 2400)
    said = log.new()
    result.update(edit=said[-3000:], edit_seconds=took)
    counted = re.search(r"\{'clips': (\d+), 'talk': (\d+), 'broll': (\d+)\}", said)
    done = re.search(r"^done: (.+?)\s+\(([\d.]+) s, (\d+)x(\d+)\)\s*$", said, re.M)
    note("with 'edit' it goes from the folder of clips to a video", code == 0 and bool(done), f"exit code {code} after {took} s")
    note("speech recognition works inside the program", bool(counted) and int(counted.group(2)) >= 1 and "Traceback" not in said,
         f"talk heard in {counted.group(2)} of {counted.group(1)} clips with the '{args.whisper}' model" if counted else "no count in the log")
    video = Path(done.group(1)) if done else Path("missing")
    note("the video is a file in the program's data folder", video.is_file() and str(home).lower() in str(video.resolve()).lower() and video.stat().st_size > 100_000,
         f"{video.name}, {video.stat().st_size // 1024} kB" if video.is_file() else "no file")
    tools = [path for path in [*(home / "bin").rglob("ffprobe*"), *whole.rglob("ffprobe*")] if path.is_file()] if video.is_file() else []
    if tools:
        told = probe(tools[0], video)
        kinds = sorted(stream.get("codec_type", "") for stream in told.get("streams", []))
        seconds = float(told.get("format", {}).get("duration", 0) or 0)
        result["video"] = told
        note("the video has picture and sound and the length the program said", kinds == ["audio", "video"] and abs(seconds - float(done.group(2))) < 0.5,
             f"{kinds}, {seconds:.2f} s measured, {done.group(2)} s said, {done.group(3)}x{done.group(4)}")
    else:
        note("the video has picture and sound and the length the program said", False, "no ffprobe of the program's own to measure with")
    return finish(out, result, log)


def finish(out: Path, result: dict, log: Log) -> int:
    failed = [name for name, ok in notes if not ok]
    result["checks"] = [{"name": name, "ok": ok} for name, ok in notes]
    (out / "app.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    if failed and log.path.exists():
        print("--- the end of the program's log ---")
        print(log.path.read_text(encoding="utf-8", errors="replace")[-4000:])
    print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
