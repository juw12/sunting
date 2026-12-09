"""Walk the phone page in a real browser at phone size: sample -> mark, drop, move, note -> save notes -> the app accepts them."""
import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from sunting import phone  # noqa: E402

out = Path(__file__).parent / "ui"
out.mkdir(exist_ok=True)
problems, notes, refused_tool_styles = [], [], []


def note(name, ok, detail=""):
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:160] if detail else ""), flush=True)


def shoot(page, path):
    """Take a picture of the page.

    The screenshot tool adds a style tag of its own. In Safari's engine the page's content rule
    (style-src 'self') refuses it and logs an error, once per picture and never without one
    (measured: 0 errors after load and after opening the sample, 1 more after each picture).
    That refusal is the rule working, so it is counted apart from the page's own errors.
    """
    page.wait_for_timeout(200)
    before = len(problems)
    page.screenshot(path=str(path))
    page.wait_for_timeout(300)
    for index in range(len(problems) - 1, before - 1, -1):
        if "Refused to apply a stylesheet" in problems[index]:
            refused_tool_styles.append(problems.pop(index))
            break


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def launch(play):
    """SUNTING_BROWSER picks the browser: msedge (default, already on Windows), chromium, webkit or firefox."""
    name = os.environ.get("SUNTING_BROWSER", "msedge")
    if name in ("chromium", "webkit", "firefox"):
        return getattr(play, name).launch()
    return play.chromium.launch(channel=name)


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root / "phone")))
threading.Thread(target=web.serve_forever, daemon=True).start()
address = os.environ.get("SUNTING_PHONE_URL") or f"http://127.0.0.1:{web.server_address[1]}/"  # the live page, or this checkout

with sync_playwright() as play:
    browser = launch(play)
    phone_like = dict(play.devices["iPhone 14"]) if browser.browser_type.name == "webkit" else {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True}
    context = browser.new_context(accept_downloads=True, **phone_like)
    print(f"browser: {browser.browser_type.name} {browser.version}, {phone_like['viewport']}", flush=True)
    shares = browser.browser_type.name == "webkit"  # Safari hands the notes file to the share sheet
    if shares:
        context.add_init_script("""
            window.sharedByTest = null;
            navigator.canShare = (data) => Boolean(data && data.files && data.files.length);
            navigator.share = async (data) => { window.sharedByTest = { name: data.files[0].name, text: await data.files[0].text() }; };
        """)
    page = context.new_page()
    page.on("console", lambda m: problems.append(f"console {m.type}: {m.text[:300]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(f"pageerror: {str(e)[:400]}"))
    page.on("response", lambda r: problems.append(f"http {r.status}: {r.url[:140]}") if r.status >= 400 else None)
    page.goto(address)
    page.wait_for_selector("text=Open review file")
    head = page.content()
    note("page is installable: manifest and home-screen icon", 'rel="manifest"' in head and 'rel="apple-touch-icon"' in head)
    note("it says what the phone version does not do", "does not" in page.locator("#app").inner_text())
    shoot(page, out / "phone-1-home.png")

    page.locator("#sample").click()
    page.wait_for_selector("article.cut")
    sample = json.loads((root / "phone" / "sample.json").read_text(encoding="utf-8"))
    cuts = page.locator("article.cut")
    note("the sample review opens with every cut", cuts.count() == len(sample["beats"]), f"{cuts.count()} cuts")
    loaded = page.evaluate("() => [...document.querySelectorAll('article.cut img.pic')].every((i) => i.naturalWidth > 0)")
    note("every shot has its picture", loaded)

    ids = [beat["id"] for beat in sample["beats"]]
    kept_before = int(page.locator("#sum-kept").inner_text())
    cuts.nth(0).get_by_role("button", name="Good").click()
    page.locator("article.cut").nth(1).get_by_role("button", name="Fix").click()
    page.locator("article.cut").nth(2).get_by_role("button", name="Drop").click()
    page.locator("article.cut").nth(3).get_by_role("button", name="Move later").click()
    box = page.locator("article.cut").nth(1).locator("textarea")
    box.fill("start a bit later")
    box.press("Tab")
    note("the summary follows the marks", page.locator("#sum-good").inner_text() == "1" and page.locator("#sum-fix").inner_text() == "1"
         and int(page.locator("#sum-kept").inner_text()) == kept_before - 1)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    note("no sideways scroll at 390 px", overflow <= 0, f"{overflow} px")
    small = page.evaluate("() => [...document.querySelectorAll('button')].filter((b) => b.offsetParent && (b.offsetHeight < 36 || b.offsetWidth < 36)).length")
    note("every button is big enough for a thumb", small == 0, f"{small} too small")
    shoot(page, out / "phone-2-review.png")

    page.reload()
    page.wait_for_selector("article.cut")
    note("marks survive closing and reopening the page", page.locator("#sum-good").inner_text() == "1" and page.locator("article.cut").nth(1).locator("textarea").input_value() == "start a bit later")

    if shares:
        page.locator("#save").click()
        shared = None
        for _ in range(40):
            shared = page.evaluate("window.sharedByTest")
            if shared:
                break
            page.wait_for_timeout(250)
        made = json.loads(shared["text"]) if shared else {}
        note("Save notes hands a notes file to the share sheet", bool(shared) and shared["name"] == f"{sample['project']}-notes.json" and made.get("kind") == "notes", shared and shared["name"])
    else:
        with page.expect_download() as waiting:
            page.locator("#save").click()
        saved = waiting.value
        made = json.loads(Path(saved.path()).read_text(encoding="utf-8"))
        note("Save notes writes a notes file", saved.suggested_filename == f"{sample['project']}-notes.json" and made["kind"] == "notes", saved.suggested_filename)

    # the notes go back onto a cut list shaped like the one the review file was made from
    beats = []
    for row in sample["beats"]:
        beat = {"id": row["id"], "type": row["type"], "enabled": row["enabled"], "status": row["status"], "note": row["note"]}
        if row["type"] == "card":
            beat.update(text=row["text"], sub=row["sub"])
        elif row.get("has_title"):
            beat["title"] = {"text": row["title"]}
        beats.append(beat)
    project = {"id": sample["project"], "edl": {"beats": beats}}
    changed = phone.apply_notes(project, phone.read_notes(json.dumps(made)))
    order = [beat["id"] for beat in project["edl"]["beats"]]
    wanted = ids[:3] + [ids[4], ids[3]] + ids[5:]
    note("the computer accepts the notes: good, fix, drop, note and new order", changed["good"] == 1 and changed["to_fix"] == 1 and changed["dropped"] == 1
         and changed["notes"] == 1 and changed["reworded"] == 0 and changed["unknown"] == 0 and order == wanted, changed)
    browser.close()

web.shutdown()
tool = f"{len(refused_tool_styles)} style tag(s) of the screenshot tool refused by the page's content rule" if refused_tool_styles else ""
note("no console errors or failed requests", not problems, "; ".join(problems[:4]) or tool)
failed = [name for name, ok in notes if not ok]
print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed")
sys.exit(1 if failed else 0)
