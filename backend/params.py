"""ตารางพารามิเตอร์ (หัวข้อ 3) — ค่า default ทุกค่าอยู่ที่นี่ที่เดียว และถูกส่งไปแสดงบนหน้าเว็บผ่าน /api/defaults
หน่วยที่แสดง (unit) คือหน่วยที่ผู้ใช้กรอก; การแปลงเป็น mm / µm / rad ทำใน units.py
"""
from __future__ import annotations

import copy

# แต่ละแถว: key, group, name, value(default), unit, note, kind, min, max
_P = []


def _row(key, group, name, value, unit, note="", kind="number", vmin=None, vmax=None, options=None):
    _P.append(dict(key=key, group=group, name=name, default=value, unit=unit, note=note,
                   kind=kind, min=vmin, max=vmax, options=options))


G = "เกรตติง"
_row("d_um", G, "d ระยะห่างร่อง", 1.600, "µm", "แผ่นซีดี", vmin=0.3, vmax=10)
_row("m", G, "m อันดับที่ใช้วัด", 1, "–", "อันดับที่ใช้สร้างภาพ/พีค", kind="int", vmin=-3, vmax=3)
_row("theta_i_deg", G, "θi มุมตกกระทบ", 0.0, "°", "ตั้งฉาก แบบส่องผ่าน (หมุนแผ่นเกรตติงรอบแกน y)", vmin=-30, vmax=30)
_row("grating_size_mm", G, "ขนาดชิ้นเกรตติง (กว้าง = สูง)", 28.0, "mm", "28 × 28 mm", vmin=5, vmax=60)
_row("grating_thk_mm", G, "ความหนาเกรตติง", 1.2, "mm", "ร่องอยู่ที่ผิวด้านหลัง (ด้านกล้อง)", vmin=0.1, vmax=5)
_row("n_pc", G, "n พอลิคาร์บอเนต", 1.585, "–", "ถือว่าไม่มีการกระจายตัว (ค่าคงที่)", vmin=1.0, vmax=2.0)

G = "ช่องแคบ"
_row("w_um", G, "w ความกว้าง", 50.0, "µm", "ตอนที่ 1 (การสอบเทียบความยาวคลื่น)", vmin=1, vmax=2000)
_row("h_mm", G, "h ความสูง", 3.0, "mm", "", vmin=0.05, vmax=20)

G = "แหล่งแสง (ตอนที่ 1: ไม่มีเลนส์ในท่อหน้า)"
_row("src_z_mm", G, "ตำแหน่งแหล่งแสง", -80.0, "mm", "ปลายท่อหน้า วัดจากระนาบ slit", vmin=-1000, vmax=-1)
_row("src_dia_mm", G, "Ø ส่วนเปล่งแสงของแหล่งแสง", 0.0, "mm",
     "0 = จุดบนแกน (ไม่ทราบขนาดจริง); กรอกขนาดจริงของหลอดถ้าทราบ", vmin=0, vmax=40)
_row("src_rings", G, "จำนวนวงของจุดบนแหล่งแสง (เมื่อ Ø > 0)", 3, "วง", "จุดทั้งหมด = 1 + 3n(n+1)", kind="int", vmin=1, vmax=10)

G = "การสุ่มรังสี"
_row("img_nx", G, "ภาพเซนเซอร์: จุดบน slit ตามความกว้าง", 161, "จุด",
     "ต้องหนาแน่นพอให้ histogram 1 px มีหลายรังสีต่อช่อง (ภาพ slit กว้างประมาณ 16 px)", kind="int", vmin=5, vmax=2001)
_row("img_ny", G, "ภาพเซนเซอร์: จุดบน slit ตามความสูง", 21, "จุด", "", kind="int", vmin=3, vmax=401)
_row("chk_nx", G, "ชุดตรวจเต็มรูรับแสง: จุดบน slit ตามความกว้าง", 7, "จุด", "ขั้นต่ำ 5 (ข้อ 5.4)", kind="int", vmin=5, vmax=61)
_row("chk_ny", G, "ชุดตรวจเต็มรูรับแสง: จุดบน slit ตามความสูง", 5, "จุด", "ขั้นต่ำ 5 (ข้อ 5.4)", kind="int", vmin=5, vmax=41)
_row("pupil_n", G, "ชุดตรวจเต็มรูรับแสง: ทิศต่อจุด (กริด n × n ในวงกลม)", 9, "–",
     "เล็งให้เต็มรูรับแสงอะโครแมต (กรณีเลวร้ายสุด)", kind="int", vmin=3, vmax=21)

G = "เลนส์ทำลำแสงขนาน: อะโครแมต"
SRC = ("ค่า default ตาม datasheet Thorlabs AC254-050-A รุ่นแก้ว N-BAF10/SF10 (เขียนจากความรู้เดิม "
       "ตรวจออนไลน์ไม่ได้เพราะเครือข่ายเข้า thorlabs.com ไม่ได้ — โปรดเทียบกับ datasheet) "
       "Optiland 0.6.3 ไม่มี catalog ของ Thorlabs จึงกรอกเป็นพารามิเตอร์")
_row("f_col_mm", G, "f_col", 50.0, "mm", "ใช้ในสมการ S4–S7 เท่านั้น; Optiland ใช้ R/CT/แก้ว", vmin=5, vmax=500)
_row("ach_dia_mm", G, "เส้นผ่านศูนย์กลาง", 25.30, "mm", "วัดจริง (ใช้เป็นรูรับแสงของเลนส์)", vmin=5, vmax=60)
_row("ach_edge_mm", G, "ความหนาขอบ (วัดจริง)", 10.0, "mm", "แสดงเทียบกับค่าที่คำนวณจาก prescription", vmin=0.5, vmax=30)
_row("ach_R1_mm", G, "R1 (ด้านนูน ครอน)", 33.3, "mm", SRC, vmin=-1e4, vmax=1e4)
_row("ach_R2_mm", G, "R2 (ผิวติดกาว)", -22.0, "mm", "AC254-050-A", vmin=-1e4, vmax=1e4)
_row("ach_R3_mm", G, "R3 (ด้านแบนกว่า ฟลินต์)", -291.1, "mm", "AC254-050-A", vmin=-1e5, vmax=1e5)
_row("ach_CT1_mm", G, "CT1 (ครอน)", 9.0, "mm", "AC254-050-A", vmin=0.5, vmax=30)
_row("ach_CT2_mm", G, "CT2 (ฟลินต์)", 2.5, "mm", "AC254-050-A", vmin=0.5, vmax=30)
_row("ach_glass1", G, "แก้วชิ้นที่ 1 (ครอน)", "N-BAF10", "ชื่อแก้ว", "จากฐานข้อมูลแก้วของ Optiland", kind="text")
_row("ach_glass2", G, "แก้วชิ้นที่ 2 (ฟลินต์)", "SF10", "ชื่อแก้ว", "รุ่นใหม่ของ Thorlabs ใช้ N-SF6HT (ค่า R ต่างเล็กน้อย)", kind="text")
_row("ach_flat_to_slit", G, "ทิศ: ด้านแบนกว่า (R3) หันเข้าหา slit", 1, "เปิด/ปิด", "1 = หันเข้าหา slit (ตามโจทย์)", kind="bool")

G = "ระยะตามแกนหลัก (วัดจากระนาบ slit)"
_row("z_ach_mm", G, "slit → กึ่งกลางอะโครแมต", 50.0, "mm", "กึ่งกลาง = กลางความหนารวม CT1+CT2", vmin=5, vmax=500)
_row("ach_to_grat_mm", G, "อะโครแมต → เกรตติง", 38.8, "mm",
     "ถึงกึ่งกลางความหนาของแผ่นเกรตติง (จุดหมุนกล้อง); ช่องคิวเวตว่าง แสงเดินในอากาศ", vmin=5, vmax=300)
_row("tube_dia_mm", G, "รูในท่อหลัก Ø", 26.6, "mm", "ใช้ตรวจว่ารังสีชนผนัง (slit → เกรตติง)", vmin=5, vmax=100)

G = "กล้อง"
_row("theta_c_deg", G, "มุมแกนกล้อง θc", 20.00, "°", "ท่อที่พิมพ์จริง (ค่าจาก S2 แสดงในผล)", vmin=0, vmax=60)
_row("grat_to_cam_mm", G, "เกรตติง → หน้าเลนส์กล้อง (ตามแกนกล้อง)", 10.0, "mm", "", vmin=0.5, vmax=100)
_row("F_mm", G, "เลนส์กล้อง f (paraxial)", 25.0, "mm", "Optiland surface_type=\"paraxial\"", vmin=1, vmax=200)
_row("fnum", G, "f-number", 1.4, "–", "รูรับแสง = f / N", vmin=0.5, vmax=32)
_row("Nx", G, "จำนวนพิกเซลแนว x", 4056, "พิกเซล", "", kind="int", vmin=10, vmax=20000)
_row("Ny", G, "จำนวนพิกเซลแนว y", 3040, "พิกเซล", "", kind="int", vmin=10, vmax=20000)
_row("p_um", G, "p ขนาดพิกเซล", 1.55, "µm", "", vmin=0.1, vmax=50)
_row("xc_px", G, "xc", 2028, "พิกเซล", "พิกเซลที่แกนกล้องตัดเซนเซอร์ (แนว x)", vmin=0, vmax=20000)
_row("yc_px", G, "yc", 1520, "พิกเซล", "พิกเซลที่แกนกล้องตัดเซนเซอร์ (แนว y)", vmin=0, vmax=20000)
_row("cam_tube1_dia_mm", G, "รูในท่อกล้องช่วงแรก Ø", 30.0, "mm", "", vmin=1, vmax=100)
_row("cam_tube1_len_mm", G, "ความยาวช่วงแรก", 10.0, "mm", "0–10 mm ตามแกนกล้อง", vmin=0, vmax=100)
_row("cam_tube2_dia_mm", G, "รูในท่อกล้องช่วงถัดไป Ø", 36.2, "mm", "", vmin=1, vmax=100)

G = "ช่วงความยาวคลื่นและการวิเคราะห์"
_row("lam1_nm", G, "λ1 ขอบล่าง", 400.0, "nm", "", vmin=200, vmax=2000)
_row("lam2_nm", G, "λ2 ขอบบน", 700.0, "nm", "", vmin=200, vmax=2000)
_row("sens_d_min_um", G, "ความไว: d ต่ำสุด", 1.55, "µm", "", vmin=0.3, vmax=10)
_row("sens_d_max_um", G, "ความไว: d สูงสุด", 1.65, "µm", "", vmin=0.3, vmax=10)
_row("sens_dtheta_deg", G, "ความไว: θc ±", 1.0, "°", "", vmin=0, vmax=10)
_row("sens_steps", G, "ความไว: จำนวนขั้น", 5, "–", "", kind="int", vmin=3, vmax=21)

PARAMS = _P

DEFAULT_LINES = [
    dict(label="Hg", nm=404.66, measured_px=None, use_fit=True),
    dict(label="Hg", nm=435.83, measured_px=None, use_fit=True),
    dict(label="Hg", nm=546.07, measured_px=None, use_fit=True),
    dict(label="Tb", nm=487.7, measured_px=None, use_fit=False),
    dict(label="Eu", nm=611.6, measured_px=None, use_fit=False),
    dict(label="เลเซอร์เขียว", nm=532.0, measured_px=None, use_fit=False),
]
DEFAULT_CHECK_NM = dict(key="check_nm", value=546.07)  # λ สำหรับข้อ 5.3 (แก้ได้บนหน้าเว็บ)


def defaults_payload():
    return dict(params=copy.deepcopy(PARAMS), lines=copy.deepcopy(DEFAULT_LINES),
                check_nm=DEFAULT_CHECK_NM["value"])


def OM_HALF_LENS(p):
    """ครึ่งหนึ่งของความหนารวมอะโครแมต (mm) ใช้ตรวจว่าเกรตติงไม่ทับเลนส์"""
    return 0.5 * (p["ach_CT1_mm"] + p["ach_CT2_mm"])


def validate(values: dict, lines: list):
    """5.1 อ่านพารามิเตอร์ ตรวจชนิด หน่วย และช่วงค่า คืน (ค่าที่ใช้ได้, errors, warnings)"""
    errors, warnings, out = [], [], {}
    for r in PARAMS:
        k = r["key"]
        v = values.get(k, r["default"])
        try:
            if r["kind"] in ("number",):
                v = float(v)
            elif r["kind"] in ("int", "select", "bool"):
                v = int(round(float(v)))
            else:
                v = str(v).strip()
        except (TypeError, ValueError):
            errors.append(f"{r['name']}: ค่า '{values.get(k)}' ไม่ใช่ตัวเลข")
            continue
        if r["kind"] in ("number", "int") and r["min"] is not None:
            if not (r["min"] <= v <= r["max"]):
                errors.append(f"{r['name']} = {v} {r['unit']} อยู่นอกช่วงที่สมเหตุสมผล [{r['min']}, {r['max']}]")
        out[k] = v
    if not errors:
        if out["lam1_nm"] >= out["lam2_nm"]:
            errors.append("λ1 ต้องน้อยกว่า λ2")
        if out["m"] == 0:
            errors.append("อันดับ m ที่ใช้วัดต้องไม่เป็น 0")
        if abs(out["lam2_nm"] * 1e-3 / out["d_um"]) >= 1:
            errors.append("λ2/d ≥ 1: อันดับ 1 ไม่มีอยู่จริงที่ λ2")
        if out["sens_d_min_um"] >= out["sens_d_max_um"]:
            errors.append("ความไว: d ต่ำสุดต้องน้อยกว่า d สูงสุด")
        if out["ach_to_grat_mm"] <= OM_HALF_LENS(out):
            warnings.append("เกรตติงอยู่ชิด/ทับอะโครแมต — ตรวจระยะ")
    clean_lines = []
    for i, ln in enumerate(lines or []):
        try:
            nm = float(ln.get("nm"))
        except (TypeError, ValueError):
            errors.append(f"เส้นที่ {i+1}: λ ไม่ใช่ตัวเลข")
            continue
        if not (100 <= nm <= 2000):
            errors.append(f"เส้นที่ {i+1}: λ = {nm} nm อยู่นอกช่วง 100–2000 nm")
        mp = ln.get("measured_px")
        if mp in ("", None):
            mp = None
        else:
            try:
                mp = float(mp)
            except (TypeError, ValueError):
                errors.append(f"เส้นที่ {i+1}: พิกเซลที่วัดได้ไม่ใช่ตัวเลข")
                mp = None
        clean_lines.append(dict(label=str(ln.get("label", "")), nm=nm, measured_px=mp,
                                use_fit=bool(ln.get("use_fit", False))))
    if not clean_lines:
        errors.append("ต้องมีความยาวคลื่นอย่างน้อย 1 เส้น")
    return out, clean_lines, errors, warnings
