# 理光 Ricoh GR IV 零裁切 3K UHD 视频研究项目 (`ricoh-gr4-3k-mod`)

[English](README.md) | **简体中文**

> **[当前活跃实现 -> 我的 Ricoh-GRMod Fork 分支 (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)**  
> 当前可编译、可与其它 GRMod 补丁叠加打包的 **28mm 零裁切 3K UHD (`3072×1728`)** 固件补丁（同时支持 GR IV **v1.21 / v1.20**，已整合 **传感器防抖** 与 **FHD 相位对焦**，与 4K 补丁三层互斥）已迁移并维护在我的 GRMod Fork 仓库对应分支中：
> - **GRMod Fork 仓库**：[`cqkking/Ricoh-GRMod`](https://github.com/cqkking/Ricoh-GRMod)
> - **3K 活跃开发分支**：[`feat/3k-2x2-zero-crop`](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)
> - **当前状态**：活跃实机调通阶段（`feat/3k-2x2-zero-crop` 提交 `a95239a`）。`bisect`（3×3）实测 100% 干净；`12a` 已点亮 28mm 2×2 实景；`12e` 证伪 14-bit 假说；**`12f`（`SyncSig 0x1f XHS 680 → 782 @ 32.63 fps`）已完成双版本 15 组（36 断言）Unicorn 仿真与单测打包，待实机验证**（`12g` `M0A/M0B + f4=2` 备选方案已离线审计就绪）。
>
> *本仓库（`ricoh-gr4-3k-mod`）作为逆向研究记录、里程碑开发日志及历史独立探索（`v1.1`–`v1.5.x`）归档维护。早期独立版 `v1.5.x` 实机验证未通过，已由上述 GRMod 2×2 集成方案取代。*

## 为什么做 2×2 全宽零裁切 3K？

上游 [`Maxwooow/Ricoh-GRMod`](https://github.com/Maxwooow/Ricoh-GRMod) 开启了原厂 4K（`3840×2160`）管线，采用 IMX571 中心 1×1 裁切读出（`4592×2584`，视角约 1.35× 裁切）。本项目探索互补方向：直接驱动 **Sony IMX571BQR 片上原生 2×2 全宽 12-bit 读出（`Readout mode 5`：`3122×2084 @ 37.55 fps`）** 接入 `3072×1728` H.264 录制管线，在避免 1080p 插值拉大的同时，**完整保留 28mm APS-C 广角视野**。

## [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop) 核心特性

| 模块 | 实现说明 |
| :--- | :--- |
| **支持基线固件** | 理光 GR IV **v1.21** 与 **v1.20**（`fwdc248b.bin`） |
| **传感器与取景（Step A）** | IMX571BQR `Readout mode 5`（`M2/M8` 12-bit 2×2 全宽 `3122×2084 @ 32.63 fps`、`SyncSig 0x1f XHS=782`、`SLVS-EC #4`）接入 Map `0x12`（总宽 `3136×1760`、有效 `3072×1744`、Dual-Tile `1536` / SRO `1600+1472`、`OX = 24`、`Win0 = 349`、`H_start = 0`、`V_start = 162`、2×2 OB 与 AE/AWB 网格、2×2 像素间距） |
| **3K H.264 录制（Step B）** | `3072×1728`（`movie_size = 3`）、严格对齐 Y/UV 缓冲（`0x510000` + `0x288000` = `0x798000`）、Milbeaut VPU `0x0d -> 0x530fbea4`（`192×108` 宏块 / `0x5100`）、真实码控（基准 `40,000 kbps`：30p 40M/48M、24p 32M/38.4M）；选 `60p` 自动回落原厂 FHD |
| **传感器防抖（Sensor SR）** | 影片菜单 `[Movie SR]` 变为 `[关闭]` / `[传感器SR]`，彻底消除原厂电子防抖 10% 裁切余量，实现真正的 28mm 零裁切与五轴物理防抖 |
| **视频相位对焦（Phase AF）** | FHD / 60p 下完整启用相位对焦；3K（2×2 `3072×1744`）刻意不启用针对 4K 1×1 裁切（`4592×2584`）硬编码的 `movie4kaf`，在 3K 下安全回退原厂反差对焦以防 PDSP 越界卡死 |
| **GRMod 生态兼容** | 与「视频录制增强 (4K)」在 Core、回读、UI 三层严格互斥；已实测与 **视频模式曝光控制**、HLG 照片、电量百分比、HDR Gain Map、直闪等补丁共存并通过 `selfcheck` |

## 仓库目录结构

```text
ricoh-gr4-3k-mod/
├── README.md                      # 英文说明（指向 GRMod Fork 3K 分支）
├── README.zh-CN.md                # 中文说明
├── docs/
│   ├── DEV_LOG_2x2_v121.md        # 当前活跃开发日志（Milestone 0–4 完整记录与实机二分排障）
│   ├── FEAT_4K_VIDEO.md           # 早期 4K/3K 视频管线逆向记录
│   ├── FEAT_4K_K3_PORT_HEVC.md    # 早期 K-3 III / HEVC 调研笔记
│   ├── v1.20_4K_STANDARD_MOD_REPORT.md
│   └── releases/                  # 历史版本发布说明归档（v1.2.0–v1.5.5）
├── src/video_4k/                  # 历史独立 Python 补丁与校验脚本（v1.1–v1.5）
├── tools/                         # 固件解包、RTOS 与 Linux 分析脚本
└── analysis/                      # 静态分析清单、符号表与审计报告
```

## 开发日志与经验教训

完整逆向过程与踩坑记录见 [`docs/DEV_LOG_2x2_v121.md`](docs/DEV_LOG_2x2_v121.md)：
- **Milestone 0**：确认 Sony IMX571BQR `Readout mode 5` 2×2 全宽读出，并与 GR IV v1.21 `M0A/M0B` 完成 92/92 共有寄存器零差异核验。
- **Milestone 1–2**：拆解 `UpdateCisMode`、`ImageMapParameterSettingLiveViewKb636`、双 Tile 几何与独立 Step A 构建。
- **Milestone 3–3.1**：将 Step A + Step B、传感器防抖与 FHD 相位对焦整合至 [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)，完成三层 3K/4K 互斥校验与单文件 `GRMod-0.9.10-3k.exe` 构建。

## 开源协议

[GPL-2.0](LICENSE)
