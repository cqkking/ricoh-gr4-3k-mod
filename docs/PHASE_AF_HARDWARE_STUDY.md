# Sony IMX571BQR Readout Mode 5 (2×2 Binning) Phase AF Hardware Study

*English | [简体中文](PHASE_AF_HARDWARE_STUDY.zh-CN.md)*

## Executive Summary

To evaluate whether Ricoh GR IV's Zero-Crop 3K (`3072×1728`, Sony IMX571BQR `Readout mode 5`, `GR4_mode 5`, 10-bit `0-e-base`) can support native full-time Phase Detection AF (`movie3kaf`) analogous to 4K `movie4kaf`, we built four successive ARMv7-A hardware probe firmware builds (`12m-probe1` through `12m-probe4` on `exp/3k-phase-af-probe`) and captured raw Milbeaut PDSP phase-buffer dumps directly from a GR IV (v1.21) to SD card.

**Key conclusion:**
1. **Milbeaut PDSP DMA works cleanly in 3K** (`PWCH0/1 = 0x3`, `P2M0/1 = 0x3`, `errch = 0`, zero hangs, live 10-bit pixel stream). The 3K PDSP DMA channel block stride is exactly **`0xcc0` bytes (`1,632` u16)** — matching 3K Dual-Tile `LDIV width = 1632`.
2. **No sparse PDAF pixel rows were detected in IMX571 `Readout mode 5` across 4 hardware rounds** (`y = 100..171` all 72 consecutive even+odd rows verified on a crisp vertical edge in `12m-probe4`, plus `y = 172..179` in `12m-probe3` and `y = 186..208` even rows in `12m-probe2`). Every captured row exhibited flat brightness relative to neighbors (`b_ratio ∈ [0.984, 1.019]`), high adjacent-row correlation (`> 0.971`), flat `mod-2/3/6` column ratios (`<= 0.058`), and zero L/R microlens shading skew (`skew_ln <= 0.122`).
3. **Silicon-level root cause (Sony IMX571BQR-C datasheet):** Unlike stock 1080p (`Readout mode 6`, **Vertical 1/3 subsampling**, which skips 2 of every 3 rows and therefore outputs sparse 1-row PDAF lines un-averaged) and 6K/4K (`Readout mode 0`, 1×1), `Readout mode 5` performs **on-die Vertical 2/2-line + Horizontal 2/2-line weighted analog binning**. Averaging/masking across 2×2 adjacent same-color sites in the analog/ADC domain destroys or suppresses the sparse 1-row Type-2 PDAF signal before readout — consistent with Ricoh never implementing a `Mode 5` PDSP table in retail firmware.

## Probe Hardware Matrix (`12m-probe1` – `12m-probe4`)

| Probe | Branch Commit | PDSP `MakePos` Config | Captured Data (`cur` plane 1) | Key Findings |
| :--- | :--- | :--- | :--- | :--- |
| **`12m-probe1`** (`ver=1`) | `8e242ea` | `x=216, w=2712`, `lines=15`, `first=195`, `spacing=1` | `errch=0`, live 10-bit pixels, 5 lines | Proved PDSP DMA is alive in 3K; `spacing_minus_1=0` collided with 2-row Bayer pair constraint. |
| **`12m-probe2`** (`ver=2`) | `11e80a9` | `x=216, w=1200` (Tile 0), `lines=15`, `first=186`, `spacing=2` | `4,896` u16 (`3 × 1,632`, `9` even rows `R0..R8`) | Discovered exact `PWSA1 - PWSA0 = 0xcc0` (`1,632` u16) DMA stride; `600` samples/row truncated at `2.72` rows/block. All 9 bright rows (`mean 127..416`) had zero PDAF dip, flat `mod-6` (`0.96..1.04`), flat 3-sample group skew (`0.93..1.11`). |
| **`12m-probe3`** (`ver=3`) | `63de6d0` | `x=600, w=192` (`96` u16/row, `1632/96=17.0`), `lines=54`, `first=112/113`, `spacing=2` | `3,264` u16 (`2 × 1,632`, `34` rows/file, `EV+OD`) | Verified `UpdatePos` supports up to 128 vertical entries (`0x53a88234`) and exact `17` rows/block zero-truncation alignment. Scene was mostly dark (`mean 7..9`); bright patch (`mean 30..63`, `y=172..179`) showed zero PDAF signal. |
| **`12m-probe4`** (`ver=4`) | `8eb5c95` | `x=600, w=96` (`48` u16/row, `1632/48=34.0`), `lines=68`, `first=100/101`, `spacing=2` | `1,760` u16 (`Block 0` full `34` rows + `2.67` rows, `EV+OD`) | **Clean high-contrast vertical edge** (`EV` `mean=48.1`, `OD` `mean=36.8`). All **72 consecutive even+odd rows (`y = 100..171`)** verified normal Bayer: `b_ratio ∈ [0.984, 1.019]`, `nb_corr ∈ [0.9717, 1.0000]`, `mod-6 dev <= 0.058`, `skew_ln <= 0.122`. Eliminated theoretical first-row candidates `y=108, 120, 121`. |

## Quantitative Verification (`12m-probe4`)

- **3K PDAF vertical period**: Full-res 6K has `first = 565, spacing = 210` (`1×1`), which scales to **`105` readout rows** in 2×2 (`210 / 2`).
- **Coverage summary**:
  - `y = 100..171` (all 72 consecutive even & odd rows): **0 PDAF rows** (`12m-probe4`, `< ±1.9%` brightness variance, `> 0.971` neighbor correlation across sharp edge).
  - `y = 172..179`: **0 PDAF rows** (`12m-probe3` bright patch).
  - `y = 186..208` (9 even rows): **0 PDAF rows** (`12m-probe2` bright scene).
- Combined with the IMX571BQR-C `Mode 5` 2/2 weighted binning architecture, native recording-time 2×2 Phase AF (**Path A**) is closed as a silicon-level limitation. Zero-Crop 3K (`Maxwooow/Ricoh-GRMod#97`, merged into `main` on `2027-01-01` as `23f9361`) cleanly retains stock Contrast AF / Touch AF / Snap Focus without any PDSP hacks.
