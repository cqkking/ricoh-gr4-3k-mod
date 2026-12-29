#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Verify Ricoh GR IV 3K (3072x1728) recorded .MOV files for:
  1. Stream metadata (codec, profile, resolution, fps, bitrate, duration)
  2. Frame-interval jitter & dropped frames via ffprobe
  3. Dual-Tile center seam continuity (x = W/2 - 1 vs x = W/2)
  4. Right-edge chroma/red-stripe check (last 20 columns vs interior baseline)

Requires: ffprobe, ffmpeg (standard library Python only, no Pillow/NumPy needed).

Usage:
    python3 tools/verify_3k_mov.py path/to/R0000264.MOV [more.MOV ...]
"""
import json
import subprocess
import sys
from pathlib import Path


def probe_stream(mov: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,profile,level,width,height,r_frame_rate,bit_rate,nb_frames,duration",
        "-of", "json", str(mov),
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)["streams"][0]


def check_frame_drops(mov: Path) -> tuple[int, int, float, float]:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "packet=pts_time",
        "-of", "csv=p=0", str(mov),
    ]
    pts = [float(line.strip()) for line in subprocess.check_output(cmd, text=True).splitlines() if line.strip()]
    if len(pts) < 2:
        return len(pts), 0, 0.0, 0.0
    dts = [pts[i + 1] - pts[i] for i in range(len(pts) - 1)]
    med = sorted(dts)[len(dts) // 2]
    drops = sum(1 for d in dts if d > med * 1.5)
    return len(pts), drops, min(dts), max(dts)


def extract_rgb_frame(mov: Path, ts: float, w: int, h: int) -> bytes:
    cmd = [
        "ffmpeg", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(mov),
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    raw = subprocess.check_output(cmd)
    expected = w * h * 3
    if len(raw) != expected:
        raise RuntimeError(f"Expected {expected} bytes for {w}x{h} rgb24, got {len(raw)}")
    return raw


def col_rgb_mean(raw: bytes, w: int, h: int, x: int) -> tuple[float, float, float]:
    r_sum = g_sum = b_sum = 0
    stride = w * 3
    off = x * 3
    for _ in range(h):
        r_sum += raw[off]
        g_sum += raw[off + 1]
        b_sum += raw[off + 2]
        off += stride
    return r_sum / h, g_sum / h, b_sum / h


def analyze_mov(mov: Path) -> None:
    s = probe_stream(mov)
    w, h = int(s["width"]), int(s["height"])
    br_mbps = int(s.get("bit_rate", 0)) / 1e6
    dur = float(s.get("duration", 0.0))
    n_pts, drops, dt_min, dt_max = check_frame_drops(mov)

    print(f"=== {mov.name} ===")
    print(f"  Stream : {w}x{h} {s.get('codec_name')} {s.get('profile')}@L{s.get('level')} | {s.get('r_frame_rate')} fps | {br_mbps:.2f} Mbps | {dur:.2f}s")
    print(f"  Frames : {n_pts} packets | drops={drops} | dt=[{dt_min:.6f}s, {dt_max:.6f}s]")

    ts = min(1.0, max(0.0, dur * 0.5))
    raw = extract_rgb_frame(mov, ts, w, h)

    # Dual-Tile center seam check
    c_left = col_rgb_mean(raw, w, h, w // 2 - 1)
    c_right = col_rgb_mean(raw, w, h, w // 2)
    seam_delta = tuple(abs(a - b) for a, b in zip(c_left, c_right))
    print(f"  Seam   : x={w//2-1}->{w//2} delta RGB=({seam_delta[0]:.2f}, {seam_delta[1]:.2f}, {seam_delta[2]:.2f}) @ t={ts:.2f}s")

    # Right-edge 16 columns vs interior reference (x = W - 24)
    ref = col_rgb_mean(raw, w, h, w - 24)
    ref_rg = ref[0] - ref[1]
    flagged = []
    for x in range(w - 16, w):
        r, g, b = col_rgb_mean(raw, w, h, x)
        rg_shift = (r - g) - ref_rg
        if abs(rg_shift) > 15.0:
            flagged.append((x, rg_shift))
    if flagged:
        xs = f"x={flagged[0][0]}..{flagged[-1][0]} ({len(flagged)} cols)"
        max_shift = max(abs(v) for _, v in flagged)
        print(f"  Edge   : WARNING chroma shift detected at {xs}, max |d(R-G)|={max_shift:.1f}")
    else:
        print(f"  Edge   : CLEAN (x={w-16}..{w-1} all within ±15 of interior R-G={ref_rg:+.1f})")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__.strip())
        return 2
    for arg in sys.argv[1:]:
        analyze_mov(Path(arg))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
