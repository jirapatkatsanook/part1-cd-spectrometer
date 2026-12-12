# Part 1 CD Spectrometer Simulation

แบบจำลองการติดตามรังสี (ray tracing) ของเครื่องวัดสเปกตรัมแบบท่อที่ใช้เกรตติงจากแผ่น CD-R
สำหรับโครงงาน YSC 2026 **ตอนที่ 1: การสอบเทียบความยาวคลื่น**

แสงเดินจากแหล่งแสง (ไม่มีเลนส์ในท่อหน้า) → slit → เลนส์อะโครแมต → ช่องคิวเวตว่าง (อากาศ) → เกรตติง CD-R → เลนส์กล้อง → เซนเซอร์
รังสีทุกเส้น ทุกตำแหน่ง และทุกพิกเซลคำนวณด้วย Optiland หน้าเว็บมีไว้แสดงผลเท่านั้น
สมการ S1–S7 ใช้เทียบผล ไม่ได้ใช้สร้างผล

## หน้าเว็บ (Web demo)

**https://jirapatkatsanook.github.io/part1-cd-spectrometer/**

ซอร์สโค้ด: https://github.com/jirapatkatsanook/part1-cd-spectrometer

หน้าเว็บรัน Optiland ใน Pyodide (Python ในเบราว์เซอร์) จึงไม่ต้องมีเซิร์ฟเวอร์
- เปิดแล้วจะแสดงผลของค่า default ที่คำนวณไว้ทันที (`docs/snapshot.json`)
- เบราว์เซอร์จะโหลด Pyodide และ Optiland ต่อในพื้นหลัง (ครั้งแรกราว 30–40 MB) เมื่อขึ้นว่า "พร้อม" จึงแก้พารามิเตอร์แล้วกด "คำนวณ" ได้
- ดาวน์โหลดกราฟเป็น PNG และข้อมูลเป็น CSV ได้

## ไลบรารีและเวอร์ชัน (Libraries)

| ไลบรารี | เวอร์ชัน | ใช้ทำอะไร |
|---|---|---|
| Optiland | 0.6.3 | ติดตามรังสีแบบ sequential (เครื่องคำนวณหลัก) |
| NumPy | 2.5.3 (ในเครื่อง) / 2.2.5 (Pyodide) | จัดการข้อมูล, histogram |
| SciPy | 1.18.1 (ในเครื่อง) / 1.14.1 (Pyodide) | `least_squares` สำหรับการสอบเทียบ |
| FastAPI + Uvicorn | 0.166.0 + 0.54.0 | เซิร์ฟเวอร์สำหรับรันในเครื่อง |
| three.js | 0.170.0 | แสดงรังสีสามมิติ (ไม่คำนวณรังสี) |
| Pyodide | 0.29.5 (Python 3.13) | รัน Optiland ในเบราว์เซอร์ (GitHub Pages) |

ผลจาก Pyodide กับ CPython ตรงกันทุกค่าเมื่อใช้ค่า default (ตรวจทั้งตำแหน่งพีค, FWHM และ histogram ทั้ง 4056 พิกเซล)

## วิธีรันในเครื่อง (Run locally)

ต้องใช้ Python 3.11 ขึ้นไป (ทดสอบกับ 3.13)

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

(macOS/Linux ใช้ `source .venv/bin/activate`)

```bash
pip install -r requirements.txt
```

```bash
uvicorn backend.app:app --port 8000
```

เปิด http://localhost:8000 (รันจากโฟลเดอร์รากของคลัง) หน้าเว็บเดียวกับใน `docs/` จะใช้เซิร์ฟเวอร์ FastAPI คำนวณแทน Pyodide

ทดลองหน้า Pyodide ในเครื่องได้ด้วย (ต้องต่ออินเทอร์เน็ตเพื่อโหลด Pyodide และ three.js จาก cdn.jsdelivr.net):

```bash
python -m http.server 8080 --directory docs
```

หลังแก้โค้ดใน `backend/` หรือ `docs/index.html` ให้สร้างไฟล์ของหน้าเว็บใหม่:

```bash
python -m backend.build_docs
```

## โครงสร้างคลัง (Repository layout)

| ที่อยู่ | หน้าที่ |
|---|---|
| `backend/params.py` | ตารางพารามิเตอร์และค่า default ทั้งหมด (แสดงบนหน้าเว็บ) และการตรวจช่วงค่า |
| `backend/optics_model.py` | สร้างระบบใน Optiland ทีละพื้นผิว, สร้างชุดรังสี, แปลงจุดตกเป็นพิกเซล |
| `backend/analysis.py` | ตรวจหน่วย, ปลายทางรังสีทุกอันดับ, ภาพบนเซนเซอร์ (histogram 1 px), FWHM, การสอบเทียบ + LOO RMSE, ความไว |
| `backend/equations.py` | สมการ S1–S7 (ใช้เทียบเท่านั้น) |
| `backend/selfcheck.py` | ตรวจว่าไม่มีตัวเลขผลลัพธ์ฝังในโค้ด |
| `backend/service.py` | ตรวจค่า → คำนวณ → ตรวจตัวเอง (ใช้ร่วมกันทั้ง FastAPI และ Pyodide) |
| `backend/app.py` | FastAPI: `GET /api/defaults`, `POST /api/compute` และเสิร์ฟ `docs/index.html` |
| `backend/pyodide_entry.py`, `backend/pyodide_stubs.py` | จุดเข้าใช้งานใน Pyodide และโมดูลแทนที่ (numba, vtk, matplotlib …) ที่ Optiland import แต่ไม่ได้ใช้คำนวณ |
| `backend/build_docs.py` | สร้าง `docs/optiland_bundle.json` และ `docs/snapshot.json` |
| `docs/index.html` | หน้าเว็บไฟล์เดียว (ใช้ทั้ง GitHub Pages และเซิร์ฟเวอร์ในเครื่อง) |
| `docs/optiland_bundle.json` | ซอร์สโค้ด Optiland 0.6.3 (ตัด GUI และฐานข้อมูลที่ไม่ใช่แก้วออก) + `backend/` สำหรับ Pyodide |
| `docs/snapshot.json` | ค่า default และผลคำนวณของค่า default |

## สิ่งที่แบบจำลองคำนวณ

- **การตรวจ 4 ข้อ:** มุมจาก Optiland ตรงกับ S1 (≤ 0.001°), พิกเซลต่างจาก S3 ≤ 5 px, ช่วง 400–700 nm อยู่บนเซนเซอร์ครบ, ไม่มีผลลัพธ์ฝังในโค้ด
- **ชุดรังสีสองชุด:** ชุดภาพ (แหล่งแสง → กริดบน slit) ใช้หาพีคและ FWHM ส่วนชุดตรวจ (ยิงจาก slit เต็มรูรับแสงอะโครแมต) ใช้ดูการบังและการชนผนังของทุกอันดับ
- **ภาพบนเซนเซอร์:** histogram ช่องละ 1 px ของจุดตกที่ Optiland คำนวณ รวมทุกแถว ไม่ปรับเรียบ แกนบนเป็นความยาวคลื่นจาก S7
- **การสอบเทียบ:** fit θc และ F ด้วย `scipy.optimize.least_squares` และรายงาน leave-one-out RMSE
  ถ้ายังไม่กรอกพิกเซลที่วัดจริง จะแสดง "ยังไม่มีข้อมูลวัด" โดยไม่สร้างข้อมูลสมมติ
- **ความไว:** ตำแหน่งพีคเมื่อ d และ θc เปลี่ยน

## ข้อจำกัด (Limitations)

1. **ค่าเลนส์อะโครแมตมาจาก AC254-050-A** (R1 33.3, R2 −22.0, R3 −291.1 mm, CT 9.0/2.5 mm, แก้ว N-BAF10/SF10)
   ค่าเหล่านี้กรอกจากความรู้เดิม ยังไม่ได้ตรวจกับ datasheet ฉบับจริง (ให้ EFL ≈ 50.15 mm ใน Optiland) แก้ได้บนหน้าเว็บ
2. **เลนส์กล้องเป็นเลนส์ paraxial (เลนส์บางอุดมคติ, f = 25 mm)** ไม่มีความคลาดของเลนส์กล้องจริง
3. **ผนังท่อตัดสินจากพิกัดรังสี:** Optiland เป็นแบบ sequential ไม่มีผนังท่อ แบบจำลองจึงตัดสินว่ารังสีชนผนังโดยเทียบพิกัดบนส่วนเส้นตรงระหว่างจุดตัดพื้นผิวที่ Optiland คำนวณกับรัศมีท่อ (ขอบชิปเซนเซอร์ตรวจแบบเดียวกัน)
4. สมการ S5 ไม่รวมกำลังขยายเชิงมุมของเกรตติง (1/cos θm) จึงแคบกว่า FWHM จาก Optiland ราว 5–9 %

## สัญญาอนุญาต (License)

MIT — ดู [LICENSE](LICENSE)
