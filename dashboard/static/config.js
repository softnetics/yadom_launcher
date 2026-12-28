// Config page: plan image, scale, origin, the shooter's place and heading, its address.
const $ = (id) => document.getElementById(id);
const map = makeMap($("map"));
let state = null;
let mode = null;              // "scale" | "origin" | "place" | "aim"
let scalePts = [];
let ghost = null;             // shooter edits not saved yet: {x, y, heading_deg}

const HINTS = {
  scale: "คลิกจุดแรก แล้วคลิกจุดที่สอง (เช่น หัวกับท้ายผนังที่รู้ความยาว)",
  origin: "คลิกจุดที่จะเป็น (0, 0)",
  place: "คลิกจุดที่ตั้งเครื่องยิง",
  aim: "คลิกจุดที่เครื่องยิงหันไปหา",
};

function setMode(m) {
  mode = m;
  if (m === "scale") scalePts = [];
  $("hint").hidden = !m;
  $("hint").textContent = m ? HINTS[m] : "";
  draw();
}

function shooterNow() {
  const st = state.settings;
  return ghost || { x: st.shooter_x, y: st.shooter_y, heading_deg: st.heading_deg };
}

function draw() {
  if (!state) return;
  showShooter(state.shooter);
  map.redraw(state.settings, { shooterGhost: shooterNow() });
  const g = map.layers.marks;
  g.replaceChildren();
  const r = Math.max(5, map.frame.w / 200);
  if (state.settings.origin_px) {
    const [ox, oy] = state.settings.origin_px;
    el("path", { d: `M${ox - r * 2},${oy} h${r * 4} M${ox},${oy - r * 2} v${r * 4}`, stroke: "#2f6fde", "stroke-width": 2, "vector-effect": "non-scaling-stroke" }, g);
  }
  for (const p of scalePts) el("circle", { cx: p[0], cy: p[1], r, fill: "#d9822b" }, g);
  if (scalePts.length === 2)
    el("line", { x1: scalePts[0][0], y1: scalePts[0][1], x2: scalePts[1][0], y2: scalePts[1][1], stroke: "#d9822b", "stroke-width": 2, "vector-effect": "non-scaling-stroke" }, g);
}

function fillFields() {
  const st = state.settings, s = shooterNow();
  const set = (id, v) => { if (document.activeElement !== $(id)) $(id).value = v ?? ""; };
  set("s-x", round(s.x)); set("s-y", round(s.y)); set("s-h", round(s.heading_deg)); set("s-base", st.base_h);
  set("s-url", st.shooter_url); set("s-mac", st.shooter_mac);
  $("plan-info").textContent = st.plan_file ? `${st.plan_w} × ${st.plan_h} px` : "ยังไม่มี: ใช้ตารางเปล่าไปก่อน";
  $("scale-info").textContent = st.m_per_px ? `1 ม. = ${round(1 / st.m_per_px)} px` : "ยังไม่ได้ตั้ง";
}

const round = (v) => (v === null || v === undefined ? v : Math.round(v * 100) / 100);

$("map").addEventListener("pointerdown", async (ev) => {
  if (!mode) return;
  const px = map.eventPx(ev);
  if (mode === "scale") {
    scalePts.push(px);
    if (scalePts.length === 2) { $("b-scale-save").disabled = false; $("hint").textContent = "พิมพ์ระยะระหว่าง 2 จุดแล้วกดบันทึกสเกล"; mode = null; }
    draw();
  } else if (mode === "origin") {
    setMode(null);
    await put({ origin_px: px.map((v) => Math.round(v)) });
  } else if (mode === "place") {
    const [x, y] = map.pxToOffice(...px);
    ghost = { ...shooterNow(), x, y };
    setMode(null); fillFields();
  } else if (mode === "aim") {
    const s = shooterNow();
    const [x, y] = map.pxToOffice(...px);
    ghost = { ...s, heading_deg: Math.round(Math.atan2(y - s.y, x - s.x) * 180 / Math.PI) };
    setMode(null); fillFields();
  }
});

for (const id of ["s-x", "s-y", "s-h"]) {
  $(id).addEventListener("input", () => {
    const v = parseFloat($(id).value);
    if (isNaN(v)) return;
    ghost = { ...shooterNow(), [{ "s-x": "x", "s-y": "y", "s-h": "heading_deg" }[id]]: v };
    draw();
  });
}

$("plan").onchange = async () => {
  const f = $("plan").files[0];
  if (!f) return;
  try { await api("POST", "/api/yadom/plan", f); } catch (e) { alert("อัปโหลดไม่ได้: " + e.message); }
  refresh();
};
$("b-scale").onclick = () => { $("b-scale-save").disabled = true; setMode("scale"); };
$("b-scale-save").onclick = async () => {
  const m = parseFloat($("scale-m").value);
  if (scalePts.length !== 2 || !(m > 0)) return alert("คลิก 2 จุด แล้วพิมพ์ระยะเป็นเมตร");
  const d = Math.hypot(scalePts[1][0] - scalePts[0][0], scalePts[1][1] - scalePts[0][1]);
  if (!d) return alert("2 จุดต้องไม่ใช่จุดเดียวกัน");
  scalePts = []; $("b-scale-save").disabled = true; $("hint").hidden = true;
  await put({ m_per_px: m / d });
};
$("b-origin").onclick = () => setMode("origin");
$("b-place").onclick = () => setMode("place");
$("b-aim").onclick = () => setMode("aim");
$("b-shooter-save").onclick = async () => {
  const body = {};
  for (const [id, k] of [["s-x", "shooter_x"], ["s-y", "shooter_y"], ["s-h", "heading_deg"], ["s-base", "base_h"]]) {
    const v = parseFloat($(id).value);
    if (!isNaN(v)) body[k] = v;
  }
  ghost = null;
  await put(body);
};
$("b-url-save").onclick = () => put({ shooter_url: $("s-url").value.trim() || null });
$("b-find").onclick = async () => {
  $("addr-msg").textContent = "กำลังค้นหา… (ราว 10–20 วิ)";
  try { const r = await api("POST", "/api/yadom/find-shooter", { mac: $("s-mac").value.trim() }); $("addr-msg").textContent = "เจอที่ " + r.url; }
  catch (e) { $("addr-msg").textContent = e.message; }
  refresh();
};

async function put(body) {
  try { await api("PUT", "/api/yadom/settings", body); } catch (e) { alert("บันทึกไม่ได้: " + e.message); }
  await refresh();
}

async function refresh() {
  try { state = await api("GET", "/api/yadom/state"); fillFields(); draw(); } catch (e) { /* keep the last view */ }
}

drawNav("config");
refresh();
setInterval(refresh, 3000);
