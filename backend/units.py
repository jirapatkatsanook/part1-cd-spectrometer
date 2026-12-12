"""การแปลงหน่วยแบบชัดเจน: ภายในใช้ mm สำหรับระยะ, nm สำหรับ λ ที่แสดงผล.
Optiland 0.6.3: ความยาวคลื่นของรังสี (RealRays.w) เป็น µm และ grating_period ใช้หน่วยเดียวกับ λ คือ µm
(ตรวจแล้วจากสูตร m·w/d ใน RealRays.gratingdiffract และยืนยันด้วยการตรวจข้อ 5.3)
"""
import numpy as np

UM_PER_MM = 1000.0
NM_PER_UM = 1000.0


def um_to_mm(v):
    return v / UM_PER_MM


def mm_to_um(v):
    return v * UM_PER_MM


def nm_to_um(v):
    return v / NM_PER_UM


def um_to_nm(v):
    return v * NM_PER_UM


def deg(v):
    return np.rad2deg(v)


def rad(v):
    return np.deg2rad(v)
