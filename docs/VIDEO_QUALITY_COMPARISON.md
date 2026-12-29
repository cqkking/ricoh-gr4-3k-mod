# Ricoh GR IV Video Image Quality & Sensor Readout Analysis: 3K 2×2 vs. 4K 1.35× Crop vs. Stock 1080p 3×3

**English** | [简体中文](VIDEO_QUALITY_COMPARISON.zh-CN.md)

## Executive Summary

Confirmed against the **Sony IMX571BQR-C official datasheet** and GR IV RTOS `IMX571Driver::SetMode` register tables, **3K (`GR4_mode 5`, `reg 0x0001 = 5`, `3122×2084`) is true on-die 2×2 weighted binning—not 2×2 subsampling**:

- **3K 2×2 (`Readout mode 5`)**: **`Vertical 2/2-line and horizontal 2/2-line weighted binning readout mode`** — reads **100% of vertical lines (2/2)** and **100% of horizontal columns (2/2)** with on-die weighted binning (`100%` APS-C 16:9 silicon utilization, 10-bit ADC `M6 0x3d`).
- **4K 1.35× Crop (`movie4k`)**: **1×1 full-pixel center window readout** (`~4608×2592 → 3840×2160`, `54.9%` silicon utilization, 10-bit ADC `M6 0x3d`).
- **Stock 1080p (`GR4_mode 0x0b`, `reg 0x0001 = 6`)**: **`Vertical 1/3 subsampling, horizontal 3 weighted binning readout mode`** — bins 3 pixels horizontally, but **skips 2 out of every 3 rows vertically** (`33.3%` silicon utilization, 12-bit ADC `M10/M11 0x54`).

**Practical Image-Quality Verdict** (Sony IMX571BQR, 3.76 μm, RGGB Bayer, **no OLPF**):
- **Daylight / Maximum Resolution & Anti-Moiré**: **4K 1.35× Center Crop (`movie4k`)** leads via 1×1 full-pixel sampling and mild 1.2× oversampling.
- **Low-Light / True 28mm Framing / Overall Daily Balance**: **3K 2×2 Weighted Binning (`movie3k` / PR #97)** leads with 100% APS-C 16:9 silicon utilization (**+0.86 EV** total light over 4K, **+1.58 EV** over stock 1080p), symmetric H+V on-die weighted anti-aliasing, ~33% lower readout load than 4K, and zero-crop 28 mm FOV.
- **Both 4K 1.35× and 3K 2×2 decisively outperform Stock 1080p**, whose vertical 1/3 line-skipping loses 2/3 of total light and triggers severe vertical moiré on an OLPF-less sensor.


![Ricoh GR IV IMX571BQR Video Readout Modes Simulation](assets/imx571_video_modes_comparison_en.png)

> **Reproduce locally**: `python3 tools/imx571_readout_sim.py --lang en --iso 6400 --out docs/assets/imx571_video_modes_comparison_en.png` (requires `numpy`, `pillow`, `matplotlib`; models optical PSF without OLPF → RGGB Bayer mosaic → Poisson shot noise + dual-gain read noise `3.3e⁻ / 1.5e⁻` → Mode 5 2×2 binning / Mode 6 V1/3 skip + H3 binning / 1×1 crop → bilinear demosaic → equal-area SNR).

## 1. Side-by-Side Comparison

| Dimension | 4K 1.35× Center Crop (`movie4k`) | 3K 2×2 Weighted Binning (`movie3k` / PR #97) | Stock 1080p (`Readout mode 6`) |
| :--- | :--- | :--- | :--- |
| **IMX571 Readout Mode** | 1×1 Windowed (`~4608×2592`) → `3840×2160` | **Mode 5 (`reg 0x0001 = 5`)**: **V 2/2-line + H 2/2-line weighted binning** (`3072×1744 → 3072×1728`) | **Mode 6 (`reg 0x0001 = 6`)**: **V 1/3 subsampling + H 3 weighted binning** (`2080×1170 → 1920×1080`) |
| **ADC Bit Depth** | 10-bit (`M6 0x3d`) | 10-bit (`M6 0x3d`) | 12-bit (`M10/M11 0x54`) |
| **Equivalent Focal Length** | ~**37.8 mm** (1.35× crop) | **28 mm** (zero-crop full width) | **28 mm** (zero-crop full width) |
| **Effective Silicon Area** | **54.9%** (~Micro Four Thirds area) | **100%** (full APS-C 16:9, zero skipped lines) | **33.3%** (2/3 of vertical rows discarded) |
| **Photon Collection (vs. 1080p)** | **1.65×** (**+0.72 EV**) | **3.00×** (**+1.58 EV**; **+0.86 EV** over 4K) | **1.00×** (baseline) |
| **Resolution / Sharpness** | **Highest** (1.2× oversampling, crispest detail) | **Good** (2.56× pixels of 1080p, 64% of 4K) | **Lowest** (undersampled vertically, soft) |
| **Anti-Moiré / False Color** | **Best** (continuous 1×1 sampling) | **Strong** (symmetric H+V 2/2 weighted binning AA) | **Poor** (no OLPF + V 1/3 line-skipping = heavy vertical moiré) |
| **Low-Light High-ISO SNR** | **Moderate** (−2.6 dB vs. 3K at equal area) | **Best** (**+2.6 dB** over 4K, **+4.8 dB** over 1080p shot-noise equiv.) | **Worst** (vertical line-skipping loses 2/3 photons) |
| **Rolling Shutter & Heat** | Highest (~2,600 lines readout, heaviest ISP load) | Moderate (1,744 lines, ~33% lower readout load) | Lowest (1,170 lines, supports 60p) |

## 2. First-Principles Imaging Physics

### 2.1 Silicon Proof: Why 3K `Readout mode 5` Is Confirmed True 2×2 Binning
In the official **Sony IMX571BQR-C** datasheet, Sony explicitly enumerates the chip's reduced-resolution readout modes:
- **2×2 (`Readout mode 5`, `3122×2084`, max `37.55 fps`)**: *"Vertical 2/2-line and horizontal 2/2-line weighted binning readout mode."*
- **3×3 high-speed (`Readout mode 6/7`, `2080×1388`, max `111.84 fps`)**: *"Vertical 1/3 subsampling, horizontal 3 weighted binning readout mode."* (Used by GR IV stock video `GR4_mode 0x0b` → `reg 0x0001 = 6` to support 60p.)
- **3×3 full-binning (`Readout mode 10/11`, `2080×1388`, max `55.52 fps`)**: *"Vertical 3/3-line binning, horizontal 3 weighted binning."* (Too slow for 60p.)

In Sony's notation, **`2/2-line`** means **2 out of every 2 lines (100%)** are read and combined—zero lines are skipped. Furthermore, **weighted binning** applies non-uniform weights across same-color Bayer neighbors rather than naive box averaging, better preserving Bayer spatial centroids and suppressing aliasing in both horizontal and vertical axes.

### 2.2 Why 4K 1.35× Crop Wins Peak Sharpness & Anti-Moiré
GR IV omits an optical low-pass filter (OLPF) behind a very sharp 18.3 mm f/2.8 lens. `movie4k` reads the sensor center 1×1 (`H_start = 800`, ~4,608 px wide) and downsamples by ~1.2× to `3840×2160`. Continuous 1×1 sampling maximizes the Nyquist limit and eliminates inter-pixel sampling gaps, suppressing moiré on fine patterns (Siemens stars, brick walls, fabrics). Real-world Pentax K-3 Mark III reviews (sharing the IMX571BQR + Milbeaut lineage) confirm the same trade-off: cropped 4K is visibly crisper than full-width 1080p, at the cost of ~1.35–1.4× crop reducing effective sensor area to roughly M4/3.

### 2.3 Why 3K 2×2 Weighted Binning Is the Low-Light & 28mm Sweet Spot
- **Full APS-C Photon Collection**: Combining 100% of the APS-C 16:9 width collects **1.82× (+0.86 EV)** more photons than 4K 1.35× crop (both on 10-bit ADC `M6 0x3d`—an exact apples-to-apples comparison) and **3.00× (+1.58 EV)** more photons than stock 1080p `Readout mode 6` (`33.3%` area).
- **Symmetric Anti-Aliasing**: Unlike stock 1080p `mode 6` (which bins horizontally but skips 2/3 of rows vertically), `mode 5` applies **weighted binning along both H and V axes**, acting as an on-die spatial low-pass filter on an OLPF-less sensor.
- **Note on 10-bit vs. 12-bit ADC**: Both `movie3k` and `movie4k` run on IMX571's 10-bit ADC (`M6 0x3d`). Stock 1080p runs 12-bit ADC (`0x54`), but for 8-bit 4:2:0 H.264 video encoding, the 3× photon advantage (+1.58 EV) and 2.56× pixel count of 3K vastly outweigh the 10-bit vs. 12-bit raw ADC difference.

### 2.4 Why Stock 1080p (`Readout mode 6`) Still Shows Severe Moiré
Although stock 1080p `Readout mode 6` uses horizontal 3-pixel weighted binning (making it better than pure 1/9 point-skipping), its **vertical axis is 1/3 subsampling**—dropping 2 out of every 3 rows with zero vertical anti-aliasing. Behind GR IV's sharp OLPF-less lens, horizontal lines (blinds, roof tiles, bricks, foliage) still alias aggressively into vertical false color and stair-stepping.

## 3. Scenario-Based Selection Guide

- **Sensor / Optical Quality Perspective**: In bright daylight (`ISO 100–800`) when tighter ~38 mm framing works, **4K 1.35×** delivers the highest per-pixel resolution and cleanest fine textures. In night or dim indoor scenes (`ISO ≥ 1600`), **3K 2×2**'s +0.86 EV full-frame SNR advantage outweighs the 25% linear resolution difference.
- **Street & Everyday 28mm Vlog Perspective**: GR IV is a fixed 28 mm camera; cropping to **37.8 mm** changes framing completely (tight indoors/handheld and amplifies shake by 1.35×). **3K 2×2** preserves native 28 mm FOV while lifting image quality from soft, vertically aliased 1080p to near-4K clarity.
- **Firmware & Thermal Engineering Perspective**: Reading 1,744 lines instead of ~2,600 lines cuts sensor/ISP bandwidth by ~33%, improving rolling shutter and sustained recording thermals. Native full-time 2×2 Phase AF (`movie3kaf`) is being developed separately on `exp/3k-phase-af-probe` for a dedicated follow-up PR.

## 4. Recommended On-Camera ABX Verification (`12l` vs. `movie4k` vs. Stock 1080p)

Even with the Sony silicon specification confirmed, a 3-minute real-camera ABX test is recommended to measure end-to-end Milbeaut ISP sharpening, NR, and H.264 bitrate impact:
1. **Horizontal vs. Vertical Moiré Test**: Daylight `ISO 100`, film fine horizontal and vertical stripes (or window blinds) for 5 seconds in **3K (`12l`)**, **4K (`movie4k`)**, and **Stock 1080p** (step back 1.35× for 4K to match framing). Inspect 200% frame grabs—note how stock 1080p shows much worse **vertical** moiré than horizontal moiré (confirming V 1/3 subsampling + H 3-binning), while 3K stays clean on both axes.
2. **Equal-Area Low-Light SNR Test**: Tripod-mounted at night, manual `1/50 s · f/2.8 · ISO 6400`, in-camera NR off. Record a uniform gray wall in **3K** and **4K**, downscale both to `1920×1080` via FFmpeg, and measure luma noise standard deviation (expected ~+2.5 dB / ~0.86 EV advantage for 3K).
