# Ricoh GR IV Zero-Crop 3K UHD Video Research (`ricoh-gr4-3k-mod`)

**English** | [简体中文](README.zh-CN.md)

> **[Active Implementation -> Forked Ricoh-GRMod (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)**  
> The active, buildable **Zero-Crop 28mm 3K UHD (`3072×1728`)** firmware patch (supporting GR IV **v1.21** & **v1.20**, bundled with **Sensor-Shift Movie SR** and **FHD Phase AF**, mutually exclusive with 4K) now lives in my forked GRMod branch:
> - **Forked GRMod Repository**: [`cqkking/Ricoh-GRMod`](https://github.com/cqkking/Ricoh-GRMod)
> - **Active 3K Branch**: [`feat/3k-2x2-zero-crop`](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)
> - **Upstream PR**: [`Maxwooow/Ricoh-GRMod#97`](https://github.com/Maxwooow/Ricoh-GRMod/pull/97) — **MERGED into `main`** on `2027-01-01` (commit [`23f9361`](https://github.com/Maxwooow/Ricoh-GRMod/commit/23f93614ce8f20e716864966ed31391b540f3b7f), merged by `@Maxwooow`)
> - **Status**: **Merged into upstream `Maxwooow/Ricoh-GRMod` `main` (`2027-01-01`, `12l` hardware-verified)!** On real GR IV v1.21 hardware, true 2×2 on-die 10-bit LiveView and native **`3072×1728` 29.97 fps (~41 Mbps, 0 dropped frames)** recording work cleanly with both SR off and SR on (Dual-Tile center seam `ΔRGB ≈ 0.1`, right-edge chroma stripe resolved in `12k`, and video Touch-AF vertical frame shift resolved in `12l` via `WINMODE=1` + `hcropZeroStub`). Four rounds of hardware PDSP probing (`12m-probe1..4`) confirmed IMX571 `Readout mode 5` omits sparse PDAF rows at the silicon level (see [`docs/PHASE_AF_HARDWARE_STUDY.md`](docs/PHASE_AF_HARDWARE_STUDY.md)), so 3K retains stock Contrast AF / Touch AF / Snap Focus with no `movie3kaf` follow-up PR planned.
>
> *This repository (`ricoh-gr4-3k-mod`) serves as the reverse-engineering research hub, development log, and historical archive (`v1.1`–`v1.5.x`). Legacy standalone `v1.5.x` builds failed hardware verification and are superseded by the GRMod 2×2 integration above.*

## Why 2×2 Full-Width 3K?

Upstream [`Maxwooow/Ricoh-GRMod`](https://github.com/Maxwooow/Ricoh-GRMod) unlocks Ricoh's native 4K (`3840×2160`) pipeline using Sony IMX571BQR's 1×1 center-cropped readout (`4592×2584`, ~1.35× crop). This project explores the complementary path: driving **Sony IMX571BQR's native on-die 2×2 full-width 10-bit readout (`GR4_mode 5`: `M6 0x3d` / `0-e-base`, `SyncSig 0x1f XHS=680`, `VMAX=2116`, `37.53 fps`)** into the `3072×1728` H.264 pipeline to preserve the **full 28mm APS-C field of view** without upscaling from 1080p.

## Key Features in [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)

| Component | Details |
| :--- | :--- |
| **Target Firmwares** | Ricoh GR IV **v1.21** & **v1.20** (`fwdc248b.bin`) |
| **Sensor & LiveView (Step A)** | IMX571BQR `GR4_mode 5` routed to **10-bit `M6` (`0x0002 = 0x3d`, 92/92 regs matching Sony `0-e-base` via mode-5-only `0x5a/5b=150, 0x62/63=492`)** + stock `SyncSig 0x1f` (`XHS=680, VMAX=2116`) + stock 10-bit `SLVS-EC #1` (`0x3ff0`), mapped onto Map `0x12` (`Table C[12] = 3126`, `LDIV = 1632`, Dual-Tile `1472+1632=3104`, `3072×1744` active, `OX = 24`, `Win0 = 349`, 2×2 OB & AE/AWB grid, 2×2 pixel pitch) |
| **3K H.264 Recording (Step B)** | `3072×1728` (`movie_size = 3`), aligned Y/UV buffers (`0x510000` + `0x288000` = `0x798000`), Milbeaut VPU `0x0d -> 0x530fbea4` (`192×108` MBs / `0x5100`), genuine bitrate control (`40,000 kbps` base: 40M/48M @ 30p, 32M/38.4M @ 24p); `60p` falls back cleanly to stock FHD |
| **Sensor-Shift Movie SR** | Replaces `[Movie SR]` with `[Off]` / `[Mechanical (Sensor SR)]`, removing the stock 10% electronic SR crop margin for true zero-crop 28mm framing with 5-axis physical IBIS |
| **Video Phase AF** | Active in FHD / 60p; intentionally omits 4K-specific `movie4kaf` (whose `4592×2584` PDSP coordinates do not match 2×2 `3072×1744`), falling back safely to stock contrast AF in 3K |
| **GRMod Compatibility** | Strictly mutually exclusive with **Video Recording Enhancements (4K)** across core, metadata readback, and UI; verified compatible with **Movie Exposure Control**, HLG Photo, Battery %, HDR Gain Map, Direct Flash, and other GRMod patches |

## Video Quality Comparison: 3K 2×2 vs. 4K 1.35× Crop vs. Stock 1080p

Confirmed against the **Sony IMX571BQR-C official datasheet**: `Readout mode 5` (`reg 0x0001 = 5`) is **true on-die Vertical 2/2-line + Horizontal 2/2-line Weighted Binning** (100% silicon area, zero skipped lines), whereas stock 1080p (`Readout mode 6`, `reg 0x0001 = 6`) uses **Vertical 1/3 subsampling + Horizontal 3 weighted binning** (33.3% silicon area). Full analysis: **[`docs/VIDEO_QUALITY_COMPARISON.md`](docs/VIDEO_QUALITY_COMPARISON.md)**.

| Metric | 4K 1.35× Crop (`movie4k`) | 3K 2×2 Weighted Binning (`movie3k` / PR #97) | Stock 1080p (`Readout mode 6`) |
| :--- | :--- | :--- | :--- |
| **IMX571 Hardware Mode** | 1×1 window (`~4608×2592`) → `3840×2160` | **Mode 5**: V 2/2 + H 2/2 weighted binning (`3072×1744 → 3072×1728`) | **Mode 6**: V 1/3 skip + H 3 weighted binning (`2080×1170 → 1920×1080`) |
| **ADC Bit Depth** | 10-bit (`M6 0x3d`) | 10-bit (`M6 0x3d`) | 12-bit (`M10/M11 0x54`) |
| **Equivalent FOV** | ~**37.8 mm** (1.35× crop) | **28 mm** (zero-crop full width) | **28 mm** (zero-crop full width) |
| **Silicon Utilization** | **54.9%** (~M4/3 area) | **100%** (full APS-C 16:9, zero skipped lines) | **33.3%** (2/3 of vertical rows discarded) |
| **Peak Sharpness / Anti-Moiré** | **Best** (1.2× oversampling) | **Strong** (2.56× pixels of 1080p, symmetric H+V weighted AA) | **Poor** (soft, heavy vertical moiré) |
| **Low-Light Photon Advantage** | **+0.72 EV** vs. 1080p | **+1.58 EV** vs. 1080p (**+0.86 EV** / ~+2.6 dB over 4K) | Baseline (`1.0×`) |
| **Rolling Shutter / Heat** | Highest (~2,600 lines) | Moderate (1,744 lines, ~33% less load) | Lowest (1,170 lines, 60p) |

![Ricoh GR IV IMX571BQR Video Readout Modes Simulation](docs/assets/imx571_video_modes_comparison_en.png)

*Reproducible simulation generated by [`tools/imx571_readout_sim.py`](tools/imx571_readout_sim.py) (`python3 tools/imx571_readout_sim.py --lang en --iso 6400 --out docs/assets/imx571_video_modes_comparison_en.png`).*

## Repository Structure

```text
ricoh-gr4-3k-mod/
├── README.md                      # Project overview & link to active GRMod 3K fork
├── README.zh-CN.md                # Chinese overview
├── docs/
│   ├── VIDEO_QUALITY_COMPARISON.md        # 3K 2×2 vs. 4K 1.35× crop vs. Stock 1080p 3×3 image quality & sensor analysis (EN / ZH)
│   ├── PHASE_AF_HARDWARE_STUDY.md         # IMX571 Mode 5 (2×2) native Phase AF hardware probe study (12m-probe1..4, EN / ZH)
│   ├── assets/                            # Simulation figures (imx571_video_modes_comparison_en.png / imx571_video_modes_comparison.png)
│   ├── DEV_LOG_2x2_v121.md                # Complete Milestones 0–5 log (IMX571 ADC ladder, 12a–12k matrix, 12j/12k analysis)
│   ├── GR4_MILBEAUT_ISP_MAP.md            # GR IV v1.20/v1.21 IMX571 x SyncSig timing & ImageMap struct reference
│   ├── IMX571_CROSS_PLATFORM_REFERENCE.md # Pentax K-3 III v2.20, opal_imx571 (0-e-base), QHY268 & ToupTek comparison
│   ├── FEAT_4K_VIDEO.md                   # Historical 4K/3K video pipeline reverse-engineering notes
│   ├── FEAT_4K_K3_PORT_HEVC.md            # Historical K-3 III / HEVC investigation notes
│   ├── v1.20_4K_STANDARD_MOD_REPORT.md
│   └── releases/                          # Archived v1.2.0–v1.5.5 historical release notes
├── tools/
│   ├── imx571_readout_sim.py              # Physical readout simulator (3K Mode 5 vs 4K 1.35× vs 1080p Mode 6)
│   ├── verify_3k_mov.py                   # CLI .MOV verifier (drop-frame, Dual-Tile seam, right-edge chroma scan)
│   ├── reverse/                           # Curated read-only Capstone/ARM scripts for GR IV ImageMap & SLVS-EC
│   └── fw_container.py / *_analyzer.py    # Firmware container, RTOS, and Linux analysis utilities
├── analysis/
│   ├── 3k_hardware_verification.json      # Structured 12j hardware .MOV metrics & 12k verification checklist
│   └── *.json / *.md / *.csv              # Static analysis manifests, symbol tables, and audit reports
├── archive/
│   └── README.md                          # Index of local-only gitignored firmware/RTOS/3rd-party binary archive
└── src/video_4k/                          # Historical standalone Python patchers & verifiers (v1.1–v1.5)
```

## Development Log & Lessons Learned

See [`docs/DEV_LOG_2x2_v121.md`](docs/DEV_LOG_2x2_v121.md) for the complete milestone record covering:
- **Milestone 0**: Sony IMX571BQR `Readout mode 5` silicon verification and 92/92 register diff against GR IV v1.21 `M0A/M0B`.
- **Milestone 1–2**: `UpdateCisMode`, `ImageMapParameterSettingLiveViewKb636`, Dual-Tile geometry, and standalone Step A build.
- **Milestone 3–3.1**: Unified Step A + Step B integration into [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop), 3-layer mutual exclusion with 4K, Sensor-Shift Movie SR + FHD Phase AF bundling.
- **Milestone 4**: Hardware bisect (`bisect` 3×3 clean, `12a`–`12f`), Unicorn ARM emulator verification suite, and Milbeaut full-struct offline audit.
- **Milestone 5**: **10-bit `0-e-base` breakthrough (`IMX571` ADC bit-depth ↔ `reg 0x0002` ↔ `SyncSig XHS` ladder)**, `12j` clean LiveView & native `3072×1728` real hardware recording (`40.3–42.1 Mbps`, 0 dropped frames), `12k` 10px right-edge fix (`Table C[12]=3126`, `LDIV=1632`), `12l` Touch-AF vertical centering fix, and **merged upstream PR [`Maxwooow/Ricoh-GRMod#97`](https://github.com/Maxwooow/Ricoh-GRMod/pull/97)** (`main`, `23f9361`, `2027-01-01`).

## License

[GPL-2.0](LICENSE)
