"""The Footage page with phone clips, in a real browser. Run after: python -m sunting serve --no-browser --port 8791

python tests/ui_phone.py [address]   makes clips built like an iPhone 15 Pro's files (sunting.demo.make_phone),
opens them as a project and checks what the page says about them.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent.parent))
from sunting import core, demo  # noqa: E402

address = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8791/"
out = Path(__file__).parent / "ui"
out.mkdir(exist_ok=True)
problems, notes = [], []


def note(name, ok, detail=""):
    notes.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:160] if detail else ""), flush=True)


folder = demo.make_phone(core.data_root() / "sample-phone-footage")
with sync_playwright() as play:
    browser = play.chromium.launch(channel=os.environ.get("SUNTING_BROWSER") or ("msedge" if os.name == "nt" else "chrome"))
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.on("console", lambda m: problems.append(f"console {m.type}: {m.text[:300]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(f"pageerror: {str(e)[:400]}"))
    page.on("response", lambda r: problems.append(f"http {r.status}: {r.url[:140]}") if r.status >= 400 else None)
    page.goto(address, timeout=30000)
    page.wait_for_selector("text=New project")
    token = page.locator('meta[name="sunting-token"]').get_attribute("content")

    def api(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(address + "api/" + path, data=data, headers={"X-Sunting-Token": token, "Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(request, timeout=30).read())

    made = api("project", {"footage": str(folder), "name": "Phone day", "whisper": "off"})
    project_id = made["project"]
    for _ in range(300):
        if api("job/" + made["job"]["id"])["status"] != "running":
            break
        time.sleep(1)
    page.goto(address + "#" + project_id)
    page.reload()
    page.wait_for_selector("article.clip")
    heading = page.locator("main .head").inner_text()
    note("the page names the phone", "iPhone 15 Pro" in heading, heading.replace("\n", " | "))
    note("three phone clips are read", page.locator("article.clip").count() == 3)
    first = page.locator("article.clip", has_text="IMG_0001.MOV")
    note("the HDR clip is marked HDR and upright", first.get_by_text("HDR", exact=True).count() == 1 and first.get_by_text("portrait").count() == 1)
    note("the HDR clip is read as HLG", first.locator("select").input_value() == "hlg")
    log = page.locator("article.clip", has_text="IMG_0002.MOV")
    note("the ProRes clip is read as Apple Log", log.locator("select").input_value() == "applelog")
    page.screenshot(path=str(out / "phone-1-footage.png"))
    log.locator("select").select_option("rec709")
    for _ in range(60):  # the still is drawn again in the new colour first: a few seconds in the packed program
        saved = next(c for c in api("project/" + project_id)["clips"] if c["name"] == "IMG_0002.MOV")
        if saved["transform"] == "rec709":
            break
        page.wait_for_timeout(500)
    note("the colour of a clip can be corrected by hand", saved["transform"] == "rec709", saved["transform"])
    log = page.locator("article.clip", has_text="IMG_0002.MOV")
    log.locator("select").select_option("applelog")
    for _ in range(60):
        if next(c for c in api("project/" + project_id)["clips"] if c["name"] == "IMG_0002.MOV")["transform"] == "applelog":
            break
        page.wait_for_timeout(500)
    page.wait_for_timeout(800)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(600)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    note("no sideways scroll at 390 px on Footage with phone clips", overflow <= 0, f"{overflow} px")
    browser.close()

real = [p for p in problems if "/media/" not in p]
note("no console errors or failed requests", not real, "; ".join(real[:4]))
failed = [name for name, ok in notes if not ok]
print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed; project {project_id}")
