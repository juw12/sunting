"""The start page on a computer with no ffmpeg, in a real browser: it says what is happening and follows it.

Run by hand (python tests/first_start_flow.py); it needs Playwright and a browser. The server is the real one,
only its answer to "is ffmpeg here" is set by this script: being fetched -> here, and being fetched -> failed.
It starts in an empty data folder, so nothing of yours is touched.
"""
import os
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("SUNTING_HOME", tempfile.mkdtemp(prefix="sunting-first-start-"))

from sunting import doctor, server  # noqa: E402

real_check = doctor.check
NOW = {"ready": False, "fetch": "fetching", "fetch_note": ""}


def check():
    status = real_check()
    if NOW["ready"]:
        status.update(ffmpeg="ffmpeg", ffprobe="ffprobe", titles=True, ready=True)
    else:
        status.update(ffmpeg="", ffprobe="", titles=False, ready=False)
    status.update(fetch=NOW["fetch"], fetch_note=NOW["fetch_note"])
    return status


doctor.check = check
failed = []


def note(name, ok, detail=""):
    if not ok:
        failed.append(name)
    print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:200] if detail else ""), flush=True)


def launch(play):
    name = os.environ.get("SUNTING_BROWSER", "msedge")
    if name in ("chromium", "webkit", "firefox"):
        return getattr(play, name).launch()
    return play.chromium.launch(channel=name)


def buttons_off(page):
    return [page.get_by_role("button", name=name).is_disabled() for name in ("Read my footage", "Try with sample clips")]


web = server.make_server(0)
threading.Thread(target=web.serve_forever, daemon=True).start()
address = f"http://127.0.0.1:{web.server_address[1]}/"
out = Path(__file__).parent / "ui"
out.mkdir(exist_ok=True)

with sync_playwright() as play:
    browser = launch(play)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    problems = []
    page.on("pageerror", lambda error: problems.append(str(error)[:300]))

    # 1. ffmpeg is being fetched, then it arrives: the page says so, never shows a command, and switches on by itself.
    page.goto(address)
    page.wait_for_selector("#tools-note")
    said = page.locator("#tools-note").inner_text()
    note("while ffmpeg is fetched the page says so", "Getting ffmpeg" in said, said)
    note("no command to type is shown", "python" not in page.locator("body").inner_text().split("Whisper is not installed")[0], said)
    note("both buttons wait", buttons_off(page) == [True, True], buttons_off(page))
    page.screenshot(path=str(out / "first-start-fetching.png"))
    NOW.update(ready=True, fetch="")
    page.wait_for_selector("#tools-note", state="detached", timeout=15000)
    note("the note goes away without a reload when ffmpeg is here", page.locator("#tools-note").count() == 0)
    note("both buttons switch on by themselves", buttons_off(page) == [False, False], buttons_off(page))
    page.screenshot(path=str(out / "first-start-ready.png"))

    # 2. ffmpeg is being fetched, then the fetch fails: the page says why and what to do by hand.
    NOW.update(ready=False, fetch="fetching", fetch_note="")
    page.goto(address)
    page.wait_for_selector("#tools-note")
    NOW.update(fetch="failed", fetch_note="could not download ffmpeg; put ffmpeg.exe and ffprobe.exe in E:\\Sunting\\bin")
    for _ in range(30):
        said = page.locator("#tools-note").inner_text()
        if "could not be fetched" in said:
            break
        page.wait_for_timeout(500)
    note("a failed fetch is said, with what to do by hand", "put ffmpeg.exe and ffprobe.exe in E:\\Sunting\\bin. Then start Sunting again." in said, said)
    note("no command to type is shown after a failed fetch", "python" not in said, said)
    note("both buttons stay off", buttons_off(page) == [True, True], buttons_off(page))
    page.screenshot(path=str(out / "first-start-failed.png"))
    note("no page errors", not problems, problems)
    browser.close()

web.shutdown()
web.server_close()
print(f"{'FAILED: ' + ', '.join(failed) if failed else 'first start: all passed'}")
sys.exit(1 if failed else 0)
