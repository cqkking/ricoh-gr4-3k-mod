# GR IV v1.21 Reverse-Engineering Analysis Scripts

Curated read-only Capstone/ARM analysis scripts used during Milestones 1–4 to inspect `ImageMapParameterSettingLiveViewKb636`, `UpdateCisMode`, SLVS-EC bit-depth routing, and Dual-Tile geometry.

## Prerequisites
- Python 3.10+ with `capstone` (`pip install capstone`)
- Decoded GR IV v1.21 payload placed locally at `firmware/gr4_v121_payload.bin` (gitignored; see `archive/README.md`)

## Scripts
- `p2_dump_imagemap.py` — Disassemble and dump `ImageMapParameterSettingLiveViewKb636` struct writes.
- `p2_compare_maps.py` — Compare `Map 0x00/0x0a` (1×1), `Map 0x02/0x03` (3×3), and `Map 0x12` (4K/3K) geometry tables.
- `p2_bitdepth_source.py` / `p2_slvsec_bitdepth.py` — Trace SLVS-EC bit-depth selector (`#1`/`#4`/`#6`) and `UpdateCisMode` masks.
- `p2_cis_table_and_tile.py` — Inspect CIS readout tables and SRO/LDIV Dual-Tile split boundaries.
- `p2_verify_stepA_sites.py` — Static verification of Step A patch addresses on GR IV v1.21.
