# IMX571BQR Cross-Platform Firmware & Driver Reference

This document consolidates reverse-engineering findings from comparing **Ricoh GR IV (v1.20 / v1.21)** against **Pentax K-3 Mark III (v2.20)** and external **Sony IMX571** camera drivers (`opal_imx571`, `QHY268`, `ToupTek`). Only clean address maps, register diffs, and architectural conclusions are recorded here; proprietary binaries remain local-only under `archive/`.

## 1. Pentax K-3 Mark III v2.20 vs. Ricoh GR IV v1.21

Pentax K-3 Mark III and Ricoh GR IV share the same Milbeaut ISP lineage and Sony IMX571BQR sensor driver codebase (`ImageSensorIMX571Driver.cpp`).

| Item | Pentax K-3 Mark III v2.20 (`05_RTOS.bin`) | Ricoh GR IV v1.21 (`RTOS`) | Implication for 3K 2×2 Mod |
| :--- | :--- | :--- | :--- |
| **RTOS Load Base** | `0x52500000` | `0x53000000` | Same ARMv7-A instruction conventions & jump-table layout |
| **Sensor Driver Source** | `ImageSensorIMX571Driver.cpp` | `ImageSensorIMX571Driver.cpp` | Identical mode-table architecture (`jt1[]` base table + `jt2[]` mode override) |
| **`GR4_mode 5` (`jt1[5]`)** | `0x53189dd4` — assert stub (unimplemented) | `0x5397c038` — assert stub (unimplemented) | Confirmed Ricoh/Pentax never shipped an active `mode 5` 2×2 table in retail firmware |
| **`GR4_mode 5` (`jt2[5]`)** | `0x53189da4` — assert stub (unimplemented) | `0x5397cc90` — assert stub (unimplemented) | Both jump tables must be patched cleanly when enabling `mode 5` |
| **VPU / Video Pipeline** | Supports HEVC/4K (`3840×2160`) with dedicated codec profiles | Milbeaut H.264 VPU (`0x0d -> 0x530fbea4` for 4K/3K slots) | GR IV 3K (`3072×1728`, `192×108` MBs) fits natively inside the Milbeaut H.264 VPU allocation |

## 2. `opal_imx571` (`imx571_table.c`) vs. GR IV IMX571 Register Bases

Comparing GR IV's factory IMX571 register tables against the open-source `opal_imx571` reference tables (`0-c-base` 12-bit and `0-e-base` 10-bit) yielded the breakthrough that unlocked clean 2×2 LiveView and recording in `12j`.

### Bit-Depth Selector (`reg 0x0002`) & Base Alignment

| Reference / GR IV Base | ADC Bit Depth | `reg 0x0002` | Matching GR IV `SyncSig` | `XHS` (clocks) | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| GR IV `M1` (`jt1[1]`) | 16-bit | `0x80` | `SyncSig 0x01` | `1872` | Uniquely sets `0x0069=0x30, 0x006c=0xe6, 0x006d=0x00, 0x00df=0x01` |
| GR IV `M2/M8` (`jt1[2]`) | 14-bit | `0x6a` | `SyncSig 0x08` | `1562` | 24 internal ADC timing regs shifted by `+0x1e` |
| `opal_imx571` `0-c-base` / GR IV `M10/M11` (`jt1[10]`) | 12-bit | `0x54` | `SyncSig 0x20/0x21` | `900` (`f4=2`) | 92/92 common regs match GR IV `M0A/M0B`; used by stock 3×3 (`bisect`) |
| **`opal_imx571` `0-e-base` / GR IV `M6` (`jt1[6]`)** | **10-bit** | **`0x3d`** | **`SyncSig 0x1f` (stock `mode 5`)** | **`680` (`f4=1`)** | **Exact match for GR IV's factory 2×2 `SyncSig 0x1f` (`VMAX=2116`, `37.53 fps`)** |

### Exact 4-Byte Diff: GR IV `M6` vs. Sony `0-e-base`

Across all **92 common registers**, GR IV's `M6` (`1.20: 0x5397c270`, `1.21: 0x5397d838`) is byte-identical to `opal_imx571` `0-e-base` on **88/92** registers. Only 4 bytes (two 16-bit line-timing thresholds) differ because GR IV's `M6` targets a wider horizontal period:

| Register Pair | GR IV `M6` Value | Sony `0-e-base` Value | Why `mode 5` Must Restore `0-e-base` |
| :--- | :--- | :--- | :--- |
| `0x005a / 0x005b` | `0x0414` (`1044`) | **`0x0096` (`150`)** | `1044 > XHS (680)` — exceeds the `SyncSig 0x1f` line period |
| `0x0062 / 0x0063` | `0x043f` (`1087`) | **`0x01ec` (`492`)** | `1087 > XHS (680)` — exceeds the `SyncSig 0x1f` line period |

Restoring these 4 bytes exclusively when `GR4_mode == 5` inside `IMX_M0A_FLUSH` (`1.20: 0x5397ae84`, `1.21: 0x5397c44c`) makes all **92/92** common registers byte-identical to Sony `0-e-base` with zero impact on any other shooting mode.

## 3. Astronomical Camera Drivers (`QHY268` & `ToupTek`) Audit

- **QHY268 (`QHY268.img`, `QHY26800A.img`, `libqhy.a`)**: Inspected symbol tables and sensor init tables; only implements full-frame 6K (`Readout mode 0x00`) and DOL HDR (`0x03`). Software/FPGA binning is used rather than IMX571 on-die `Readout mode 5`.
- **ToupTek (`touptek_cameras.csv`)**: Confirms sensor geometry (`6280×4210` total / `6224×4168` effective) and standard full-frame/binned resolutions, with no exposed Sony register sequence for `mode 5`.
- **Conclusion**: No third-party driver provides a ready-made `mode 5` table, making the GR IV `M6 (0x3d)` + `0-e-base` `0x5a/5b/62/63` + factory `SyncSig 0x1f` synthesis the cleanest known native 2×2 configuration for IMX571BQR.
