"""Sunting-Setup.exe: the Windows installer of the packed program, built, tried and taken off again.

    python scripts/setup_windows.py where                                   # is Inno Setup on this computer?
    python scripts/setup_windows.py build <folder with Sunting.exe> --out <folder>
    python scripts/setup_windows.py check <Sunting-Setup.exe> --into <folder> [--same-as <folder with Sunting.exe>]
    python scripts/setup_windows.py remove <folder>\\Sunting [--home <data folder that must stay>]

`check` installs the way a user does, only without the clicks (into <folder>\\Sunting, so scripts/app_field.py can be
pointed at <folder> afterwards), then looks at what a user would look at: the program, the Start menu entry, the desktop
icon, the entry under "Installed apps". `remove` runs the uninstaller and looks that all of those are gone again and
that the data folder is not. Only the standard library is used. Prints PASS / FAIL lines and a RESULT line, and exits 1
when a check failed.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "windows" / "Sunting.iss"
SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
notes: list[tuple[str, bool]] = []


def note(name: str, ok: bool, detail="") -> None:
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" - {str(detail)[:260]}" if detail != "" else ""), flush=True)


def version() -> str:
    """The version the source says, read as text."""
    return re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "sunting" / "__init__.py").read_text(encoding="utf-8")).group(1)


def app_id() -> str:
    """The installer's fixed id, read from the script so that it is written down in one place only."""
    return re.search(r"^AppId=\{(\{[0-9A-F-]+\})", SCRIPT.read_text(encoding="utf-8"), flags=re.MULTILINE).group(1)


def find_iscc() -> str:
    """Inno Setup's compiler: on PATH, or where its own installer puts it (for all users, or for this one)."""
    found = shutil.which("iscc") or shutil.which("ISCC.exe")
    if found:
        return found
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        folder = os.environ.get(variable, "")
        if not folder:
            continue
        middle = "Programs" if variable == "LOCALAPPDATA" else ""
        path = Path(folder) / middle / "Inno Setup 6" / "ISCC.exe"
        if path.is_file():
            return str(path)
    return ""


def command(iscc: str, source: Path, out: Path) -> list[str]:
    return [iscc, f"/DAppVersion={version()}", f"/DSource={source}", f"/DOut={out}", str(SCRIPT)]


def build(source: Path, out: Path) -> int:
    if not (source / "Sunting.exe").is_file():
        print(f"{source / 'Sunting.exe'} not found: pack the program first (scripts/build_app.py)")
        return 1
    iscc = find_iscc()
    if not iscc:
        print("Inno Setup 6 not found. Get it from https://jrsoftware.org/isdl.php (or: choco install innosetup).")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    began = time.time()
    done = subprocess.run(command(iscc, source, out), capture_output=True, text=True)
    if done.returncode != 0:
        print((done.stdout + done.stderr)[-3000:])
        return done.returncode
    made = out / "Sunting-Setup.exe"
    print(f"made {made} ({made.stat().st_size // 1_000_000} MB) in {time.time() - began:.0f} s")
    return 0


def files_of(folder: Path) -> dict[str, str]:
    """Every file below a folder with its checksum; the uninstaller's own two files are not the program's."""
    found = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not re.fullmatch(r"unins\d+\.(exe|dat|msg)", path.name):
            found[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def shortcut_target(link: Path) -> str:
    """Where a shortcut points, asked of Windows itself."""
    ask = f"(New-Object -ComObject WScript.Shell).CreateShortcut('{link}').TargetPath"
    done = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True)
    return done.stdout.strip()


def places() -> dict[str, Path]:
    """This user's Start menu and desktop, asked of Windows (a desktop can be moved, to OneDrive say)."""
    ask = "[Environment]::GetFolderPath('Programs'); [Environment]::GetFolderPath('DesktopDirectory')"
    done = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True)
    lines = [line.strip() for line in done.stdout.splitlines() if line.strip()]
    return {"Start menu": Path(lines[0]) / "Sunting.lnk", "desktop": Path(lines[1]) / "Sunting.lnk"}


def listed() -> dict:
    """The entry under "Installed apps" (this user's part of the registry), or {} when there is none."""
    import winreg

    key = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{app_id()}_is1"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
            entry = {}
            for name in ("DisplayName", "DisplayVersion", "InstallLocation", "UninstallString", "Publisher"):
                try:
                    entry[name] = winreg.QueryValueEx(opened, name)[0]
                except OSError:
                    entry[name] = ""
            return entry
    except OSError:
        return {}


def same_file(one: str, other: Path) -> bool:
    return bool(one) and os.path.normcase(os.path.abspath(one)) == os.path.normcase(os.path.abspath(other))


def check(setup: Path, into: Path, same_as: Path | None) -> int:
    target = (into / "Sunting").resolve()
    log = into.resolve() / "setup-log.txt"
    into.mkdir(parents=True, exist_ok=True)
    began = time.time()
    done = subprocess.run([str(setup), *SILENT, "/CURRENTUSER", f"/DIR={target}", f"/LOG={log}"])
    took = time.time() - began
    program = target / "Sunting.exe"
    inside = files_of(target) if target.is_dir() else {}
    size = sum((target / name).stat().st_size for name in inside) // 1_000_000
    note("Setup runs without a question and without administrator rights, and the program is there",
         done.returncode == 0 and program.is_file() and (target / "_internal").is_dir(),
         f"exit code {done.returncode} after {took:.0f} s; {len(inside)} files, {size} MB in {target}")
    if same_as is not None:
        wanted = files_of(same_as)
        differ = sorted(name for name in set(wanted) | set(inside) if wanted.get(name) != inside.get(name))
        note("what Setup installs is file for file what is in the zip", bool(wanted) and not differ,
             f"{len(wanted)} files compared" + (f"; different: {differ[:5]}" if differ else ""))
    for name, link in places().items():
        note(f"the {name} entry starts the installed program", link.is_file() and same_file(shortcut_target(link), program),
             f"{link} -> {shortcut_target(link) if link.is_file() else 'missing'}")
    entry = listed()
    note("Windows lists it under Installed apps, in the version of the source, with a way to take it off",
         entry.get("DisplayName") == "Sunting" and entry.get("DisplayVersion") == version()
         and (target / "unins000.exe").is_file(),
         entry or "no entry")
    return result()


def remove(target: Path, home: Path | None) -> int:
    target = target.resolve()
    uninstaller = target / "unins000.exe"
    if not uninstaller.is_file():
        print(f"{uninstaller} not found")
        return 1
    kept = len(list(home.rglob("*"))) if home and home.is_dir() else None
    done = subprocess.run([str(uninstaller), *SILENT])
    end = time.time() + 60  # the uninstaller finishes its own removal a moment after it returns
    while time.time() < end and target.exists():
        time.sleep(1)
    links = places()
    note("the uninstaller takes the program, its two entries and its line under Installed apps away",
         done.returncode == 0 and not target.exists() and not any(link.exists() for link in links.values()) and not listed(),
         f"exit code {done.returncode}; folder there: {target.exists()}; "
         f"entries there: {[name for name, link in links.items() if link.exists()]}; listed: {bool(listed())}")
    if kept is not None:
        now = len(list(home.rglob("*"))) if home.is_dir() else 0
        note("the data folder (projects, styles, models) is left alone", now == kept and kept > 0, f"{now} entries, {kept} before")
    return result()


def result() -> int:
    passed = sum(1 for _, ok in notes if ok)
    print(f"RESULT {passed} of {len(notes)} checks passed")
    return 0 if passed == len(notes) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parts = parser.add_subparsers(dest="what", required=True)
    parts.add_parser("where")
    part = parts.add_parser("build")
    part.add_argument("source")
    part.add_argument("--out", default=str(ROOT / "dist"))
    part = parts.add_parser("check")
    part.add_argument("setup")
    part.add_argument("--into", required=True)
    part.add_argument("--same-as", default="")
    part = parts.add_parser("remove")
    part.add_argument("target")
    part.add_argument("--home", default="")
    args = parser.parse_args()
    if os.name != "nt":
        print("Sunting-Setup.exe is for Windows; on a Mac the disk image is the installer.")
        return 1
    if args.what == "where":
        iscc = find_iscc()
        print(iscc or "Inno Setup 6 not found")
        return 0 if iscc else 1
    if args.what == "build":
        return build(Path(args.source).resolve(), Path(args.out).resolve())
    if args.what == "check":
        return check(Path(args.setup).resolve(), Path(args.into), Path(args.same_as).resolve() if args.same_as else None)
    return remove(Path(args.target), Path(args.home) if args.home else None)


if __name__ == "__main__":
    sys.exit(main())
