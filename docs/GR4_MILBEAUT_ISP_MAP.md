# Ricoh GR IV (v1.20 / v1.21) Milbeaut ISP & IMX571 Pipeline Reference

Structured hardware & firmware reference distilled from Unicorn ARM emulation, Capstone disassembly, and real-camera bring-up (`bisect`, `12a`–`12k`) on Ricoh GR IV **v1.20** and **v1.21** (RTOS Base `0x53000000`).

## 1. IMX571Driver & SyncSignalDriver Timing Ladder

| Mode / Role | `jt1` Base | `reg 0x0002` | ADC Bits | `SyncSig` | `XHS` | `VMAX` | `f4` | `fA` | Nominal FPS | SLVS-EC Mode | `UpdateCisMode` Mask |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Full Still (`M1`) | `jt1[1]` | `0x80` | 16-bit | `0x01` | `1872` | — | `1` | `1736` | — | — | — |
| High-Bit (`M2/M8`) | `jt1[2]` | `0x6a` | 14-bit | `0x08` | `1562` | — | `1` | `1452` | — | `#6` (14b) | `0x3fff` |
| 3×3 Binning (`M10/M11`, `bisect`) | `jt1[10]` | `0x54` | 12-bit | `0x20/0x21` | `900` | `1480` | `2` | `692` | `30/60` | `#4` (12b) | `0x3ffc` |
| **2×2 3K Video (`GR4_mode 5`, `12j/12k`)** | **`jt1[6]` (`M6`)** | **`0x3d`** | **10-bit** | **`0x1f` (stock)** | **`680`** | **`2116`** | **`1`** | **`692`** | **`37.53`** | **`#1` (10b, stock)** | **`0x3ff0` (stock)** |

## 2. `ImageMapParameterSettingLiveViewKb636` Geometry Reference

Comparison across stock full-width `1×1`, stock full-width `3×3`, stock `4K` crop (`Map 0x12`), and our `12k` `3K 2×2` zero-crop (`Map 0x12`):

| Parameter | Stock `Map 0x00/0x0a` (`1×1` Full) | Stock `Map 0x02/0x03` (`3×3` Full) | `12k` `Map 0x12` (`2×2` 3K Zero-Crop) | Hardware Invariant / Constraint |
| :--- | :--- | :--- | :--- | :--- |
| **`Table C[2]` (`OX`)** | `54` | `18` (`54/3`) | `24` | Optical left offset; must satisfy `OX + active_W <= LDIV_end` |
| **`Table C[12]` (`TotW`)** | `6252` | `2082` (`≈6252/3`) | **`3126`** (`6252/2`) | Exceeding `3126` (e.g. `3136` in `12j`) produces a fixed `10px` right-edge red stripe (`x=3062..3071`) |
| **`fullH`** | `6272` | `2112` | `3136` | Must be divisible by 4 pixels and 8 SLVS-EC lanes |
| **`DmaSizeH`** | — | — | `1536` | Must remain 64px-aligned (`1536 % 64 == 0`) |
| **`TotH`** | — | — | `1760` | Output sensor lines per frame (`3K` 16:9 + OB/margin) |
| **`active_W × active_H`** | — | — | `3072 × 1744` | Feeds `3072×1728` H.264 encoder cleanly |
| **Dual-Tile SRO Split** | — | — | Pipe 0: `0..1600`, Pipe 1: `1472..3104` | Overlap region covers center join (`x=1536`, verified `ΔRGB ≈ 0.1`) |
| **`LDIV` (`pf4+0x02` / `pc4_8+0x00`)** | — | — | **`1632` (`0x0660`)** | `1472 + 1632 = 3104` covers `OX 24 + 3072 = 3096` with `+8px` headroom (`<= 3126`) |
| **`Table B[2]`** | — | — | `2064` (preserved stock) | Shared with `PPUCaptureIspDriver::SetSizeH` — **do not shrink** |
| **`Win0` / `C3` / `C10` / `C11`** | — | — | `349` / `94` / `12` / `0` | 2×2 vertical window & OB/CLPOB_V alignment |
| **Pixel Pitch (`H / V`)** | `1 / 1` | `3 / 3` | `2 / 2` | Applied strictly to `Map 0x12` only |

## 3. 3K H.264 Recording Backend (`movie_size = 3`)

- **Encoded Resolution**: `3072 × 1728` (`192 × 108` macroblocks, High@L5.1)
- **Y / UV Buffer Allocation**: Y = `0x510000` (`3072 × 1728 = 5,308,416` bytes), UV = `0x288000` (`2,654,208` bytes), Total = `0x798000`
- **Milbeaut VPU**: Jump table `0x0d → 0x530fbea4`, MB allocation `0x5100` (`192 × 108 = 20,736`)
- **Bitrate Control**: Base `40,000 kbps` (`30p`: `40M / 48M`, hardware-measured `40.3–42.1 Mbps`; `24p`: `32M / 38.4M`); `60p` falls back cleanly to stock FHD (`1920×1080`)

## 4. Exact Firmware Hook Addresses (`v1.20` vs. `v1.21`, Base `0x53000000`)

| Symbol / Patch Site | GR IV v1.20 | GR IV v1.21 |
| :--- | :--- | :--- |
| `IMX_SETMODE` | `0x5397aa38` | `0x5397c000` |
| `IMX_JT1_5` | `0x5397aa70` | `0x5397c038` |
| `IMX_M6_BASE` (`jt1[6]`) | `0x5397c270` | `0x5397d838` |
| `IMX_M0A_FLUSH` | `0x5397ae84` | `0x5397c44c` |
| `IMX_JT2_5` | `0x5397b6c8` | `0x5397cc90` |
| `IMX_REG0001_SET` | `0x5397c5bc` | `0x5397db84` |
| `IMX_WRITE_REG` | `0x5397a99c` | `0x5397bf64` |
| `UpdateCisMode` 4K/3K branch | `0x53883738` | `0x53884cfc` |
| `Map 0x12` `pf4+0x02` (`LDIV`) | `0x538aad10` | `0x538ac2d4` |
| `Map 0x12` `pc4_8+0x00` (`LDIV`) | `0x538aab94` | `0x538ac158` |
| `Map 0x12` `SLVS-EC` bit depth | `0x538aad30` | `0x538ac2f4` |
| `GetPixelPitchSizeH / V` | `0x538a9f20` / `0x538a9ff0` | `0x538ab4e4` / `0x538ab5b4` |
| `VPU` jump table `0x0d` | `0x530fb404` | `0x530fb404` |
