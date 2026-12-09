"use strict";
// Sunting on the phone: open the review file the computer made, mark each cut, send the notes back.
// Nothing is uploaded. The review and your marks stay in this browser until you save the notes file.

const FORMAT = 1;
const KEY = "sunting-review";
const S = { review: null, toast: "", toastTimer: 0 };

function h(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return node;
}
const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, "0")}`;

function say(message) {
  S.toast = message;
  clearTimeout(S.toastTimer);
  S.toastTimer = setTimeout(() => { S.toast = ""; draw(); }, 5000);
  draw();
}

function check(data) {
  if (!data || typeof data !== "object" || data.kind !== "review" || !Array.isArray(data.beats)) {
    throw new Error("This is not a Sunting review file. Make one on the Review Board: Make phone file.");
  }
  if (data.sunting !== FORMAT) throw new Error("This review file is from a different Sunting version. Update the app on the computer or reload this page.");
  if (!data.beats.length || data.beats.length > 400) throw new Error("This review file has no cuts in it.");
  const text = (value, limit) => String(value === undefined || value === null ? "" : value).slice(0, limit);
  return {
    sunting: FORMAT, kind: "review", project: text(data.project, 80), name: text(data.name, 80), made: text(data.made, 30), target: Number(data.target) || 0,
    beats: data.beats.map((beat, index) => ({
      id: text(beat.id || `b${index + 1}`, 20), type: beat.type === "card" ? "card" : beat.type === "talk" ? "talk" : "broll",
      role: text(beat.role, 20), reason: text(beat.reason, 200), enabled: beat.enabled !== false,
      status: ["ok", "flag"].includes(beat.status) ? beat.status : "", note: text(beat.note, 300),
      text: text(beat.text, 60), sub: text(beat.sub, 60), seconds: Number(beat.seconds) || 0, clip: text(beat.clip, 80),
      title: text(beat.title, 60), has_title: Boolean(beat.has_title), said: text(beat.said, 400),
      thumb: typeof beat.thumb === "string" && beat.thumb.startsWith("data:image/jpeg;base64,") ? beat.thumb : "",
    })),
  };
}

function keep() {
  try {
    localStorage.setItem(KEY, JSON.stringify(S.review));
  } catch (error) {
    // a very long review can be bigger than the browser's storage; the marks still work until the page closes
  }
}
function changed() { keep(); draw(); }

function notes() {
  const review = S.review;
  return {
    sunting: FORMAT, kind: "notes", project: review.project, made: new Date().toISOString().slice(0, 19),
    beats: review.beats.map((beat) => {
      const row = { id: beat.id, enabled: beat.enabled, status: beat.status, note: beat.note };
      if (beat.type === "card") Object.assign(row, { text: beat.text, sub: beat.sub });
      else if (beat.has_title) row.title = beat.title;
      return row;
    }),
    order: review.beats.map((beat) => beat.id),
  };
}

async function open(file) {
  try {
    S.review = check(JSON.parse(await file.text()));
    keep();
    say(`Opened “${S.review.name}”: ${S.review.beats.length} cuts.`);
  } catch (error) {
    say(error instanceof SyntaxError ? "This file could not be read. Choose the -review.json file from Sunting." : error.message);
  }
}
async function sample() {
  try {
    S.review = check(await (await fetch("sample.json")).json());
    keep();
    say("This is a sample made from test footage. Try the buttons.");
  } catch (error) {
    say("The sample could not be loaded. Check the connection and try again.");
  }
}

async function save() {
  const text = JSON.stringify(notes());
  const name = `${S.review.project}-notes.json`;
  const native = window.Capacitor && window.Capacitor.Plugins;
  try {
    if (native && native.Filesystem && native.Share) {
      // inside the Android app: write the file to the app's cache, then hand it to the share sheet
      const written = await native.Filesystem.writeFile({ path: name, data: text, directory: "CACHE", encoding: "utf8" });
      await native.Share.share({ title: name, files: [written.uri] });
      return say("Notes handed to the share sheet. Send them to your computer, then Import notes on the Review Board.");
    }
    const file = new File([text], name, { type: "application/json" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], title: name });
      return say("Notes shared. On the computer: Review Board, Import notes.");
    }
  } catch (error) {
    if (error && error.name === "AbortError") return undefined;
  }
  if (native) return copyText();
  const link = h("a", { href: URL.createObjectURL(new Blob([text], { type: "application/json" })), download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 4000);
  return say(`Saved ${name}. Send it to your computer, then Import notes on the Review Board.`);
}
async function copyText() {
  const text = JSON.stringify(notes());
  try {
    await navigator.clipboard.writeText(text);
    say("Notes copied as text. Send them to yourself, then Paste notes on the Review Board.");
  } catch (error) {
    const box = document.getElementById("notes-text");
    if (box) { box.hidden = false; box.value = text; box.focus(); box.select(); }
    say("Copy the text in the box, send it to yourself, then Paste notes on the Review Board.");
  }
}

function viewHome() {
  return h("div", { class: "wrap" },
    h("div", { class: "brand" }, h("img", { src: "icon.svg", alt: "" }), h("h1", {}, "Sunting review")),
    h("p", {}, "Look through the cut list your computer made and mark each cut, wherever you are. The editing and rendering stay on the computer."),
    h("div", { class: "panel" },
      h("h2", {}, "Open a review file"),
      h("ol", { class: "steps" },
        h("li", {}, "On the computer, on the Review Board, press Make phone file."),
        h("li", {}, "Send that file to this phone (AirDrop, chat, e-mail, cable)."),
        h("li", {}, "Open it here, mark the cuts, then Save notes and send the notes file back.")),
      h("label", { class: "button primary", for: "pick" }, "Open review file"),
      h("input", { id: "pick", type: "file", accept: ".json,application/json", hidden: true, onchange: (event) => { if (event.target.files[0]) open(event.target.files[0]); } }),
      h("button", { id: "sample", onclick: sample }, "Try with a sample")),
    h("div", { class: "panel" },
      h("h2", {}, "What this page does not do"),
      h("p", { class: "muted" }, "It does not hold your footage, play video, trim, grade or render. It shows one small picture per cut. Nothing is uploaded: the review file and your marks stay on this phone."),
      h("p", { class: "muted" }, "To keep it like an app: iPhone, Safari, Share, Add to Home Screen. Android, Chrome, menu, Install app."),
      h("p", {}, h("a", { href: "https://github.com/juw12/sunting" }, "Sunting for Windows and Mac"))));
}

function cutCard(beat, index, beats) {
  const mark = (status) => () => { beat.status = beat.status === status ? "" : status; changed(); };
  const move = (step) => () => {
    beats.splice(index + step, 0, beats.splice(index, 1)[0]);
    changed();
  };
  const field = (key, label) => h("label", {}, label,
    h("input", { type: "text", value: beat[key], maxLength: 60, "data-key": `${beat.id}.${key}`, onchange: (event) => { beat[key] = event.target.value.trim(); keep(); } }));
  const picture = beat.type === "card" ? h("div", { class: "pic card" }, beat.text || "Card")
    : beat.thumb ? h("img", { class: "pic", src: beat.thumb, alt: `Frame of cut ${index + 1}` }) : h("div", { class: "pic card muted" }, "no picture");
  return h("article", { class: "cut" + (beat.enabled ? "" : " off"), "data-id": beat.id },
    h("div", { class: "top" }, picture,
      h("div", { style: "display:grid;gap:6px" },
        h("div", { class: "line" }, h("b", { class: "mono" }, index + 1), h("span", { class: "tag" + (beat.role === "hook" ? " hot" : "") }, beat.role || beat.type),
          h("span", { class: "mono muted" }, `${beat.seconds.toFixed(1)} s`)),
        h("strong", {}, beat.type === "card" ? "Title card" : beat.clip),
        h("p", { class: "why" }, beat.said ? `“${beat.said}”` : beat.reason))),
    beat.type === "card" ? [field("text", "Card text"), field("sub", "Small line")] : beat.has_title ? field("title", "Title on this cut") : null,
    h("div", { class: "tools" },
      h("button", { class: beat.status === "ok" ? "on" : "", "aria-pressed": beat.status === "ok", onclick: mark("ok") }, "Good"),
      h("button", { class: beat.status === "flag" ? "on bad" : "", "aria-pressed": beat.status === "flag", onclick: mark("flag") }, "Fix"),
      h("button", { onclick: () => { beat.enabled = !beat.enabled; changed(); } }, beat.enabled ? "Drop" : "Keep"),
      h("button", { "aria-label": "Move earlier", disabled: index === 0, onclick: move(-1) }, "↑"),
      h("button", { "aria-label": "Move later", disabled: index === beats.length - 1, onclick: move(1) }, "↓")),
    h("label", {}, "Note for this cut",
      h("textarea", { maxLength: 300, "data-key": `${beat.id}.note`, placeholder: "e.g. start later, too shaky", value: beat.note, onchange: (event) => { beat.note = event.target.value.trim(); keep(); } })));
}

function viewReview() {
  const review = S.review;
  const kept = review.beats.filter((beat) => beat.enabled);
  const seconds = kept.reduce((sum, beat) => sum + beat.seconds, 0);
  const close = () => {
    if (!confirm("Close this review? Marks you have not saved as notes are lost.")) return;
    S.review = null;
    localStorage.removeItem(KEY);
    draw();
  };
  return [
    h("div", { class: "wrap" },
      h("div", { class: "brand" }, h("img", { src: "icon.svg", alt: "" }), h("h1", {}, review.name || "Review"),
        h("button", { style: "margin-left:auto;min-height:36px", onclick: close }, "Close")),
      h("div", { class: "sum" },
        h("div", {}, h("b", { id: "sum-time" }, clock(seconds)), h("span", {}, review.target ? `of ${review.target} s` : "long")),
        h("div", {}, h("b", { id: "sum-kept" }, kept.length), h("span", {}, "cuts kept")),
        h("div", {}, h("b", { id: "sum-good" }, kept.filter((beat) => beat.status === "ok").length), h("span", {}, "good")),
        h("div", {}, h("b", { id: "sum-fix" }, kept.filter((beat) => beat.status === "flag").length), h("span", {}, "to fix"))),
      review.beats.map((beat, index) => cutCard(beat, index, review.beats)),
      h("textarea", { id: "notes-text", hidden: true, readOnly: true, "aria-label": "Notes as text" })),
    h("div", { class: "bar" }, h("div", { class: "in" },
      h("button", { id: "copy", onclick: copyText }, "Copy as text"),
      h("button", { id: "save", class: "primary", onclick: save }, "Save notes"))),
  ];
}

function draw() {
  const root = document.getElementById("app");
  const focused = document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute("data-key");
  const scroll = window.scrollY;
  root.replaceChildren(...[S.review ? viewReview() : viewHome()].flat(),
    S.toast ? h("div", { class: "toast", role: "status" }, S.toast) : "");
  if (focused) {
    const again = root.querySelector(`[data-key="${focused}"]`);
    if (again) again.focus();
  }
  window.scrollTo(0, scroll);
}

try {
  const saved = localStorage.getItem(KEY);
  if (saved) S.review = check(JSON.parse(saved));
} catch (error) {
  localStorage.removeItem(KEY);
}
draw();
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
window.suntingNotes = notes; // read by the automated check
