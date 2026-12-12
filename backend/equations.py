"""สมการหัวข้อ 1 (S1–S7; ตอนที่ 1 การสอบเทียบความยาวคลื่น) — ใช้ตรวจสอบผลจาก Optiland เท่านั้น ไม่ได้ใช้วาดหรือคำนวณรังสี
หน่วย: d, w, p เป็น mm; λ เป็น mm (แปลงก่อนเรียก); มุมเป็นเรเดียน
"""
import numpy as np


def S1_theta_m(lam, d, m, theta_i):
    """d (sin θm − sin θi) = m λ  →  θm"""
    return np.arcsin(m * lam / d + np.sin(theta_i))


def S2_theta_c(lam1, lam2, d):
    return 0.5 * (np.arcsin(lam1 / d) + np.arcsin(lam2 / d))


def S3_pixel(theta, theta_c, F, p, xc):
    return xc + F * np.tan(theta - theta_c) / p


def S4_slit_distance(f_col):
    return f_col


def S5_image_size_px(w, h, F, f_col, p):
    return w * F / (f_col * p), h * F / (f_col * p)


def S6_bandwidth(w, d, theta, m, f_col):
    return w * d * np.cos(theta) / (m * f_col)


def S7_lambda(x, theta_c, F, p, xc, d, m):
    return (d / m) * np.sin(theta_c + np.arctan((x - xc) * p / F))
