"""ขั้นตอน 5.3–5.7, 5.9 ของตอนที่ 1 (การสอบเทียบความยาวคลื่น)
ทุกตำแหน่ง/มุม/พิกเซลมาจาก Optiland; สมการ S1–S7 ใช้เทียบเท่านั้น"""
from __future__ import annotations

import math
import time
from importlib.metadata import version

import numpy as np
from scipy.optimize import least_squares

from . import equations as EQ
from . import optics_model as OM
from . import units as U

ORDERS_TO_REPORT = (0, 1, -1, 2)          # ข้อ 5.4
TOL_ANGLE_DEG = 1e-3                      # เกณฑ์ข้อ 8
TOL_PIXEL = 5.0                           # เกณฑ์ข้อ 8
DRAW_SLIT_IDX = 3                         # จำนวนจุด slit ต่อแกนที่ใช้วาด (มุม + กลาง)
DRAW_PUPIL_FAN = 5                        # จำนวนรังสีต่อพัดสำหรับวาด
ZOOM_HALF_PX = 40                         # กราฟขยายรายเส้น: ±40 px รอบพีค
SWEEP_N = 31
DLAM_NM = 0.5                             # ระยะต่างของ λ สำหรับหา dλ/dx (ผลต่างกลาง)
WALL_SAMPLES = 17

STATUS_TH = {
    "sensor": "ตกบนเซนเซอร์",
    "off_chip": "ตกบนระนาบเซนเซอร์ แต่นอกชิป",
    "tube_main": "ชนผนังท่อหลัก",
    "tube_cam": "ชนผนังท่อกล้อง",
    "evanescent": "ไม่มีอันดับนี้ (evanescent)",
}


def _status_label(s):
    if s.startswith("clip:"):
        return "ถูกบังที่ " + s[5:]
    return STATUS_TH.get(s, s)


# ---------------------------------------------------------------- การจัดประเภทรังสีจากผลของ Optiland
def _tube_radius_cam(P, s):
    return np.where(s <= P["cam_tube1_len_mm"], OM.HALF * P["cam_tube1_dia_mm"], OM.HALF * P["cam_tube2_dia_mm"])


def classify(S, T, P):
    """เดินตามพื้นผิว: evanescent → ชนผนังท่อ (ตรวจบนส่วนเส้นตรงระหว่างจุดตัดของ Optiland) → ถูกบังโดยรูรับแสง
    คืน status, stop (index ผิวสุดท้ายที่รังสีไปถึง), wall_pt (จุดชนผนัง หรือ None)"""
    X, Y, Z, I = T["x"], T["y"], T["z"], T["I"]
    ns, nr = X.shape
    status = np.full(nr, "sensor", dtype=object)
    stop = np.full(nr, ns - 1)
    wall = np.full((nr, 3), np.nan)
    alive = np.ones(nr, bool)
    i_gf, i_gr = S.role("grating_front"), S.role("grating_rear")
    R_main = OM.HALF * P["tube_dia_mm"]
    z_g = S.g["z_g"]
    t = np.linspace(0, 1, WALL_SAMPLES)[:, None]
    for k in range(1, ns):
        bad = alive & ~(np.isfinite(X[k]) & np.isfinite(Y[k]) & np.isfinite(Z[k]) & np.isfinite(I[k]))
        status[bad], stop[bad] = "evanescent", k - 1
        alive &= ~bad
        if k <= i_gf or k > i_gr:
            xs = X[k - 1] + t * (X[k] - X[k - 1])
            ys = Y[k - 1] + t * (Y[k] - Y[k - 1])
            zs = Z[k - 1] + t * (Z[k] - Z[k - 1])
            if k <= i_gf:
                hit = (np.hypot(xs, ys) > R_main) & (zs >= 0) & (zs <= z_g)
                lab = "tube_main"
            else:
                s, r = OM.camera_frame(S, xs, ys, zs)
                hit = (r > _tube_radius_cam(P, s)) & (s >= 0)
                lab = "tube_cam"
            any_hit = alive & hit.any(axis=0)
            if any_hit.any():
                first = np.argmax(hit, axis=0)
                ii = np.where(any_hit)[0]
                wall[ii] = np.stack([xs[first[ii], ii], ys[first[ii], ii], zs[first[ii], ii]], axis=1)
                status[ii], stop[ii] = lab, k - 1
                alive &= ~any_hit
        clip = alive & (I[k] <= 0)
        status[clip], stop[clip] = "clip:" + S.info[k].name, k
        alive &= ~clip
    return status, stop, wall, alive


# ---------------------------------------------------------------- การติดตามชุดรังสีหลัก
def trace_bundle(P, order, lam_nm, fan, start, d_um=None, theta_c_deg=None):
    """ติดตามชุดรังสีด้วย Optiland (หลาย λ ในการเรียกครั้งเดียว) แล้วจัดประเภทและแปลงเป็นพิกเซล"""
    lam_nm = np.asarray(lam_nm, float)
    S = OM.build_main(P, order, start, d_um, theta_c_deg)
    x0, y0, z0, L0, M0, N0, meta = fan
    nb = len(x0)
    rep = lambda a: np.tile(a, len(lam_nm))  # noqa: E731
    wl = np.repeat(U.nm_to_um(lam_nm), nb)
    lam_idx = np.repeat(np.arange(len(lam_nm)), nb)
    T = S.trace(rep(x0), rep(y0), rep(z0), rep(L0), rep(M0), rep(N0), wl)
    status, stop, wall, alive = classify(S, T, P)
    k_s = S.role("sensor")
    xl, yl, off = OM.sensor_local(S, T["x"][k_s], T["y"][k_s], T["z"][k_s])
    pmm = U.um_to_mm(P["p_um"])
    px = P["xc_px"] + xl / pmm
    py = P["yc_px"] + yl / pmm
    in_chip = (px >= 0) & (px < P["Nx"]) & (py >= 0) & (py < P["Ny"])
    status = np.where(alive & ~in_chip, "off_chip", status)
    on = alive & in_chip
    return dict(S=S, T=T, status=status, stop=stop, wall=wall, on=on, px=px, py=py, xl=xl, yl=yl,
                off_plane=off, lam_nm=lam_nm, lam_idx=lam_idx, meta=meta, nb=nb, I=T["I"][k_s])


def image_bundle(P, order, lam_nm, **kw):
    """ชุดรังสีสำหรับภาพบนเซนเซอร์: จากแหล่งแสงผ่าน slit (กริดหนาแน่น)"""
    return trace_bundle(P, order, lam_nm, OM.source_fan(P), "source", **kw)


def check_bundle(P, order, lam_nm):
    """ชุดตรวจเต็มรูรับแสง (ข้อ 5.4): จุดบน slit × ทิศที่เล็งเต็มรูรับแสงอะโครแมต"""
    S0 = OM.build_main(P, order, "slit")
    fan = OM.slit_fan(P, S0.g, ach_first_z=S0.info[S0.role("ach1")].pos[2])
    return trace_bundle(P, order, lam_nm, fan, "slit")


def chief_px(P, order, lam_nm, **kw):
    """chief ray: กลาง slit ขนานแกน (ตรงกับรังสีจากแหล่งแสงบนแกนผ่านกลาง slit)"""
    fan = tuple(np.asarray(v, float) for v in OM.chief_ray()) + (None,)
    return trace_bundle(P, order, lam_nm, fan, "slit", **kw)


# ---------------------------------------------------------------- เครื่องมือวิเคราะห์ภาพ
def histogram_px(px, weight, n):
    """โปรไฟล์ตามพิกเซล: histogram ช่องละ 1 px (พิกเซล k ครอบคลุม [k, k+1)) รวมทุกแถว
    น้ำหนัก = ความเข้มของรังสีที่ Optiland ให้ที่เซนเซอร์ ไม่มีการปรับเรียบหรือแต่งรูปร่าง"""
    return np.histogram(px, bins=np.arange(n + 1), weights=weight)[0].astype(float)


def fwhm_hist(prof):
    """FWHM จาก histogram: หาช่วงต่อเนื่องที่ ≥ ครึ่งของค่าสูงสุดรอบพีค แล้วประมาณจุดตัดครึ่งความสูง
    แบบเส้นตรงระหว่างศูนย์กลางช่อง (ช่อง k มีศูนย์กลาง k + 0.5) คืน (FWHM, x ซ้าย, x ขวา, ระดับครึ่ง)"""
    if prof.max() <= 0:
        return float("nan"), float("nan"), float("nan"), float("nan")
    k = int(np.argmax(prof))
    half = OM.HALF * prof[k]
    left = k
    while left > 0 and prof[left - 1] >= half:
        left -= 1
    right = k
    while right < len(prof) - 1 and prof[right + 1] >= half:
        right += 1
    c = np.arange(len(prof)) + OM.HALF
    xl = c[left - 1] + (half - prof[left - 1]) / (prof[left] - prof[left - 1]) if left > 0 else c[left]
    xr = c[right] + (prof[right] - half) / (prof[right] - prof[right + 1]) if right < len(prof) - 1 else c[right]
    return float(xr - xl), float(xl), float(xr), float(half)


def _f(v, nd=6):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if not math.isfinite(v) else round(v, nd)


# ---------------------------------------------------------------- 5.2 ตารางพื้นผิว
def surface_table(S):
    rows = []
    for s in S.info:
        rows.append(dict(idx=s.idx, name=s.name, kind=s.kind, x=_f(s.pos[0], 4), y=_f(s.pos[1], 4),
                         z=_f(s.pos[2], 4), ry_deg=_f(U.deg(s.ry), 4),
                         radius=None if not np.isfinite(s.radius) else _f(s.radius, 4),
                         material=s.material, n=_f(s.n_ref, 5), aperture=s.aperture))
    return rows


# ---------------------------------------------------------------- 3D
def scene_surfaces(S, P, include_tubes=True):
    out = []
    for s in S.info:
        out.append(dict(name=s.name, kind=s.kind, pos=s.pos.tolist(), ry=float(s.ry), draw=s.draw, role=s.role))
    if include_tubes:
        out.append(dict(name="ท่อหลัก", kind="tube", draw=dict(type="tube", p0=[0, 0, 0], p1=S.g["pivot"].tolist(),
                                                               r=OM.HALF * P["tube_dia_mm"])))
        L1 = P["cam_tube1_len_mm"]
        p_mid = S.g["pivot"] + L1 * S.axis
        out.append(dict(name="ท่อกล้องช่วง 1", kind="tube", draw=dict(
            type="tube", p0=S.g["pivot"].tolist(), p1=p_mid.tolist(), r=OM.HALF * P["cam_tube1_dia_mm"])))
        out.append(dict(name="ท่อกล้องช่วง 2", kind="tube", draw=dict(
            type="tube", p0=p_mid.tolist(), p1=S.sens_pos.tolist(), r=OM.HALF * P["cam_tube2_dia_mm"])))
    return out


def ray_polylines(B, select):
    T = B["T"]
    lines = []
    for i in np.where(select)[0]:
        k = int(B["stop"][i])
        pts = np.stack([T["x"][: k + 1, i], T["y"][: k + 1, i], T["z"][: k + 1, i]], axis=1)
        if np.isfinite(B["wall"][i]).all():
            pts = np.vstack([pts, B["wall"][i]])
        pts = pts[np.isfinite(pts).all(axis=1)]
        lines.append(dict(lam=float(B["lam_nm"][B["lam_idx"][i]]), st=str(B["status"][i]),
                          p=np.round(pts, 4).tolist()))
    return lines


def draw_mask(B):
    m = B["meta"]
    if m is None:
        return np.ones(len(B["status"]), bool)
    nx, ny = m["nx"], m["ny"]
    sx = np.unique(np.linspace(0, nx - 1, DRAW_SLIT_IDX).round().astype(int))
    sy = np.unique(np.linspace(0, ny - 1, DRAW_SLIT_IDX).round().astype(int))
    if m["kind"] == "source":
        return np.tile(np.isin(m["ix"], sx) & np.isin(m["iy"], sy), len(B["lam_nm"]))
    tyv = np.unique(np.round(m["ty"], 9))
    t0 = tyv[np.argmin(np.abs(tyv))]
    fan = np.isclose(m["ty"], t0)
    txv = np.unique(np.round(m["tx"][fan], 9))
    pick = txv[np.unique(np.linspace(0, len(txv) - 1, DRAW_PUPIL_FAN).round().astype(int))]
    sel_p = fan & np.isin(np.round(m["tx"], 9), pick)
    base = np.isin(m["ix"], sx) & np.isin(m["iy"], sy) & sel_p
    return np.tile(base, len(B["lam_nm"]))


# ---------------------------------------------------------------- ขั้นตอนหลัก
def run(P, lines, check_nm):
    t_start = time.time()
    R = dict(versions=dict(optiland=version("optiland"), numpy=np.__version__,
                           scipy=version("scipy")), notes=[])
    m = int(P["m"])
    d_mm = U.um_to_mm(P["d_um"])
    p_mm = U.um_to_mm(P["p_um"])
    w_mm = U.um_to_mm(P["w_um"])
    th_c = U.rad(P["theta_c_deg"])
    alpha = -U.rad(P["theta_i_deg"])
    lam_lines = np.array([ln["nm"] for ln in lines])
    lam_nm_mm = lambda v: U.um_to_mm(U.nm_to_um(v))  # noqa: E731  nm → mm

    # 5.2 ระบบตอนที่ 1: แหล่งแสง → slit → อะโครแมต → (ช่องคิวเวตว่าง: อากาศ) → เกรตติง → เลนส์กล้อง → เซนเซอร์
    S_user = OM.build_main(P, m, "source", wl_ref_um=U.nm_to_um(check_nm))
    R["surfaces_main"] = surface_table(S_user)

    # ข้อมูลอะโครแมต (Optiland paraxial ของเลนส์เดี่ยว) — ใช้ตรวจ S4
    R["achromat"] = achromat_check(P)

    # 5.3 ตรวจหน่วย
    Bc = chief_px(P, m, [check_nm])
    k_gr = Bc["S"].role("grating_rear")
    Lg, Ng = Bc["T"]["L"][k_gr, 0], Bc["T"]["N"][k_gr, 0]
    th_opt = math.atan2(Lg, Ng) - alpha
    th_s1 = float(EQ.S1_theta_m(lam_nm_mm(check_nm), d_mm, m, -alpha))
    R["unit_check"] = dict(lam_nm=check_nm, theta_optiland_deg=_f(U.deg(th_opt), 7),
                           theta_S1_deg=_f(U.deg(th_s1), 7), diff_deg=_f(U.deg(th_opt - th_s1), 9),
                           passed=bool(abs(U.deg(th_opt - th_s1)) <= TOL_ANGLE_DEG))

    # 5.4 ทุกอันดับ ทุก λ — สองชุดรังสี: (ก) ชุดภาพ แหล่งแสง→slit  (ข) ชุดตรวจเต็มรูรับแสงจาก slit
    orders = list(dict.fromkeys(list(ORDERS_TO_REPORT) + [m]))
    order_rows, rays3d, B_m = [], [], None
    for o in orders:
        for set_name, B in (("image", image_bundle(P, o, lam_lines)), ("check", check_bundle(P, o, lam_lines))):
            if o == m and set_name == "image":
                B_m = B
            for j, lam in enumerate(lam_lines):
                sel = B["lam_idx"] == j
                cnt = {}
                for st in B["status"][sel]:
                    cnt[st] = cnt.get(st, 0) + 1
                on = B["on"][sel]
                px_on = B["px"][sel][on]
                offc = (B["status"][sel] == "off_chip")
                order_rows.append(dict(
                    set=set_name, order=o, lam_nm=float(lam), n=int(sel.sum()),
                    fates=[dict(status=k, label=_status_label(k), n=v, pct=_f(100 * v / sel.sum(), 3))
                           for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])],
                    px_min=_f(px_on.min(), 2) if on.any() else None, px_max=_f(px_on.max(), 2) if on.any() else None,
                    px_mean=_f(px_on.mean(), 3) if on.any() else None,
                    offchip_x_mm=_f(np.nanmean(B["xl"][sel][offc]), 3) if offc.any() else None))
            sel3d = draw_mask(B)
            if set_name == "check":
                sel3d &= (np.arange(len(sel3d)) % 3 == 0)
            elif o != m:
                continue
            for pl in ray_polylines(B, sel3d):
                pl["order"] = o
                pl["set"] = set_name
                rays3d.append(pl)
    R["orders"] = order_rows

    # 5.5 ภาพบนเซนเซอร์จากอันดับ m: histogram ช่องละ 1 px ของจุดตกที่ Optiland คำนวณ รวมทุกแถว
    Nx = int(P["Nx"])
    k_sen = B_m["S"].role("sensor")
    prof_lines, peaks, zooms = [], [], []
    wpx, hpx = EQ.S5_image_size_px(w_mm, P["h_mm"], P["F_mm"], P["f_col_mm"], p_mm)
    for j, ln in enumerate(lines):
        lam = ln["nm"]
        sel = (B_m["lam_idx"] == j) & B_m["on"]
        wgt = B_m["T"]["I"][k_sen][sel]
        pxs, pys = B_m["px"][sel], B_m["py"][sel]
        prof = histogram_px(pxs, wgt, Nx)
        prof_lines.append(prof)
        fw_px, x_l, x_r, half = fwhm_hist(prof)
        ny_s = B_m["meta"]["ny"]
        fw_y = (pys.max() - pys.min()) * ny_s / (ny_s - 1) if sel.any() else float("nan")
        cen = float(np.sum(pxs * wgt) / np.sum(wgt)) if sel.any() else float("nan")
        # chief ray & การกระจาย (Optiland) ที่ λ ± δ
        Bd = chief_px(P, m, [lam - DLAM_NM, lam, lam + DLAM_NM])
        cpx = Bd["px"]
        disp = (2 * DLAM_NM) / (cpx[2] - cpx[0]) if np.isfinite(cpx).all() else float("nan")
        th1 = float(EQ.S1_theta_m(lam_nm_mm(lam), d_mm, m, -alpha))
        th_g = th1 + alpha
        x_s3 = float(EQ.S3_pixel(th_g, th_c, P["F_mm"], p_mm, P["xc_px"]))
        dl_s6 = U.um_to_nm(U.mm_to_um(EQ.S6_bandwidth(w_mm, d_mm, th1, m, P["f_col_mm"])))
        # มุมจริงหลังเกรตติงของ chief ray (Optiland) → แยกสาเหตุความต่างจาก S3
        kg = Bd["S"].role("grating_rear")
        th_chief_g = math.atan2(Bd["T"]["L"][kg, 1], Bd["T"]["N"][kg, 1])
        x_s3_chief = float(EQ.S3_pixel(th_chief_g, th_c, P["F_mm"], p_mm, P["xc_px"]))
        diff = cen - x_s3
        x_raw = pxs  # จุดตกจริงของรังสี (ใช้รายงานความกว้างเต็มของภาพ)
        peaks.append(dict(
            label=ln["label"], lam_nm=lam, n_rays=int(sel.sum()), centroid_px=_f(cen, 3),
            chief_px=_f(cpx[1], 3), S3_px=_f(x_s3, 3), diff_px=_f(diff, 3),
            pass_S3=bool(abs(diff) <= TOL_PIXEL) if math.isfinite(diff) else False,
            theta_S1_deg=_f(U.deg(th1), 5), theta_optiland_chief_deg=_f(U.deg(th_chief_g - alpha), 5),
            S3_from_optiland_angle_px=_f(x_s3_chief, 3),
            fwhm_px=_f(fw_px, 3), S5_width_px=_f(wpx, 3), fwhm_nm=_f(fw_px * abs(disp), 4), S6_nm=_f(dl_s6, 4),
            full_width_px=_f(x_raw.max() - x_raw.min(), 3) if sel.any() else None,
            height_px=_f(fw_y, 2), S5_height_px=_f(hpx, 2), disp_nm_per_px=_f(disp, 6),
            measured_px=ln["measured_px"], use_fit=ln["use_fit"]))
        # กราฟขยาย ±ZOOM_HALF_PX รอบพีค (ค่าจาก histogram เดียวกัน ไม่ปรับเรียบ)
        if prof.max() > 0:
            k0 = int(np.argmax(prof))
            a0, b0 = max(0, k0 - ZOOM_HALF_PX), min(Nx, k0 + ZOOM_HALF_PX + 1)
            zooms.append(dict(label=ln["label"], lam_nm=lam, x0=a0, values=np.round(prof[a0:b0], 6).tolist(),
                              peak=_f(prof[k0], 6), half=_f(half, 6), xl=_f(x_l, 3), xr=_f(x_r, 3),
                              centroid_px=_f(cen, 3), S3_px=_f(x_s3, 3), fwhm_px=_f(fw_px, 3),
                              fwhm_nm=_f(fw_px * abs(disp), 4)))
        if math.isfinite(diff) and abs(diff) > TOL_PIXEL:
            R["notes"].append(explain_s3(ln, diff, x_s3, x_s3_chief, cen, cpx[1]))
    R["peaks"] = peaks
    prof_total = np.sum(prof_lines, axis=0) if prof_lines else np.zeros(Nx)
    R["sensor_profile"] = dict(
        x0=0, bin_px=1, values=np.round(prof_total, 6).tolist(),
        per_line=[dict(label=ln["label"], lam_nm=ln["nm"], values=np.round(pl, 6).tolist())
                  for ln, pl in zip(lines, prof_lines)],
        method="histogram ช่องละ 1 px ของตำแหน่งตกบนเซนเซอร์ (Optiland) ถ่วงด้วยความเข้มของรังสี รวมทุกแถว "
               "ไม่ปรับเรียบ; ชุดรังสี: แหล่งแสง → กริด slit %d×%d จุด" % (B_m["meta"]["nx"], B_m["meta"]["ny"]))
    R["zooms"] = zooms
    # แกนบนของกราฟ: λ จาก S7 ด้วยพารามิเตอร์ปัจจุบัน (θc, F, p, xc, d, m) — สมการใช้แปลงแกนเท่านั้น
    ax_px = np.arange(Nx) + OM.HALF          # ศูนย์กลางของแต่ละพิกเซล
    ax_lam = U.um_to_nm(U.mm_to_um(EQ.S7_lambda(ax_px, th_c, P["F_mm"], p_mm, P["xc_px"], d_mm, m)))
    R["s7_axis"] = dict(px0=float(ax_px[0]), lam_nm=np.round(np.ravel(ax_lam), 4).tolist(),
                       params=dict(theta_c_deg=P["theta_c_deg"], F_mm=P["F_mm"], p_um=P["p_um"], xc_px=P["xc_px"],
                                   d_um=P["d_um"], m=m))
    R["S2_theta_c_deg"] = _f(U.deg(EQ.S2_theta_c(lam_nm_mm(P["lam1_nm"]), lam_nm_mm(P["lam2_nm"]), d_mm)), 5)
    R["S4"] = dict(f_col=P["f_col_mm"], slit_to_achromat=P["z_ach_mm"])

    # ช่วง λ1–λ2 บนเซนเซอร์ (chief ray sweep + ชุดภาพเต็มที่ขอบ)
    sweep = np.linspace(P["lam1_nm"], P["lam2_nm"], SWEEP_N)
    Bs = chief_px(P, m, sweep)
    Be = image_bundle(P, m, [P["lam1_nm"], P["lam2_nm"]])
    edge = []
    for j, lam in enumerate([P["lam1_nm"], P["lam2_nm"]]):
        sel = Be["lam_idx"] == j
        reach = sel & ((Be["status"] == "sensor") | (Be["status"] == "off_chip"))
        on = sel & Be["on"]
        edge.append(dict(lam_nm=lam, n_traced=int(sel.sum()), n_reach_plane=int(reach.sum()), n_on_chip=int(on.sum()),
                         px_min=_f(Be["px"][on].min(), 2) if on.any() else None,
                         px_max=_f(Be["px"][on].max(), 2) if on.any() else None))
    s7 = EQ.S7_lambda(Bs["px"], th_c, P["F_mm"], p_mm, P["xc_px"], d_mm, m)
    R["sweep"] = dict(lam_nm=sweep.tolist(), px=[_f(v, 3) for v in Bs["px"]],
                      S3_px=[_f(EQ.S3_pixel(EQ.S1_theta_m(lam_nm_mm(l), d_mm, m, -alpha) + alpha, th_c,
                                            P["F_mm"], p_mm, P["xc_px"]), 3) for l in sweep],
                      S7_nm=[_f(U.um_to_nm(U.mm_to_um(v)), 4) for v in s7],
                      status=[str(s) for s in Bs["status"]])
    all_on = bool(np.all(Bs["on"])) and all(e["n_on_chip"] == e["n_reach_plane"] and e["n_on_chip"] > 0 for e in edge)
    R["range_check"] = dict(passed=all_on, edge=edge, chief_on_chip=int(np.sum(Bs["on"])), n=SWEEP_N)

    # 5.6 การสอบเทียบ
    R["calibration"] = calibrate(P, lines, [ln.get("measured_px") for ln in lines], measured=True)
    R["calibration_model_test"] = calibrate(P, lines, [pk["centroid_px"] for pk in peaks], measured=False)

    # 5.7 ความไว
    R["sensitivity"] = sensitivity(P, m, lam_lines, lines)

    # 3D
    R["scene"] = dict(main=scene_surfaces(S_user, P), rays=rays3d, m=m)
    R["elapsed_s"] = round(time.time() - t_start, 2)
    return R


def explain_s3(ln, diff, x_s3, x_s3_chief, cen, chief):
    part_angle = x_s3_chief - x_s3
    part_cam = chief - x_s3_chief
    part_bundle = cen - chief
    return (f"{ln['label']} {ln['nm']} nm: ต่างจาก S3 {diff:+.2f} px — แยกเป็น "
            f"(ก) มุมจริงหลังเกรตติงต่างจาก S1 (รังสีไม่ขนานหลังอะโครแมต) {part_angle:+.2f} px, "
            f"(ข) การแปลงมุม→ตำแหน่งของเลนส์กล้อง/ตำแหน่ง chief ray {part_cam:+.2f} px, "
            f"(ค) centroid ของทั้งชุดรังสีต่างจาก chief ray (ความคลาดของอะโครแมต/โฟกัสไม่ตรง/การบังรังสี) "
            f"{part_bundle:+.2f} px")


def achromat_check(P):
    """ใช้ Optiland paraxial ของอะโครแมตเดี่ยว (ทิศเดียวกับในระบบ) หาความยาวโฟกัสและจุดโฟกัสด้านหน้า (ตรวจ S4)"""
    from optiland.materials import Material
    from optiland.optic import Optic
    ct1, ct2 = P["ach_CT1_mm"], P["ach_CT2_mm"]
    if P["ach_flat_to_slit"]:
        seq = [(-P["ach_R3_mm"], ct2, P["ach_glass2"]), (-P["ach_R2_mm"], ct1, P["ach_glass1"])]
        last = -P["ach_R1_mm"]
    else:
        seq = [(P["ach_R1_mm"], ct1, P["ach_glass1"]), (P["ach_R2_mm"], ct2, P["ach_glass2"])]
        last = P["ach_R3_mm"]
    tot = ct1 + ct2
    rows = []
    for lam in (P["lam1_nm"], OM.HALF * (P["lam1_nm"] + P["lam2_nm"]), P["lam2_nm"]):
        o = Optic()
        o.surfaces.add(index=0, thickness=np.inf)
        o.surfaces.add(index=1, radius=seq[0][0], thickness=seq[0][1], material=Material(seq[0][2]), is_stop=True)
        o.surfaces.add(index=2, radius=seq[1][0], thickness=seq[1][1], material=Material(seq[1][2]))
        o.surfaces.add(index=3, radius=last, thickness=P["f_col_mm"])
        o.surfaces.add(index=4)
        o.set_aperture("EPD", OM.HALF * P["ach_dia_mm"])
        o.fields.set_type("angle")
        o.fields.add(y=0)
        o.wavelengths.add(float(U.nm_to_um(lam)), is_primary=True)
        f2 = float(np.ravel(o.paraxial.f2())[0])
        F1 = float(np.ravel(o.paraxial.F1())[0])
        # F1 วัดจากผิวแรก; ผิวแรกอยู่ที่ z = z_ach − (CT1+CT2)/2
        z_ff = P["z_ach_mm"] - OM.HALF * tot + F1
        rows.append(dict(lam_nm=_f(lam, 2), efl=_f(f2, 4), z_front_focus=_f(z_ff, 4),
                         slit_minus_focus=_f(0 - z_ff, 4)))
    r = OM.HALF * P["ach_dia_mm"]

    def sag(R):
        return 0.0 if not np.isfinite(R) or R == 0 else R - np.sign(R) * math.sqrt(max(R * R - r * r, 0))
    edge = tot - sag(P["ach_R1_mm"]) + sag(P["ach_R3_mm"])
    return dict(rows=rows, edge_from_prescription=_f(edge, 3), edge_measured=P["ach_edge_mm"])


# ---------------------------------------------------------------- 5.6
def calibrate(P, lines, xs, measured=True):
    d_mm, p_mm, m = U.um_to_mm(P["d_um"]), U.um_to_mm(P["p_um"]), int(P["m"])
    xc = P["xc_px"]
    lam_mm = lambda nm: U.um_to_mm(U.nm_to_um(nm))  # noqa: E731
    data = [(i, ln, x) for i, (ln, x) in enumerate(zip(lines, xs)) if x is not None and math.isfinite(float(x))]
    fit_set = [(i, ln, float(x)) for i, ln, x in data if ln["use_fit"]]
    out = dict(source="วัดจริง (ผู้ใช้กรอก)" if measured else "ตำแหน่งพีคจาก Optiland (ไม่ใช่ข้อมูลวัด)",
               n_fit=len(fit_set), status="ok")
    if not data:
        out["status"] = "ยังไม่มีข้อมูลวัด"
        return out
    if len(fit_set) < 2:
        out["status"] = "ข้อมูลสำหรับ fit ไม่พอ (ต้องมีอย่างน้อย 2 เส้นที่ทำเครื่องหมาย 'ใช้ fit' และมีค่าพิกเซล)"
        return out

    def fit(pts):
        x = np.array([p[2] for p in pts])
        lam = np.array([p[1]["nm"] for p in pts])

        def res(q):
            th, F = q
            return U.um_to_nm(U.mm_to_um(EQ.S7_lambda(x, U.rad(th), F, p_mm, xc, d_mm, m))) - lam
        r = least_squares(res, x0=[P["theta_c_deg"], P["F_mm"]], method="lm" if len(pts) > 2 else "trf")
        return r.x

    def pred(q, x):
        return float(U.um_to_nm(U.mm_to_um(EQ.S7_lambda(x, U.rad(q[0]), q[1], p_mm, xc, d_mm, m))))

    q = fit(fit_set)
    out["theta_c_deg"] = _f(q[0], 5)
    out["F_mm"] = _f(q[1], 5)
    rows = []
    for i, ln, x in data:
        x = float(x)
        lp = pred(q, x)
        rows.append(dict(label=ln["label"], lam_nm=ln["nm"], px=_f(x, 3), used_in_fit=ln["use_fit"],
                         pred_nm=_f(lp, 4), err_nm=_f(lp - ln["nm"], 4)))
    out["rows"] = rows
    loo = []
    if len(fit_set) >= 3:
        for k in range(len(fit_set)):
            rest = fit_set[:k] + fit_set[k + 1:]
            qk = fit(rest)
            i, ln, x = fit_set[k]
            lp = pred(qk, x)
            loo.append(dict(label=ln["label"], lam_nm=ln["nm"], theta_c_deg=_f(qk[0], 5), F_mm=_f(qk[1], 5),
                            pred_nm=_f(lp, 4), err_nm=_f(lp - ln["nm"], 4)))
        out["loo"] = loo
        out["loo_rmse_nm"] = _f(math.sqrt(np.mean([r["err_nm"] ** 2 for r in loo])), 5)
    else:
        out["loo"] = []
        out["loo_rmse_nm"] = None
        out["loo_note"] = "LOO ต้องมีเส้นสำหรับ fit อย่างน้อย 3 เส้น"
    others = [r for r in rows if not r["used_in_fit"]]
    out["holdout_rmse_nm"] = _f(math.sqrt(np.mean([r["err_nm"] ** 2 for r in others])), 5) if others else None
    return out


# ---------------------------------------------------------------- 5.7
def sensitivity(P, m, lam_lines, lines):
    n = int(P["sens_steps"])
    base = chief_px(P, m, lam_lines)["px"]
    d_vals = np.linspace(P["sens_d_min_um"], P["sens_d_max_um"], n)
    t_vals = P["theta_c_deg"] + np.linspace(-P["sens_dtheta_deg"], P["sens_dtheta_deg"], n)
    d_rows, t_rows = [], []
    for dv in d_vals:
        px = chief_px(P, m, lam_lines, d_um=float(dv))["px"]
        d_rows.append(dict(value=_f(dv, 5), px=[_f(v, 3) for v in px], shift=[_f(v, 3) for v in px - base]))
    for tv in t_vals:
        px = chief_px(P, m, lam_lines, theta_c_deg=float(tv))["px"]
        t_rows.append(dict(value=_f(tv, 5), px=[_f(v, 3) for v in px], shift=[_f(v, 3) for v in px - base]))
    return dict(lines=[dict(label=ln["label"], nm=ln["nm"]) for ln in lines],
                base_px=[_f(v, 3) for v in base], d=d_rows, theta_c=t_rows,
                note="ใช้ chief ray (กลาง slit ขนานแกน) ติดตามด้วย Optiland ใหม่ทุกค่า")
