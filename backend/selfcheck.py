"""5.10 ตรวจตัวเอง: ค้นโค้ดทุกไฟล์ (Python + JavaScript ในหน้าเว็บ) ว่าไม่มีตัวเลขผลลัพธ์ฝังไว้
วิธี: (1) ดึงค่าคงที่ตัวเลขทุกตัวจากโค้ด (Python ใช้ ast, JS ใช้ regex)
      (2) เทียบกับตัวเลขผลลัพธ์ทุกตัวที่เพิ่งคำนวณ (ตำแหน่งพีค, chief ray, FWHM, มุม, ค่าการสอบเทียบ, A)
      ถ้าตัวใดตรงกันภายในค่าคลาดเคลื่อนสัมพัทธ์เล็กมาก ถือว่า "ไม่ผ่าน"
      (3) แสดงรายการค่าคงที่ที่ไม่ใช่ค่าพื้นฐานในไฟล์คำนวณ เพื่อให้ตรวจด้วยตาได้
"""
from __future__ import annotations

import ast
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY_FILES = ["backend/analysis.py", "backend/optics_model.py", "backend/equations.py", "backend/units.py",
            "backend/service.py", "backend/pyodide_stubs.py", "backend/pyodide_entry.py",
            "backend/app.py", "backend/params.py"]
JS_FILE = "docs/index.html"
TRIVIAL = {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 10.0, 100.0, 1000.0, 0.5, -1.0, 180.0}
REL_TOL = 1e-5


def py_literals(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            out.append((float(node.value), node.lineno))
    return out


def js_literals(path):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"<script type=\"module\">(.*)</script>", text, re.S)
    code = m.group(1) if m else ""
    start = text[: m.start(1)].count("\n") + 1 if m else 1
    out = []
    for i, line in enumerate(code.split("\n")):
        for t in re.findall(r"(?<![\w.#])(\d+\.\d+|\d+)(?![\w])", line):
            out.append((float(t), start + i))
    return out


def result_numbers(R):
    vals = []
    for p in R.get("peaks", []):
        for k in ("centroid_px", "chief_px", "fwhm_px", "fwhm_nm", "height_px", "theta_optiland_chief_deg",
                  "disp_nm_per_px", "full_width_px"):
            vals.append((f"peaks[{p['lam_nm']}].{k}", p.get(k)))
    for i, v in enumerate(R.get("sweep", {}).get("px", [])):
        vals.append((f"sweep.px[{i}]", v))
    uc = R.get("unit_check", {})
    vals.append(("unit_check.theta_optiland_deg", uc.get("theta_optiland_deg")))
    for key in ("calibration", "calibration_model_test"):
        c = R.get(key, {})
        vals += [(f"{key}.theta_c_deg", c.get("theta_c_deg")), (f"{key}.F_mm", c.get("F_mm"))]
    for z in R.get("zooms", []):
        vals += [(f"zooms[{z['lam_nm']}].xl", z.get("xl")), (f"zooms[{z['lam_nm']}].xr", z.get("xr"))]
    for o in R.get("orders", []):
        vals.append((f"orders[{o.get('set')},{o['order']},{o['lam_nm']}].px_mean", o.get("px_mean")))
    out = []
    for name, v in vals:
        if v is None:
            continue
        v = float(v)
        if math.isfinite(v) and v not in TRIVIAL and abs(v) > 1e-9:
            out.append((name, v))
    return out


def run(R):
    lits = []
    files = []
    for f in PY_FILES:
        p = ROOT / f
        if p.exists():
            L = py_literals(p)
            files.append(dict(file=f, n_literals=len(L)))
            lits += [(v, f, ln) for v, ln in L]
    pj = ROOT / JS_FILE
    if pj.exists():
        L = js_literals(pj)
        files.append(dict(file=JS_FILE, n_literals=len(L)))
        lits += [(v, JS_FILE, ln) for v, ln in L]
    res = result_numbers(R)
    hits = []
    for name, v in res:
        for lv, f, ln in lits:
            if lv in TRIVIAL:
                continue
            if abs(lv - v) <= REL_TOL * abs(v):
                hits.append(dict(result=name, value=v, literal=lv, file=f, line=ln))
    nontriv = [dict(value=v, file=f, line=ln) for v, f, ln in lits
               if v not in TRIVIAL and f in ("backend/analysis.py", "backend/optics_model.py")]
    return dict(passed=len(hits) == 0, n_results_checked=len(res), n_literals=len(lits), files=files,
                matches=hits[:50], constants_in_compute_files=nontriv,
                method="เทียบตัวเลขผลลัพธ์ทุกตัวกับค่าคงที่ทุกตัวในโค้ด (ค่าคลาดเคลื่อนสัมพัทธ์ ≤ 1e-5)")
