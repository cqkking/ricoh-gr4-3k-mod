# Ricoh GR IV Zero-Crop 3K UHD Video Research (`ricoh-gr4-3k-mod`)

**English** | [简体中文](README.zh-CN.md)

> **[Active Implementation -> Forked Ricoh-GRMod (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)**  
> The active, buildable **Zero-Crop 28mm 3K UHD (`3072×1728`)** firmware patch (supporting GR IV **v1.21** & **v1.20**, bundled with **Sensor-Shift Movie SR** and **FHD Phase AF**, mutually exclusive with 4K) now lives in my forked GRMod branch:
> - **Forked GRMod Repository**: [`cqkking/Ricoh-GRMod`](https://github.com/cqkking/Ricoh-GRMod)
> - **Active 3K Branch**: [`feat/3k-2x2-zero-crop`](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)
> - **Status**: Active hardware bring-up (`a95239a` on `feat/3k-2x2-zero-crop`). `bisect` (3×3) 100% clean; `12a` lit up 28mm 2×2 pixels; `12e` falsified 14-bit; **`12f` (`SyncSig 0x1f XHS 680 -> 782 @ 32.63 fps`) built & 100% offline-verified (Unicorn 15 groups / 36 assertions on v1.21 & v1.20), awaiting hardware test** (`12g` `M0A/M0B + f4=2` backup audited & ready).
>
> *This repository (`ricoh-gr4-3k-mod`) serves as the reverse-engineering research hub, development log, and historical archive (`v1.1`–`v1.5.x`). Legacy standalone `v1.5.x` builds failed hardware verification and are superseded by the GRMod 2×2 integration above.*

## Why 2×2 Full-Width 3K?

Upstream [`Maxwooow/Ricoh-GRMod`](https://github.com/Maxwooow/Ricoh-GRMod) unlocks Ricoh's native 4K (`3840×2160`) pipeline using Sony IMX571BQR's 1×1 center-cropped readout (`4592×2584`, ~1.35× crop). This project explores the complementary path: driving **Sony IMX571BQR's native on-die 2×2 full-width 12-bit readout (`Readout mode 5`: `3122×2084 @ 37.55 fps`)** into the `3072×1728` H.264 pipeline to preserve the **full 28mm APS-C field of view** without upscaling from 1080p.

## Key Features in [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)

| Component | Details |
| :--- | :--- |
| **Target Firmwares** | Ricoh GR IV **v1.21** & **v1.20** (`fwdc248b.bin`) |
| **Sensor & LiveView (Step A)** | IMX571BQR `Readout mode 5` (`M2/M8` 12-bit 2×2 full-width `3122×2084 @ 32.63 fps`, `SyncSig 0x1f XHS=782`, `SLVS-EC #4`) mapped onto Map `0x12` (`3136×1760` total, `3072×1744` active, Dual-Tile `1536` / SRO `1600+1472`, `OX = 24`, `Win0 = 349`, `H_start = 0`, `V_start = 162`, 2×2 OB & AE/AWB grid, 2×2 pixel pitch) |
| **3K H.264 Recording (Step B)** | `3072×1728` (`movie_size = 3`), aligned Y/UV buffers (`0x510000` + `0x288000` = `0x798000`), Milbeaut VPU `0x0d -> 0x530fbea4` (`192×108` MBs / `0x5100`), genuine bitrate control (`40,000 kbps` base: 40M/48M @ 30p, 32M/38.4M @ 24p); `60p` falls back cleanly to stock FHD |
| **Sensor-Shift Movie SR** | Replaces `[Movie SR]` with `[Off]` / `[Mechanical (Sensor SR)]`, removing the stock 10% electronic SR crop margin for true zero-crop 28mm framing with 5-axis physical IBIS |
| **Video Phase AF** | Active in FHD / 60p; intentionally omits 4K-specific `movie4kaf` (whose `4592×2584` PDSP coordinates do not match 2×2 `3072×1744`), falling back safely to stock contrast AF in 3K |
| **GRMod Compatibility** | Strictly mutually exclusive with **Video Recording Enhancements (4K)** across core, metadata readback, and UI; verified compatible with **Movie Exposure Control**, HLG Photo, Battery %, HDR Gain Map, Direct Flash, and other GRMod patches |

## Repository Structure

```text
ricoh-gr4-3k-mod/
├── README.md                      # Project overview & link to active GRMod 3K fork
├── README.zh-CN.md                # Chinese overview
├── docs/
│   ├── DEV_LOG_2x2_v121.md        # Active Phase 1–4 & GRMod hardware bring-up log (Milestones 0–4)
│   ├── FEAT_4K_VIDEO.md           # Historical 4K/3K video pipeline reverse-engineering notes
│   ├── FEAT_4K_K3_PORT_HEVC.md    # Historical K-3 III / HEVC investigation notes
│   ├── v1.20_4K_STANDARD_MOD_REPORT.md
│   └── releases/                  # Archived v1.2.0–v1.5.5 historical release notes
├── src/video_4k/                  # Historical standalone Python patchers & verifiers (v1.1–v1.5)
├── tools/                         # Firmware container, RTOS, and Linux analysis utilities
└── analysis/                      # Static analysis manifests, symbol tables, and audit reports
```

## Development Log & Lessons Learned

See [`docs/DEV_LOG_2x2_v121.md`](docs/DEV_LOG_2x2_v121.md) for the complete milestone record covering:
- **Milestone 0**: Sony IMX571BQR `Readout mode 5` silicon verification and 92/92 register diff against GR IV v1.21 `M0A/M0B`.
- **Milestone 1–2**: `UpdateCisMode`, `ImageMapParameterSettingLiveViewKb636`, Dual-Tile geometry, and standalone Step A build.
- **Milestone 3–3.1**: Unified Step A + Step B integration into [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop), 3-layer mutual exclusion with 4K, Sensor-Shift Movie SR + FHD Phase AF bundling, and standalone Windows `GRMod-0.9.10-3k.exe` packaging.

## License

[GPL-2.0](LICENSE)
