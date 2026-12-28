"""Bambu Studio projects (.3mf, A1 mini) for the parts that go on the printer: oriented, packed on plates, settings set.

  python cad/v2/make_3mf.py <print set folder> [turret] [rig] [tpu]

Reads the exported STLs (out/turret, out/tyres, out/rig_v46), copies them into the set, writes
  <set>/bambu_A1mini/turret_D3.3mf, rig_vN.3mf    (own printer, PLA+)
  <set>/chalawan3d_tpu/tyres_TPU95A.3mf           (geometry only: the shop uses its own profile)
Printer / filament / speeds come from the proven project of print set v25; only what PROJECT lists is changed.
Slice in Bambu Studio before printing.
"""
import json
import os
import shutil
import sys
import uuid
import zipfile

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.dirname(HERE)
TUR, TYR = os.path.join(HERE, "out", "turret"), os.path.join(HERE, "out", "tyres")
TEMPLATE = os.path.join(CAD, "print", "v25_2026-11-20", "bambu_A1mini", "v25_face_wheel_x2.3mf")
BED, STRIDE, EDGE = 180.0, 216.0, 1.0

# down = which side of the CAD part goes on the bed
ROT = {"-z": np.eye(3), "+z": np.diag([1.0, -1, -1]),
       "+x": np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0.0]]), "-x": np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0.0]]),
       "+y": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]]), "-y": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])}

PROJECT = {"layer_height": "0.2", "initial_layer_print_height": "0.2", "wall_loops": "3", "wall_generator": "arachne",
           "top_shell_layers": "5", "bottom_shell_layers": "4", "sparse_infill_density": "15%", "sparse_infill_pattern": "gyroid",
           "nozzle_temperature": ["225"], "nozzle_temperature_initial_layer": ["225"], "enable_support": "0",
           "support_type": "tree(auto)", "support_threshold_angle": "30", "support_top_z_distance": "0.2",
           "support_bottom_z_distance": "0.2", "brim_type": "no_brim", "enable_prime_tower": "0",
           "print_settings_id": "Yadom 0.20 PLA+ @A1M", "filament_settings_id": ["Yadom eSUN PLA+ 225C @A1M"]}

SUP = {"enable_support": "1"}
SUPB = {"enable_support": "1", "support_on_build_plate_only": "1"}
B5 = {"brim_type": "outer_only", "brim_width": "5"}
B3 = {"brim_type": "outer_only", "brim_width": "3"}
STRONG = {"wall_loops": "5", "sparse_infill_density": "40%"}                    # carries load or a bearing
SOLID = {"wall_loops": "6", "sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag"}
FINE = {"precise_outer_wall": "1", "outer_wall_speed": "40"}                    # cycloid, eccentric, wheel hub


def m(*ds):
    out = {}
    for d in ds:
        out.update(d)
    return out


def reducer(c):
    return [("%s__housing" % c, "-z", 1, m(SUPB, B3, STRONG, FINE)), ("%s__output_hub" % c, "+z", 1, m(SUPB, STRONG, FINE)),
            ("%s__disc" % c, "-z", 1, m(STRONG, FINE)), ("%s__ecc_shaft" % c, "-z", 1, m(SUPB, SOLID, FINE)),
            ("%s__retainer" % c, "-z", 1, {})]


WHEEL = [("hub_D_r16", "-z", 2, m(SUP, SOLID, FINE)), ("cap_D_r16", "-z", 2, {})]
# groups never share a plate, so each can get its own filament colour
TURRET = [
    ("PAN_DRIVE", TUR, reducer("PAN_DRIVE")),
    ("BASE + CARRIAGE", TUR, [
        ("BASE__shell", "+z", 1, SUPB), ("BASE__floor", "+z", 1, {}), ("BASE__board_tray", "-z", 1, {}),
        ("BASE__mains_cover", "+z", 1, {}), ("BASE__switch_post", "-z", 1, {}), ("BASE__inlet_cover", "+z", 1, {}),
        ("BASE__ribbon_clamp", "-z", 1, {}), ("CARRIAGE__bed", "-z", 1, m(B3, STRONG)), ("CARRIAGE__skirt", "+z", 1, m(SUPB, B3)),
        ("CARRIAGE__cheek_R", "-y", 1, m(B5, STRONG)), ("CARRIAGE__cheek_L", "+y", 1, m(SUPB, B5, STRONG)),
        ("CARRIAGE__switch_post", "-z", 1, {}), ("CARRIAGE__pan_cam", "-z", 1, {}), ("CARRIAGE__cable_clamp", "-y", 1, {})]),
    ("TILT_DRIVE", TUR, reducer("TILT_DRIVE")),
    ("BARREL + LAUNCHER + FEED", TUR, [
        ("BARREL__receiver", "-z", 1, m(SUPB, B5, STRONG)), ("BARREL__receiver_cover", "-z", 1, {}),
        ("BARREL__cascabel", "+x", 1, m(SUP, B3)), ("BARREL__shroud", "+z", 1, B3),
        ("BARREL__barrel_tube", "-x", 1, m(SUPB, B3)), ("BARREL__esc_box", "+y", 1, m(SUPB, B3, STRONG)),
        ("LAUNCHER__base_plate", "+z", 1, STRONG), ("LAUNCHER__seat_R", "-z", 1, STRONG), ("LAUNCHER__seat_L", "-z", 1, STRONG),
        ("FEED__rail", "-z", 1, SUPB), ("FEED__hopper", "-z", 1, m(SUPB, B5)), ("FEED__hopper_lid", "-z", 1, SUPB),
        ("FEED__saddle", "-z", 1, {}), ("FEED__strap", "-z", 1, {})]),
    ("WHEELS", TYR, WHEEL),
]
RIG = os.path.join(HERE, "out", "rig_v46")
MEDIUM = {"wall_loops": "4", "sparse_infill_density": "20%"}                   # stiff enough by tools/rig_fea.py, 20 % lighter than STRONG
QUICK = {"outer_wall_speed": "120"}                                            # rig: looks do not matter (project default 60)
RIG46 = [
    ("COUPONS (print first)", RIG, [("bell_fit_coupon", "-z", 1, FINE), ("rig46_insert_coupon", "-z", 1, m(STRONG, QUICK))]),
    ("RIG", RIG, [
        ("rig46_deck", "+z", 1, QUICK), ("rig46_saddle", "-z", 2, m(SUPB, MEDIUM, QUICK)), ("rig46_carrier", "-y", 2, m(SUPB, B3, MEDIUM, QUICK)),
        ("rig46_rail", "-z", 1, QUICK), ("rig46_sol_cradle", "-z", 1, QUICK), ("rig46_sol_strap", "-z", 1, m(STRONG, QUICK)),
        ("rig46_stand_15_L", "-y", 1, QUICK), ("rig46_stand_15_R", "+y", 1, QUICK)]),
    ("WHEELS", RIG, [("rig46_hub", "-z", 2, m(SUP, SOLID, FINE)), ("rig46_cap", "-z", 2, {})]),
]
TPU = [("tyre_DR_N24_t1.2_lean45_topkeys", 2), ("tyre_DL_N24_t1.2_lean45_topkeys", 1)]


def load(path, down):
    """Oriented mesh, bbox centre at the origin."""
    t = trimesh.load(path)
    if not t.is_watertight:
        raise SystemExit("not watertight: " + path)
    t.apply_transform(np.vstack([np.c_[ROT[down], np.zeros(3)], [0, 0, 0, 1]]))
    t.apply_translation(-t.bounds.mean(axis=0))
    return t


def margin(cfg):
    """Free space kept round a part (each side)."""
    return max(float(cfg["brim_width"]) if "brim_width" in cfg else 0.0, 8.0 if "enable_support" in cfg else 0.0) + 1.5   # tree supports spread


def pack(items):
    """Max-rects packing (best short side) on as few plates as it finds, biggest first. item: dict with w, h."""
    plates = []
    for it in sorted(items, key=lambda i: -i["w"] * i["h"]):
        spot = None
        for p, free in enumerate(plates + [[(EDGE, EDGE, BED - EDGE, BED - EDGE)]]):
            for x0, y0, x1, y1 in free:
                for turn in (False, True):
                    w, h = (it["h"], it["w"]) if turn else (it["w"], it["h"])
                    if w <= x1 - x0 + 1e-6 and h <= y1 - y0 + 1e-6:
                        s = min(x1 - x0 - w, y1 - y0 - h)
                        if spot is None or s < spot[0]:
                            spot = (s, p, x0, y0, w, h, turn)
            if spot:
                break
        if spot is None:
            raise SystemExit("does not fit the bed: %s" % it["name"])
        _, p, x, y, w, h, turn = spot
        if p == len(plates):
            plates.append([(EDGE, EDGE, BED - EDGE, BED - EDGE)])
        it.update(plate=p, cx=x + w / 2, cy=y + h / 2, turn=turn)
        new = []
        for x0, y0, x1, y1 in plates[p]:
            if x >= x1 or x + w <= x0 or y >= y1 or y + h <= y0:
                new.append((x0, y0, x1, y1))
                continue
            new += [r for r in ((x0, y0, x, y1), (x + w, y0, x1, y1), (x0, y0, x1, y), (x0, y + h, x1, y1))
                    if r[2] - r[0] > 5 and r[3] - r[1] > 5]
        plates[p] = [a for i, a in enumerate(new) if not any(
            j != i and b[0] <= a[0] and b[1] <= a[1] and b[2] >= a[2] and b[3] >= a[3] and (b != a or j < i)
            for j, b in enumerate(new))]
    # centre each plate's content
    for p in range(len(plates)):
        on = [i for i in items if i["plate"] == p]
        ext = [(i["h"], i["w"]) if i["turn"] else (i["w"], i["h"]) for i in on]
        dx = BED / 2 - (min(i["cx"] - e[0] / 2 for i, e in zip(on, ext)) + max(i["cx"] + e[0] / 2 for i, e in zip(on, ext))) / 2
        dy = BED / 2 - (min(i["cy"] - e[1] / 2 for i, e in zip(on, ext)) + max(i["cy"] + e[1] / 2 for i, e in zip(on, ext))) / 2
        for i in on:
            i["cx"] += dx
            i["cy"] += dy
    return len(plates)


def uid():
    return str(uuid.uuid4())


def mesh_xml(t):
    v = "".join('<vertex x="%.5f" y="%.5f" z="%.5f"/>\n' % tuple(p) for p in t.vertices)
    f = "".join('<triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(p) for p in t.faces)
    return "<mesh><vertices>\n%s</vertices><triangles>\n%s</triangles></mesh>" % (v, f)


HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
        'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n')
META = '<metadata key="%s" value="%s"/>'
CT = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>')
REL = '<Relationship Target="%s" Id="rel-%d" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'


def project(groups, path, stl_dir):
    os.makedirs(stl_dir, exist_ok=True)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    items, names, base = [], [], 0
    for gname, src, parts in groups:
        g = []
        for name, down, qty, cfg in parts:
            f = os.path.join(src, name + ".stl")
            shutil.copy2(f, stl_dir)
            t = load(f, down)
            for k in range(qty):
                e = t.extents + 2 * margin(cfg)
                g.append({"name": name + ("_%d" % (k + 1) if qty > 1 else ""), "mesh": t, "cfg": cfg,
                          "w": min(e[0], BED - 2 * EDGE) if t.extents[0] <= BED - 2 else e[0],
                          "h": min(e[1], BED - 2 * EDGE) if t.extents[1] <= BED - 2 else e[1]})
        n = pack(g)
        for i in g:
            i["plate"] += base
        names += [gname + (" %d/%d" % (k + 1, n) if n > 1 else "") for k in range(n)]
        base += n
        items += g
    cols = int(np.ceil(np.sqrt(base)))
    res, build, cfgx, files = "", "", "", {}
    for k, i in enumerate(items):
        oid, pid, t = 2 * k + 2, 2 * k + 1, i["mesh"]
        i["oid"] = oid
        z = t.extents[2] / 2
        fn = "3D/Objects/object_%d.model" % (k + 1)
        files[fn] = HEAD + '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources><object id="%d" p:UUID="%s" type="model">%s</object></resources><build/></model>' % (pid, uid(), mesh_xml(t))
        res += ('<object id="%d" p:UUID="%s" type="model"><components><component p:path="/%s" objectid="%d" p:UUID="%s" '
                'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>\n') % (oid, uid(), fn, pid, uid())
        x, y = i["cx"] + STRIDE * (i["plate"] % cols), i["cy"] - STRIDE * (i["plate"] // cols)
        r = "0 1 0 -1 0 0 0 0 1" if i["turn"] else "1 0 0 0 1 0 0 0 1"
        build += '<item objectid="%d" p:UUID="%s" transform="%s %.4f %.4f %.4f" printable="1"/>\n' % (oid, uid(), r, x, y, z)
        cfgx += '<object id="%d">\n' % oid + META % ("name", i["name"]) + META % ("extruder", 1)
        cfgx += "".join(META % kv for kv in sorted(i["cfg"].items()))
        cfgx += '<part id="%d" subtype="normal_part">' % pid + META % ("name", i["name"]) + META % ("matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1")
        cfgx += "</part>\n</object>\n"
    for p in range(base):
        cfgx += "<plate>\n" + META % ("plater_id", p + 1) + META % ("plater_name", names[p]) + META % ("locked", "false")
        for i in items:
            if i["plate"] == p:
                cfgx += "<model_instance>" + META % ("object_id", i["oid"]) + META % ("instance_id", 0) + META % ("identify_id", 100 + i["oid"]) + "</model_instance>\n"
        cfgx += "</plate>\n"
    with zipfile.ZipFile(TEMPLATE) as z:
        s = json.loads(z.read("Metadata/project_settings.config"))
    for k in PROJECT:
        if k not in s:
            raise SystemExit("setting not in the template: " + k)
    s.update(PROJECT)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS % (REL % ("/3D/3dmodel.model", 1)))
        z.writestr("3D/3dmodel.model", HEAD + '<metadata name="Application">BambuStudio-%s</metadata>\n<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n%s</resources>\n<build p:UUID="%s">\n%s</build>\n</model>' % (s["version"], res, uid(), build))
        z.writestr("3D/_rels/3dmodel.model.rels", RELS % "".join(REL % ("/" + f, n + 1) for n, f in enumerate(files)))
        for f, x in files.items():
            z.writestr(f, x)
        z.writestr("Metadata/project_settings.config", json.dumps(s, indent=1, ensure_ascii=False))
        z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n%s</config>' % cfgx)
    print("%s: %d objects, %d plates" % (path, len(items), base))
    for p in range(base):
        print("  plate %2d %-28s %s" % (p + 1, names[p], ", ".join(i["name"] for i in items if i["plate"] == p)))


def tpu(folder):
    """Plain core 3MF, 3 tyres side by side in their print orientation."""
    os.makedirs(folder, exist_ok=True)
    res = build = ""
    n = 0
    for k, (name, qty) in enumerate(TPU):
        for ext in (".stl", ".step"):
            shutil.copy2(os.path.join(TYR, name + ext), folder)
        t = load(os.path.join(TYR, name + ".stl"), "-z")
        res += '<object id="%d" name="%s" type="model">%s</object>\n' % (k + 1, name, mesh_xml(t))
        for _ in range(qty):
            build += '<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.1f 90 %.4f"/>\n' % (k + 1, 35 + 55 * n, t.extents[2] / 2)
            n += 1
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
    with zipfile.ZipFile(os.path.join(folder, "tyres_TPU95A.3mf"), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS % (REL % ("/3D/3dmodel.model", 1)))
        z.writestr("3D/3dmodel.model", head + "<resources>\n%s</resources>\n<build>\n%s</build>\n</model>" % (res, build))
    print("tyres: %d" % n)


if __name__ == "__main__":
    out, what = sys.argv[1], sys.argv[2:] or ["turret", "rig", "tpu"]
    if "turret" in what:
        project(TURRET, os.path.join(out, "bambu_A1mini", "turret_D3.3mf"), os.path.join(out, "pla_turret"))
    if "rig" in what:
        shutil.copy2(os.path.join(HERE, "out", "bell_fit_coupon.stl"), RIG)
        project(RIG46, os.path.join(out, "bambu_A1mini", "rig_%s.3mf" % os.path.basename(os.path.normpath(out)).split("_")[0]), os.path.join(out, "pla_rig"))
    if "tpu" in what:
        tpu(os.path.join(out, "chalawan3d_tpu"))
