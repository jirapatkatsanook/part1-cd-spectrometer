"""สร้างระบบใน Optiland ทีละพื้นผิว (ข้อ 5.2) และติดตามรังสี
แกนพิกัด (หัวข้อ 4): z = แกนแสงหลัก (z = 0 ที่ระนาบ slit), x = ทิศกระจายสี, y = ความสูง slit
กล้องหมุนรอบแกน y ที่จุดกึ่งกลางเกรตติงไปทาง +x  (Optiland: ry > 0 หมุนแกน z ไปทาง +x ตรวจแล้ว)

ทุกตำแหน่งและทิศของรังสีมาจาก Optiland (Optic.surfaces.trace) ไฟล์นี้มีเพียง
(1) การวางพื้นผิว (2) การสร้างจุดเริ่ม/ทิศเริ่มของรังสี (3) การแปลงพิกัดโลก → พิกัดเซนเซอร์ของจุดที่ Optiland ให้มา
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
from optiland.materials import IdealMaterial, Material
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture, RectangularAperture
from optiland.rays import RealRays

from . import units as U

warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

HALF = 0.5


def rot_y(a, v):
    """หมุนเวกเตอร์ (x, y, z) รอบแกน y ด้วยมุม a (เรเดียน) แบบเดียวกับ Optiland ry"""
    x, y, z = v
    return np.array([x * np.cos(a) + z * np.sin(a), y, -x * np.sin(a) + z * np.cos(a)])


@dataclass
class SurfInfo:
    idx: int
    name: str
    kind: str
    pos: np.ndarray
    ry: float = 0.0
    radius: float = np.inf
    material: str = "air"
    n_ref: float = 1.0
    aperture: str = "–"
    role: str = ""          # source | slit | ach1..3 | grating_front | grating_rear | cam_lens | sensor
    draw: dict = field(default_factory=dict)


class System:
    """ห่อ Optic ของ Optiland พร้อมข้อมูลพื้นผิวสำหรับตาราง/การวาด"""

    def __init__(self):
        self.optic = Optic()
        self.info: list[SurfInfo] = []

    def add(self, name, kind, pos, role="", ry=0.0, radius=np.inf, material=None, mat_label="air",
            n_ref=1.0, aperture=None, ap_label="–", draw=None, **kw):
        idx = len(self.info)
        args = dict(index=idx, x=float(pos[0]), y=float(pos[1]), z=float(pos[2]), comment=name)
        if ry:
            args["ry"] = float(ry)
        if np.isfinite(radius):
            args["radius"] = float(radius)
        if material is not None:
            args["material"] = material
        if aperture is not None:
            args["aperture"] = aperture
        args.update(kw)
        self.optic.surfaces.add(**args)
        self.info.append(SurfInfo(idx, name, kind, np.asarray(pos, float), ry, radius, mat_label, n_ref,
                                  ap_label, role, draw or {}))
        return idx

    def finalize(self, wl_um):
        o = self.optic
        o.set_aperture("EPD", 1.0)
        o.fields.set_type("angle")
        o.fields.add(y=0)
        o.wavelengths.add(float(wl_um), is_primary=True)

    def role(self, r):
        for s in self.info:
            if s.role == r:
                return s.idx
        return None

    def trace(self, x, y, z, L, M, N, wl_um):
        """ติดตามรังสีด้วย Optiland คืนอาร์เรย์ (n_surface, n_ray) ของ x y z L M N intensity"""
        n = len(x)
        wl = np.broadcast_to(np.asarray(wl_um, float), (n,)).copy()
        rays = RealRays(x=np.asarray(x, float), y=np.asarray(y, float), z=np.asarray(z, float),
                        L=np.asarray(L, float), M=np.asarray(M, float), N=np.asarray(N, float),
                        intensity=np.ones(n), wavelength=wl)
        sg = self.optic.surfaces
        sg.trace(rays)
        return dict(x=np.array(sg.x), y=np.array(sg.y), z=np.array(sg.z), L=np.array(sg.L),
                    M=np.array(sg.M), N=np.array(sg.N), I=np.array(sg.intensity))


def material_n(mat, wl_um):
    try:
        return float(np.ravel(mat.n(wl_um))[0])
    except Exception:  # noqa: BLE001
        return float("nan")


def lens_profile(R, r_max, nseg=24):
    """ส่วนโค้ง (r, sag) ของผิวทรงกลม สำหรับวาดเท่านั้น (เท่ากับ sag ของ Optiland standard geometry)"""
    r = np.linspace(0, r_max, nseg)
    if not np.isfinite(R):
        return r.tolist(), np.zeros_like(r).tolist()
    s = R - np.sign(R) * np.sqrt(np.maximum(R * R - r * r, 0))
    return r.tolist(), s.tolist()


def geometry(P):
    """ตำแหน่งหลักของระบบ (mm, rad) จากพารามิเตอร์"""
    g = dict()
    g["z_ach"] = P["z_ach_mm"]
    g["z_g"] = P["z_ach_mm"] + P["ach_to_grat_mm"]
    g["alpha"] = -U.rad(P["theta_i_deg"])  # การหมุนแผ่นเกรตติง: θi = −α (ดู README)
    g["pivot"] = np.array([0.0, 0.0, g["z_g"]])
    return g


def build_main(P, order, start="source", d_um=None, theta_c_deg=None, wl_ref_um=0.55):
    """ระบบหลักของตอนที่ 1 (ช่องคิวเวตว่าง แสงเดินในอากาศ):
    [แหล่งแสง →] slit → อะโครแมต → เกรตติง → เลนส์กล้อง → เซนเซอร์
    start = 'source': ผิววัตถุอยู่ที่แหล่งแสง (z = src_z) และระนาบ slit เป็นรูรับแสงสี่เหลี่ยม w × h
            ใช้สร้างภาพบนเซนเซอร์ (รังสีที่ผ่าน slit มาจากแหล่งแสงจริง)
    start = 'slit'  : ผิววัตถุอยู่ที่ระนาบ slit ใช้กับชุดตรวจเต็มรูรับแสงและ chief ray
    """
    d_um = P["d_um"] if d_um is None else d_um
    th_c = U.rad(P["theta_c_deg"] if theta_c_deg is None else theta_c_deg)
    g = geometry(P)
    S = System()
    w, h = U.um_to_mm(P["w_um"]), P["h_mm"]
    slit_draw = dict(type="rect", w=w, h=h)
    if start == "source":
        S.add("แหล่งแสง (วัตถุ)", "object", [0, 0, P["src_z_mm"]], role="source",
              draw=dict(type="disc", r=max(HALF * P["src_dia_mm"], HALF)))
        S.add("ระนาบ slit (ช่องแคบ)", "plane", [0, 0, 0], role="slit",
              aperture=RectangularAperture(-HALF * w, HALF * w, -HALF * h, HALF * h),
              ap_label=f"{w * 1000:.0f} µm × {h:.2f} mm", draw=slit_draw)
    else:
        S.add("ระนาบ slit (วัตถุ)", "object", [0, 0, 0], role="slit", draw=slit_draw)

    # --- อะโครแมต (ตามโจทย์: ด้านแบนกว่าหันเข้าหา slit) ---
    ct1, ct2 = P["ach_CT1_mm"], P["ach_CT2_mm"]
    m1, m2 = Material(P["ach_glass1"]), Material(P["ach_glass2"])
    r_ap = HALF * P["ach_dia_mm"]
    z0 = g["z_ach"] - HALF * (ct1 + ct2)
    if P["ach_flat_to_slit"]:
        surfs = [(-P["ach_R3_mm"], m2, P["ach_glass2"], ct2), (-P["ach_R2_mm"], m1, P["ach_glass1"], ct1),
                 (-P["ach_R1_mm"], None, "air", None)]
    else:
        surfs = [(P["ach_R1_mm"], m1, P["ach_glass1"], ct1), (P["ach_R2_mm"], m2, P["ach_glass2"], ct2),
                 (P["ach_R3_mm"], None, "air", None)]
    z = z0
    for k, (R, mat, lab, t) in enumerate(surfs):
        rr, ss = lens_profile(R, r_ap)
        S.add(f"อะโครแมต ผิว {k + 1}", "standard", [0, 0, z], role=f"ach{k + 1}", radius=R, material=mat,
              mat_label=lab, n_ref=material_n(mat, wl_ref_um) if mat is not None else 1.0,
              aperture=RadialAperture(r_ap), ap_label=f"Ø{2 * r_ap:.2f}",
              draw=dict(type="lens_surface", r=rr, sag=ss))
        if t is not None:
            z += t

    # --- เกรตติง (แผ่นพอลิคาร์บอเนต ร่องอยู่ผิวหลัง) ---
    a = g["alpha"]
    half_t = HALF * P["grating_thk_mm"]
    half_s = HALF * P["grating_size_mm"]
    pc = IdealMaterial(n=P["n_pc"])
    S.add("เกรตติง ผิวหน้า", "plane", g["pivot"] + rot_y(a, [0, 0, -half_t]), role="grating_front", ry=a,
          material=pc, mat_label="พอลิคาร์บอเนต", n_ref=P["n_pc"],
          aperture=RectangularAperture(-half_s, half_s, -half_s, half_s),
          ap_label=f"{2 * half_s:.1f}×{2 * half_s:.1f}")
    S.add(f"เกรตติง ผิวหลัง (ร่อง d={d_um:.4f} µm, m={order:+d})", "grating",
          g["pivot"] + rot_y(a, [0, 0, half_t]), role="grating_rear", ry=a,
          surface_type="grating", grating_order=int(order), grating_period=float(d_um),
          groove_orientation_angle=float(U.rad(-90.0)),  # เวกเตอร์เกรตติงตามแกน x (กระจายสีแนว x)
          aperture=RectangularAperture(-half_s, half_s, -half_s, half_s),
          ap_label=f"{2 * half_s:.1f}×{2 * half_s:.1f}",
          draw=dict(type="box", w=2 * half_s, h=2 * half_s, t=P["grating_thk_mm"], ry=a,
                    center=g["pivot"].tolist()))

    # --- กล้อง ---
    axis = rot_y(th_c, [0, 0, 1])
    lens_pos = g["pivot"] + P["grat_to_cam_mm"] * axis
    r_lens = HALF * P["F_mm"] / P["fnum"]
    S.add("เลนส์กล้อง (paraxial)", "paraxial", lens_pos, role="cam_lens", ry=th_c,
          surface_type="paraxial", f=float(P["F_mm"]), aperture=RadialAperture(r_lens),
          ap_label=f"Ø{2 * r_lens:.2f}", draw=dict(type="disc", r=r_lens))
    sens_pos = lens_pos + P["F_mm"] * axis  # โฟกัส ∞
    pmm = U.um_to_mm(P["p_um"])
    S.add("เซนเซอร์ (ภาพ)", "image", sens_pos, role="sensor", ry=th_c,
          ap_label="ตรวจขอบชิปด้วยพิกัดจาก Optiland",
          draw=dict(type="sensor", w=P["Nx"] * pmm, h=P["Ny"] * pmm,
                    x0=-P["xc_px"] * pmm, y0=-P["yc_px"] * pmm))
    S.finalize(wl_ref_um)
    S.theta_c = th_c
    S.axis = axis
    S.sens_pos = sens_pos
    S.lens_pos = lens_pos
    S.g = g
    return S


# ---------------------------------------------------------------- การสร้างรังสีเริ่มต้น
def slit_fan(P, g, nx=None, ny=None, npup=None, ach_first_z=None):
    """จุดบน slit (nx × ny, กึ่งกลางช่องกริด) × ทิศที่เล็งไปยังกริด npup × npup ภายในรูรับแสงอะโครแมต"""
    nx = int(P["chk_nx"] if nx is None else nx)
    ny = int(P["chk_ny"] if ny is None else ny)
    npup = int(P["pupil_n"] if npup is None else npup)
    w, h = U.um_to_mm(P["w_um"]), P["h_mm"]
    xs = (np.arange(nx) + HALF) / nx * w - HALF * w
    ys = (np.arange(ny) + HALF) / ny * h - HALF * h
    r_ap = HALF * P["ach_dia_mm"]
    u = (np.arange(npup) + HALF) / npup * 2 - 1
    tu, tv = np.meshgrid(u, u, indexing="ij")
    keep = tu ** 2 + tv ** 2 <= 1
    tx, ty = tu[keep] * r_ap, tv[keep] * r_ap
    sx, sy = np.meshgrid(xs, ys, indexing="ij")
    sx, sy = sx.ravel(), sy.ravel()
    X0 = np.repeat(sx, len(tx))
    Y0 = np.repeat(sy, len(tx))
    TX = np.tile(tx, len(sx))
    TY = np.tile(ty, len(sx))
    zt = ach_first_z
    dx, dy, dz = TX - X0, TY - Y0, np.full_like(TX, zt)
    nrm = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
    meta = dict(slit_i=np.repeat(np.arange(len(sx)), len(tx)), pup_i=np.tile(np.arange(len(tx)), len(sx)),
                ix=np.repeat(np.repeat(np.arange(nx), ny), len(tx)), iy=np.repeat(np.tile(np.arange(ny), nx), len(tx)),
                tx=TX, ty=TY, nx=nx, ny=ny, npup=len(tx), kind="slit")
    return X0, Y0, np.zeros_like(X0), dx / nrm, dy / nrm, dz / nrm, meta


def source_fan(P, z_slit=0.0):
    """ภาพบนเซนเซอร์: กริดหนาแน่นบน slit (img_nx × img_ny, กึ่งกลางช่อง) แต่ละจุดจับคู่กับจุดหนึ่งบนแหล่งแสง
    รังสีเริ่มที่แหล่งแสงและเล็งไปยังจุดบน slit (ตอนที่ 1 ไม่มีเลนส์ระหว่างแหล่งแสงกับ slit จึงเป็นเส้นตรงในอากาศ)
    Optiland ติดตามต่อตั้งแต่แหล่งแสง ผ่านรูรับแสง slit ไปจนถึงเซนเซอร์"""
    nx, ny = int(P["img_nx"]), int(P["img_ny"])
    w, h = U.um_to_mm(P["w_um"]), P["h_mm"]
    xs = (np.arange(nx) + HALF) / nx * w - HALF * w
    ys = (np.arange(ny) + HALF) / ny * h - HALF * h
    sx, sy = np.meshgrid(xs, ys, indexing="ij")
    sx, sy = sx.ravel(), sy.ravel()
    r_src = HALF * P["src_dia_mm"]
    px_, py_ = [0.0], [0.0]
    if r_src > 0:
        n = int(P["src_rings"])
        for k in range(1, n + 1):
            npt = 6 * k
            a = np.arange(npt) * 2 * np.pi / npt
            px_ += list(r_src * k / n * np.cos(a))
            py_ += list(r_src * k / n * np.sin(a))
    px_, py_ = np.array(px_), np.array(py_)
    # จับคู่จุด slit กับจุดแหล่งแสงแบบกำหนดได้ (ไม่สุ่ม) ให้ทุกจุดแหล่งแสงถูกใช้เท่า ๆ กัน
    j = (np.arange(len(sx)) * 7919) % len(px_)
    x0, y0 = px_[j], py_[j]
    z0 = np.full_like(sx, P["src_z_mm"])
    dx, dy, dz = sx - x0, sy - y0, z_slit - z0
    nrm = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
    ix = np.repeat(np.arange(nx), ny)
    iy = np.tile(np.arange(ny), nx)
    meta = dict(ix=ix, iy=iy, nx=nx, ny=ny, npup=1, kind="source", n_src=len(px_))
    return x0, y0, z0, dx / nrm, dy / nrm, dz / nrm, meta


def chief_ray():
    return [0.0], [0.0], [0.0], [0.0], [0.0], [1.0]


def sensor_local(S, X, Y, Z):
    """แปลงจุดตกบนเซนเซอร์ (พิกัดโลกจาก Optiland) เป็นพิกัดบนระนาบเซนเซอร์ (mm)
    แกน x ของเซนเซอร์ = R_y(θc)·(1,0,0) = (cos θc, 0, −sin θc)"""
    th = S.theta_c
    ex = np.array([np.cos(th), 0.0, -np.sin(th)])
    rel = np.stack([X - S.sens_pos[0], Y - S.sens_pos[1], Z - S.sens_pos[2]])
    xl = ex[0] * rel[0] + ex[2] * rel[2]
    yl = rel[1]
    off_plane = S.axis[0] * rel[0] + S.axis[2] * rel[2]
    return xl, yl, off_plane


def camera_frame(S, X, Y, Z):
    """ระยะตามแกนกล้อง s (จากจุดหมุน) และระยะห่างจากแกน r — ใช้ตรวจการชนท่อกล้อง"""
    rel = np.stack([X - S.g["pivot"][0], Y - S.g["pivot"][1], Z - S.g["pivot"][2]])
    s = S.axis[0] * rel[0] + S.axis[2] * rel[2]
    px = rel[0] - s * S.axis[0]
    pz = rel[2] - s * S.axis[2]
    r = np.sqrt(px ** 2 + rel[1] ** 2 + pz ** 2)
    return s, r
