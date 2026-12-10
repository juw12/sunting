"""Walk the whole app in a real browser: sample project -> style -> template -> board edits -> render -> export."""
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sunting import __version__  # noqa: E402

address = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8791/"
out = Path(__file__).parent / "ui"
out.mkdir(exist_ok=True)
problems, notes = [], []


def note(name, ok, detail=""):
    notes.append((name, bool(ok), str(detail)[:160]))
    print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:160] if detail else ""), flush=True)


def launch(play):
    """SUNTING_BROWSER picks the browser: msedge (default, already on Windows), chromium, webkit or firefox."""
    name = os.environ.get("SUNTING_BROWSER", "msedge")
    if name in ("chromium", "webkit", "firefox"):
        return getattr(play, name).launch()
    return play.chromium.launch(channel=name)


with sync_playwright() as play:
    browser = launch(play)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.on("console", lambda m: problems.append(f"console {m.type}: {m.text[:300]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(f"pageerror: {str(e)[:400]}"))
    page.on("response", lambda r: problems.append(f"http {r.status}: {r.url[:140]}") if r.status >= 400 else None)
    page.on("dialog", lambda d: d.accept())
    for attempt in range(30):  # the server may still be starting
        try:
            page.goto(address, timeout=15000)
            break
        except Exception:
            if attempt == 29:
                raise
            time.sleep(2)
    page.wait_for_selector("text=New project")
    token = page.locator('meta[name="sunting-token"]').get_attribute("content")

    def until(expression, timeout=60, arg=None):
        """Poll a page expression. Playwright's own waiter needs eval, which the app's CSP refuses."""
        end = time.time() + timeout
        while time.time() < end:
            if page.evaluate(expression, arg):
                return True
            page.wait_for_timeout(400)
        raise TimeoutError(expression[:80])

    def api(path):
        request = urllib.request.Request(address + "api/" + path, headers={"X-Sunting-Token": token})
        return json.loads(urllib.request.urlopen(request, timeout=20).read())

    # 1. what's new
    page.get_by_text("What's new").click()
    page.wait_for_selector("[role=dialog]")
    note("version history opens inside the app", __version__ in page.locator("[role=dialog]").inner_text(), __version__)
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    if page.locator("[role=dialog]").count():
        page.locator("[role=dialog] button").first.click()
    note("version history closes", page.locator("[role=dialog]").count() == 0)

    # 2. sample project
    began = time.time()
    page.get_by_text("Try with sample clips").click()
    page.wait_for_selector("text=Next: Style Lab", timeout=420000)
    note("sample footage is read", True, f"{time.time() - began:.0f} s")
    heading = page.locator("main h2").first.inner_text()
    note("footage page counts clips", "8 clips" in heading, heading)
    project_id = page.evaluate("location.hash.slice(1)")
    listen = page.locator('select[data-key="whisper"]')
    choices = listen.locator("option").evaluate_all("(options) => options.map((o) => o.value)") if listen.count() else []
    note("how carefully speech is heard can be chosen", not api("state")["doctor"]["whisper"] or
         (set(choices) == {"tiny", "base", "small", "medium", "off"} and listen.input_value() == api("project/" + project_id)["whisper"]), choices)
    page.screenshot(path=str(out / "flow-1-footage.png"))

    # 3. style lab: pick a look, move a slider, save as mine
    page.get_by_text("Next: Style Lab").click()
    until("() => Boolean(document.getElementById('still-after')) && document.getElementById('still-after').src.startsWith('blob:')")
    first = page.evaluate("document.getElementById('still-after').src")
    slider = page.locator('input[type=range][data-key="grade.warmth"]')
    slider.evaluate("(el) => { el.value = -0.6; el.dispatchEvent(new Event('input', {bubbles: true})); }")
    until("(old) => document.getElementById('still-after').src !== old", arg=first)
    note("moving a slider redraws the graded frame", True)
    page.locator('select[data-key="text.title_design"]').select_option("type")
    page.locator('select[data-key="text.caption_design"]').select_option("word")
    sketch = page.locator("#title-demo").get_attribute("class")
    page.locator('input[data-key="look.name"]').fill("Juwen cool")
    page.locator("#save-look").click()
    page.wait_for_timeout(1200)
    styles = [s["name"] for s in api("state")["styles"]]
    note("the tuned look is saved as a style of my own", "Juwen cool" in styles, styles)
    kept = next((s["text"] for s in api("state")["styles"] if s["name"] == "Juwen cool"), {})
    note("a title design and a caption design are chosen, sketched and saved with the style",
         kept.get("title_design") == "type" and kept.get("caption_design") == "word" and "type" in (sketch or ""),
         [kept.get("title_design"), kept.get("caption_design"), sketch])

    # 3b. learn a style from a reference file, then see how close it is on my own footage
    clips_folder = Path(api("project/" + project_id)["footage"])
    reference = Path(tempfile.mkdtemp(prefix="sunting-flow-")) / "reference.mp4"
    shutil.copyfile(sorted(clips_folder.glob("*.MP4"))[0], reference)
    page.locator('input[data-key="learn.source"]').fill(str(reference))
    page.locator('input[data-key="learn.name"]').fill("Flow reference")
    page.get_by_text("Measure and save").click()
    until("() => Boolean(document.getElementById('match-saved'))", timeout=240)
    saved = page.locator("#match-saved").inner_text()
    note("a learned style is matched on my footage straight away", "/100" in saved, saved)
    until("() => [...document.querySelectorAll('#match .refs img')].length === 3 && [...document.querySelectorAll('#match .refs img')].every((i) => i.naturalWidth > 0)", timeout=20)
    note("three reference frames are shown", True)
    page.locator("#match-measure").click()
    until("() => Boolean(document.getElementById('match-numbers'))", timeout=60)
    numbers = page.locator("#match-numbers").inner_text()
    note("reference and own numbers are listed with a score", "Contrast" in numbers and "Brightness" in numbers and "/100" in numbers, numbers.replace("\n", " ")[:150])
    try:
        until("() => { const own = [...document.querySelectorAll('#match-mine img')]; return own.length >= 1 && own.every((i) => i.naturalWidth > 0 && i.src.startsWith('blob:')); }", timeout=30)
        own = page.locator("#match-mine img").count()
    except TimeoutError:
        own = 0
    note("my own frames with the style on are shown under the reference frames", own >= 1, f"{own} frames")
    page.locator("#match").scroll_into_view_if_needed()
    page.screenshot(path=str(out / "flow-2b-match.png"))
    shutil.rmtree(reference.parent, ignore_errors=True)
    page.locator(".styles button").filter(has_text="Juwen cool").click()
    page.wait_for_timeout(800)
    page.screenshot(path=str(out / "flow-2-style.png"))

    # 4. template
    page.get_by_text("Next: Template").click()
    page.wait_for_selector("text=Build the edit")
    length = page.locator('input[data-key="param.target"]').input_value()
    note("template shows its own length, not 0", length not in ("", "0"), length)
    page.locator('input[data-key="param.hook"]').fill("flow test hook") if page.locator('input[data-key="param.hook"]').count() else None
    page.get_by_text("Build the edit").click()
    page.wait_for_selector("article.beat", timeout=60000)
    beats = page.locator("article.beat").count()
    note("building the edit opens the board with cuts", beats >= 5, f"{beats} cuts")
    fresh = api("project/" + project_id).get("changes") or {}
    note("a new edit starts with nothing changed after the first cut", fresh.get("fixes") == 0 and fresh.get("first") == beats
         and page.locator("#fixes b").inner_text() == "0", f"{fresh.get('line')}; the board shows {page.locator('#fixes b').inner_text()}")

    # 5. board edits, saved automatically
    before = api("project/" + project_id)["edl"]["beats"]
    card = page.locator("article.beat").nth(1)
    card.get_by_text("Good").click()
    page.locator("article.beat").nth(2).get_by_text("Drop").click()
    page.locator("article.beat").nth(0).locator('button[title^="End 0.2 s later"]').click()
    title = page.locator("article.beat").nth(0).locator("input[type=text]").first
    title.fill("typed in the board")
    title.press("Tab")
    page.wait_for_timeout(1500)
    after = api("project/" + project_id)["edl"]["beats"]
    note("Good mark is saved", after[1].get("status") == "ok", after[1].get("status"))
    note("Drop is saved", after[2].get("enabled") is False)
    note("trim is saved", abs(after[0]["out"] - before[0]["out"] - 0.2) < 0.011, f'{before[0]["out"]} -> {after[0]["out"]}')
    note("title text is saved", (after[0].get("title") or {}).get("text") == "typed in the board", (after[0].get("title") or {}).get("text"))
    counted = api("project/" + project_id).get("changes") or {}
    note("the board counts what I changed after the first cut: one cut dropped, one trimmed and retitled; a Good mark is no change",
         counted.get("fixes") == 2 and counted.get("dropped") == 1 and counted.get("trimmed") == 1 and counted.get("reworded") == 1
         and page.locator("#fixes b").inner_text() == "2", f"{counted.get('line')}; the board shows {page.locator('#fixes b').inner_text()}")
    page.locator("article.beat").nth(0).locator('button[title^="End 0.2 s earlier"]').click(modifiers=["Shift"])
    page.wait_for_timeout(1300)
    framed = api("project/" + project_id)["edl"]
    step = after[0]["out"] - framed["beats"][0]["out"]
    note("Shift+click trims exactly one frame", abs(step - 1 / framed["fps"]) < 0.0011, f"{step:.3f} s at {framed['fps']} fps")
    page.locator("article.beat").nth(0).locator('button[title^="End 0.2 s later"]').click(modifiers=["Shift"])
    page.wait_for_timeout(1300)
    page.locator("article.beat").nth(1).locator('button[title="Move later"]').click()
    page.wait_for_timeout(1300)
    moved = api("project/" + project_id)["edl"]["beats"]
    note("reorder is saved", moved[2]["id"] == after[1]["id"])

    # 5b. undo takes the last change back, and a cut plays in place
    page.locator("#undo").click()
    page.wait_for_timeout(1300)
    undone = api("project/" + project_id)["edl"]["beats"]
    note("undo puts the cut back where it was", [b["id"] for b in undone] == [b["id"] for b in after])
    page.keyboard.press("Control+z")
    page.wait_for_timeout(1300)
    again = api("project/" + project_id)["edl"]["beats"]
    note("Ctrl+Z takes back the step before", abs(after[0]["out"] - again[0]["out"] - 1 / framed["fps"]) < 0.0011, f'{after[0]["out"]} -> {again[0]["out"]}')
    page.locator("#redo").click()
    page.wait_for_timeout(1300)
    redone = api("project/" + project_id)["edl"]["beats"]
    note("Redo brings the step back", abs(redone[0]["out"] - after[0]["out"]) < 0.0011, f'{again[0]["out"]} -> {redone[0]["out"]}')
    page.keyboard.press("Control+y")
    page.wait_for_timeout(1300)
    redone = api("project/" + project_id)["edl"]["beats"]
    note("Ctrl+Y redoes the next one", [b["id"] for b in redone] == [b["id"] for b in moved], [b["id"] for b in redone][:4])
    page.locator("#undo").click()
    page.wait_for_timeout(1300)
    page.locator("article.beat").nth(0).locator("button[title='Play this cut']").click(force=True)
    spot = [0, 0]
    for _ in range(20):  # same check as before; a busy machine gets up to 10 s to load the clip
        page.wait_for_timeout(500)
        spot = page.evaluate("() => { const v = document.querySelector('article.beat video'); return [v.currentTime, v.readyState]; }")
        if spot[1] >= 2:
            break
    start = api("project/" + project_id)["edl"]["beats"][0]["in"]
    note("a cut plays in place from its own start", spot[1] >= 2 and spot[0] >= start - 0.05, f"at {spot[0]:.2f} s, cut starts {start} s")
    # 5b. scrub: every frame of the cut under one slider; the frame shown can become the cut's start
    board = api("project/" + project_id)
    cut = board["edl"]["beats"][0]
    rate = next(clip["fps"] for clip in board["clips"] if clip["id"] == cut["clip"])
    slider = page.locator("article.beat").nth(0).locator(".scrub input[type=range]")
    target = int(slider.evaluate("(el) => Number(el.value)")) + 2
    slider.evaluate("(el, frame) => { el.value = frame; el.dispatchEvent(new Event('input', {bubbles: true})); }", target)
    shown = [0, True, False, ""]
    for _ in range(20):
        page.wait_for_timeout(500)
        shown = page.evaluate("() => { const v = document.querySelector('article.beat video'); return [v.currentTime, v.seeking || Boolean(v.dataset.busy), v.paused, document.querySelector('article.beat .scrub .at').textContent, v.dataset.heard || '']; }")
        if not shown[1] and shown[2]:
            break
    exact = abs(shown[0] - (target + 0.5) / rate) < 0.5 / rate
    note("the slider stops on the exact frame asked for", exact and shown[2] and f"frame {target}" in shown[3], f"{shown[0]:.3f} s, {shown[3]}")
    note("a short piece of the sound plays at that frame, then the picture is back on it", shown[4] == str(target) and exact, f"heard at frame {shown[4] or 'none'}")
    page.locator("article.beat").nth(0).get_by_text("Start here").click()
    page.wait_for_timeout(1300)
    moved_in = api("project/" + project_id)["edl"]["beats"][0]["in"]
    page.locator("#undo").click()
    page.wait_for_timeout(1300)
    back_in = api("project/" + project_id)["edl"]["beats"][0]["in"]
    note("the frame shown becomes the cut's start, and Undo takes it back", abs(moved_in - target / rate) < 0.0011 and back_in == cut["in"], f"{cut['in']} -> {moved_in} -> {back_in}")
    # 5c. the same slider with the look on: the frames come from a graded file made for this stretch
    first_frame = int(max(0.0, cut["in"] - 1) * rate + 0.5)
    state = "() => { const v = document.querySelector('article.beat video'); return [v.currentSrc, v.currentTime, v.seeking || Boolean(v.dataset.busy), v.paused, v.videoWidth, v.videoHeight]; }"

    def settled(want):
        got = ["", 0, True, False, 0, 0]
        for _ in range(60):  # the graded stretch is made on the first ask
            page.wait_for_timeout(500)
            got = page.evaluate(state)
            if want in got[0] and not got[2] and got[3]:
                break
        return got

    target = int(slider.evaluate("(el) => Number(el.value)"))  # Undo drew the board again, so the slider is back on the cut's start
    page.locator("article.beat").nth(0).locator('button[data-scrub="look"]').click()
    graded = settled("/cuts/s")
    pressed = page.evaluate("() => [...document.querySelectorAll('button[data-scrub=\"look\"]')].map((b) => b.getAttribute('aria-pressed'))")
    frame = api("project/" + project_id)["edl"]
    upright = frame["height"] > frame["width"]
    on_frame = abs(graded[1] - (target - first_frame + 0.5) / rate) < 0.5 / rate
    note("scrubbing with the look shows the same frame, graded and in the export's shape",
         "/cuts/s" in graded[0] and on_frame and graded[3] and (graded[5] > graded[4]) == upright and set(pressed) == {"true"},
         f"{graded[1]:.3f} s into the graded stretch for frame {target}, {graded[4]}x{graded[5]}")
    slider.evaluate("(el, frame) => { el.value = frame; el.dispatchEvent(new Event('input', {bubbles: true})); }", target + 3)
    page.wait_for_timeout(300)
    stepped = settled("/cuts/s")
    note("the graded slider moves frame by frame in the same file", stepped[0] == graded[0] and abs(stepped[1] - graded[1] - 3 / rate) < 0.5 / rate,
         f"{graded[1]:.3f} -> {stepped[1]:.3f} s for 3 frames at {rate} fps")
    page.locator("article.beat").nth(0).locator('button[data-scrub="look"]').click()
    plain = settled("/proxies/")
    note("turning the look off goes back to the camera's own picture on the same frame",
         "/proxies/" in plain[0] and abs(plain[1] - (target + 3 + 0.5) / rate) < 0.5 / rate, f"{plain[1]:.3f} s")
    page.locator("article.beat").nth(0).locator("button.look").click()
    seen = ["", 0, 0, 0]
    for _ in range(40):  # the cut is made on the first ask, which takes a few seconds on a busy machine
        page.wait_for_timeout(500)
        seen = page.evaluate("() => { const v = document.querySelector('article.beat video'); return [v.currentSrc, v.readyState, v.videoWidth, v.videoHeight]; }")
        if "/cuts/" in seen[0] and seen[1] >= 2:
            break
    note("a cut plays with its look, in the export's shape", "/cuts/" in seen[0] and seen[1] >= 2 and (seen[3] > seen[2]) == upright, f"{seen[2]}x{seen[3]}")
    page.screenshot(path=str(out / "flow-3-board.png"))

    # 5d. a shot that lies over the join of two takes is listed on both of them, and one click takes it off both
    def send(path, body):
        request = urllib.request.Request(address + "api/" + path, data=json.dumps(body).encode(), method="PUT",
                                         headers={"X-Sunting-Token": token, "Content-Type": "application/json"})
        return urllib.request.urlopen(request, timeout=20).status

    board = api("project/" + project_id)
    cuts = board["edl"]["beats"]
    kept = json.loads(json.dumps(board["edl"]))
    was = (board.get("changes") or {}).get("fixes")
    talk = lambda cut: cut["type"] == "talk" and cut["enabled"]
    bare = lambda cut: talk(cut) and not cut.get("cutaways")
    half = lambda cut, edge: next((shot for shot in cut.get("cutaways") or [] if shot.get("edge") == edge), None)
    last = len(cuts) - 1
    # The first cut may have laid shots over its joins already, and which ones differs from one computer to the next.
    # Two takes with nothing over them get a shot of the test's own; failing that one such take; failing that the
    # check uses a join the first cut covered itself.
    pair = next((i for i in range(last) if bare(cuts[i]) and bare(cuts[i + 1])), None)
    single = next((i for i in range(last + 1) if bare(cuts[i])), None)
    made = next((i for i in range(last) if talk(cuts[i]) and talk(cuts[i + 1]) and half(cuts[i], "end") and half(cuts[i + 1], "start")
                 and half(cuts[i], "end")["clip"] == half(cuts[i + 1], "start")["clip"]), None)
    at, joined, ours = (pair, True, True) if pair is not None else (single, False, True) if single is not None else (made, True, False)
    if at is None:
        note("a shot over a take is listed on the board and can be taken off", False, "this edit has no talk cut to try it on")
    else:
        takes = (at, at + 1) if joined else (at,)
        if ours:
            shot = next(clip for clip in board["clips"] if clip["kind"] != "talk")
            cuts[at]["cutaways"] = [{"clip": shot["id"], "in": 0.2, "out": 0.8, "at": 0.0, "edge": "end"}]
            if joined:
                cuts[at + 1]["cutaways"] = [{"clip": shot["id"], "in": 0.8, "out": 1.4, "at": 0.0, "edge": "start"}]
            send(f"project/{project_id}/edl", {"edl": board["edl"]})
            page.reload()
            page.wait_for_selector("article.beat", timeout=60000)
        else:
            shot = next(clip for clip in board["clips"] if clip["id"] == half(cuts[at], "end")["clip"])
        where = f"over the join with cut {at + 2}" if joined else "over the end"
        chip = page.locator("article.beat").nth(at).locator(".over", has_text=where)
        found = chip.count()
        listed = chip.inner_text() if found == 1 else f"{found} listed"
        other = page.locator("article.beat").nth(at + 1).locator(".over", has_text=f"over the join with cut {at + 1}").count() if joined else 0
        counted = page.locator("#fixes b").inner_text()
        if found == 1:
            chip.scroll_into_view_if_needed()
            page.screenshot(path=str(out / "flow-3b-over.png"))
            chip.locator("button").click()
            page.wait_for_timeout(1500)
        after = api("project/" + project_id)
        left = [half(after["edl"]["beats"][i], edge) for i, edge in zip(takes, ("end", "start"))]
        fixed = (after.get("changes") or {}).get("fixes")
        chips = page.locator("article.beat .over").count()
        uncovered = lambda view: (view.get("changes") or {}).get("uncovered", 0)
        if ours:  # the test's own shot is a change until it is taken off
            right = counted == str(was + len(takes)) and fixed == was
        else:  # a shot of the first cut is a change once it is taken off; then it is put back, for the preview below
            send(f"project/{project_id}/edl", {"edl": kept})
            page.reload()
            page.wait_for_selector("article.beat", timeout=60000)
            back = (api("project/" + project_id).get("changes") or {}).get("fixes")
            right = counted == str(was) and uncovered(after) == uncovered(board) + len(takes) and back == was
        note("a shot over a take is listed on the board and can be taken off",
             shot["name"] in listed and where in listed and other == (1 if joined else 0) and not any(left)
             and chips == sum(len(cut.get("cutaways") or []) for cut in after["edl"]["beats"])
             and right,
             f"{'a shot of the test' if ours else 'a shot the first cut laid there'}: {listed!r}; changes {was} -> {counted} -> {fixed}; left over the takes: {left}")

    # 6. render a preview from the board
    began = time.time()
    page.locator("aside.side button.primary").first.click()
    until("() => [...document.querySelectorAll('video')].some((v) => v.src.includes('/renders/'))", timeout=300)
    renders = api("project/" + project_id)["renders"]
    note("preview renders from the board", len(renders) == 1, f"{renders[-1]['seconds']} s video in {time.time() - began:.0f} s")
    page.wait_for_timeout(1500)
    ready = page.evaluate("() => [...document.querySelectorAll('video')].find((v) => v.src.includes('/renders/')).readyState")
    note("the browser can play the render", ready >= 1, f"readyState {ready}")
    page.screenshot(path=str(out / "flow-4-rendered.png"))

    # 6b. review on the phone: make the file, bring notes back, undo them
    page.locator("#phone-make").click()
    until("() => Boolean(document.getElementById('phone-link'))", timeout=120)
    link = page.evaluate("document.getElementById('phone-link').href")
    review = json.loads(urllib.request.urlopen(link, timeout=20).read())
    note("the phone review file has a picture for every shot", review["kind"] == "review" and all(b["thumb"] for b in review["beats"] if b["type"] != "card"), f"{len(review['beats'])} cuts")
    if os.environ.get("SUNTING_SAMPLE_OUT"):
        # the sample on the phone page starts with no marks on it
        clean = json.loads(json.dumps(review))
        for row in clean["beats"]:
            row.update(enabled=True, status="", note="")
            if row.get("has_title"):
                row["title"] = "One day, start to finish"
        Path(os.environ["SUNTING_SAMPLE_OUT"]).write_text(json.dumps(clean, ensure_ascii=False), encoding="utf-8", newline="\n")
    rows = [{"id": b["id"], "enabled": b["enabled"], "status": b["status"], "note": b["note"]} for b in review["beats"]]
    rows[-1].update(status="flag", note="from the phone")
    notes_file = Path(tempfile.mkdtemp(prefix="sunting-flow-")) / "notes.json"
    notes_file.write_text(json.dumps({"sunting": 1, "kind": "notes", "project": project_id, "beats": rows, "order": [b["id"] for b in review["beats"]]}), encoding="utf-8")
    page.set_input_files("#phone-notes", str(notes_file))
    until("() => (document.querySelector('.toast') || {textContent: ''}).textContent.includes('Phone notes applied')", timeout=30)
    noted = api("project/" + project_id)["edl"]["beats"][-1]
    note("notes from the phone land on the board", noted["status"] == "flag" and noted["note"] == "from the phone", page.locator(".toast").inner_text())
    page.locator("#undo").click()
    page.wait_for_timeout(1300)
    note("one Undo takes the phone notes off again", api("project/" + project_id)["edl"]["beats"][-1]["status"] != "flag")
    shutil.rmtree(notes_file.parent, ignore_errors=True)

    # 7. export page
    page.get_by_text("Next: Export").click()
    page.wait_for_selector("text=Title engine")
    engines = page.locator("main").inner_text()
    note("export lists the three title engines", all(name in engines for name in ("Built-in", "Remotion", "HyperFrames")))
    said = page.locator("#first-cut").inner_text() if page.locator("#first-cut").count() else ""
    final = api("project/" + project_id).get("changes") or {}
    listed = page.locator("ul.renders").inner_text()
    note("the export page says how far the edit is from the first cut, and so does the render",
         bool(final) and said == final.get("line", "") + "." and f"{renders[-1].get('fixes')} change" in listed, f"{said} / {listed[:90]!r}")
    page.screenshot(path=str(out / "flow-5-export.png"))

    # 8. phone width
    page.set_viewport_size({"width": 390, "height": 844})
    for step in ("Review Board", "Style Lab", "Export"):
        page.locator("header button, nav button").filter(has_text=step).first.click()
        page.wait_for_timeout(700)
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        note(f"no sideways scroll at 390 px on {step}", overflow <= 0, f"{overflow} px")
        page.screenshot(path=str(out / f"flow-phone-{step.split()[0].lower()}.png"))

    # 9. a first question that gets an error (seen while ffmpeg was being written) is asked again
    refused = []

    def refuse_twice(route):
        if len(refused) < 2:
            refused.append(route.request.url)
            route.fulfill(status=400, content_type="application/json", body=json.dumps({"error": "ffmpeg cannot be started yet"}))
        else:
            route.continue_()

    second = browser.new_page(viewport={"width": 1440, "height": 900})
    second.route("**/api/state", refuse_twice)
    second.goto(address, timeout=15000)
    try:
        second.wait_for_selector("text=New project", timeout=20000)
        drawn = True
    except Exception:
        drawn = False
    note("a first question that gets an error is asked again, and the start page is drawn",
         drawn and len(refused) == 2, f"{len(refused)} refused; the page says {second.locator('#app').inner_text()[:60]!r}")
    second.close()
    browser.close()

real = [p for p in problems if "/media/" not in p]
note("no console errors or failed requests", not real, "; ".join(real[:4]))
failed = [name for name, ok, _ in notes if not ok]
print(f"RESULT {len(notes) - len(failed)}/{len(notes)} passed; project {project_id}")
sys.exit(1 if failed else 0)
