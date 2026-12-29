# Local-Only Binary & Proprietary Research Archive (`archive/`)

This directory organizes official camera firmwares, unpacked RTOS dumps, third-party IMX571 sensor driver binaries, and intermediate build artifacts **locally on disk** for convenient offline reverse-engineering and cross-referencing.

> **Git Policy**: All files inside `archive/` except this `README.md` are strictly ignored by `.gitignore` (`archive/*`, `!archive/README.md`, `*.rtos`, `*.a`, `*.o`, `*.bin`, `*.img`). Never commit or push copyrighted Ricoh/Pentax firmware images or third-party proprietary blobs to GitHub.

## Local Directory Layout

```text
archive/
├── README.md                              # Tracked index (this file)
├── firmware/
│   └── gr4/
│       ├── gr4_v120_fwdc248b.bin          # Official Ricoh GR IV v1.20 firmware
│       ├── gr4_v121_fwdc248b.bin          # Official Ricoh GR IV v1.21 firmware
│       └── gr4_v121_payload.bin           # Decoded v1.21 payload (used by tools/reverse/p2_*.py)
├── rtos/
│   ├── off_1.20.rtos                      # Official GR IV v1.20 RTOS section (Base 0x53000000)
│   ├── off_1.21.rtos                      # Official GR IV v1.21 RTOS section (Base 0x53000000)
│   ├── 3k_1.20.rtos                       # Patched 3K 2x2 GR IV v1.20 RTOS (12k)
│   ├── 3k_1.21.rtos                       # Patched 3K 2x2 GR IV v1.21 RTOS (12k)
│   └── k3iii_v220.rtos                    # Pentax K-3 Mark III v2.20 RTOS (Base 0x52500000)
├── third_party_imx571/
│   ├── opal_imx571/                       # Open-source IMX571 reference driver (0-c-base 12b / 0-e-base 10b)
│   ├── QHY268.img / QHY26800A.img         # QHY268M/C astronomical camera firmware blobs
│   ├── libqhy.a / qhy_objs/               # QHY SDK static library & unpacked object files
│   └── touptek_cameras.csv                # ToupTek IMX571 camera mode capability table
└── builds/
    ├── gr4_v121_2x2_stepA_liveview_fwdc248b.bin  # Standalone Step A prototype build
    └── build-win-3k.sh                    # Local Windows GUI cross-compile helper
```

All distilled findings, register diffs, and disassembly address tables derived from these local binaries are documented in plain Markdown under `docs/`:
- `docs/IMX571_CROSS_PLATFORM_REFERENCE.md`
- `docs/GR4_MILBEAUT_ISP_MAP.md`
- `docs/DEV_LOG_2x2_v121.md`
