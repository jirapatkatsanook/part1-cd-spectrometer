"""สร้างไฟล์ของหน้า GitHub Pages (docs/) ใหม่:
  docs/optiland_bundle.json  = Optiland (จาก site-packages ที่ติดตั้งในเครื่อง) + โค้ดใน backend/  สำหรับ Pyodide
  docs/snapshot.json         = ค่า default + ผลคำนวณของค่า default (แสดงทันทีระหว่างรอ Pyodide โหลด)
รัน:  python -m backend.build_docs   (จากโฟลเดอร์รากของคลัง หลังแก้โค้ดใน backend/ หรือ docs/index.html ทุกครั้ง)
"""
from __future__ import annotations

import base64
import json
import platform
import warnings
from importlib.metadata import distribution, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
# ส่วนของ Optiland ที่ไม่ใช้ในเบราว์เซอร์ (GUI และฐานข้อมูลดัชนีหักเหที่ไม่ใช่แก้ว) — ตัดออกเพื่อลดขนาด
SKIP_PREFIXES = ("optiland_gui/", "optiland/database/data-nk/main/", "optiland/database/data-nk/organic/",
                 "optiland/database/data-nk/other/", "optiland/database/info/", "optiland/database/doc/")
SKIP_NAMES = ("RECORD",)


def build_bundle() -> dict:
    text, binary = {}, {}
    dist = distribution("optiland")
    for f in dist.files:
        rel = str(f).replace("\\", "/")
        if rel.startswith(SKIP_PREFIXES) or rel.rsplit("/", 1)[-1] in SKIP_NAMES or "__pycache__" in rel:
            continue
        if not (rel.startswith("optiland/") or rel.startswith("optiland-")):
            continue
        data = Path(dist.locate_file(f)).read_bytes()
        try:
            text[rel] = data.decode("utf-8")
        except UnicodeDecodeError:
            binary[rel] = base64.b64encode(data).decode("ascii")
    for p in sorted((ROOT / "backend").glob("*.py")):
        text["backend/" + p.name] = p.read_text(encoding="utf-8")
    return dict(text=text, binary=binary)


def build_snapshot() -> dict:
    from . import params, service
    d = params.defaults_payload()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        R = service.compute({r["key"]: r["default"] for r in d["params"]}, d["lines"], d["check_nm"])
    if not R.get("ok"):
        raise SystemExit("คำนวณค่า default ไม่สำเร็จ: %s" % R.get("errors"))
    R["snapshot_note"] = ("คำนวณไว้ล่วงหน้าด้วย Optiland %s บน CPython %s ด้วยค่า default"
                          % (version("optiland"), platform.python_version()))
    return dict(defaults=d, result=R)


def main():
    DOCS.mkdir(exist_ok=True)
    b = build_bundle()
    (DOCS / "optiland_bundle.json").write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    s = build_snapshot()
    (DOCS / "snapshot.json").write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    r = s["result"]
    print("bundle: %d text + %d binary files" % (len(b["text"]), len(b["binary"])))
    print("checks: S1 %s, S3 %s, range %s, selfcheck %s" % (
        r["unit_check"]["passed"], all(p["pass_S3"] for p in r["peaks"]), r["range_check"]["passed"],
        r["selfcheck"]["passed"]))


if __name__ == "__main__":
    main()
