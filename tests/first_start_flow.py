"""The start page on a computer with no ffmpeg, in a real browser: it says what is happening and follows it.

Run by hand (python tests/first_start_flow.py); it needs Playwright and a browser. The server is the real one,
only its answer to "is ffmpeg here" is set by this script: being fetched -> here, being fetched -> failed,
and being fetched -> here but not answering yet -> here (assumed for one first start on GitHub's Windows; not seen).
Part 5 is the camera card: none in the computer, then a made-up Sony card with two clips and a photo.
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
os.environ["SUNTING_CARD_ROOTS"] = ""  # no camera card, whatever is in this computer; part 5 puts one in

from sunting import doctor, server  # noqa: E402

real_check = doctor.check
NOW = {"ready": False, "fetch": "fetching", "fetch_note": "", "settling": False}


def check():
    status = real_check()
    if NOW["ready"]:
        status.update(ffmpeg="ffmpeg", ffprobe="ffprobe", titles=True, ready=True, settling=False)
    elif NOW["settling"]:  # the files are there, ffmpeg has not answered yet
        status.update(ffmpeg="ffmpeg", ffprobe="ffprobe", titles=False, ready=False, settling=True)
    else:
        status.update(ffmpeg="", ffprobe="", titles=False, ready=False, settling=False)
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

    # 3. ffmpeg is fetched and does not answer the first time it is asked: the page says it is being checked,
    # keeps asking by itself and switches on when ffmpeg answers. Before 0.11.1 it asked once and stayed off.
    NOW.update(ready=False, fetch="fetching", fetch_note="", settling=False)
    page.goto(address)
    page.wait_for_selector("#tools-note")
    NOW.update(fetch="", settling=True)
    for _ in range(30):
        said = page.locator("#tools-note").inner_text()
        if "Checking ffmpeg" in said:
            break
        page.wait_for_timeout(500)
    note("a new ffmpeg that has not answered is said to be checked, not to be missing", said.startswith("Checking ffmpeg") and "libass" not in said and "missing" not in said, said)
    note("both buttons wait for it", buttons_off(page) == [True, True], buttons_off(page))
    page.screenshot(path=str(out / "first-start-checking.png"))
    page.wait_for_timeout(5000)  # more than two of the page's questions: it is still asking, nothing else has changed
    note("it is still being checked a few questions later", "Checking ffmpeg" in page.locator("#tools-note").inner_text())
    NOW.update(ready=True, settling=False)
    page.wait_for_selector("#tools-note", state="detached", timeout=15000)
    note("when ffmpeg answers, both buttons switch on by themselves", buttons_off(page) == [False, False], buttons_off(page))

    # 4. the same on a page that is opened after the fetch has ended (its first answer is already "not answering").
    NOW.update(ready=False, fetch="", settling=True)
    page.goto(address)
    page.wait_for_selector("#tools-note")
    note("a page opened just after the fetch says the same", "Checking ffmpeg" in page.locator("#tools-note").inner_text(), page.locator("#tools-note").inner_text())
    NOW.update(ready=True, settling=False)
    page.wait_for_selector("#tools-note", state="detached", timeout=15000)
    note("and switches on by itself as well", buttons_off(page) == [False, False], buttons_off(page))

    # 5. a camera card. With none in the computer the page offers to look and says where an a6400 keeps its video.
    # With one in, it offers the folder with the video (PRIVATE/M4ROOT/CLIP), not the one with the photos (DCIM).
    page.goto(address)
    page.wait_for_selector("#find-card")
    page.locator("#find-card").click()
    told = ""
    for _ in range(20):
        told = page.locator("body").inner_text()
        if "No camera card found" in told:
            break
        page.wait_for_timeout(300)
    note("with no card in the computer the page says where an a6400 keeps its video", "PRIVATE\\M4ROOT\\CLIP" in told, told[-200:])
    card = Path(tempfile.mkdtemp(prefix="sunting-card-"))
    clips = card / "PRIVATE" / "M4ROOT" / "CLIP"
    clips.mkdir(parents=True)
    for name in ("C0001.MP4", "C0002.MP4", "C0001M01.XML"):
        (clips / name).write_bytes(b"made up")
    (card / "DCIM" / "100MSDCF").mkdir(parents=True)
    (card / "DCIM" / "100MSDCF" / "DSC00001.JPG").write_bytes(b"made up")
    os.environ["SUNTING_CARD_ROOTS"] = str(card)
    page.goto(address)
    page.wait_for_selector("#cards")
    offered = page.locator("#cards").inner_text()
    note("a card in the computer is offered by its video folder, not by its photo folder",
         str(clips) in offered and "2 clips" in offered and "100MSDCF" not in offered, offered)
    page.locator("#cards button").first.click()
    chosen = page.locator('input[data-key="footage"]').input_value()
    note("one click puts that folder in the field", chosen == str(clips), chosen)
    page.screenshot(path=str(out / "first-start-card.png"))
    note("no page errors", not problems, problems)
    browser.close()

web.shutdown()
web.server_close()
print(f"{'FAILED: ' + ', '.join(failed) if failed else 'first start: all passed'}")
sys.exit(1 if failed else 0)
