#!/usr/bin/env python3
"""
Sony IMX571BQR-C (Ricoh GR IV) Video Readout Modes Physical Pipeline Simulator
==============================================================================
Based on the official Sony IMX571BQR-C datasheet specifications and GR IV RTOS
register definitions, simulates three video readout modes under equal framing
and normalized viewing size:
  1. 4K 1.35x Center Crop (movie4k): 1x1 full-pixel (~4608x2592 -> 3840x2160, 10-bit M6 0x3d, 54.9% silicon)
  2. 3K 2x2 Weighted Binning (Mode 5, reg 0x0001=5): V 2/2 + H 2/2 weighted binning (3072x1728, 10-bit M6 0x3d, 100% silicon)
  3. Stock 1080p (Mode 6, reg 0x0001=6): V 1/3 subsampling + H 3 weighted binning (1920x1080, 12-bit M10/M11 0x54, 33.3% silicon)

Pipeline:
  Optical PSF (no OLPF) -> RGGB Bayer mosaic -> Poisson shot noise + dual-native gain read noise
  -> On-die readout (1x1 / Mode 5 weighted binning / Mode 6 V1/3 skip + H3 binning) -> Demosaic -> Equal-area SNR

Dependencies:
  Python 3.9+, numpy, pillow, matplotlib

Examples:
  python3 tools/imx571_readout_sim.py --lang zh --out docs/assets/imx571_video_modes_comparison.png
  python3 tools/imx571_readout_sim.py --lang en --out docs/assets/imx571_video_modes_comparison_en.png
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def configure_fonts(lang: str) -> None:
    """Configure fonts for Chinese (CJK auto-detect) or English (DejaVu Sans)."""
    if lang == "en":
        plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
        plt.rcParams["axes.unicode_minus"] = False
        return

    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/mnt/c/Windows/Fonts/msyh.ttc",
        "/mnt/c/Windows/Fonts/msyhbd.ttc",
        "/mnt/c/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]
    loaded_name = None
    for fpath in candidates:
        if os.path.exists(fpath):
            try:
                fm.fontManager.addfont(fpath)
                if loaded_name is None:
                    loaded_name = fm.FontProperties(fname=fpath).get_name()
            except Exception:
                continue

    if loaded_name:
        plt.rcParams["font.sans-serif"] = [loaded_name, "DejaVu Sans"]
    else:
        plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def gaussian_blur_2d(img: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0:
        return img
    radius = max(1, int(np.ceil(3 * sigma)))
    x = np.arange(-radius, radius + 1)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    out = np.empty_like(img)
    for c in range(img.shape[2]):
        tmp = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), axis=1, arr=img[:, :, c])
        out[:, :, c] = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), axis=0, arr=tmp)
    return out


def make_resolution_scene(n: int) -> np.ndarray:
    """High-res optical chart: Siemens star + top-right H-bars (V-skip test) + bottom-right V-bars (H-bin test)."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    u = (x / n) * 2 - 1
    v = (y / n) * 2 - 1
    img = np.ones((n, n, 3), dtype=np.float32) * 0.48

    cx, cy = -0.48, 0.0
    r = np.sqrt((u - cx) ** 2 + (v - cy) ** 2)
    theta = np.arctan2(v - cy, u - cx)
    star = 0.5 + 0.45 * np.cos(56 * theta)
    star_mask = (r < 0.45) & (r > 0.03)
    for c in range(3):
        img[:, :, c] = np.where(star_mask, star, img[:, :, c])

    rt_mask = (u > 0.05) & (u < 0.94) & (v > -0.88) & (v < -0.05)
    u_rt = np.clip((u - 0.05) / 0.89, 0, 1)
    v_rt = np.clip((v + 0.88) / 0.83, 0, 1)
    f_h = np.where(u_rt < 0.33, 38.0, np.where(u_rt < 0.66, 56.0, 78.0))
    h_bars = 0.5 + 0.45 * np.sin(2 * np.pi * f_h * (v_rt + 0.08 * u_rt))
    for c in range(3):
        img[:, :, c] = np.where(rt_mask, h_bars, img[:, :, c])

    rb_mask = (u > 0.05) & (u < 0.94) & (v > 0.05) & (v < 0.88)
    v_rb = np.clip((v - 0.05) / 0.83, 0, 1)
    u_rb = np.clip((u - 0.05) / 0.89, 0, 1)
    f_v = np.where(v_rb < 0.33, 38.0, np.where(v_rb < 0.66, 56.0, 78.0))
    v_bars = 0.5 + 0.45 * np.sin(2 * np.pi * f_v * (u_rb + 0.08 * v_rb))
    for c in range(3):
        img[:, :, c] = np.where(rb_mask, v_bars, img[:, :, c])

    return np.clip(img, 0.02, 0.98)


def make_lowlight_scene(n: int) -> np.ndarray:
    """Low-light chart: textured disk + 18% middle gray patch + 6% deep shadow patch."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    u = x / n
    v = y / n
    img = np.zeros((n, n, 3), dtype=np.float32)

    img[:, :, 0] = 0.05 + 0.12 * (1 - v)
    img[:, :, 1] = 0.06 + 0.13 * (1 - v)
    img[:, :, 2] = 0.10 + 0.17 * (1 - v)

    r = np.sqrt((u - 0.31) ** 2 + (v - 0.48) ** 2)
    ring = r < 0.22
    tex = 0.5 + 0.38 * np.sin(2 * np.pi * 22 * u) * np.cos(2 * np.pi * 22 * v)
    img[:, :, 0] = np.where(ring, 0.30 * tex + 0.07, img[:, :, 0])
    img[:, :, 1] = np.where(ring, 0.26 * tex + 0.06, img[:, :, 1])
    img[:, :, 2] = np.where(ring, 0.20 * tex + 0.05, img[:, :, 2])

    m1 = (u > 0.59) & (u < 0.93) & (v > 0.12) & (v < 0.44)
    img[m1] = [0.18, 0.18, 0.18]
    m2 = (u > 0.59) & (u < 0.93) & (v > 0.54) & (v < 0.86)
    img[m2] = [0.06, 0.065, 0.075]

    return np.clip(img, 0.01, 0.95)


def bayer_mosaic_rggb(rgb: np.ndarray) -> np.ndarray:
    h, w, _ = rgb.shape
    raw = np.zeros((h, w), dtype=np.float32)
    raw[0::2, 0::2] = rgb[0::2, 0::2, 0]
    raw[0::2, 1::2] = rgb[0::2, 1::2, 1]
    raw[1::2, 0::2] = rgb[1::2, 0::2, 1]
    raw[1::2, 1::2] = rgb[1::2, 1::2, 2]
    return raw


def add_sensor_noise(raw: np.ndarray, peak_electrons: float, read_noise_e: float, rng: np.random.Generator) -> np.ndarray:
    electrons = np.clip(raw, 0, None) * peak_electrons
    noisy = rng.poisson(electrons).astype(np.float32)
    noisy += rng.normal(0.0, read_noise_e, size=raw.shape).astype(np.float32)
    return np.clip(noisy / peak_electrons, 0.0, 1.5)


def bayer_weighted_bin_2x2(raw: np.ndarray) -> np.ndarray:
    """IMX571 Mode 5: V 2/2-line + H 2/2-line weighted binning (100% silicon; 1st-order equal-weight model)."""
    h, w = raw.shape
    h4, w4 = (h // 4) * 4, (w // 4) * 4
    r = raw[:h4, :w4]
    out = np.zeros((h4 // 2, w4 // 2), dtype=np.float32)
    out[0::2, 0::2] = 0.25 * (r[0::4, 0::4] + r[0::4, 2::4] + r[2::4, 0::4] + r[2::4, 2::4])
    out[0::2, 1::2] = 0.25 * (r[0::4, 1::4] + r[0::4, 3::4] + r[2::4, 1::4] + r[2::4, 3::4])
    out[1::2, 0::2] = 0.25 * (r[1::4, 0::4] + r[1::4, 2::4] + r[3::4, 0::4] + r[3::4, 2::4])
    out[1::2, 1::2] = 0.25 * (r[1::4, 1::4] + r[1::4, 3::4] + r[3::4, 1::4] + r[3::4, 3::4])
    return out


def bayer_mode6_vskip3_hbin3(raw: np.ndarray) -> np.ndarray:
    """IMX571 Mode 6 (Stock 1080p): V 1/3 subsampling + H 3 weighted binning (33.3% silicon)."""
    h, w = raw.shape
    h6, w6 = (h // 6) * 6, (w // 6) * 6
    r = raw[:h6, :w6]
    out = np.zeros((h6 // 3, w6 // 3), dtype=np.float32)
    out[0::2, 0::2] = (r[0::6, 0::6] + r[0::6, 2::6] + r[0::6, 4::6]) / 3.0
    out[0::2, 1::2] = (r[0::6, 1::6] + r[0::6, 3::6] + r[0::6, 5::6]) / 3.0
    out[1::2, 0::2] = (r[1::6, 0::6] + r[1::6, 2::6] + r[1::6, 4::6]) / 3.0
    out[1::2, 1::2] = (r[1::6, 1::6] + r[1::6, 3::6] + r[1::6, 5::6]) / 3.0
    return out


def demosaic_bilinear_rggb(raw: np.ndarray) -> np.ndarray:
    h, w = raw.shape
    p = np.pad(raw, ((2, 2), (2, 2)), mode="reflect")
    r = np.zeros_like(raw)
    g = np.zeros_like(raw)
    b = np.zeros_like(raw)

    r[0::2, 0::2] = raw[0::2, 0::2]
    g[0::2, 1::2] = raw[0::2, 1::2]
    g[1::2, 0::2] = raw[1::2, 0::2]
    b[1::2, 1::2] = raw[1::2, 1::2]

    g[0::2, 0::2] = 0.25 * (p[1:h+1:2, 2:w+2:2] + p[3:h+3:2, 2:w+2:2] + p[2:h+2:2, 1:w+1:2] + p[2:h+2:2, 3:w+3:2])
    g[1::2, 1::2] = 0.25 * (p[2:h+2:2, 3:w+3:2] + p[4:h+4:2, 3:w+3:2] + p[3:h+3:2, 2:w+2:2] + p[3:h+3:2, 4:w+4:2])

    r[0::2, 1::2] = 0.5 * (p[2:h+2:2, 2:w+2:2] + p[2:h+2:2, 4:w+4:2])
    r[1::2, 0::2] = 0.5 * (p[2:h+2:2, 2:w+2:2] + p[4:h+4:2, 2:w+2:2])
    r[1::2, 1::2] = 0.25 * (p[2:h+2:2, 2:w+2:2] + p[2:h+2:2, 4:w+4:2] + p[4:h+4:2, 2:w+2:2] + p[4:h+4:2, 4:w+4:2])

    b[1::2, 0::2] = 0.5 * (p[3:h+3:2, 1:w+1:2] + p[3:h+3:2, 3:w+3:2])
    b[0::2, 1::2] = 0.5 * (p[1:h+1:2, 3:w+3:2] + p[3:h+3:2, 3:w+3:2])
    b[0::2, 0::2] = 0.25 * (p[1:h+1:2, 1:w+1:2] + p[1:h+1:2, 3:w+3:2] + p[3:h+3:2, 1:w+1:2] + p[3:h+3:2, 3:w+3:2])

    return np.stack([r, g, b], axis=-1)


def resize_rgb_float(rgb: np.ndarray, out_size: int, method=Image.BICUBIC) -> np.ndarray:
    chs = []
    for c in range(3):
        im = Image.fromarray(rgb[:, :, c], mode="F")
        im = im.resize((out_size, out_size), method)
        chs.append(np.asarray(im, dtype=np.float32))
    return np.stack(chs, axis=-1)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def run_pipeline(scene_fn, peak_e: float, rn_e: float, rng: np.random.Generator, gamma_encode: bool = False):
    display_sz = 320

    s_4k = gaussian_blur_2d(scene_fn(384), sigma=0.50)
    raw_4k = add_sensor_noise(bayer_mosaic_rggb(s_4k), peak_e, rn_e, rng)
    nat_4k = resize_rgb_float(demosaic_bilinear_rggb(raw_4k), 320, Image.BICUBIC)

    s_3k = gaussian_blur_2d(scene_fn(512), sigma=0.50)
    raw_3k = add_sensor_noise(bayer_mosaic_rggb(s_3k), peak_e, rn_e, rng)
    nat_3k = demosaic_bilinear_rggb(bayer_weighted_bin_2x2(raw_3k))
    disp_3k = resize_rgb_float(nat_3k, display_sz, Image.BICUBIC)

    s_hd = gaussian_blur_2d(scene_fn(516), sigma=0.50)
    raw_hd = add_sensor_noise(bayer_mosaic_rggb(s_hd), peak_e, rn_e, rng)
    nat_hd = resize_rgb_float(demosaic_bilinear_rggb(bayer_mode6_vskip3_hbin3(raw_hd)), 160, Image.BICUBIC)
    disp_hd = resize_rgb_float(nat_hd, display_sz, Image.BICUBIC)

    if gamma_encode:
        return (lin_to_srgb(nat_4k), lin_to_srgb(disp_3k), lin_to_srgb(disp_hd)), (nat_4k, nat_3k, nat_hd)
    return (np.clip(nat_4k, 0, 1), np.clip(disp_3k, 0, 1), np.clip(disp_hd, 0, 1)), (nat_4k, nat_3k, nat_hd)


def area_norm_snr_db(nat_lin: np.ndarray) -> float:
    """Box-downsample to 40x40 macro-blocks to remove demosaic correlation, then scale to 1080p-equiv SNR (dB)."""
    common = resize_rgb_float(nat_lin, 40, Image.BOX)
    patch = common[int(0.16 * 40):int(0.40 * 40), int(0.63 * 40):int(0.89 * 40), 1]
    return float(20.0 * np.log10(np.mean(patch) / max(np.std(patch), 1e-6)) - 20.0 * np.log10(160.0 / 40.0))


def calc_snr_db(n_phys_px: float, e_per_px: np.ndarray, rn: np.ndarray) -> np.ndarray:
    sig = n_phys_px * e_per_px
    noise = np.sqrt(n_phys_px * (e_per_px + rn ** 2))
    return 20.0 * np.log10(sig / noise)


def get_labels(lang: str, iso: int, rn_e_ll: float) -> dict:
    if lang == "en":
        return {
            "suptitle": "Ricoh GR IV (Sony IMX571BQR · No OLPF) Video Readout Modes Physical Simulation",
            "subtitle": "Grounded in Sony IMX571BQR-C Datasheet · Mode 5 (V2/2 + H2/2 Weighted Binning) vs. 4K 1.35x Crop vs. Mode 6 (V1/3 Skip + H3 Binning)",
            "titles": [
                ("4K 1.35x Center Crop (1x1 Full-Pixel)", "4608x2592 -> 3840x2160 · 10-bit · 37.8mm", "#38bdf8"),
                ("3K Mode 5 (V2/2 + H2/2 Weighted Binning)", "100% Silicon · 3072x1728 · 10-bit · 28mm", "#34d399"),
                ("Stock 1080p Mode 6 (V1/3 Skip + H3 Bin)", "33.3% Silicon · 1920x1080 · 12-bit · 28mm", "#fb7185"),
            ],
            "row0_ylabel": "Scene A: Sharpness & 2D Moire\n(Top-R H-bars: V-skip / Bot-R V-bars: H-bin)",
            "row0_badges": [
                "Sharpest H+V · Minimal Moire",
                "Symmetric H+V Weighted AA · Clean",
                "Clean H · Heavy Vertical 1/3 Skip Moire",
            ],
            "row1_ylabel": f"Scene B: Low-Light Noise\n(ISO {iso} · RN {rn_e_ll:.1f}e-)",
            "row1_badges": [
                "Equal-Area SNR: {sv:.1f} dB (54.9% Area)",
                "Equal-Area SNR: {sv:.1f} dB (100% Cleanest)",
                "Equal-Area SNR: {sv:.1f} dB (33.3% Area)",
            ],
            "snr_labels": [
                "3K Mode 5: V2/2+H2/2 Weighted Binning (100% Silicon · 3.00x Photons)",
                "4K 1.35x Center Crop: 1x1 Full-Pixel (54.9% Silicon · 1.65x Photons)",
                "Stock 1080p Mode 6: V1/3 Skip + H3 Bin (33.3% Silicon · 1.00x Photons)",
            ],
            "hcg_text": "IMX571 HCG\nDual-Gain Step",
            "snr_ylabel": "Equal-Area Equivalent SNR (dB)",
            "snr_title": "IMX571BQR Normalized Full-Frame SNR Curve (18% Gray · Shot-Noise Model)",
            "fov_title": "APS-C Effective FOV & Silicon Utilization",
            "fov_full": "Full APS-C 3:2 Sensor (23.3 x 15.5 mm)",
            "fov_3k": "3K Mode 5 (28mm Zero-Crop)\nEffective Silicon: 100% (3.00x Photons)",
            "fov_4k": "4K 1.35x Crop\n~37.8mm Equiv.\nSilicon: 54.9% (1.65x)",
            "fov_hd": "Stock 1080p Mode 6: 28mm FOV, V 1/3 Skip -> 33.3% Silicon",
        }
    return {
        "suptitle": "理光 GR IV (Sony IMX571BQR · 无低通滤镜) 三种视频读出模式物理管线仿真对比",
        "subtitle": "对照 Sony IMX571BQR-C 官方数据手册实证参数 · Mode 5 (V2/2+H2/2 加权合并) vs 4K 1.35x 裁切 vs Mode 6 (V1/3 跳采+H3 加权合并)",
        "titles": [
            ("4K 1.35x 中心裁切 (1x1 全像素)", "4608x2592 -> 3840x2160 · 10-bit · 37.8mm", "#38bdf8"),
            ("3K Mode 5 (V2/2 + H2/2 加权合并)", "100% 硅片 · 3072x1728 · 10-bit · 28mm", "#34d399"),
            ("原厂 1080p Mode 6 (V1/3 跳采 + H3 合并)", "33.3% 硅片 · 1920x1080 · 12-bit · 28mm", "#fb7185"),
        ],
        "row0_ylabel": "场景 A: 锐度与双向摩尔纹\n(右上横纹测垂直跳采 / 右下竖纹测水平)",
        "row0_badges": [
            "双向最锐 · 几乎零摩尔纹",
            "双向加权抗混叠 · 画面干净",
            "水平较稳 · 垂直 1/3 跳采严重摩尔纹",
        ],
        "row1_ylabel": f"场景 B: 暗光高感噪点\n(ISO {iso} · RN {rn_e_ll:.1f}e-)",
        "row1_badges": [
            "等面积 SNR: {sv:.1f} dB (54.9% 面积)",
            "等面积 SNR: {sv:.1f} dB (100% 满血最净)",
            "等面积 SNR: {sv:.1f} dB (33.3% 面积)",
        ],
        "snr_labels": [
            "3K Mode 5: V2/2+H2/2 加权合并 (100% 硅片 · 3.00x 光子)",
            "4K 1.35x 中心裁切: 1x1 全像素 (54.9% 硅片 · 1.65x 光子)",
            "原厂 1080p Mode 6: V1/3 跳采+H3 合并 (33.3% 硅片 · 1.00x 光子)",
        ],
        "hcg_text": "IMX571 HCG\n高转换增益拐点",
        "snr_ylabel": "等面积等效信噪比 SNR (dB)",
        "snr_title": "IMX571BQR 等显示尺寸整帧信噪比曲线 (18% 中灰 · 散粒噪声模型)",
        "fov_title": "APS-C 有效视场与硅片利用率",
        "fov_full": "APS-C 3:2 全传感器 (23.3x15.5mm)",
        "fov_3k": "3K Mode 5 (28mm 零裁切)\n有效硅片: 100% (3.00x 光子)",
        "fov_4k": "4K 1.35x 裁切\n等效 37.8mm\n有效硅片: 54.9% (1.65x)",
        "fov_hd": "原厂 1080p Mode 6: 28mm 视场, 垂直 1/3 跳采 -> 33.3% 硅片",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Sony IMX571BQR-C (Ricoh GR IV) Video Readout Modes Physical Simulator")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="Label language: zh or en (default: zh)")
    parser.add_argument("--iso", type=int, default=6400, help="Simulated low-light ISO (default: 6400)")
    parser.add_argument("--fwc", type=float, default=50000.0, help="Base ISO 100 full-well capacity in e- (default: 50000)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--dpi", type=int, default=180, help="Output PNG DPI (default: 180)")
    parser.add_argument("--out", type=str, default="imx571_video_modes_comparison.png", help="Output PNG path")
    args = parser.parse_args()

    configure_fonts(args.lang)
    rng = np.random.default_rng(args.seed)

    peak_e_ll = args.fwc * (100.0 / max(args.iso, 100))
    rn_e_ll = 1.5 if args.iso >= 800 else 3.3
    lbl = get_labels(args.lang, args.iso, rn_e_ll)

    (res_4k, res_3k, res_hd), _ = run_pipeline(make_resolution_scene, peak_e=args.fwc, rn_e=3.3, rng=rng, gamma_encode=False)
    (ll_4k, ll_3k, ll_hd), (nat_4k_ll, nat_3k_ll, nat_hd_ll) = run_pipeline(
        make_lowlight_scene, peak_e=peak_e_ll, rn_e=rn_e_ll, rng=rng, gamma_encode=True
    )

    snr_4k = area_norm_snr_db(nat_4k_ll)
    snr_3k = area_norm_snr_db(nat_3k_ll)
    snr_hd = area_norm_snr_db(nat_hd_ll)
    print(f"[{args.lang}] ISO {args.iso} equal-area SNR: 3K Mode 5={snr_3k:.1f} dB, 4K 1.35x={snr_4k:.1f} dB, 1080p Mode 6={snr_hd:.1f} dB")

    isos = np.array([100, 200, 400, 800, 1600, 3200, 6400, 12800])
    e_per_px = (0.18 * args.fwc) * (100.0 / isos)
    rn = np.where(isos >= 800, 1.5, 3.3)
    snr_curve_3k = calc_snr_db(10.24, e_per_px, rn)
    snr_curve_4k = calc_snr_db(10.24 * 0.549, e_per_px, rn)
    snr_curve_hd = calc_snr_db(10.24 / 3.0, e_per_px, rn)

    fig = plt.figure(figsize=(15.5, 13.4), dpi=args.dpi, facecolor="#0f1117")
    gs = fig.add_gridspec(3, 3, height_ratios=[1.08, 1.08, 1.05], hspace=0.35, wspace=0.14,
                          left=0.055, right=0.965, top=0.865, bottom=0.055)

    fig.suptitle(lbl["suptitle"], fontsize=16.0 if args.lang == "en" else 16.5, fontweight="bold", color="#f0f4f8", y=0.972)
    fig.text(0.5, 0.936, lbl["subtitle"], ha="center", fontsize=10.0 if args.lang == "en" else 10.3, color="#94a3b8")

    titles = lbl["titles"]

    for i, (img, (t1, t2, col)) in enumerate(zip([res_4k, res_3k, res_hd], titles)):
        ax = fig.add_subplot(gs[0, i])
        ax.imshow(img)
        ax.set_title(f"{t1}\n{t2}", fontsize=10.6 if args.lang == "en" else 11.0, fontweight="bold", color=col, pad=8)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(col); sp.set_linewidth(1.8)
        if i == 0:
            ax.set_ylabel(lbl["row0_ylabel"], fontsize=9.4 if args.lang == "en" else 9.8, color="#e2e8f0", fontweight="bold", labelpad=10)
        ax.text(0.5, 0.04, lbl["row0_badges"][i], transform=ax.transAxes, ha="center", va="bottom",
                fontsize=8.8 if args.lang == "en" else 9.1, fontweight="bold", color="#ffffff",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#0f1117", edgecolor=col, alpha=0.88))

    for i, (img, (_, _, col), sv) in enumerate(zip([ll_4k, ll_3k, ll_hd], titles, [snr_4k, snr_3k, snr_hd])):
        ax = fig.add_subplot(gs[1, i])
        ax.imshow(img)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(col); sp.set_linewidth(1.8)
        if i == 0:
            ax.set_ylabel(lbl["row1_ylabel"], fontsize=10.2 if args.lang == "en" else 10.5, color="#e2e8f0", fontweight="bold", labelpad=10)
        ax.text(0.5, 0.04, lbl["row1_badges"][i].format(sv=sv), transform=ax.transAxes, ha="center", va="bottom",
                fontsize=8.8 if args.lang == "en" else 9.1, fontweight="bold", color="#ffffff",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#0f1117", edgecolor=col, alpha=0.88))

    ax_snr = fig.add_subplot(gs[2, 0:2], facecolor="#161a23")
    x_idx = np.arange(len(isos))
    ax_snr.plot(x_idx, snr_curve_3k, "-o", color="#34d399", lw=2.6, ms=6, label=lbl["snr_labels"][0])
    ax_snr.plot(x_idx, snr_curve_4k, "-s", color="#38bdf8", lw=2.6, ms=6, label=lbl["snr_labels"][1])
    ax_snr.plot(x_idx, snr_curve_hd, "-^", color="#fb7185", lw=2.6, ms=6, label=lbl["snr_labels"][2])
    ax_snr.axvline(3, color="#facc15", ls="--", lw=1.2, alpha=0.75)
    ax_snr.text(3.08, 23.0, lbl["hcg_text"], color="#facc15", fontsize=8.8, va="bottom")

    ax_snr.annotate("+2.6 dB vs 4K (+0.86 EV)", xy=(5, snr_curve_3k[5]), xytext=(4.6, snr_curve_3k[5] + 4.5),
                    color="#34d399", fontsize=8.8, fontweight="bold",
                    arrowprops=dict(arrowstyle="->", color="#34d399", lw=1.2))
    ax_snr.annotate("-4.8 dB vs 3K (-1.58 EV)", xy=(5, snr_curve_hd[5]), xytext=(4.2, snr_curve_hd[5] - 6.2),
                    color="#fb7185", fontsize=8.8, fontweight="bold",
                    arrowprops=dict(arrowstyle="->", color="#fb7185", lw=1.2))

    ax_snr.set_xticks(x_idx)
    ax_snr.set_xticklabels([f"ISO {v}" for v in isos], color="#cbd5e1", fontsize=9.2)
    ax_snr.tick_params(axis="y", colors="#cbd5e1", labelsize=9.2)
    ax_snr.set_ylim(18, 54)
    ax_snr.set_ylabel(lbl["snr_ylabel"], color="#e2e8f0", fontsize=10.5, fontweight="bold")
    ax_snr.set_title(lbl["snr_title"], color="#f0f4f8", fontsize=11.0 if args.lang == "en" else 11.3, fontweight="bold", pad=8)
    ax_snr.grid(True, color="#2a3040", ls=":", lw=0.8)
    ax_snr.legend(loc="lower left", facecolor="#0f1117", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8.5 if args.lang == "en" else 8.8)
    for sp in ax_snr.spines.values():
        sp.set_edgecolor("#334155")

    ax_fov = fig.add_subplot(gs[2, 2], facecolor="#161a23")
    ax_fov.set_xlim(-13.5, 13.5)
    ax_fov.set_ylim(-9.8, 9.8)
    ax_fov.set_aspect("equal")
    ax_fov.set_xticks([]); ax_fov.set_yticks([])
    for sp in ax_fov.spines.values():
        sp.set_edgecolor("#334155")
    ax_fov.set_title(lbl["fov_title"], color="#f0f4f8", fontsize=11.0 if args.lang == "en" else 11.3, fontweight="bold", pad=8)

    ax_fov.add_patch(patches.Rectangle((-11.65, -7.75), 23.3, 15.5, fill=True, facecolor="#1e293b", edgecolor="#64748b", lw=1.5, ls="--"))
    ax_fov.text(0, 8.3, lbl["fov_full"], ha="center", color="#94a3b8", fontsize=8.4)
    ax_fov.add_patch(patches.Rectangle((-11.65, -6.55), 23.3, 13.1, fill=True, facecolor="#34d399", alpha=0.16, edgecolor="#34d399", lw=2.2))
    ax_fov.text(-11.1, 6.0, lbl["fov_3k"], color="#34d399", fontsize=8.2 if args.lang == "en" else 8.4, fontweight="bold", va="top")
    ax_fov.add_patch(patches.Rectangle((-8.63, -4.85), 17.26, 9.71, fill=True, facecolor="#38bdf8", alpha=0.22, edgecolor="#38bdf8", lw=2.2))
    ax_fov.text(0, 0.0, lbl["fov_4k"], ha="center", va="center", color="#38bdf8", fontsize=8.8 if args.lang == "en" else 9.0, fontweight="bold")
    ax_fov.text(0, -8.9, lbl["fov_hd"], ha="center", color="#fb7185", fontsize=7.6 if args.lang == "en" else 8.0, fontweight="bold")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path, dpi=args.dpi, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
