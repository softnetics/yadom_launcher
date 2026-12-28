"""Assembly of the rev D3 cannon turret (designs D11 + D12, tasks 7.8 / 7.11). Must end "assembly: CLEAN".

Builds every component (BASE, PAN_DRIVE, CARRIAGE, TILT_DRIVE, BARREL with LAUNCHER and FEED) in its
own frame, places them through the layout's frame maps, and checks:
  - static clearance at pan 0 / tilt 25 between components,
  - pan sweep -110..+110 at tilt 10 and 40 (everything that pans against the base),
  - tilt sweep 10..40 at pan 0 (the barrel against the carriage and the tilt drive),
  - each reducer's insides at five eccentric angles,
  - homing: the tilt switch is pressed only below +10 deg, the pan cam only beyond -110 deg,
  - the barrel's gravity bias (barrel.py).
Writes the labelled viewer (component tree, colours, hover labels, explode, pan/tilt), a STEP with the
part names, report.txt. Run below-normal priority (about 5 min).
"""
import base64
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import barrel as BR  # noqa: E402
import bom as BOM  # noqa: E402
import base as BS  # noqa: E402
import carriage as CA  # noqa: E402
import cycloidal as C  # noqa: E402
import layout as LAY  # noqa: E402
import pan_drive as PD  # noqa: E402
import tilt_drive as TD  # noqa: E402

B = C.B
L = LAY.derive()
SELF_CHECKED = ("PAN_DRIVE", "TILT_DRIVE", "LAUNCHER", "FEED")   # reducer_inside / launcher.checks / feed.checks
TOL = 0.5          # mm^3: below this an intersection is a touching face, not a clash

COMPONENTS = ["BASE", "PAN_DRIVE", "CARRIAGE", "TILT_DRIVE", "BARREL", "LAUNCHER", "FEED"]
COMP_COL = {"BASE": "#8d6e63", "PAN_DRIVE": "#4f7cac", "CARRIAGE": "#a0522d", "TILT_DRIVE": "#5c9bd1",
            "BARREL": "#3a3d42", "LAUNCHER": "#2e9e8f", "FEED": "#c58b2a"}
PRINT_COL = {"BASE": "#6b4a2f", "PAN_DRIVE": "#6b4a2f", "CARRIAGE": "#7b5233", "TILT_DRIVE": "#9aa0a8",
             "BARREL": "#26282b", "LAUNCHER": "#26282b", "FEED": "#26282b"}
COMP_TH = {"BASE": "ฐาน: PSU (แนว x), AC inlet, บอร์ด, ที่หนีบสายแบน", "PAN_DRIVE": "cycloidal pan 1:15 มอเตอร์ตรงแกน",
           "CARRIAGE": "แท่นปืน: bed, skirt ร่องสาย, cheeks, 6806 ซ้าย", "TILT_DRIVE": "cycloidal tilt 1:15 มอเตอร์ตรงแกน (trunnion ขวา)",
           "BARREL": "ลำกล้อง: receiver, กล่อง ESC + trunnion ซ้ายกลวง, shroud, tube, cascabel", "LAUNCHER": "ล้อ 2 ล้อ ยึดตาย skew 20, ยาง D gap 13.52",
           "FEED": "rail + hopper 10 นัด + solenoid"}
BOUGHT_PREFIX = ("psu", "ac_inlet", "pan_switch", "xiao", "tmc_", "buck5", "mosfet", "stepper", "b6",
                 "ring_pin", "out_pin", "motor_L", "motor_R", "solenoid", "round", "esc", "counterweight", "tilt_switch", "ribbon")


def comp_of(name):
    return name.split("/")[0]


def is_bought(name):
    part = name.split("/")[1]
    return part.startswith(BOUGHT_PREFIX) and part not in ("esc_box", "ribbon_clamp")      # printed, share a prefix


def material_col(name):
    n = name.split("/")[1]
    if n.startswith("round"):
        return "#e8b923"
    if n.startswith(("tyre",)):
        return "#2f8f5b"
    if n.startswith(("stepper", "motor_L", "motor_R", "solenoid", "psu", "ac_inlet")):
        return "#1f2124"
    if n.startswith(("xiao", "tmc_", "buck5", "mosfet", "esc", "pan_switch", "tilt_switch")):
        return "#2f7d5b"
    if n.startswith(("b6", "ring_pin", "out_pin", "counterweight")):
        return "#b8bcc4"
    if n == "ribbon":
        return "#d9534f"
    return None


# ------------------------------------------------------------------ groups
def prefixed(comp, d, loc=None):
    return {"%s/%s" % (comp, k): (loc * v if loc is not None else v) for k, v in d.items()}


def fixed_group():
    g = prefixed("BASE", {**{k: f() for k, f in BS.PRINTED.items()}, **BS.bought()})
    g.pop("BASE/ribbon", None)
    pd = PD.group(0.0)
    T = LAY.pan_reducer_to_world(L)
    g.update(prefixed("PAN_DRIVE", pd["fixed"], T))
    g.update(prefixed("PAN_DRIVE", pd["ecc"], T))
    return g


def pan_group():
    """Everything that pans, carriage frame (pan 0), except the barrel."""
    g = prefixed("CARRIAGE", {**CA.printed(), **CA.bought()})
    g.update(prefixed("PAN_DRIVE", PD.group(0.0)["output"], LAY.pan_reducer_to_world(L)))
    td = TD.group(0.0)
    T = LAY.tilt_reducer_to_carriage(L)
    g.update(prefixed("TILT_DRIVE", td["fixed"], T))
    g.update(prefixed("TILT_DRIVE", td["ecc"], T))
    return g


def barrel_group(n_rounds=None):
    """Everything that tilts, barrel frame."""
    g = dict(BR.group(n_rounds))
    td = TD.group(0.0)
    Tb = LAY.barrel_to_carriage(L, 0.0).inverse() * LAY.tilt_reducer_to_carriage(L)
    g.update(prefixed("TILT_DRIVE", td["output"], Tb))
    return g


def moved(group, loc):
    return {k: loc * v for k, v in group.items()}


# ------------------------------------------------------------------ clash test
def _bb(s):
    return s.bounding_box()


def _overlap(b1, b2, pad=0.01):
    return not (b1.max.X < b2.min.X - pad or b2.max.X < b1.min.X - pad or b1.max.Y < b2.min.Y - pad or
                b2.max.Y < b1.min.Y - pad or b1.max.Z < b2.min.Z - pad or b2.max.Z < b1.min.Z - pad)


def clashes(ga, gb=None, same_comp_ok=True):
    bad = []
    bba = {k: _bb(v) for k, v in ga.items()}
    if gb is None:
        keys = list(ga)
        pairs = [(keys[i], keys[j]) for i in range(len(keys)) for j in range(i + 1, len(keys))]
        gbb, bbb = ga, bba
    else:
        pairs = [(a, b) for a in ga for b in gb]
        gbb, bbb = gb, {k: _bb(v) for k, v in gb.items()}
    for a, b in pairs:
        if same_comp_ok and comp_of(a) == comp_of(b) and comp_of(a) in SELF_CHECKED:
            continue                       # these components check their own insides
        if not _overlap(bba[a], bbb[b]):
            continue
        v = (ga[a] & gbb[b]).volume
        if v > TOL:
            bad.append((a, b, round(v, 1)))
    return bad


def reducer_inside(drive, name):
    bad = []
    for ecc in (0.0, 7.0, 11.25, 17.0, 22.5):
        g = drive.group(ecc)
        parts = {**{"f/" + k: v for k, v in g["fixed"].items()}, **{"o/" + k: v for k, v in g["output"].items()},
                 **{"e/" + k: v for k, v in g["ecc"].items()}}
        keys = list(parts)
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a, b = keys[i], keys[j]
                if a[0] == b[0]:
                    continue
                pair = {a[2:], b[2:]}
                if not _overlap(_bb(parts[a]), _bb(parts[b])):
                    continue
                v = (parts[a] & parts[b]).volume
                if v > TOL:
                    bad.append((name, ecc, a, b, round(v, 2)))
    return bad


def run_checks(gf, gp, gb):
    rep = []
    ok = True

    def note(label, bad):
        nonlocal ok
        if bad:
            ok = False
            rep.append("%s: %s" % (label, bad))
        else:
            rep.append("%s: clean" % label)
        print(rep[-1], flush=True)

    t0 = time.time()
    note("static pan 0 tilt 25: base vs carriage", clashes(gf, gp))
    note("static: carriage + tilt drive vs barrel", clashes(gp, moved(gb, LAY.barrel_to_carriage(L, 25.0))))
    note("static: barrel internal (between components)", clashes(gb))
    note("static: base internal (between components)", clashes(gf))
    note("static: carriage internal (between components)", clashes(gp))
    for name, drv in (("PAN_DRIVE", PD), ("TILT_DRIVE", TD)):
        note("%s insides at 5 eccentric angles" % name, reducer_inside(drv, name))
    for t in range(int(L["tilt_min"]), int(L["tilt_max"]) + 1, 5):
        note("tilt %d: barrel vs carriage + tilt drive" % t, clashes(gp, moved(gb, LAY.barrel_to_carriage(L, t))))
    for tilt in (L["tilt_min"], L["tilt_max"]):
        moving = {**gp, **moved(gb, LAY.barrel_to_carriage(L, tilt))}
        for pan in range(-int(L["pan_work"]), int(L["pan_work"]) + 1, 22):
            note("pan %+d tilt %d: moving vs base" % (pan, tilt), clashes(gf, moved(moving, LAY.carriage_to_world(pan))))
    # homing
    sw = gp["CARRIAGE/tilt_switch"]
    rec = gb["BARREL/receiver"]
    at_stop = [c for c in clashes(gp, moved(gb, LAY.barrel_to_carriage(L, L["tilt_stop"])))
               if not (c[0] == "CARRIAGE/tilt_switch" and c[1] == "BARREL/receiver")]   # the lever deflects there
    note("tilt %.1f (hard stop): barrel vs carriage (switch lever excepted)" % L["tilt_stop"], at_stop)
    ot = (sw & (LAY.barrel_to_carriage(L, L["tilt_stop"]) * rec)).bounding_box()
    note("tilt switch overtravel at the stop %.2f mm" % (ot.max.Z - ot.min.Z), [] if ot.max.Z - ot.min.Z < 1.6 else [("overtravel", ot.max.Z - ot.min.Z)])
    stop = gp["CARRIAGE/switch_post"]
    gap = stop.distance_to(LAY.barrel_to_carriage(L, L["tilt_stop"]) * rec)
    note("tilt hard stop: floor to pads %.2f mm at %.1f deg" % (gap, L["tilt_stop"]), [] if gap < 0.2 else [("stop gap", gap)])
    for t, want in ((L["tilt_min"], False), (L["tilt_min"] + 5, False), (7.0, True), (L["tilt_stop"] + 0.1, True)):
        hit = (sw & (LAY.barrel_to_carriage(L, t) * rec)).volume > 0.05
        note("tilt homing at %.0f deg: switch %s (want %s)" % (t, "pressed" if hit else "free", "pressed" if want else "free"),
             [] if hit == want else [("tilt_switch", t)])
    cam = gp["CARRIAGE/pan_cam"]
    psw = gf["BASE/pan_switch"]
    for pan, want in ((-135.0, True), (-125.0, True), (-115.0, True), (-110.0, False), (0.0, False), (110.0, False)):
        hit = (psw & (LAY.carriage_to_world(pan) * cam)).volume > 0.05
        note("pan homing at %+.0f deg: switch %s (want %s)" % (pan, "pressed" if hit else "free", "pressed" if want else "free"),
             [] if hit == want else [("pan_switch", pan)])
    rep.append("checks took %.0f s" % (time.time() - t0))
    return ok, rep


# ------------------------------------------------------------------ viewer + STEP
def pack(shape, tol=0.1):
    import numpy as np
    import trimesh
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "m.stl")
        B._export_stl(shape, p, tolerance=tol, angular_tolerance=0.3)
        m = trimesh.load(p)
    return base64.b64encode(m.triangles.astype(np.float32).reshape(-1).tobytes()).decode()


LABEL_TH = {
    "shell": "เคสฐานหน้า (ผนัง + ดาดฟ้า, หน้าต่างไปช่องบอร์ด)", "floor": "พื้นฐานหน้า", "bay_floor": "พื้นช่องบอร์ด",
    "bay": "ช่องบอร์ดหลัง (ผนัง + ดาดฟ้า, AC inlet + USB)", "board_tray": "ถาดบอร์ด (หันหน้าหาขั้ว DC ของ PSU)",
    "mains_hood": "ฝาครอบไฟบ้าน: AC inlet + ขั้ว L/N/FG ของ PSU", "switch_post": "เสาสวิตช์",
    "motor_can": "ฝาครอบ stepper tilt + รางสายลง cheek", "cheek_cover": "ฝาครอบ cheek ซ้าย (ปลาย stub + ที่หนีบ)",
    "connector_box": "กล่อง connector สายแบน (บน bed)", "bed_strip": "รางครอบสายบน bed", "housing": "เสื้อ ring pin + spigot มอเตอร์", "retainer": "แหวนกด 6812",
    "ribbon_clamp": "ที่หนีบสายแบน (ปลายตาย บน deck)", "ribbon": "สายแบน pan 10 เส้น (U-loop, ภาพที่ pan 0)",
    "skirt": "skirt: ผนังนอกร่องสาย pan + ที่หนีบปลายหมุน", "cable_clamp": "ที่หนีบสาย tilt (นอก cheek ซ้าย)",
    "esc_box": "กล่อง ESC + trunnion ซ้ายกลวง (สาย tilt ผ่าน)", "seat_R": "ฐานมอเตอร์ล้อขวา (ยึดตาย, skew 20)",
    "seat_L": "ฐานมอเตอร์ล้อซ้าย (ยึดตาย, skew 20)", "hub_R": "ดุมล้อ D ขวา", "hub_L": "ดุมล้อ D ซ้าย",
    "tyre_R": "ยาง D ขวา (TPU มีซี่)", "tyre_L": "ยาง D ซ้าย (TPU มีซี่)",
    "disc": "จาน cycloid", "ecc_shaft": "eccentric (รู D Ø5 บนเพลามอเตอร์ + set screw)", "output_hub": "ดุม output",
    "bed": "แท่น (bed)", "cheek_R": "แก้มขวา (ยึด tilt drive)", "cheek_L": "แก้มซ้าย + ที่นั่ง 6806",
    "pan_cam": "ลูกเบี้ยว home pan", "receiver": "receiver (พื้น + ผนัง + trunnion)", "receiver_cover": "ฝาบน receiver",
    "cascabel": "ท้ายปืน + ช่องเหล็กถ่วง", "shroud": "ครอบล้อ (breech)", "barrel_tube": "ลำกล้อง + ปากกระบอก",
    "base_plate": "แผ่นฐานล้อ",
    "rail": "รางรับลูก", "hopper": "hopper 10 นัด", "hopper_lid": "ฝา hopper", "saddle": "แท่น solenoid", "strap": "สายรัด solenoid",
}
SHELL = {"BASE/shell", "BASE/bay", "BASE/mains_hood", "BARREL/shroud", "BARREL/receiver_cover", "CARRIAGE/motor_can",
         "CARRIAGE/cheek_cover"}
EXPLODE = {   # component vector (mm, in the part's own frame), spread factor, spread axes
    "BASE": ((0, 0, -170), 0.5, (1, 1, 1)), "PAN_DRIVE": ((0, 0, -60), 1.4, (0, 0, 1)),
    "CARRIAGE": ((0, 0, 0), 0.7, (1, 1, 1)), "TILT_DRIVE": ((0, -140, 0), 1.6, (0, 1, 0)),
    "BARREL": ((0, 0, 110), 0.45, (1, 1, 1)), "LAUNCHER": ((70, 0, 150), 0.8, (1, 1, 1)), "FEED": ((-50, 0, 280), 0.5, (1, 1, 1)),
}
OPEN_ITEMS = [
    "hopper สูงเกิน (ยอด 174 มม. เหนือแกนลูก): ใช้แบบเดิมไปก่อน ต้องหาแบบที่เตี้ยลง (D12f)",
    "gap ล้อยังปรับไม่ได้ (D12e): วันหลังต้องมีตัวปรับ ล็อคจุดเดียวตรงกลางด้านหน้า สองล้อขยับเท่ากัน",
    "ต้องวัด: คู่ coil ของ stepper (≈5 Ω), ความลึก D-flat, ขนาด ESC, ความยาวสายมอเตอร์ 2207",
    "ความยาวสายทุกเส้น: hardware/HARNESS.md (สร้างจาก harness.py)",
]


def part_label(name):
    comp, part = name.split("/", 1)
    if part.startswith("round"):
        return "ยาดม นัดที่ %d (ไม่ใช่ชิ้นส่วน)" % int(part[5:])
    for k, v in LABEL_TH.items():
        if part == k or part.startswith(k + "_"):
            return v + ("" if part == k else " (%s)" % part[len(k) + 1:])
    row = BOM.match(part)
    return row[1] if row else part


def explode_vectors(group):
    """Per part: the component's vector + its offset from the component centre (spread), in the frame."""
    cen = {}
    for k, v in group.items():
        c = v.center()
        cen[k] = (c.X, c.Y, c.Z)
    byc = {}
    for k in group:
        byc.setdefault(comp_of(k), []).append(k)
    out = {}
    for comp, names in byc.items():
        vec, f, ax = EXPLODE[comp]
        mc = [sum(cen[n][i] for n in names) / len(names) for i in range(3)]
        for n in names:
            out[n] = [round(vec[i] + f * ax[i] * (cen[n][i] - mc[i]), 1) for i in range(3)]
    return out


def write_viewer(gf, gp, gb, path, info, checks, clean, mass_line):
    parts, bomrows = [], []
    allshapes = list(gf.values()) + list(gp.values()) + [LAY.barrel_to_carriage(L, L["tilt_default"]) * v for v in gb.values()]
    bb = B.Compound(children=allshapes).bounding_box()
    for frame, g in (("fixed", gf), ("pan", gp), ("barrel", gb)):
        ex = explode_vectors(g)
        for k, v in g.items():
            c = comp_of(k)
            mc = material_col(k)
            bought = is_bought(k) and not k.split("/", 1)[1].startswith("round")
            vol = v.volume
            bomrows.append((k, bought, vol))
            part = k.split("/", 1)[1]
            if bought:
                row = BOM.match(part)
                note = "" if row is None else "%s%s" % (row[2], "" if row[3] is None else " · %s บาท" % row[3])
            elif part.startswith("tyre"):
                note = "TPU 95A พิมพ์ที่ Chalawan3D"
            else:
                note = "พิมพ์ PLA+ ≈ %.0f g" % BOM.printed_grams(vol)
            metal = part.startswith(("b6", "ring_pin", "out_pin", "counterweight"))
            parts.append({"name": k, "label": part_label(k), "comp": c, "frame": frame, "bought": bought,
                          "color": mc or COMP_COL[c], "pcolor": mc or PRINT_COL[c], "metal": metal, "note": note,
                          "shell": k in SHELL, "ex": ex[k], "data": pack(v)})
    meta = {"trunnion_z": L["z_trunnion"], "tilt": [L["tilt_min"], L["tilt_max"], L["tilt_default"]], "tilt_stop": L["tilt_stop"],
            "pan": [-L["pan_work"], L["pan_work"]], "rev": LAY.REVISION, "compcol": COMP_COL,
            "comps": [{"id": c, "th": COMP_TH[c], "color": COMP_COL[c]} for c in COMPONENTS],
            "info": info, "checks": checks, "clean": clean, "mass": mass_line, "open": OPEN_ITEMS,
            "dims": "%.0f × %.0f × %.0f มม. (pan 0, tilt %g)" % (bb.size.X, bb.size.Y, bb.size.Z, L["tilt_default"]),
            "bom": BOM.build(bomrows)}
    tpl = open(os.path.join(HERE, "viewer_template.html"), encoding="utf-8").read()
    html = tpl.replace("/*PARTS*/[]", json.dumps(parts, ensure_ascii=False)).replace("/*META*/{}", json.dumps(meta, ensure_ascii=False))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("viewer: %s (%.1f MB, %d parts)" % (path, os.path.getsize(path) / 1e6, len(parts)), flush=True)


def write_step(gf, gp, gb, path, pan=0.0, tilt=None):
    t = L["tilt_default"] if tilt is None else tilt
    shapes = []
    for k, v in gf.items():
        s = B.Pos(0, 0, 0) * v
        s.label = k
        shapes.append(s)
    for k, v in gp.items():
        s = LAY.carriage_to_world(pan) * v
        s.label = k
        shapes.append(s)
    for k, v in gb.items():
        s = LAY.barrel_to_world(L, pan, t) * v
        s.label = k
        shapes.append(s)
    B.export_step(B.Compound(children=shapes, label="yadom_turret_" + LAY.REVISION.split()[0]), path)
    print("step: %s" % path, flush=True)


def main():
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    gf, gp, gb = fixed_group(), pan_group(), barrel_group()
    gf_view = {**gf, "BASE/ribbon": BS.ribbon()}
    print("groups: %d fixed, %d pan, %d barrel (%.0f s)" % (len(gf), len(gp), len(gb), time.time() - t0), flush=True)
    lo, hi, wt, wn, M, (cx, cz) = BR.bias(gb)
    limit = 0.25 * L["holding_nm"] * 0.5 * L["ratio"]
    bias_line = ("barrel %.3f kg (full), CoM x %+.1f z %+.1f mm from the trunnion; gravity torque %.3f..%.3f N.m nose-down "
                 "(min at tilt %d with %d rounds), limit %.3f" % (M, cx, cz, lo, hi, wt, wn, limit))
    print(bias_line, flush=True)
    mass_line = "%.2f kg, CoM หน้า trunnion %.0f มม., แรงกดหัวลง %.2f-%.2f N·m" % (M, cx, lo, hi)
    info = [l for l in LAY.summary(L)] + [("bias", bias_line)]
    if "--viewer" in sys.argv:          # page only: reuse the last full run's checks
        rp = os.path.join(out, "report.txt")
        rep = open(rp, encoding="utf-8").read().splitlines()[2:] if os.path.exists(rp) else []
        ok = any(r.startswith("assembly: CLEAN") for r in rep) or (rep and all("clean" in r or "took" in r for r in rep))
        write_viewer(gf_view, gp, gb, os.path.join(out, "turret_viewer.html"), info, rep, ok, mass_line)
        return
    ok, rep = run_checks(gf, gp, gb)
    if lo < L["bias_min"] or hi > limit:
        ok = False
        rep.append("BIAS out of the window")
    write_viewer(gf_view, gp, gb, os.path.join(out, "turret_viewer.html"), info, rep, ok, mass_line)
    write_step(gf_view, gp, gb, os.path.join(out, "turret_assembly_pan0_tilt25.step"))
    with open(os.path.join(out, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write("layout %s\n%s\n" % (LAY.REVISION, bias_line) + "\n".join(rep) + "\n")
    print("assembly: %s" % ("CLEAN" if ok else "PROBLEMS (see above)"))




if __name__ == "__main__":
    main()
