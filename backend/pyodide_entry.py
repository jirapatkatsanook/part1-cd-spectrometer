"""ใช้เฉพาะในหน้าเว็บที่รัน Pyodide ในเบราว์เซอร์ (docs/ บน GitHub Pages): ติดตั้งตัวแทนโมดูลวาดรูป/JIT แล้วเรียก service.compute"""
import json

from . import pyodide_stubs

pyodide_stubs.install()
import optiland.optic  # noqa: E402,F401

pyodide_stubs.use_numpy_array_path()

from . import params, service  # noqa: E402


def defaults_json():
    return json.dumps(params.defaults_payload(), ensure_ascii=False)


def compute_json(req_json):
    req = json.loads(req_json)
    return json.dumps(service.compute(req.get("values"), req.get("lines"), req.get("check_nm")), ensure_ascii=False)
