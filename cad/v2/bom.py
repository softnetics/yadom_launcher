"""BOM of the rev D2 cannon for the viewer: bought parts (matched to the assembly's part names, qty counted
from the model), printed parts (grams from the CAD volume) and the small parts the model does not draw.

Prices: full list prices from docs/order-list-2026-12-18.md / 2026-12-21.md (THB), None = not priced yet.
Links: hardware/BOM.md. "มีแล้ว" = on hand.
"""
from purchased import PLA_DENSITY, PLA_FILL

FILAMENT_THB_PER_G = 0.5      # EST: eSUN PLA+ about 500 THB / kg

# name prefix (after COMPONENT/) -> (label, spec, unit price THB or None, link or shop note)
BOUGHT = [
    ("psu", "Mean Well LRS-150-12", "12 V 12.5 A โครงเปิด 159×97×30", 830, "https://shopee.co.th/product/1680913954/51807462654"),
    ("ac_inlet", "AC-01 ปลั๊ก C14 + สวิตช์ + ฟิวส์", "10 A 250 V snap-in", 80, "https://www.zonemaker.com/product/2982"),
    ("pan_switch", "Micro switch roller (home pan)", "KW12-3 roller lever", 12, "https://www.arduitronics.com/product/3649"),
    ("tilt_switch", "Micro switch roller (home tilt)", "KW12-3 roller lever", 12, "https://www.arduitronics.com/product/3649"),
    ("xiao", "Seeed XIAO ESP32-S3", "MCU", None, "มีแล้ว"),
    ("tmc_", "BIGTREETECH TMC2209", "UART, StallGuard", 254, "https://shopee.co.th/product/388842/5705453032"),
    ("buck5", "Step-down 5 V 5 A (SY8205)", "ไฟ XIAO", 65, "https://www.cybertice.com/product/3794/"),
    ("mosfet", "MOSFET module (XY-MOS)", "สวิตช์ solenoid + diode SS34", 40, "https://www.ortech-online.com/product/1590"),
    ("stepper", "Teco DSH40EX24A (pancake)", "40×40×25, 1.0 A, 0.118 N·m, เพลา Ø5 ปลาย D 6 มม. ตรงเข้า eccentric", None, "มีแล้ว (2 ตัว)"),
    ("ribbon", "สายแบน pan (2×20 AWG + 8×24 AWG เรียงข้าง)", "≈ 0.75 ม. (ดู hardware/HARNESS.md) + ปลอก/kapton", None, "https://shopee.co.th/search?keyword=silicone%20wire%2024awg"),
    ("b6812", "Bearing 6812-2RS", "60×78×10", None, "https://www.lazada.co.th/products/608-2rs-8-22-7-8x22x7-mm-l2280-2rs-i564290441.html"),
    ("b6806", "Bearing 6806-2RS", "30×42×7 (eccentric ×2, trunnion ซ้าย ×1)", 94, "https://shopee.co.th/product/1025445189/24263232626"),
    ("b6804", "Bearing 6804-2RS", "20×32×7 (ปลาย eccentric ใน output hub)", 57, "https://shopee.co.th/product/1025445189/24263232626"),
    ("ring_pin", "Dowel pin Ø4×16", "ring pin (16 ต่อชุด)", 1.8, "https://shopee.co.th/product/175793292/41405848362"),
    ("out_pin", "Dowel pin Ø4×16", "output pin (8 ต่อชุด)", 1.8, "https://shopee.co.th/product/175793292/41405848362"),
    ("counterweight", "เหล็กเพลาขาว Ø30 ตัด 35 มม.", "ถ่วงน้ำหนัก 0.19 kg ใน cascabel", None, "ร้านเหล็ก"),
    ("esc", "ESC SpeedyBee 4-in-1", "Bluejay / bidirectional DShot", None, "มีแล้ว"),
    ("motor_L", "iFlight XING-E Pro 2207 1800KV", "มอเตอร์ล้อยิง", 555, "https://www.fpvthai.com/products/xing-e-pro-2207-1800kv-fpv-motor"),
    ("solenoid", "Solenoid JF-0826B", "12 V 2 A, ระยะชัก 10 มม.", 170, "https://www.arduitronics.com/product/4171"),
]
CHALAWAN = ("tyre_",)          # TPU tyres printed by Chalawan3D, not on our printer

# not drawn in the model: (label, spec, qty, unit price, link)
EXTRA = [
    ("ยาง TPU 95A (พิมพ์ที่ Chalawan3D)", "ล้อละ 1 วง", 2, None, "Chalawan3D"),
    ("Heat-set insert M3×6×5 / M3×3×4", "ทุกจุดยึด", "≈ 90", None, "shop stock"),
    ("Set screw M3×4 (cup point)", "ดันแกนมอเตอร์ให้ D-flat แนบรู eccentric", 2, None, "shop stock"),
    ("Connector JST-XH / Dupont ที่ปลายสายแบน", "ถอดสาย pan ได้โดยไม่รื้อ reducer", "2 ชุด", None, "shop stock"),
    ("Zip tie 2.5 มม. + JST-XH 10 pin ×2", "มัดสายใต้ deck / connector สายแบน", "≈ 20", None, "shop stock"),
    ("สกรู M3×15 หัวจม (ยึด stepper)", "DIN912: เข้าเกลียวมอเตอร์ 4 มม. (รูลึก 4.5)", 8, None, "https://shopee.co.th/product/86478117/27136292731"),
    ("สกรู M3 หัวจม (8-20 มม.) + M3×50", "DIN912", "≈ 90", None, "https://shopee.co.th/product/86478117/27136292731"),
    ("ฟิวส์เซรามิก 5×20 4 A", "AC inlet", 1, 2.6, "https://shopee.co.th/product/755103386/25838259523"),
    ("สายไฟ silicone 20 AWG + 24 AWG", "tilt 5 เส้น + สายใน barrel", "1 ม. ต่อสี", None, "https://shopee.co.th/search?keyword=silicone%20wire%2024awg"),
    ("สาย AC VSF 0.75 mm² + หางปลา", "ในฐาน", "0.5 ม.", None, "ร้านไฟฟ้า"),
    ("สายปลั๊ก IEC C13", "", 1, None, "มีแล้ว"),
]


def match(part):
    if part == "motor_R":
        part = "motor_L"
    for row in BOUGHT:
        if part.startswith(row[0]):
            return row
    return None


def printed_grams(volume_mm3):
    return volume_mm3 * PLA_DENSITY * PLA_FILL * 1000.0


def build(parts):
    """parts: list of (full name 'COMP/part', bought: bool, volume mm^3). Returns BOM dict for the viewer."""
    bought, printed = {}, []
    for name, is_b, vol in parts:
        comp, part = name.split("/", 1)
        if part.startswith("round"):
            continue
        if is_b:
            row = match(part)
            if row is None:
                continue
            key = (row[1], row[2])
            b = bought.setdefault(key, {"label": row[1], "spec": row[2], "price": row[3], "link": row[4],
                                        "qty": 0, "where": set()})
            b["qty"] += 1
            b["where"].add(comp)
        else:
            tpu = part.startswith(CHALAWAN)
            g = 0.0 if tpu else printed_grams(vol)
            printed.append({"comp": comp, "part": part, "grams": round(g, 1), "tpu": tpu})
    brows = []
    for b in bought.values():
        b["where"] = ", ".join(sorted(b["where"]))
        b["total"] = None if b["price"] is None else round(b["price"] * b["qty"], 1)
        brows.append(b)
    brows.sort(key=lambda r: (r["where"], r["label"]))
    grams = sum(p["grams"] for p in printed)
    priced = sum(r["total"] for r in brows if r["total"] is not None)
    unpriced = [r["label"] for r in brows if r["total"] is None]
    return {"bought": brows, "printed": printed, "extra": [dict(zip(("label", "spec", "qty", "price", "link"), e)) for e in EXTRA],
            "grams": round(grams), "filament_thb": round(grams * FILAMENT_THB_PER_G),
            "priced_thb": round(priced), "unpriced": unpriced}
