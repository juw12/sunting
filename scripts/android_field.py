"""Field check for the Android app: install the released APK on an emulator (or a phone on USB) and use it.

    python scripts/android_field.py Sunting-android.apk field-out

Needs adb on the PATH and one device attached. Prints PASS / FAIL lines and exits 1 when a check failed.
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

APP = "io.github.juw12.sunting"
notes: list[tuple[str, bool]] = []


def note(name: str, ok: bool, detail="") -> None:
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" - {str(detail)[:200]}" if detail != "" else ""), flush=True)


def adb(*args: str, binary: bool = False):
    done = subprocess.run(["adb", *args], capture_output=True, timeout=180)
    return done.stdout if binary else (done.stdout + done.stderr).decode("utf-8", "replace")


def screen() -> str:
    """What is on the screen, as the accessibility tree a screen reader gets."""
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    return adb("exec-out", "cat", "/sdcard/ui.xml")


def wait_for(*texts: str, seconds: int = 90) -> str:
    """The screen once every one of the texts is on it (or the last screen seen when the time is up)."""
    end = time.time() + seconds
    seen = ""
    while time.time() < end:
        seen = screen()
        if all(text in seen for text in texts):
            return seen
        time.sleep(3)
    return seen


def tap(tree: str, label: str, nth: int = 0) -> bool:
    spots = re.findall(r'(?:text|content-desc)="%s"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"' % re.escape(label), tree)
    if len(spots) <= nth:
        return False
    left, top, right, bottom = map(int, spots[nth])
    adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))
    return True


def shot(path: Path) -> None:
    path.write_bytes(adb("exec-out", "screencap", "-p", binary=True))


def main() -> int:
    apk, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    print(adb("shell", "getprop", "ro.build.version.release").strip(), adb("shell", "getprop", "ro.product.model").strip(), flush=True)
    installed = adb("install", "-r", apk)
    note("the downloaded app installs", "Success" in installed, installed.strip()[-120:])
    listed = adb("shell", "dumpsys", "package", APP)
    version = re.search(r"versionName=(\S+)", listed)
    note("it is the released version", bool(version), version.group(1) if version else "not listed")
    adb("shell", "monkey", "-p", APP, "-c", "android.intent.category.LAUNCHER", "1")
    home = wait_for("Try with a sample", "Open review file", seconds=120)
    note("it opens on the review page", "Try with a sample" in home and "Open review file" in home)
    shot(out / "android-1-home.png")
    note("the sample button can be tapped", tap(home, "Try with a sample"))
    review = wait_for('text="Drop"', 'text="Good"', seconds=60)
    cuts = review.count('text="Drop"')
    note("the sample cut list opens", cuts >= 1 and 'text="Good"' in review, f"{cuts} cuts on screen")
    tap(review, "Good")
    time.sleep(2)
    marked = screen()
    good = re.search(r'text="1"[^>]*>\s*(?:<[^>]*>\s*){0,3}<node[^>]*text="good"', marked)
    note("Good is counted", bool(good), "the summary shows 1 good" if good else "summary not found in the screen reader tree")
    note("the first cut can be dropped", tap(marked, "Drop"))
    time.sleep(2)
    after = screen()
    note("the dropped cut now offers Keep", after.count('text="Keep"') == 1, f"{after.count('text=\"Keep\"')} Keep buttons, {after.count('text=\"Drop\"')} Drop buttons")
    shot(out / "android-2-review.png")
    adb("shell", "am", "force-stop", APP)
    adb("shell", "monkey", "-p", APP, "-c", "android.intent.category.LAUNCHER", "1")
    again = wait_for('text="Keep"', seconds=60)
    note("the marks are still there after closing the app", again.count('text="Keep"') == 1 and "Try with a sample" not in again)
    shot(out / "android-3-reopened.png")
    crashed = adb("logcat", "-d", "-b", "crash")
    others = sorted(set(re.findall(r"Process: ([\w.:]+)", crashed)) - {APP})
    note("no crash of this app was logged", APP not in crashed,
         f"another program in the emulator crashed: {', '.join(others)}" if others else crashed.strip()[-200:])
    failed = [name for name, ok in notes if not ok]
    print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
