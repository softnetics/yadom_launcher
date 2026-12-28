// Yadom page: buttons on the office map. Drag an icon or type x / y: both stay in step.
const RESULT = ["ยิงแล้ว", "แม็กกาซีนหมด", "ยังไม่ได้ตั้งตำแหน่ง", "ไกลเกิน", "เครื่องยิงยังไม่ calibrate", "คิวเต็ม", "ยังไม่ได้จับคู่"];
const $ = (id) => document.getElementById(id);
const map = makeMap($("map"));
let state = null;
let selected = null;          // mac
let drag = null;              // {mac, x, y} while an icon is being dragged
let edits = {};               // mac -> {x, y} typed but not saved: the icon follows them
let pairUntil = 0;
let track = null;             // mac the shooter follows, or null
let aim = { sent: null, busy: false, last: null };   // last position sent and the shooter's answer

const fmt = (v) => (v === null || v === undefined ? "" : (Math.round(v * 100) / 100).toString());
const when = (t) => new Date(t * 1000).toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const label = (b) => b.name || b.mac.slice(-5);

function buttonPos(b) {
  if (drag && drag.mac === b.mac) return drag;
  if (edits[b.mac]) return { x: edits[b.mac].x ?? b.x, y: edits[b.mac].y ?? b.y };
  return b;
}

function render() {
  if (!state) return;
  showShooter(state.shooter);
  map.redraw(state.settings);
  const g = map.layers.buttons;
  g.replaceChildren();
  const r = Math.max(8, 0.14 / map.frame.mPerPx);
  const tb = trackedButton();
  if (tb) {
    const [sx, sy] = map.officeToPx(state.settings.shooter_x, state.settings.shooter_y);
    const [bx, by] = map.officeToPx(...trackPos(tb).slice(0, 2));
    el("line", { class: "track-line", x1: sx, y1: sy, x2: bx, y2: by }, g);
  }
  for (const b of state.buttons.filter((b) => b.placed)) {
    const p = buttonPos(b);
    const [px, py] = map.officeToPx(p.x, p.y);
    const icon = el("g", { class: "btn-icon" + (b.mac === selected ? " sel" : "") + (b.mac === track ? " tracked" : ""), "data-mac": b.mac }, g);
    el("circle", { cx: px, cy: py, r }, icon);
    el("text", { x: px + r * 1.3, y: py + r * 0.4, "font-size": Math.max(12, r * 1.2) }, icon).textContent = label(b);
    icon.addEventListener("pointerdown", (ev) => startIconDrag(ev, b));
  }
  const tray = $("tray");
  tray.replaceChildren();
  const unplaced = state.buttons.filter((b) => !b.placed);
  if (unplaced.length) {
    tray.append("ยังไม่ได้วาง (ลากลงแผนผัง):");
    for (const b of unplaced) {
      const c = document.createElement("span");
      c.className = "chip"; c.textContent = label(b);
      c.addEventListener("pointerdown", (ev) => startTrayDrag(ev, b));
      tray.appendChild(c);
    }
  }
  renderLog($("log"), state.presses);
  renderPanel();
  renderPair();
  renderTrack();
  trackTick();
  $("f-press-point").checked = state.settings.press_point;
}

function renderLog(ul, presses) {
  ul.replaceChildren();
  for (const p of presses) {
    const li = document.createElement("li");
    const who = p.name || p.mac.slice(-5);
    li.innerHTML = `<span class="muted">${when(p.at)}</span> ${escapeHtml(who)}${p.seq === 0 ? " (ทดสอบ)" : ""} → <span class="r${p.result}">${RESULT[p.result] ?? "ผล " + p.result}</span>`;
    ul.appendChild(li);
  }
  if (!presses.length) ul.innerHTML = '<li class="muted">ยังไม่มี</li>';
}

function escapeHtml(s) { return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

function renderPanel() {
  const b = state.buttons.find((b) => b.mac === selected);
  $("panel-empty").hidden = !!b;
  $("panel-body").hidden = !b;
  if (!b) return;
  const p = buttonPos(b);
  setField("f-name", b.name);
  setField("f-x", fmt(p.x), drag);
  setField("f-y", fmt(p.y), drag);
  setField("f-h", fmt(b.desk_h));
  $("f-mac").textContent = b.mac + " · " + (b.last_seen ? "กดล่าสุด " + when(b.last_seen) : "ยังไม่เคยกด");
  renderLog($("f-log"), state.presses.filter((x) => x.mac === b.mac));
}

// never overwrite a field someone is typing in (unless a drag drives it)
function setField(id, v, force) {
  const f = $(id);
  if (force || document.activeElement !== f) f.value = v ?? "";
}

// ------------------------------------------------------------ dragging
function startIconDrag(ev, b) {
  ev.preventDefault();
  selected = b.mac;
  if (track) track = b.mac;     // tracking follows the button you pick
  const p = buttonPos(b);
  drag = { mac: b.mac, x: p.x, y: p.y };
  const move = (e) => { [drag.x, drag.y] = map.pxToOffice(...map.eventPx(e)); render(); };
  const up = async () => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", up);
    const { mac, x, y } = drag;
    drag = null;
    delete edits[mac];
    await save(mac, { x: round(x), y: round(y), placed: true });
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", up);
  render();
}

function startTrayDrag(ev, b) {
  ev.preventDefault();
  const ghost = document.createElement("span");
  ghost.className = "chip ghost"; ghost.textContent = label(b);
  document.body.appendChild(ghost);
  const move = (e) => { ghost.style.left = e.clientX + 8 + "px"; ghost.style.top = e.clientY + 8 + "px"; };
  const up = async (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", up);
    ghost.remove();
    const box = $("map").getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom) return;
    const [x, y] = map.pxToOffice(...map.eventPx(e));
    selected = b.mac;
    await save(b.mac, { x: round(x), y: round(y), placed: true });
  };
  move(ev);
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", up);
}

const round = (v) => Math.round(v * 100) / 100;

// ------------------------------------------------------------ panel
$("f-h").addEventListener("input", () => render());   // a new desk height re-aims

for (const id of ["f-x", "f-y"]) {
  $(id).addEventListener("input", () => {       // typing moves the icon right away
    const v = parseFloat($(id).value);
    if (!selected || isNaN(v)) return;
    edits[selected] = { ...edits[selected], [id === "f-x" ? "x" : "y"]: v };
    render();
  });
}

$("b-save").onclick = async () => {
  const b = state.buttons.find((b) => b.mac === selected);
  if (!b) return;
  const body = { name: $("f-name").value.trim() };
  for (const [id, k] of [["f-x", "x"], ["f-y", "y"], ["f-h", "desk_h"]]) {
    const v = parseFloat($(id).value);
    if (!isNaN(v)) body[k] = v;
  }
  if ("x" in body && "y" in body) body.placed = true;
  delete edits[selected];
  await save(selected, body);
  for (const id of ["f-name", "f-x", "f-y", "f-h"]) $(id).blur();
};

$("b-fire").onclick = async () => {
  try {
    const r = await api("POST", `/api/yadom/buttons/${selected}/fire`);
    msg(RESULT[r.result] ?? "ผล " + r.result);
  } catch (e) { msg("ยิงไม่ได้: " + e.message); }
  refresh();
};

$("b-del").onclick = async () => {
  const b = state.buttons.find((b) => b.mac === selected);
  if (!b || !confirm(`ลบ ${label(b)} ออกจากระบบ? (ต้องจับคู่ใหม่ถ้าจะใช้อีก)`)) return;
  await api("DELETE", `/api/yadom/buttons/${selected}`).catch((e) => msg(e.message));
  selected = null;
  refresh();
};

$("b-pair").onclick = async () => {
  try {
    const r = await api("POST", "/api/yadom/pair", { secs: 120 });
    pairUntil = Date.now() + r.secs * 1000;
  } catch (e) { $("pair-msg").textContent = "เปิดไม่ได้: " + e.message; }
  renderPair();
};

function renderPair() {
  const left = Math.round((pairUntil - Date.now()) / 1000);
  if (left > 0) $("pair-msg").textContent = `เปิดรับอยู่ ${left} วิ: กดปุ่มใหม่ค้าง 3 วิ แล้วปล่อยตอนไฟแว้บ ปุ่มจะโผล่ใต้แผนผัง`;
  else if (pairUntil) { $("pair-msg").textContent = ""; pairUntil = 0; }
}

function msg(t) { $("f-msg").textContent = t; }

async function save(mac, body) {
  try { await api("PUT", `/api/yadom/buttons/${mac}`, body); msg("บันทึกแล้ว"); }
  catch (e) { msg("บันทึกไม่ได้: " + e.message); }
  await refresh();
}

// ------------------------------------------------------------ track mode
// The shooter turns toward the tracked button whenever its position changes: one request at a
// time, always the newest position. Before calibration it points along the line of sight and
// cannot fire; once calibrated it holds the ballistic aim and "ยิง" shoots there.
const AIM_TEXT = {
  ok: "เล็งแล้ว พร้อมยิง",
  notFitted: "ชี้ตรงไปที่ปุ่ม · เครื่องยิงยังไม่ calibrate จึงยังยิงไม่ได้",
  outsidePan: "ปุ่มอยู่หลังเครื่องยิง หันไปได้สุดแค่ ±90°",
  tooFar: "ไกลเกิน ชี้ไว้เฉยๆ",
  tooClose: "ใกล้เกิน ชี้ไว้เฉยๆ",
};

function trackedButton() {
  const b = track && state && state.buttons.find((b) => b.mac === track);
  return b && b.placed ? b : null;
}

function trackPos(b) {                       // [x, y, desk_h], following a drag or typed fields
  const p = buttonPos(b);
  let h = b.desk_h;
  if (b.mac === selected) { const v = parseFloat($("f-h").value); if (!isNaN(v)) h = v; }
  return [p.x, p.y, h];
}

async function trackTick() {
  const b = trackedButton();
  if (!b || aim.busy || !state.shooter.online) return;
  const [x, y, h] = trackPos(b);
  const key = [b.mac, x.toFixed(3), y.toFixed(3), h.toFixed(3)].join();
  if (key === aim.sent) return;
  aim.sent = key; aim.busy = true;
  try { aim.last = await api("POST", "/api/yadom/aim", { x, y, desk_h: h }); }
  catch (e) { aim.last = { error: e.message }; aim.sent = null; }
  aim.busy = false;
  renderTrack();
  trackTick();                               // the button may have moved meanwhile
}

function renderTrack() {
  const b = trackedButton();
  if (track && !b) track = null;             // deleted or taken off the map
  const sel = state.buttons.find((x) => x.mac === selected && x.placed);
  $("b-track").textContent = track ? "หยุดเล็ง" : "เริ่มเล็งตาม";
  $("b-track").disabled = !track && !sel;
  $("b-track").className = track ? "" : "primary";
  const a = aim.last;
  $("b-track-fire").disabled = !(track && a && a.mode === "ballistic" && a.status === "ok" && !aim.busy);
  let t = "";
  if (track && !state.shooter.online) t = "เครื่องยิงติดต่อไม่ได้";
  else if (track && a && a.error) t = "เล็งไม่ได้: " + a.error;
  else if (track && a) t = `${label(b)} · ${AIM_TEXT[a.status] ?? a.status} · pan ${a.pan.toFixed(1)}° tilt ${a.tilt.toFixed(1)}°`;
  else if (track) t = `กำลังหันไปที่ ${label(b)}…`;
  if (aim.note && Date.now() < aim.note.until) t = aim.note.text;
  $("track-msg").textContent = t;
}

$("f-press-point").onchange = async (ev) => {
  await api("PUT", "/api/yadom/settings", { press_point: ev.target.checked }).catch((e) => alert(e.message));
  refresh();
};

$("b-track").onclick = () => {
  track = track ? null : selected;
  aim = { sent: null, busy: false, last: null };
  render();
};

$("b-track-fire").onclick = async () => {
  const b = trackedButton();
  if (!b) return;
  const [x, y, h] = trackPos(b);
  try {
    const r = await api("POST", "/api/yadom/aim", { x, y, desk_h: h, fire: true });
    aim.note = { text: r.fired ? `ยิงไปที่ ${label(b)} แล้ว` : "ยิงไม่ได้: " + (AIM_TEXT[r.status] ?? r.status) };
  } catch (e) { aim.note = { text: "ยิงไม่ได้: " + e.message }; }
  aim.note.until = Date.now() + 5000;
  renderTrack();
  refresh();
};

$("map").addEventListener("pointerdown", (ev) => {     // empty map: deselect
  if (ev.target.closest(".btn-icon")) return;
  selected = null; edits = {}; render();
});

async function refresh() {
  try { state = await api("GET", "/api/yadom/state"); render(); } catch (e) { /* keep the last view */ }
}

drawNav("yadom");
refresh();
setInterval(() => { if (!drag) refresh(); }, 1000);
