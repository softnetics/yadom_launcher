// The office map, shared by the yadom page and the config page.
// Office frame: metres from the origin picked on the plan, x to the right, y up the image.
// heading_deg: angle of the shooter's +x from office +x, counter-clockwise.
const SVGNS = "http://www.w3.org/2000/svg";
const NO_PLAN = { w: 1000, h: 700, mPerPx: 0.02 };   // no plan yet: 50 px per metre, origin centred

function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

function makeMap(svg) {
  let geo = null;
  const layers = {};
  for (const name of ["plan", "grid", "marks", "shooter", "buttons"]) layers[name] = el("g", { class: name }, svg);

  function frame(st) {
    // the image shows as soon as it is uploaded; scale and origin fall back until they are set
    const hasPlan = !!(st.plan_file && st.plan_w && st.plan_h);
    const w = hasPlan ? st.plan_w : NO_PLAN.w, h = hasPlan ? st.plan_h : NO_PLAN.h;
    return {
      w, h, hasPlan,
      mPerPx: st.m_per_px || NO_PLAN.mPerPx,
      ox: st.origin_px ? st.origin_px[0] : w / 2,
      oy: st.origin_px ? st.origin_px[1] : h / 2,
    };
  }

  const map = {
    officeToPx(x, y) { return [geo.ox + x / geo.mPerPx, geo.oy - y / geo.mPerPx]; },
    pxToOffice(px, py) { return [(px - geo.ox) * geo.mPerPx, (geo.oy - py) * geo.mPerPx]; },
    // a pointer event -> image px
    eventPx(ev) {
      const p = svg.createSVGPoint();
      p.x = ev.clientX; p.y = ev.clientY;
      const q = p.matrixTransform(svg.getScreenCTM().inverse());
      return [q.x, q.y];
    },
    get frame() { return geo; },
    layers,

    redraw(st, opts = {}) {
      const next = frame(st);
      const key = JSON.stringify([next, st.plan_file, st.plan_w]);
      if (key !== map._key) {
        map._key = key;
        geo = next;
        svg.setAttribute("viewBox", `0 0 ${geo.w} ${geo.h}`);
        layers.plan.replaceChildren();
        if (geo.hasPlan) el("image", { href: "/plan?v=" + encodeURIComponent(st.plan_file + st.plan_w), x: 0, y: 0, width: geo.w, height: geo.h }, layers.plan);
        drawGrid();
      }
      drawShooter(st, opts.shooterGhost);
    },
  };

  function drawGrid() {
    const g = layers.grid;
    g.replaceChildren();
    const step = 1 / geo.mPerPx;                 // 1 m in px
    if (step < 4) return;                         // too dense to help
    for (let x = geo.ox % step; x <= geo.w; x += step)
      el("line", { x1: x, y1: 0, x2: x, y2: geo.h, class: Math.abs(x - geo.ox) < 0.5 ? "axis" : "" }, g);
    for (let y = geo.oy % step; y <= geo.h; y += step)
      el("line", { x1: 0, y1: y, x2: geo.w, y2: y, class: Math.abs(y - geo.oy) < 0.5 ? "axis" : "" }, g);
  }

  function drawShooter(st, ghost) {
    const s = ghost || { x: st.shooter_x, y: st.shooter_y, heading_deg: st.heading_deg };
    const [px, py] = map.officeToPx(s.x, s.y);
    const r = Math.max(9, 0.18 / geo.mPerPx);
    const a = -s.heading_deg * Math.PI / 180;     // screen y points down
    const len = r * 2.6;
    const g = layers.shooter;
    g.replaceChildren();
    const grp = el("g", { class: "shooter" }, g);
    const tip = [px + Math.cos(a) * len, py + Math.sin(a) * len];
    el("path", { d: `M${px},${py} L${tip[0]},${tip[1]} M${tip[0]},${tip[1]} l${Math.cos(a + 2.6) * r},${Math.sin(a + 2.6) * r} M${tip[0]},${tip[1]} l${Math.cos(a - 2.6) * r},${Math.sin(a - 2.6) * r}` }, grp);
    el("circle", { cx: px, cy: py, r }, grp);
    const t = el("text", { x: px, y: py + r * 0.35, "text-anchor": "middle", "font-size": r, fill: "#fff" }, grp);
    t.textContent = "ยิง";
  }

  return map;
}

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (body instanceof Blob) { opts.body = body; opts.headers["Content-Type"] = body.type; }
  else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers["Content-Type"] = "application/json"; }
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error((data && data.error) || r.statusText);
  return data;
}

async function drawNav(active) {
  const nav = document.querySelector("nav");
  const sections = await api("GET", "/api/sections").catch(() => []);
  nav.replaceChildren();
  for (const s of sections) {
    const a = document.createElement("a");
    a.href = s.name === "yadom" ? "/" : `/${s.name}.html`;
    a.textContent = s.title;
    if (active === s.name) a.className = "on";
    nav.appendChild(a);
  }
  const c = document.createElement("a");
  c.href = "/config.html"; c.textContent = "ตั้งค่า";
  if (active === "config") c.className = "on";
  nav.appendChild(c);
}

function showShooter(sh) {
  const b = document.getElementById("shooter-badge");
  if (!b) return;
  b.className = "badge " + (sh.online ? "on" : "off");
  b.textContent = sh.online ? "เครื่องยิง: ออนไลน์" : (sh.url ? "เครื่องยิง: ติดต่อไม่ได้" : "เครื่องยิง: ยังไม่ได้ตั้งที่อยู่");
  b.title = sh.error || sh.url || "";
}
