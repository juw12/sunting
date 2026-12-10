// Sunting: the page. No build step, no framework: small DOM helpers and one state object.
"use strict";

const token = document.querySelector('meta[name="sunting-token"]').content;
const root = document.getElementById("app");
const STEPS = [["footage", "Footage"], ["style", "Style Lab"], ["template", "Template"], ["board", "Review Board"], ["export", "Export"]];
const GRADE = [
  ["exposure", "Exposure", -1, 1, 0.05], ["contrast", "Contrast", 0.7, 1.4, 0.01], ["saturation", "Colour", 0, 1.6, 0.01],
  ["warmth", "Warmth", -1, 1, 0.05], ["split", "Warm skin, cool shadows", 0, 1, 0.05], ["fade", "Lifted blacks", 0, 0.15, 0.005],
  ["rolloff", "Soft highlights", 0, 0.15, 0.005], ["grain", "Grain", 0, 1, 0.02], ["vignette", "Vignette", 0, 1, 0.05],
  ["sharpen", "Sharpen", 0, 1, 0.05],
];
const PACE = [
  ["montage", "Fast shots (s)", 0.3, 2, 0.1], ["broll", "Normal shots (s)", 0.8, 5, 0.1], ["talk_max", "Longest talking take (s)", 3, 20, 0.5],
  ["talk_ratio", "Share of talking", 0, 1, 0.05], ["cutaway_every", "Cut away after (s)", 2, 10, 0.5],
];
const SOUND = [["music_db", "Music level (dB)", -30, -6, 1], ["nat_db", "Camera sound under b-roll (dB)", -40, 0, 1]];
// how a title comes on and how a caption reads (style.py: TITLE_DESIGNS, CAPTION_DESIGNS)
const TITLE_DESIGNS = [["rise", "Rise: words come up over a line"], ["block", "Plate: dark words on a plate of the accent colour"], ["type", "Typed: letter by letter with a cursor"]];
const CAPTION_DESIGNS = [["pop", "the whole phrase"], ["word", "the word being said, in the accent colour"]];
const inkOn = (hex) => { const n = parseInt(String(hex).slice(1), 16); return 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) > 140 ? "#111111" : "#FFFFFF"; };
const FONTS = ["Bahnschrift", "Segoe UI", "Arial", "Georgia", "Impact", "Consolas", "Helvetica Neue"];

const S = {
  boot: null, project: null, step: "footage", look: null, lookDirty: false, frameClip: null, job: null, toast: "",
  news: false, pick: null, engine: "builtin", mode: "preview", form: { name: "", footage: "", whisper: "base" }, params: {}, learn: { source: "", name: "" },
  stills: { before: "", after: "" }, saveTimer: 0, stillTimer: 0, toastTimer: 0, playing: null,
  undo: [], redo: [], lastBeats: null, match: null, phone: null, scrub: { look: false, sound: true }, cards: null,
};

// ---------- helpers
function h(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "style") node.style.cssText = value;
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return node;
}
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const media = (kind, file) => `/media/${S.project.id}/${kind}/${encodeURIComponent(file)}?k=${token}`;
const clock = (seconds) => `${Math.floor(seconds / 60)}:${(seconds % 60).toFixed(1).padStart(4, "0")}`;
const beatLength = (beat) => (beat.type === "card" ? beat.dur : beat.out - beat.in);
const clipOf = (id) => S.project.clips.find((clip) => clip.id === id);
const copy = (value) => JSON.parse(JSON.stringify(value));

async function api(path, body, method) {
  const response = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: { "X-Sunting-Token": token, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.headers.get("Content-Type").startsWith("image/")) return response.blob();
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

function say(message) {
  S.toast = message;
  clearTimeout(S.toastTimer);
  S.toastTimer = setTimeout(() => { S.toast = ""; drawChrome(); }, 6000);
  drawChrome();
}
const guard = (work) => async (...args) => {
  try { await work(...args); } catch (error) { S.job = null; say(error.message); draw(); }
};

async function track(job) {
  S.job = job;
  drawChrome();
  while (job.status === "running") {
    await sleep(700);
    job = await api("job/" + job.id);
    S.job = job;
    drawChrome();
  }
  S.job = null;
  drawChrome();
  if (job.status === "failed") throw new Error(job.error || "that did not work");
  return job.result;
}

async function refresh() { S.boot = await api("state"); }
async function openProject(id, step) {
  S.project = await api("project/" + id);
  S.undo = [];
  S.redo = [];
  S.phone = null;
  S.match = null;
  S.lastBeats = null;
  S.params = Object.assign({}, S.project.params);
  S.frameClip = (S.project.clips.find((clip) => clip.kind !== "talk" && !clip.weak) || S.project.clips[0] || {}).id || null;
  pickLook(S.project.style || "founder-pov");
  S.step = step || (S.project.edl ? "board" : "footage");
  location.hash = id;
  draw();
  if (S.project.job) guard(async () => { await track(S.project.job); await openProject(id, S.step); })();
}
function pickLook(id) {
  const found = S.boot.styles.find((style) => style.id === id) || S.boot.styles[0];
  S.look = copy(found);
  S.lookDirty = false;
}

// ---------- drawing
function draw() {
  const keep = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.key : null;
  const scroll = window.scrollY;
  const views = { footage: viewFootage, style: viewStyle, template: viewTemplate, board: viewBoard, export: viewExport };
  const view = S.project ? views[S.step]() : viewStart();
  root.replaceChildren(topBar(), h("main", {}, view), h("div", { id: "chrome" }));
  drawChrome();
  window.scrollTo(0, scroll);
  if (keep) {
    const again = root.querySelector(`[data-key="${keep}"]`);
    if (again) again.focus();
  }
  if (S.project && S.step === "style") loadStills();
  watchPictures();
}

function drawChrome() {
  const holder = document.getElementById("chrome");
  if (!holder) return;
  const parts = [];
  if (S.job) {
    parts.push(h("div", { class: "job", role: "status" },
      h("div", { class: "row" }, h("strong", {}, S.job.message || "working"), h("span", { class: "mono muted" }, Math.round(S.job.progress * 100) + "%")),
      h("div", { class: "bar" }, h("i", { style: `width:${Math.round(S.job.progress * 100)}%` }))));
  }
  if (S.toast) parts.push(h("div", { class: "toast", role: "alert" }, S.toast));
  if (S.news) parts.push(newsDialog());
  holder.replaceChildren(...parts);
}

function topBar() {
  const can = (step) => {
    if (!S.project || !S.project.clips.length) return step === "footage";
    return step === "board" || step === "export" ? Boolean(S.project.edl) : true;
  };
  return h("header", { class: "top" },
    h("button", { class: "brand", title: "All projects", onclick: guard(goHome) }, h("img", { src: "/logo.svg", alt: "" }), "Sunting"),
    S.project ? h("nav", { class: "steps", "aria-label": "Steps" }, STEPS.map(([id, label], index) =>
      h("button", { class: S.step === id ? "here" : "", disabled: !can(id), onclick: guard(() => go(id)) },
        h("span", { class: "n" }, index + 1), label))) : h("div", { class: "steps" }),
    h("div", { class: "right" },
      S.project ? h("span", { class: "muted", title: S.project.footage }, S.project.name) : null,
      h("button", { class: "ghost small", onclick: () => { S.news = true; drawChrome(); } }, "What's new · v" + S.boot.version)));
}

async function goHome() {
  await leaveStyle();
  S.project = null;
  location.hash = "";
  await refresh();
  draw();
}
async function go(step) {
  await leaveStyle();
  S.step = step;
  draw();
}

function newsDialog() {
  const close = () => { S.news = false; drawChrome(); };
  return h("div", { class: "veil", onclick: (event) => { if (event.target.classList.contains("veil")) close(); } },
    h("div", { class: "dialog", role: "dialog", "aria-label": "Version history" },
      h("div", { class: "row" }, h("h2", { class: "grow" }, "Version history"), h("button", { class: "small", onclick: close }, "Close")),
      S.boot.changelog.map((entry) => h("section", {},
        h("h3", {}, `v${entry.version} · ${entry.title}`), h("p", { class: "mono muted" }, entry.date),
        h("ul", {}, entry.items.map((item) => h("li", {}, item)))))));
}

// ---------- start
// What the start page says while ffmpeg is not there. The app window fetches it by itself, so it never asks
// anyone to type a command; the page in a browser has a terminal next to it and does.
function toolsNote(doctor) {
  if (doctor.settling) return S.toolsSilent ? "ffmpeg is here but does not start. Close Sunting and start it again." : "Checking ffmpeg. The buttons switch on when it answers.";
  if (doctor.ffmpeg && doctor.titles === false) return "This ffmpeg cannot draw titles (no libass). On a Mac: brew install ffmpeg-full, then start Sunting again.";
  if (doctor.fetch === "fetching") return "Getting ffmpeg (about 100 MB, once). The buttons switch on when it is here.";
  if (doctor.fetch === "failed") return `ffmpeg is missing and could not be fetched: ${String(doctor.fetch_note).replace(/\.$/, "")}. Then start Sunting again.`;
  return "ffmpeg is missing. Close this, run: python -m sunting doctor --fix";
}
// A new ffmpeg may not answer the first time it is asked (seen twice on a first start: the fetch had ended, the
// page asked once, was told "not ready" and stayed there with its buttons off). So after the fetch the page
// goes on asking while ffmpeg is there and has not answered, for a minute at most, then says so.
async function followTools() {
  let silent = 0;
  while (S.boot.doctor.fetch === "fetching" || (S.boot.doctor.settling && !S.toolsSilent)) {
    await sleep(2000);
    const now = (await api("state")).doctor;
    if (now.fetch === "fetching") continue;
    silent = now.settling ? silent + 1 : 0;
    S.toolsSilent = silent >= 30;
    const before = toolsNote(S.boot.doctor) + S.boot.doctor.ready;
    S.boot.doctor = now;
    if (!S.project && before !== toolsNote(now) + now.ready) draw();
  }
}

function viewStart() {
  const doctor = S.boot.doctor;
  const start = guard(async () => {
    if (!S.form.footage.trim()) throw new Error("Choose the folder with your clips first.");
    const made = await api("project", { name: S.form.name, footage: S.form.footage, whisper: S.form.whisper });
    await track(made.job);
    await refresh();
    await openProject(made.project, "footage");
  });
  const sample = guard(async () => {
    const result = await track(await api("sample", {}));
    await refresh();
    await openProject(result.project, "footage");
  });
  const browse = guard(async () => {
    const picked = await api("pick/folder", {});
    if (picked.path) { S.form.footage = picked.path; draw(); }
  });
  // A camera card that is in the computer is offered by name: an a6400 keeps its video in PRIVATE\M4ROOT\CLIP,
  // not in the DCIM folder a person looks in first (that one holds the photos).
  const lookForCards = async (asked) => {
    let cards = [];
    try { cards = (await api("cards")).cards || []; } catch (error) { cards = []; }
    const changed = JSON.stringify(cards) !== JSON.stringify(S.cards || []);
    S.cards = cards;
    if (asked && !cards.length) say("No camera card found. A Sony a6400 keeps its video in PRIVATE\\M4ROOT\\CLIP on the card. Choose the folder by hand if yours is elsewhere.");
    if (!S.project && changed) draw();
  };
  if (S.cards === null) { S.cards = []; lookForCards(false); }
  const cardRows = S.cards.slice(0, 3).map((card) => h("div", { class: "row card-found" },
    h("span", { class: "grow" }, h("b", {}, "Camera card found: "), h("span", { class: "mono" }, card.path),
      h("span", { class: "muted" }, ` · ${card.clips} ${card.clips === 1 ? "clip" : "clips"}, newest ${card.newest}`)),
    h("button", { class: "small", disabled: S.form.footage === card.path, onclick: () => { S.form.footage = card.path; draw(); } },
      S.form.footage === card.path ? "Chosen" : "Use it")));
  return h("div", {},
    h("section", { class: "hero" },
      h("div", {},
        h("h1", {}, "Hand over the day's clips. Get a cut back."),
        h("p", { class: "lead" }, "Sunting watches every clip, keeps the sharp shots and the last take of each line, and builds the edit in your style. You approve it cut by cut before anything is rendered."),
        h("ol", {}, [["Footage", "the folder from your camera card or your iPhone"], ["Style Lab", "pick a look or tune your own"], ["Template", "the shape of the video"],
          ["Review Board", "every cut, with the reason"], ["Export", "preview, then full quality"]].map(([name, text], index) =>
          h("li", {}, h("span", { class: "n" }, "0" + (index + 1)), h("b", {}, name), " — " + text)))),
      h("div", { class: "panel stack" },
        h("h2", {}, "New project"),
        doctor.ready ? null : h("p", { class: "warn", id: "tools-note" }, toolsNote(doctor)),
        doctor.whisper ? null : h("p", { class: "warn" }, "Whisper is not installed, so speech will not be captioned. pip install faster-whisper"),
        h("label", { class: "field" }, h("span", {}, "Folder with your clips"),
          h("div", { class: "row" },
            h("input", { class: "grow", type: "text", "data-key": "footage", value: S.form.footage, placeholder: "F:\\PRIVATE\\M4ROOT\\CLIP", oninput: (e) => { S.form.footage = e.target.value; } }),
            h("button", { onclick: browse }, "Choose…"))),
        cardRows.length ? h("div", { class: "stack", id: "cards" }, cardRows)
          : h("button", { class: "ghost small", id: "find-card", onclick: () => lookForCards(true) }, "Look for a camera card"),
        h("label", { class: "field" }, h("span", {}, "Project name (optional)"),
          h("input", { type: "text", "data-key": "name", value: S.form.name, placeholder: "Day 12", oninput: (e) => { S.form.name = e.target.value; } })),
        doctor.whisper ? h("label", { class: "field" }, h("span", {}, "Listening to speech"),
          listenSelect(S.form.whisper, (value) => { S.form.whisper = value; })) : null,
        h("div", { class: "row" },
          h("button", { class: "primary", disabled: Boolean(S.job) || !doctor.ready, onclick: start }, "Read my footage"),
          h("button", { class: "ghost", disabled: Boolean(S.job) || !doctor.ready, onclick: sample }, "Try with sample clips")))),
    S.boot.projects.length ? h("section", { class: "projects" },
      h("h2", {}, "Your projects"),
      h("ul", {}, S.boot.projects.map((project) => h("li", {},
        h("div", {}, h("strong", {}, project.name), h("div", { class: "mono muted" }, `${project.clips} clips · ${project.updated.replace("T", " ")}`)),
        h("div", { class: "row" },
          h("button", { class: "small", onclick: guard(() => openProject(project.id)) }, "Open"),
          h("button", { class: "small ghost", onclick: guard(async () => {
            if (!confirm(`Delete the project "${project.name}"? Your camera files are not touched.`)) return;
            await api(`project/${project.id}/delete`, {});
            await refresh();
            draw();
          }) }, "Delete")))))) : null);
}

// ---------- footage
const LISTEN = [["base", "quick"], ["small", "careful, slower"], ["medium", "most careful, slowest"], ["tiny", "rough, fastest"], ["off", "off, no captions"]];
function listenSelect(current, pick, disabled) {
  return h("select", { "data-key": "whisper", disabled: Boolean(disabled), onchange: (e) => pick(e.target.value) },
    LISTEN.map(([value, label]) => h("option", { value, selected: value === current }, label)));
}

function viewFootage() {
  const project = S.project;
  const talk = project.clips.filter((clip) => clip.kind === "talk").length;
  const weak = project.clips.filter((clip) => clip.weak).length;
  const total = project.clips.reduce((sum, clip) => sum + clip.duration, 0);
  const cameras = [...new Set(project.clips.map((clip) => clip.camera).filter(Boolean))].join(", ");
  const COLOURS = [["rec709", "Rec.709 (normal)"], ["hlg", "HDR (HLG)"], ["applelog", "Apple Log"], ["slog2", "S-Log2"], ["slog3", "S-Log3"]];
  const recolour = (clip) => guard(async (event) => {
    S.project = await api(`project/${project.id}/transform`, { clip: clip.id, transform: event.target.value });
    say(`${clip.name} is now read as ${event.target.selectedOptions[0].textContent}. Render again to see it.`);
    draw();
  });
  const profiles = [...new Set(project.clips.map((clip) => clip.transform))].join(", ");
  const rescan = guard(async (whisper) => {
    await track(await api(`project/${project.id}/rescan`, typeof whisper === "string" ? { whisper } : {}));
    await openProject(project.id, "footage");
  });
  return h("div", {},
    h("div", { class: "head" },
      h("div", {}, h("h2", {}, `${project.clips.length} clips, ${clock(total)} of footage`),
        h("p", { class: "muted" }, `${talk} with speech · ${project.clips.length - talk} b-roll · ${weak} left out as soft or dark` +
          (cameras ? ` · ${cameras}` : "") + ` · colour: ${profiles}`)),
      h("div", { class: "row" },
        S.boot.doctor.whisper ? h("label", { class: "listen" }, "Speech ",
          listenSelect(project.whisper, (value) => {
            if (value !== project.whisper && confirm("Listen to every clip again with this setting? Captions and spoken lines are replaced.")) rescan(value);
            else draw();
          }, Boolean(S.job))) : null,
        h("button", { class: "ghost", disabled: Boolean(S.job), onclick: rescan }, "Read the folder again"),
        h("button", { class: "primary", onclick: guard(() => go("style")) }, "Next: Style Lab"))),
    h("div", { class: "clips" }, project.clips.map((clip) => h("article", { class: "clip" + (clip.weak ? " weak" : "") },
      h("img", { class: clip.portrait ? "tall" : "", src: media("thumbs", clip.id + ".jpg") + "&c=" + clip.transform, alt: "", loading: "lazy" }),
      h("div", { class: "body" },
        h("div", { class: "row" }, h("strong", { class: "grow" }, clip.name), h("span", { class: "mono muted" }, clip.duration.toFixed(1) + " s")),
        h("div", { class: "row" },
          h("span", { class: "tag" + (clip.kind === "talk" ? " hot" : "") }, clip.kind === "talk" ? "speech" : "b-roll"),
          clip.weak ? h("span", { class: "tag" }, "left out") : null,
          clip.hdr ? h("span", { class: "tag", title: "HDR, toned down to normal video" }, "HDR") : null,
          clip.portrait ? h("span", { class: "tag", title: "Shot upright" }, "portrait") : null,
          h("span", { class: "mono muted" }, "picture " + clip.score)),
        h("div", { class: "bar", title: "Picture score" }, h("i", { style: `width:${clip.score}%` })),
        h("label", { class: "row colour" }, h("span", { class: "mono muted" }, "shot in"),
          h("select", { "data-clip": clip.id, "aria-label": `Colour ${clip.name} was shot in`, disabled: Boolean(S.job), onchange: recolour(clip) },
            COLOURS.map(([id, name]) => h("option", { value: id, selected: clip.transform === id }, name)))),
        clip.text ? h("p", { class: "said" }, "“" + clip.text + "”") : null)))));
}

// ---------- style lab
async function leaveStyle() {
  if (!S.project || S.step !== "style") return;
  if (S.lookDirty) await saveLook();
  if (S.project.edl && S.look.id !== S.project.style) {
    S.project = await api(`project/${S.project.id}/edl`, { edl: S.project.edl, style: S.look.id }, "PUT");
    say("Look changed. Render again to see it; press Rebuild on the board if you changed the pace.");
  }
}
async function saveLook() {
  const mine = copy(S.look);
  if (mine.preset) {
    const preset = S.boot.styles.find((style) => style.id === mine.id);
    if (!mine.name.trim() || (preset && preset.name === mine.name.trim())) mine.name = "My " + (preset ? preset.name : "style");
    mine.id = "";
  }
  const saved = await api("style", { style: mine });
  await refresh();
  pickLook(saved.id);
  say(`Saved as “${saved.name}”.`);
}
function touchLook() {
  S.lookDirty = true;
  clearTimeout(S.stillTimer);
  S.stillTimer = setTimeout(loadStills, 220);
  const button = document.getElementById("save-look");
  if (button) button.disabled = false;
}
async function loadStills(force) {
  if (!S.project || !S.frameClip) return;
  const clip = clipOf(S.frameClip);
  const ask = (graded) => api("still", { project: S.project.id, clip: clip.id, at: clip.duration / 2, style: S.look, graded });
  try {
    const key = clip.id;
    if (S.stills.key !== key || force) {
      S.stills.key = key;
      S.stills.before = URL.createObjectURL(await ask(false));
    }
    S.stills.after = URL.createObjectURL(await ask(true));
    const before = document.getElementById("still-before");
    const after = document.getElementById("still-after");
    if (before) before.src = S.stills.before;
    if (after) after.src = S.stills.after;
  } catch (error) { say(error.message); }
}
function slider(group, [key, label, min, max, step]) {
  const value = S.look[group][key];
  const out = h("output", {}, Number(value).toFixed(step < 0.01 ? 3 : 2));
  return h("label", { class: "slider" }, h("span", {}, label), out,
    h("input", { type: "range", min, max, step, value, "data-key": `${group}.${key}`, oninput: (event) => {
      S.look[group][key] = Number(event.target.value);
      out.textContent = Number(event.target.value).toFixed(step < 0.01 ? 3 : 2);
      touchLook();
    } }));
}
function check(group, key, label) {
  return h("label", {}, h("input", { type: "checkbox", checked: Boolean(S.look[group][key]), "data-key": `${group}.${key}`,
    onchange: (event) => { S.look[group][key] = event.target.checked; touchLook(); } }), label);
}
function viewStyle() {
  const look = S.look;
  const learn = guard(async () => {
    if (!S.learn.source.trim()) throw new Error("Paste a video link or choose a file first.");
    const made = await track(await api("learn", S.learn));
    await refresh();
    pickLook(made.id);
    S.learn = { source: "", name: "" };
    let matched = "";
    try {
      // close the loop straight away: grade your frames, measure them, correct towards the reference
      const tuned = await track(await api("tune", { project: S.project.id, style: made.id }));
      await refresh();
      pickLook(tuned.id);
      matched = ` Matched on your footage: ${tuned.match.score}/100 (was ${tuned.match.before}).`;
    } catch (error) {
      matched = " Could not match it on your footage yet; use “Match my footage” below.";
    }
    S.match = null;
    say(`Learned “${made.name}”: ${made.pace.broll.toFixed(1)} s shots.${matched}`);
    draw();
  });
  const remove = guard(async () => {
    if (!confirm(`Delete your style "${look.name}"?`)) return;
    await api(`style/${look.id}/delete`, {});
    await refresh();
    pickLook("founder-pov");
    draw();
  });
  return h("div", {},
    h("div", { class: "head" },
      h("div", {}, h("h2", {}, "Style Lab"), h("p", { class: "muted" }, "Pick a look, then tune it on a frame of your own footage. What you see here is the grade the render uses.")),
      h("button", { class: "primary", onclick: guard(() => go("template")) }, "Next: Template")),
    h("div", { class: "split" },
      h("div", { class: "stack" },
        h("div", { class: "styles" }, S.boot.styles.map((style) => h("button", { class: style.id === look.id ? "on" : "", onclick: guard(async () => {
          if (S.lookDirty) await saveLook();
          pickLook(style.id);
          draw();
        }) }, h("strong", {}, style.name), h("small", {}, style.preset ? "built in" : "yours")))),
        h("p", { class: "muted" }, look.note),
        h("div", { class: "compare" },
          h("figure", {}, h("img", { id: "still-before", alt: "Frame as shot", src: S.stills.before || null }), h("figcaption", {}, h("span", { class: "tag" }, "as shot"))),
          h("figure", {}, h("img", { id: "still-after", alt: "Frame with this style", src: S.stills.after || null }), h("figcaption", {}, h("span", { class: "tag hot" }, look.name)))),
        h("div", { class: "strip", "aria-label": "Frame to judge on" }, S.project.clips.map((clip) => h("button", { class: clip.id === S.frameClip ? "on" : "",
          title: clip.name, onclick: () => { S.frameClip = clip.id; draw(); } }, h("img", { src: media("thumbs", clip.id + ".jpg"), alt: clip.name })))),
        h("div", { class: "panel stack" },
          h("h3", {}, "Learn a style from a video"),
          h("p", { class: "muted" }, "Paste a link (YouTube and most sites) or choose a file. Sunting measures how fast it cuts and how it is graded, saves that as a new style, then matches it on your own footage. The video is deleted; the numbers and three small frames are kept."),
          h("div", { class: "row" },
            h("input", { class: "grow", type: "text", "data-key": "learn.source", placeholder: "https://… or a file", value: S.learn.source, oninput: (e) => { S.learn.source = e.target.value; } }),
            h("button", { onclick: guard(async () => { const picked = await api("pick/file", {}); if (picked.path) { S.learn.source = picked.path; draw(); } }) }, "Choose file…")),
          h("div", { class: "row" },
            h("input", { class: "grow", type: "text", "data-key": "learn.name", placeholder: "Name for the new style", value: S.learn.name, oninput: (e) => { S.learn.name = e.target.value; } }),
            h("button", { disabled: Boolean(S.job), onclick: learn }, "Measure and save"))),
        matchPanel(look)),
      h("div", { class: "panel stack" },
        h("div", { class: "row" },
          h("label", { class: "field grow" }, h("span", {}, "Style name"),
            h("input", { type: "text", "data-key": "look.name", value: look.name, oninput: (e) => { S.look.name = e.target.value; touchLook(); } })),
          h("button", { id: "save-look", disabled: !S.lookDirty, onclick: guard(async () => { await saveLook(); draw(); }) }, look.preset ? "Save as mine" : "Save"),
          look.preset ? null : h("button", { class: "ghost", onclick: remove }, "Delete")),
        h("fieldset", {}, h("legend", {}, "Colour"), h("div", { class: "sliders" }, GRADE.map((spec) => slider("grade", spec))),
          h("div", { class: "checks", style: "margin-top:12px" }, check("grade", "mono", "Black and white"),
            h("label", {}, "Cinema bars ", h("select", { style: "width:auto", "data-key": "frame.letterbox", onchange: (e) => { S.look.frame.letterbox = Number(e.target.value); touchLook(); } },
              [[0, "off"], [2, "2.00:1"], [2.35, "2.35:1"]].map(([value, label]) => h("option", { value, selected: Number(look.frame.letterbox) === value }, label)))))),
        h("fieldset", {}, h("legend", {}, "Pace"), h("div", { class: "sliders" }, PACE.map((spec) => slider("pace", spec)))),
        h("fieldset", {}, h("legend", {}, "Text"),
          h("div", { class: "sliders" },
            h("label", { class: "field" }, h("span", {}, "Font"), h("select", { "data-key": "text.font", onchange: (e) => { S.look.text.font = e.target.value; touchLook(); } },
              [...new Set([look.text.font, ...FONTS])].map((font) => h("option", { value: font, selected: font === look.text.font }, font)))),
            h("label", { class: "field" }, h("span", {}, "Accent colour"), h("input", { type: "color", value: look.text.accent, "data-key": "text.accent", style: "width:100%;height:38px;padding:2px;background:none;border:1px solid var(--line)",
              oninput: (e) => { S.look.text.accent = e.target.value.toUpperCase(); touchLook(); } })),
            slider("text", ["title_size", "Title size", 0.6, 1.6, 0.05]), slider("text", ["caption_words", "Words per caption", 1, 8, 1]),
            h("label", { class: "field" }, h("span", {}, "Title design"), h("select", { "data-key": "text.title_design", onchange: (e) => { S.look.text.title_design = e.target.value; touchLook(); draw(); } },
              TITLE_DESIGNS.map(([value, label]) => h("option", { value, selected: (look.text.title_design || "rise") === value }, label)))),
            h("label", { class: "field" }, h("span", {}, "Captions show"), h("select", { "data-key": "text.caption_design", onchange: (e) => { S.look.text.caption_design = e.target.value; touchLook(); draw(); } },
              CAPTION_DESIGNS.map(([value, label]) => h("option", { value, selected: (look.text.caption_design || "pop") === value }, label))))),
          h("div", { class: `title-demo ${look.text.title_design || "rise"}`, id: "title-demo",
            style: `--demo-accent:${look.text.accent};--demo-ink:${inkOn(look.text.accent)};font-family:${look.text.font}, sans-serif`,
            title: "A sketch of how the title comes on. Remotion and HyperFrames draw it with the rolling day number; the built-in engine draws a plainer version." },
            h("span", { class: "demo-line" }, h("span", { class: "demo-word" }, look.text.caps ? "DAY 12" : "Day 12")),
            h("span", { class: "demo-sub" }, look.text.caps ? "9 DEC" : "9 Dec")),
          h("div", { class: "checks", style: "margin-top:12px" }, check("text", "caps", "ALL CAPS"), check("text", "captions", "Captions on speech"))),
        h("fieldset", {}, h("legend", {}, "Sound"), h("div", { class: "sliders" }, SOUND.map((spec) => slider("audio", spec))),
          h("div", { class: "checks", style: "margin-top:12px" }, check("audio", "tick", "Tick sound when a title lands"))))));
}

// ---------- template
function viewTemplate() {
  const chosen = S.boot.templates.find((template) => template.id === (S.params._template || S.project.template)) || S.boot.templates[0];
  const value = (key, fallback) => (S.params[key] !== undefined && S.params[key] !== "" ? S.params[key] : fallback);
  const set = (key) => (event) => { S.params[key] = event.target.value; };
  const build = guard(async () => {
    await leaveStyle();
    if (S.project.edl && !confirm("Build a new edit? The changes you made on the Review Board will be replaced.")) return;
    const params = {};
    for (const field of chosen.fields) params[field.key] = value(field.key, field.value);
    for (const key of ["target", "aspect", "music"]) if (S.params[key] && S.params[key] !== "0") params[key] = S.params[key];
    S.project = await api(`project/${S.project.id}/plan`, { style: S.look.id, template: chosen.id, params });
    S.undo = [];
    S.redo = [];
    S.lastBeats = null;
    S.step = "board";
    draw();
    const summary = S.project.summary;
    if (summary.seconds < S.project.edl.target * 0.8) say(`Only ${summary.seconds} s of good material for a ${S.project.edl.target} s video. Add clips or shorten it.`);
  });
  return h("div", {},
    h("div", { class: "head" },
      h("div", {}, h("h2", {}, "Template"), h("p", { class: "muted" }, "The shape of the video. The style decides how it looks and how fast it cuts.")),
      h("button", { class: "primary", disabled: Boolean(S.job), onclick: build }, "Build the edit")),
    h("div", { class: "templates" }, S.boot.templates.map((template) => h("button", { class: "template" + (template.id === chosen.id ? " on" : ""),
      onclick: () => { S.params._template = template.id; draw(); } },
      h("div", { class: "row" }, h("h3", { class: "grow" }, template.name), h("span", { class: "tag" }, template.aspect), h("span", { class: "tag" }, template.target + " s")),
      h("div", { class: "shape", "aria-hidden": "true" }, template.sections.map((section) => section.kind === "montage" ? [...Array(section.count)].map(() => h("i", { class: "hook" }))
        : h("i", { class: section.kind === "card" ? "card" : section.kind === "cold_open" ? "cold" : "body" }))),
      h("p", {}, template.blurb)))),
    h("div", { class: "panel stack", style: "margin-top:18px" },
      h("h3", {}, chosen.name),
      h("div", { class: "sliders" },
        chosen.fields.map((field) => h("label", { class: "field" }, h("span", {}, field.label),
          h("input", { type: "text", "data-key": "param." + field.key, value: value(field.key, field.value), oninput: set(field.key) }))),
        h("label", { class: "field" }, h("span", {}, "Length in seconds"),
          h("input", { type: "number", min: 5, max: 900, "data-key": "param.target", value: Number(S.params.target) > 0 ? S.params.target : chosen.target, oninput: set("target") })),
        h("label", { class: "field" }, h("span", {}, "Frame"),
          h("select", { "data-key": "param.aspect", onchange: set("aspect") }, Object.keys(S.boot.sizes).map((aspect) =>
            h("option", { value: aspect, selected: aspect === value("aspect", chosen.aspect) }, `${aspect}  (${S.boot.sizes[aspect].join(" × ")})`))))),
      h("label", { class: "field" }, h("span", {}, "Music file (optional; use a track you have the rights to)"),
        h("div", { class: "row" },
          h("input", { class: "grow", type: "text", "data-key": "param.music", value: value("music", ""), placeholder: "D:\\Music\\track.mp3", oninput: set("music") }),
          h("button", { onclick: guard(async () => { const picked = await api("pick/file", {}); if (picked.path) { S.params.music = picked.path; draw(); } }) }, "Choose…")))));
}

// ---------- review board
function saveBoard() {
  clearTimeout(S.saveTimer);
  S.saveTimer = setTimeout(guard(async () => {
    const saved = await api(`project/${S.project.id}/edl`, { edl: S.project.edl }, "PUT");
    S.project.summary = saved.summary;
    S.project.changes = saved.changes;
    const cell = document.querySelector("#fixes b");
    if (cell && saved.changes) {
      cell.textContent = saved.changes.fixes;
      cell.parentNode.title = saved.changes.line;
    }
    const told = document.getElementById("first-cut");
    if (told && saved.changes) told.textContent = saved.changes.line + ".";
  }), 500);
}
function changed() {
  // every change on the board can be undone: keep the cut list as it was before this change
  const now = JSON.stringify(S.project.edl.beats);
  if (S.lastBeats && S.lastBeats !== now) {
    S.undo.push(S.lastBeats);
    if (S.undo.length > 50) S.undo.shift();
    S.redo = [];
  }
  S.lastBeats = now;
  saveBoard();
  draw();
}
function undoBoard() {
  if (!S.undo.length || S.step !== "board" || !S.project || !S.project.edl) return;
  S.redo.push(JSON.stringify(S.project.edl.beats));
  S.lastBeats = S.undo.pop();
  S.project.edl.beats = JSON.parse(S.lastBeats);
  saveBoard();
  draw();
  say(S.undo.length ? `Undone. ${S.undo.length} more step${S.undo.length > 1 ? "s" : ""} to go back.` : "Undone. This is the cut list as it was.");
}
function redoBoard() {
  if (!S.redo.length || S.step !== "board" || !S.project || !S.project.edl) return;
  S.undo.push(JSON.stringify(S.project.edl.beats));
  S.lastBeats = S.redo.pop();
  S.project.edl.beats = JSON.parse(S.lastBeats);
  saveBoard();
  draw();
  say(S.redo.length ? `Redone. ${S.redo.length} more to redo.` : "Redone. This is your latest cut list.");
}
async function applyNotes(payload) {
  // bring the marks made on the phone back onto the board; one Undo takes them all off again
  clearTimeout(S.saveTimer);
  await api(`project/${S.project.id}/edl`, { edl: S.project.edl }, "PUT");
  const before = JSON.stringify(S.project.edl.beats);
  const next = await api(`project/${S.project.id}/notes`, payload);
  const a = next.applied;
  S.project = next;
  S.undo.push(before);
  S.redo = [];
  S.lastBeats = JSON.stringify(next.edl.beats);
  const parts = [[a.good, "marked good"], [a.to_fix, "to fix"], [a.dropped, "dropped"], [a.restored, "brought back"], [a.reworded, "reworded"], [a.notes, "notes"], [a.moved, "moved"]]
    .filter(([count]) => count).map(([count, label]) => `${count} ${label}`);
  say(parts.length ? `Phone notes applied: ${parts.join(", ")}. Undo takes them off.` : "Phone notes read: nothing was different.");
  draw();
}
function phonePanel() {
  const make = guard(async () => { S.phone = await track(await api(`project/${S.project.id}/phone`, {})); draw(); });
  const fromFile = guard(async (event) => {
    const file = event.target.files[0];
    if (file) await applyNotes({ text: await file.text() });
  });
  const paste = guard(async () => {
    const text = prompt("Paste the notes text copied from the phone page");
    if (text) await applyNotes({ text });
  });
  return [
    h("h3", { style: "margin-top:8px" }, "Review on your phone"),
    h("p", { class: "muted", style: "font-size:13px" }, "Make a small review file, open it in the Sunting phone page, mark the cuts there, then bring the notes back here."),
    h("div", { class: "row" },
      h("button", { id: "phone-make", disabled: Boolean(S.job), onclick: make }, "Make phone file"),
      h("button", { id: "phone-import", onclick: () => document.getElementById("phone-notes").click() }, "Import notes…"),
      h("button", { class: "ghost", id: "phone-paste", onclick: paste }, "Paste notes")),
    h("input", { id: "phone-notes", type: "file", accept: ".json,application/json", style: "display:none", onchange: fromFile }),
    S.phone ? h("p", { class: "mono", style: "font-size:13px" },
      h("a", { id: "phone-link", href: media("phone", S.phone.file), download: S.phone.file }, `Save ${S.phone.file}`), ` · ${S.phone.cuts} cuts · ${S.phone.kb} KB`) : null,
  ];
}
function matchPanel(look) {
  if (!look.measured) return null;
  const refs = (S.boot.styles.find((style) => style.id === look.id) || {}).refs || 0;
  const data = S.match && S.match.id === look.id ? S.match.data : null;
  const measure = guard(async () => {
    const found = await api("match", { project: S.project.id, style: S.look });
    // the same clips the numbers come from, with this style on, to look at next to the reference frames
    const mine = await Promise.all(found.clips.slice(0, 3).map((clip) => api("still", { project: S.project.id, clip, style: S.look, graded: true })));
    for (const old of (S.match && S.match.mine) || []) URL.revokeObjectURL(old);
    S.match = { id: look.id, data: found, mine: mine.map((image) => URL.createObjectURL(image)) };
    draw();
  });
  const tune = guard(async () => {
    if (S.lookDirty) await saveLook();
    const made = await track(await api("tune", { project: S.project.id, style: S.look.id }));
    await refresh();
    pickLook(made.id);
    S.match = null;
    say(`Matched on your footage: ${made.match.score}/100 (was ${made.match.before}).`);
    draw();
  });
  const rows = [["contrast", "Contrast"], ["saturation", "Colour"], ["warmth", "Warmth"], ["black", "Blacks"], ["white", "Whites"],
    ["mid", "Brightness"], ["split", "Warm highlights, cool shadows"], ["corners", "Corners against the middle"], ["colour", "Colour apart from the tint"]].filter(([key]) => !data || key in data.reference);
  return h("div", { class: "panel stack", id: "match" },
    h("h3", {}, "How close is it to the reference?"),
    h("p", { class: "muted" }, "Frames of the reference above frames of your own footage with this style on, and the numbers of both. The score compares numbers (contrast, colour, warmth, brightness, black and white level, warm highlights over cool shadows, dark corners, colour apart from the tint), not taste."),
    refs ? h("div", { class: "refs" }, Array.from({ length: refs }, (_, index) =>
      h("img", { alt: `Reference frame ${index + 1}`, src: `/api/refstill/${look.id}/${index}?k=${token}` }))) : null,
    data && S.match.mine.length ? h("div", { class: "refs", id: "match-mine" }, S.match.mine.map((src, index) =>
      h("img", { alt: `Your frame ${index + 1} with this style`, src }))) : null,
    look.match ? h("p", { id: "match-saved" }, h("b", {}, `${look.match.score}/100`), ` after matching on ${look.match.frames} of your clips (it was ${look.match.before} before).`) : null,
    data ? h("table", { class: "numbers", id: "match-numbers" },
      h("tr", {}, h("th", {}, ""), h("th", {}, "Reference"), h("th", {}, "Yours")),
      rows.map(([key, label]) => h("tr", {}, h("td", {}, label), h("td", { class: "mono" }, data.reference[key].toFixed(2)), h("td", { class: "mono" }, data.yours[key].toFixed(2)))),
      h("tr", {}, h("td", {}, "Score"), h("td", {}, ""), h("td", { class: "mono" }, h("b", {}, `${data.score}/100`)))) : null,
    h("div", { class: "row" },
      h("button", { id: "match-measure", onclick: measure }, "Measure now"),
      h("button", { id: "match-tune", disabled: Boolean(S.job), onclick: tune }, "Match my footage")));
}
function pictureChanges(live) {
  // the planner's count (planner.picture_changes): a shot over the middle of a take is two changes, one over an end
  // is one, and a join that one shot lies across is none
  const edges = (beat, edge) => (beat.cutaways || []).filter((cut) => cut.edge === edge);
  let cuts = Math.max(0, live.length - 1);
  for (const beat of live) for (const cut of beat.cutaways || []) cuts += cut.edge ? 1 : 2;
  live.forEach((beat, index) => {
    const next = live[index + 1];
    if (next && edges(beat, "end").some((end) => edges(next, "start").some((start) => start.clip === end.clip))) cuts -= 1;
  });
  return cuts;
}
function summarise() {
  const live = S.project.edl.beats.filter((beat) => beat.enabled);
  const total = live.reduce((sum, beat) => sum + beatLength(beat), 0);
  return { seconds: total, beats: live.length, pace: total ? pictureChanges(live) / total * 60 : 0, ok: live.filter((beat) => beat.status === "ok").length,
    flag: live.filter((beat) => beat.status === "flag").length };
}
function playCut(video, beat) {
  if (S.playing && S.playing !== video) S.playing.pause();
  S.playing = video;
  if (video.dataset.look || video.dataset.scrub) {
    // this picture last showed the cut with its look; go back to the plain clip
    delete video.dataset.look;
    delete video.dataset.scrub;
    video.classList.remove("look");
    video.src = media("proxies", beat.clip + ".mp4") + "#t=" + beat.in;
  }
  video.muted = false;
  video.currentTime = beat.in;
  // a redraw of the board can take the video away before it starts; that is not an error
  const started = video.play();
  if (started && started.catch) started.catch(() => {});
  const stop = () => { if (video.currentTime >= beat.out) { video.pause(); video.removeEventListener("timeupdate", stop); } };
  video.addEventListener("timeupdate", stop);
}
async function playLook(video, beat, button) {
  // the cut as the export will show it: cropped, converted from the camera's curve, graded
  button.disabled = true;
  button.textContent = "making…";
  try {
    clearTimeout(S.saveTimer);
    await api(`project/${S.project.id}/edl`, { edl: S.project.edl }, "PUT");
    const made = await api(`project/${S.project.id}/cut`, { beat: beat.id });
    if (S.playing && S.playing !== video) S.playing.pause();
    S.playing = video;
    video.removeAttribute("data-src");
    delete video.dataset.scrub;
    video.dataset.look = made.file;
    video.classList.add("look");
    video.src = media("cuts", made.file);
    video.muted = false;
    const started = video.play();
    if (started && started.catch) started.catch(() => {});
  } catch (error) {
    say(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "with look";
  }
}
function scrubRow(video, beat, clip, index) {
  // every frame of the cut, and one second either side, under one slider; the frame shown can become the new start or end
  const fps = clip.fps || S.project.edl.fps || 25;
  const first = Math.round(Math.max(0, beat.in - 1) * fps);
  const last = Math.max(first + 1, Math.floor(Math.min(clip.duration, beat.out + 1) * fps) - 1);
  const label = (frame) => `${(frame / fps).toFixed(2)} s · frame ${frame}`;
  const readout = h("span", { class: "mono muted at" }, label(Math.round(beat.in * fps)));
  const slider = h("input", { type: "range", min: first, max: last, step: 1, value: Math.round(beat.in * fps), "aria-label": `Scrub cut ${index + 1}`,
    "data-key": `${beat.id}.scrub`, oninput: () => show(Number(slider.value)) });
  let made = null, madeFor = "", turn = 0;
  const settle = (at, frame, mine) => {
    // a short piece of the sound at this frame, then back to the frame itself
    const done = () => { if (mine === turn) delete video.dataset.busy; };
    if (!S.scrub.sound || !clip.has_audio) return done();
    video.muted = false;
    const started = video.play();
    if (!started || !started.then) return done();
    started.then(() => setTimeout(() => {
      if (mine !== turn) return;
      video.pause();
      video.muted = true;
      video.dataset.heard = String(frame);
      video.addEventListener("seeked", done, { once: true });
      video.currentTime = at;
    }, 90)).catch((error) => {  // a browser may refuse sound before the first click
      video.muted = true;
      video.dataset.heard = "refused: " + (error && error.name || "unknown");
      done();
    });
  };
  const show = async (frame) => {
    const mine = ++turn;
    if (S.playing) S.playing.pause();
    video.pause();
    video.muted = true;
    video.dataset.busy = "1";
    readout.textContent = label(frame);
    let at = (frame + 0.5) / fps;  // the middle of the frame, so rounding never shows its neighbour
    if (S.scrub.look) {
      // the same frames as the export will show them: cropped, converted from the camera's curve, graded
      const key = JSON.stringify([beat.in, beat.out, beat.crop]);
      if (!made || madeFor !== key) {
        try {
          clearTimeout(S.saveTimer);
          await api(`project/${S.project.id}/edl`, { edl: S.project.edl }, "PUT");
          made = await api(`project/${S.project.id}/cut`, { beat: beat.id, scrub: true });
          madeFor = key;
        } catch (error) {
          if (mine === turn) delete video.dataset.busy;
          return say(error.message);
        }
      }
      if (mine !== turn) return;  // the slider has moved on while the file was being made
      if (video.dataset.scrub !== made.file) {
        delete video.dataset.look;
        video.removeAttribute("data-src");
        video.dataset.scrub = made.file;
        video.classList.add("look");
        video.src = media("cuts", made.file);
      }
      at = (frame - made.first + 0.5) / made.fps;
    } else if (video.dataset.look || video.dataset.scrub) {
      delete video.dataset.look;
      delete video.dataset.scrub;
      video.classList.remove("look");
      video.src = media("proxies", beat.clip + ".mp4");
    } else if (video.dataset.src) {
      video.src = video.dataset.src;
      video.removeAttribute("data-src");
    }
    video.addEventListener("seeked", () => { if (mine === turn) settle(at, frame, mine); }, { once: true });
    video.currentTime = at;
  };
  const toggle = (what, name, title) => h("button", { class: "small" + (S.scrub[what] ? " on" : ""), title, "data-scrub": what,
    "aria-pressed": String(S.scrub[what]), onclick: () => {
      S.scrub[what] = !S.scrub[what];
      for (const button of root.querySelectorAll(`button[data-scrub="${what}"]`)) {
        button.classList.toggle("on", S.scrub[what]);
        button.setAttribute("aria-pressed", String(S.scrub[what]));
      }
      show(Number(slider.value));
    } }, name);
  const step = (by) => () => {
    slider.value = Math.max(first, Math.min(last, Number(slider.value) + by));
    show(Number(slider.value));
  };
  const cutHere = (edge) => () => {
    const frame = Number(slider.value);
    const at = Math.round((edge === "in" ? frame : frame + 1) / fps * 1000) / 1000;  // the end is after the frame shown
    if (edge === "in" && at > beat.out - 0.3) return say("The cut would be shorter than 0.3 s.");
    if (edge === "out" && at < beat.in + 0.3) return say("The cut would be shorter than 0.3 s.");
    beat[edge] = Math.max(0, Math.min(clip.duration, at));
    changed();
  };
  return h("div", { class: "scrub" },
    h("button", { class: "small", title: "One frame back", "aria-label": "One frame back", onclick: step(-1) }, "‹"),
    slider,
    h("button", { class: "small", title: "One frame on", "aria-label": "One frame on", onclick: step(1) }, "›"),
    readout,
    h("button", { class: "small", title: "Start the cut on the frame shown", onclick: cutHere("in") }, "Start here"),
    h("button", { class: "small", title: "End the cut after the frame shown", onclick: cutHere("out") }, "End here"),
    toggle("look", "look", "Scrub with the look: cropped, converted and graded as the export will be"),
    toggle("sound", "sound", "Hear a short piece of the sound at each frame"));
}
function watchPictures() {
  const waiting = root.querySelectorAll("video[data-src]");
  if (!waiting.length) return;
  const watcher = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.src = entry.target.dataset.src;
      entry.target.removeAttribute("data-src");
      watcher.unobserve(entry.target);
    }
  }, { rootMargin: "300px" });
  waiting.forEach((video) => watcher.observe(video));
}
function beatCard(beat, index, at) {
  const beats = S.project.edl.beats;
  const clip = beat.clip ? clipOf(beat.clip) : null;
  const move = (step) => () => {
    const to = index + step;
    if (to < 0 || to >= beats.length) return;
    beats.splice(to, 0, beats.splice(index, 1)[0]);
    changed();
  };
  const trim = (edge, direction) => (event) => {
    // a click moves the edge 0.2 s, Shift+click moves it exactly one frame
    const step = direction * (event.shiftKey ? 1 / (S.project.edl.fps || 25) : 0.2);
    const next = Math.round((beat[edge] + step) * 1000) / 1000;
    if (edge === "in" && (next < 0 || next > beat.out - 0.3)) return;
    if (edge === "out" && (next > clip.duration || next < beat.in + 0.3)) return;
    beat[edge] = next;
    changed();
  };
  const swap = () => {
    const next = beat.alts.shift();
    beat.alts.push({ clip: beat.clip, in: beat.in, out: beat.out, score: beat.score });
    Object.assign(beat, { clip: next.clip, in: next.in, out: next.out, score: next.score, reason: "swapped in by you" });
    changed();
  };
  const mark = (status) => () => { beat.status = beat.status === status ? "" : status; changed(); };
  const text = (holder, key, placeholder, label) => h("input", { type: "text", value: holder[key] || "", placeholder, "aria-label": label,
    "data-key": `${beat.id}.${label}`, onchange: (event) => { holder[key] = event.target.value; changed(); } });
  // the shots that lie over this take while the talk goes on under them; each can be taken off
  const overs = (beat.cutaways || []).map((cut) => {
    const where = cut.edge || "middle";
    const step = cut.edge === "end" ? 1 : cut.edge === "start" ? -1 : 0;
    // a shot over a join is one shot in two halves: the other half lies on the take next to this one
    let other = step ? index + step : -1;
    while (step && beats[other] && !beats[other].enabled) other += step;
    const half = (take) => (take && take.cutaways || []).find((part) => part.clip === cut.clip && part.edge === (step > 0 ? "start" : "end"));
    const joined = step && half(beats[other]) ? other : -1;
    const shot = clipOf(cut.clip);
    const off = () => {
      if (joined >= 0) beats[joined].cutaways = beats[joined].cutaways.filter((part) => part !== half(beats[joined]));
      beat.cutaways = beat.cutaways.filter((part) => part !== cut);
      changed();
    };
    return h("span", { class: "over" },
      `${shot ? shot.name : "a shot"} over the ${joined >= 0 ? `join with cut ${joined + 1}` : where} · ${(cut.out - cut.in).toFixed(1)} s`,
      h("button", { title: joined >= 0 ? "Take this shot off both takes: the speaker stays in view" : "Take this shot off: the speaker stays in view",
        "aria-label": `Take the shot over the ${where} off cut ${index + 1}`, onclick: off }, "×"));
  });
  let picture;
  let scrub = null;
  if (beat.type === "card") {
    picture = h("div", { class: "pic card" }, beat.text);
  } else {
    const video = h("video", { muted: true, playsInline: true, preload: "metadata", poster: media("thumbs", clip.id + ".jpg"),
      "data-src": media("proxies", clip.id + ".mp4") + "#t=" + beat.in });
    picture = h("div", { class: "pic" }, video, h("button", { title: "Play this cut", "aria-label": `Play cut ${index + 1}`, onclick: () => playCut(video, beat) }, "play"),
      h("button", { class: "look", title: "Play this cut as the export will show it: cropped and graded", "aria-label": `Play cut ${index + 1} with its look`,
        onclick: (event) => playLook(video, beat, event.currentTarget) }, "with look"));
    scrub = scrubRow(video, beat, clip, index);
  }
  const edits = [];
  if (beat.type === "card") {
    edits.push(text(beat, "text", "Card text", "card"), text(beat, "sub", "Small line", "sub"));
  } else {
    if (beat.title || beat.role === "hook" || beat.role === "outro") {
      if (!beat.title) beat.title = { text: "", sub: "", dur: 2.5 };
      edits.push(text(beat.title, "text", "Title over this shot", "title"));
    }
    for (const [number, phrase] of (beat.phrases || []).entries()) edits.push(text(phrase, "text", "Caption", "caption" + number));
  }
  if (beat.status === "flag") edits.push(text(beat, "note", "What should change?", "note"));
  return h("article", { class: `beat ${beat.status} ${beat.enabled ? "" : "off"}` },
    h("div", { class: "n" }, String(index + 1).padStart(2, "0"), h("small", {}, beat.enabled ? clock(at) : "off")),
    picture,
    h("div", { class: "info" },
      h("div", { class: "line" },
        h("span", { class: "tag" + (beat.role === "hook" ? " hot" : "") }, beat.role || beat.type),
        h("strong", {}, clip ? clip.name : "Title card"),
        h("span", { class: "mono muted" }, clip ? `${beat.in.toFixed(2)}–${beat.out.toFixed(2)} · ${beatLength(beat).toFixed(1)} s` : `${beat.dur.toFixed(1)} s`)),
      h("p", { class: "why" }, "Why: " + beat.reason),
      overs.length ? h("div", { class: "overs" }, overs) : null,
      edits.length ? h("div", { class: "edit" }, edits) : null,
      h("div", { class: "tools" },
        h("button", { class: "small" + (beat.status === "ok" ? " on" : ""), "aria-pressed": beat.status === "ok", onclick: mark("ok") }, "✓ Good"),
        h("button", { class: "small" + (beat.status === "flag" ? " on" : ""), "aria-pressed": beat.status === "flag", onclick: mark("flag") }, "⚑ Fix"),
        h("button", { class: "small", onclick: () => { beat.enabled = !beat.enabled; changed(); } }, beat.enabled ? "Drop" : "Bring back"),
        h("span", { class: "gap" }),
        h("button", { class: "small", title: "Move earlier", "aria-label": "Move earlier", disabled: index === 0, onclick: move(-1) }, "↑"),
        h("button", { class: "small", title: "Move later", "aria-label": "Move later", disabled: index === beats.length - 1, onclick: move(1) }, "↓"),
        clip ? [h("span", { class: "gap" }),
          h("button", { class: "small", title: "Start 0.2 s earlier (Shift+click: one frame)", onclick: trim("in", -1) }, "⇤ +"),
          h("button", { class: "small", title: "Start 0.2 s later (Shift+click: one frame)", onclick: trim("in", 1) }, "⇤ −"),
          h("button", { class: "small", title: "End 0.2 s earlier (Shift+click: one frame)", onclick: trim("out", -1) }, "− ⇥"),
          h("button", { class: "small", title: "End 0.2 s later (Shift+click: one frame)", onclick: trim("out", 1) }, "+ ⇥")] : null,
        beat.alts && beat.alts.length ? h("button", { class: "small", title: "Try the next best shot here", onclick: swap }, "Swap shot") : null),
      scrub));
}
function viewBoard() {
  const edl = S.project.edl;
  const sum = summarise();
  const style = S.boot.styles.find((item) => item.id === S.project.style);
  const last = S.project.renders[S.project.renders.length - 1];
  let at = 0;
  const cards = edl.beats.map((beat, index) => {
    const card = beatCard(beat, index, at);
    if (beat.enabled) at += beatLength(beat);
    return card;
  });
  if (!S.lastBeats) S.lastBeats = JSON.stringify(edl.beats);
  const rebuild = guard(async () => { S.step = "template"; draw(); });
  const approveAll = () => { edl.beats.forEach((beat) => { if (beat.enabled && beat.status !== "flag") beat.status = "ok"; }); changed(); };
  return h("div", {},
    h("div", { class: "head" },
      h("div", { class: "sum" },
        h("div", {}, h("b", {}, clock(sum.seconds)), h("span", {}, `of ${edl.target} s planned`)),
        h("div", {}, h("b", {}, sum.beats), h("span", {}, "cuts kept")),
        h("div", {}, h("b", {}, sum.pace.toFixed(0)), h("span", {}, "cuts per minute")),
        h("div", {}, h("b", {}, `${sum.ok}/${sum.beats}`), h("span", {}, "marked good")),
        h("div", {}, h("b", {}, sum.flag), h("span", {}, "to fix")),
        S.project.changes ? h("div", { id: "fixes", title: S.project.changes.line }, h("b", {}, S.project.changes.fixes), h("span", {}, "changed by you")) : null),
      h("div", { class: "row" },
        h("button", { class: "ghost", id: "undo", disabled: !S.undo.length, title: "Undo the last change (Ctrl+Z)", onclick: undoBoard }, "Undo"),
        h("button", { class: "ghost", id: "redo", disabled: !S.redo.length, title: "Redo (Ctrl+Y)", onclick: redoBoard }, "Redo"),
        h("button", { class: "ghost", onclick: rebuild }, "Rebuild…"),
        h("button", { onclick: approveAll }, "Mark the rest good"),
        h("button", { class: "primary", onclick: guard(() => go("export")) }, "Next: Export"))),
    sum.flag ? h("p", { class: "warn", style: "margin-bottom:14px" }, `${sum.flag} cut${sum.flag > 1 ? "s are" : " is"} marked to fix. Trim, swap or drop ${sum.flag > 1 ? "them" : "it"}, then mark good.`) : null,
    h("div", { class: "board" },
      h("div", { class: "beats" }, cards),
      h("aside", { class: "side" },
        h("h3", {}, "Preview"),
        last ? h("video", { controls: true, playsInline: true, preload: "metadata", src: media("renders", last.file) })
          : h("p", { class: "muted" }, "No render yet. A preview takes about as long as the video itself."),
        last ? h("p", { class: "mono muted" }, `${last.id} · ${last.mode} · ${last.seconds} s · ${last.at}`) : null,
        h("button", { class: "primary", disabled: Boolean(S.job), onclick: guard(() => renderNow("preview", "builtin")) }, last ? "Render preview again" : "Render a preview"),
        h("p", { class: "muted", style: "font-size:13px" }, `Style: ${style ? style.name : S.project.style} · ${edl.aspect} · ${edl.music && edl.music.path ? "music on" : "no music"}`),
        phonePanel())));
}
async function renderNow(mode, engine) {
  clearTimeout(S.saveTimer);
  await api(`project/${S.project.id}/edl`, { edl: S.project.edl }, "PUT");
  await track(await api(`project/${S.project.id}/render`, { mode, engine }));
  S.project = await api("project/" + S.project.id);
  draw();
  say("Render finished.");
}

// ---------- export
function viewExport() {
  const sum = summarise();
  const renders = [...S.project.renders].reverse();
  const shown = renders.find((render) => render.id === S.pick) || renders[0];
  const install = (id) => guard(async () => {
    await track(await api(`engine/${id}/install`, {}));
    await refresh();
    draw();
  });
  return h("div", {},
    h("div", { class: "head" },
      h("div", {}, h("h2", {}, "Export"), h("p", { class: "muted" }, `${clock(sum.seconds)} · ${sum.beats} cuts · ${sum.ok} marked good, ${sum.flag} to fix`),
        S.project.changes ? h("p", { class: "muted", id: "first-cut" }, S.project.changes.line + ".") : null),
      h("button", { class: "ghost", onclick: guard(() => api(`project/${S.project.id}/open`, {})) }, "Open the renders folder")),
    h("div", { class: "split" },
      h("div", { class: "panel stack player" },
        shown ? [h("video", { controls: true, playsInline: true, preload: "metadata", src: media("renders", shown.file) }),
          h("p", { class: "mono muted" }, `${shown.id} · ${shown.mode} · ${shown.width}×${shown.height} · ${shown.seconds} s · ${shown.size_mb} MB · titles: ${shown.engine}`)]
          : h("p", { class: "muted" }, "Nothing rendered yet."),
        renders.length ? h("ul", { class: "renders" }, renders.map((render) => h("li", {},
          h("span", {}, h("strong", {}, render.id), " ", h("span", { class: "tag" + (render.mode === "final" ? " hot" : "") }, render.mode), " ",
            h("span", { class: "mono muted" }, `${render.seconds} s · ${render.size_mb} MB · ${render.engine} · ${render.at}${render.fixes === undefined ? "" : ` · ${render.fixes} change${render.fixes === 1 ? "" : "s"}`}`)),
          h("button", { class: "small" + (shown && shown.id === render.id ? " on" : ""), onclick: () => { S.pick = render.id; draw(); } }, "Watch")))) : null),
      h("div", { class: "panel stack" },
        h("h3", {}, "Quality"),
        h("div", { class: "engines" }, [["preview", "Preview", "Small and quick, cut from the proxy files. For checking the edit."],
          ["final", "Final", `Full size (${S.project.edl.width} × ${S.project.edl.height}) from the camera files. Slower.`]].map(([id, name, blurb]) =>
          h("label", { class: "engine" + (S.mode === id ? " on" : "") }, h("input", { type: "radio", name: "mode", checked: S.mode === id, onchange: () => { S.mode = id; draw(); } }),
            h("span", {}, h("strong", {}, name), h("small", {}, blurb))))),
        h("h3", {}, "Title engine"),
        h("div", { class: "engines" }, S.boot.engines.map((engine) => h("label", { class: "engine" + (S.engine === engine.id ? " on" : "") },
          h("input", { type: "radio", name: "engine", disabled: !engine.ready, checked: S.engine === engine.id, onchange: () => { S.engine = engine.id; draw(); } }),
          h("span", { class: "grow" }, h("strong", {}, engine.name), h("small", {}, engine.blurb), engine.note ? h("small", {}, engine.note) : null),
          !engine.ready && engine.note === "not installed yet" ? h("button", { class: "small", disabled: Boolean(S.job), onclick: install(engine.id) }, "Install") : null))),
        sum.flag ? h("p", { class: "warn" }, `${sum.flag} cut${sum.flag > 1 ? "s are" : " is"} still marked to fix.`) : null,
        h("button", { class: "primary", disabled: Boolean(S.job), onclick: guard(() => renderNow(S.mode, S.engine)) }, S.mode === "final" ? "Render the final video" : "Render a preview"))));
}

// ---------- boot
document.addEventListener("keydown", (event) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName || "");
  if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "z" && !typing) {
    event.preventDefault();
    undoBoard();
  } else if ((event.ctrlKey || event.metaKey) && !typing && (event.key.toLowerCase() === "y" || (event.shiftKey && event.key.toLowerCase() === "z"))) {
    event.preventDefault();
    redoBoard();
  }
});
// The page's first question can get an error for a moment (seen on a first start, while ffmpeg was being
// written). Left at that, the page stayed on "Starting Sunting…" for good. It asks again, then says what is wrong.
async function firstState() {
  for (let attempt = 1; ; attempt += 1) {
    try { return await refresh(); } catch (error) {
      if (attempt >= 6) {
        root.replaceChildren(h("p", { class: "boot" }, `Sunting could not start: ${error.message}. Close it and start it again.`));
        throw error;
      }
      await sleep(1500);
    }
  }
}
(async () => {
  try { await firstState(); } catch (error) { return; }
  await guard(async () => {
    const wanted = location.hash.slice(1);
    if (wanted && S.boot.projects.some((project) => project.id === wanted)) await openProject(wanted);
    else draw();
    await followTools();
  })();
})();
