# 理光 Ricoh GR IV 零裁切 3K UHD 视频研究项目 (`ricoh-gr4-3k-mod`)

[English](README.md) | **简体中文**

> **[当前活跃实现 -> 我的 Ricoh-GRMod Fork 分支 (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)**  
> 当前可编译、可与其它 GRMod 补丁叠加打包的 **28mm 零裁切 3K UHD (`3072×1728`)** 固件补丁（同时支持 GR IV **v1.21 / v1.20**，已整合 **传感器防抖** 与 **FHD 相位对焦**，与 4K 补丁三层互斥）已迁移并维护在我的 GRMod Fork 仓库对应分支中：
> - **GRMod Fork 仓库**：[`cqkking/Ricoh-GRMod`](https://github.com/cqkking/Ricoh-GRMod)
> - **3K 活跃开发分支**：[`feat/3k-2x2-zero-crop`](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)
> - **上游 PR**：[`Maxwooow/Ricoh-GRMod#97`](https://github.com/Maxwooow/Ricoh-GRMod/pull/97) — **已正式合入 `main`**（`2027-01-01`，合并提交 [`23f9361`](https://github.com/Maxwooow/Ricoh-GRMod/commit/23f93614ce8f20e716864966ed31391b540f3b7f)，合并者 `@Maxwooow`）
> - **当前状态**：**已正式合入上游 `Maxwooow/Ricoh-GRMod` `main`（`2027-01-01`，`12l` 真机验证通过）！** GR IV v1.21 实机已实现干净的 2×2 10-bit 实时取景与原生 **`3072×1728` 29.97 fps（`40.3–42.1 Mbps`、零丢帧）** 录制（物理传感器防抖正常、Dual-Tile 中缝 `ΔRGB ≈ 0.1`、`12k` 消除右边缘红边、`12l` 通过 `WINMODE=1` + `hcropZeroStub` 修复视频触控对焦画面纵向抬升）。经四轮真机 PDSP 探测（`12m-probe1..4`），已证实 IMX571 `Readout mode 5` 在硅片层不包含稀疏 PDAF 行（详见 [`docs/PHASE_AF_HARDWARE_STUDY.zh-CN.md`](docs/PHASE_AF_HARDWARE_STUDY.zh-CN.md)），3K 维持原厂反差 AF / 触控 AF / 快拍对焦，不再单开 `movie3kaf` PR。
>
> *本仓库（`ricoh-gr4-3k-mod`）作为逆向研究记录、里程碑开发日志及历史独立探索（`v1.1`–`v1.5.x`）归档维护。早期独立版 `v1.5.x` 实机验证未通过，已由上述 GRMod 2×2 集成方案取代。*

## 为什么做 2×2 全宽零裁切 3K？

上游 [`Maxwooow/Ricoh-GRMod`](https://github.com/Maxwooow/Ricoh-GRMod) 开启了原厂 4K（`3840×2160`）管线，采用 IMX571 中心 1×1 裁切读出（`4592×2584`，视角约 1.35× 裁切）。本项目探索互补方向：直接驱动 **Sony IMX571BQR 片上原生 2×2 全宽 10-bit 读出（`GR4_mode 5`：`M6 0x3d` / `0-e-base`，原厂 `SyncSig 0x1f XHS=680, VMAX=2116, 37.53 fps`）** 接入 `3072×1728` H.264 录制管线，在避免 1080p 插值拉大的同时，**完整保留 28mm APS-C 广角视野**。

## [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop) 核心特性

| 模块 | 实现说明 |
| :--- | :--- |
| **支持基线固件** | 理光 GR IV **v1.21** 与 **v1.20**（`fwdc248b.bin`） |
| **传感器与取景（Step A）** | IMX571BQR `GR4_mode 5` 路由至 **10-bit `M6`（`0x0002 = 0x3d`，仅对 mode 5 恢复 `0x5a/5b=150, 0x62/63=492`，与 Sony `0-e-base` 92/92 共有寄存器字节一致）** + 原厂 `SyncSig 0x1f`（`XHS=680, VMAX=2116`）+ 原厂 10-bit `SLVS-EC #1`（`0x3ff0`），接入 Map `0x12`（`Table C[12] = 3126`、`LDIV = 1632`、Dual-Tile `1472+1632=3104`、有效 `3072×1744`、`OX = 24`、`Win0 = 349`、2×2 OB 与 AE/AWB 网格、2×2 像素间距） |
| **3K H.264 录制（Step B）** | `3072×1728`（`movie_size = 3`）、严格对齐 Y/UV 缓冲（`0x510000` + `0x288000` = `0x798000`）、Milbeaut VPU `0x0d -> 0x530fbea4`（`192×108` 宏块 / `0x5100`）、真实码控（基准 `40,000 kbps`：30p 40M/48M、24p 32M/38.4M）；选 `60p` 自动回落原厂 FHD |
| **传感器防抖（Sensor SR）** | 影片菜单 `[Movie SR]` 变为 `[关闭]` / `[传感器SR]`，彻底消除原厂电子防抖 10% 裁切余量，实现真正的 28mm 零裁切与五轴物理防抖 |
| **视频相位对焦（Phase AF）** | FHD / 60p 下完整启用相位对焦；3K（2×2 `3072×1744`）刻意不启用针对 4K 1×1 裁切（`4592×2584`）硬编码的 `movie4kaf`，在 3K 下安全回退原厂反差对焦以防 PDSP 越界卡死 |
| **GRMod 生态兼容** | 与「视频录制增强 (4K)」在 Core、回读、UI 三层严格互斥；已实测与 **视频模式曝光控制**、HLG 照片、电量百分比、HDR Gain Map、直闪等补丁共存并通过 `selfcheck` |

## 画质与成像原理对比：3K 2×2 vs. 4K 1.35× 裁切 vs. 原厂 1080p

已由 **Sony IMX571BQR-C 官方数据手册** 确凿证实：`Readout mode 5`（`reg 0x0001 = 5`）为**片上真 2×2 垂直 2/2 行 + 水平 2/2 列加权合并**（100% 硅片利用率、零跳行），而原厂 1080p（`Readout mode 6`，`reg 0x0001 = 6`）为**垂直 1/3 跳采 + 水平 3 像素加权合并**（33.3% 硅片利用率）。完整分析见：**[`docs/VIDEO_QUALITY_COMPARISON.zh-CN.md`](docs/VIDEO_QUALITY_COMPARISON.zh-CN.md)**（[English](docs/VIDEO_QUALITY_COMPARISON.md)）。

| 评估维度 | 4K 1.35× 中心裁切 (`movie4k`) | 3K 2×2 加权合并 (`movie3k` / PR #97) | 原厂 1080p (`Readout mode 6`) |
| :--- | :--- | :--- | :--- |
| **IMX571 硬件读出模式** | 1×1 裁窗 (`~4608×2592`) → `3840×2160` | **Mode 5**：垂直 2/2 + 水平 2/2 加权合并 (`3072×1744 → 3072×1728`) | **Mode 6**：垂直 1/3 跳采 + 水平 3 加权合并 (`2080×1170 → 1920×1080`) |
| **ADC 位深** | 10-bit (`M6 0x3d`) | 10-bit (`M6 0x3d`) | 12-bit (`M10/M11 0x54`) |
| **等效焦距与视场** | 约 **37.8 mm**（1.35× 裁切） | **28 mm**（零裁切全宽） | **28 mm**（零裁切全宽） |
| **有效硅片利用率** | **54.9%**（接近 M4/3 面积） | **100%**（满血 APS-C 16:9，零跳行） | **33.3%**（垂直丢弃 2/3 的行） |
| **极限锐度 / 抗摩尔纹** | **最强**（1.2× 轻度超采） | **优秀**（像素为 1080p 的 2.56 倍，双向加权低通） | **较差**（发肉、严重垂直摩尔纹） |
| **暗光总进光量优势** | 领先 1080p **+0.72 EV** | 领先 1080p **+1.58 EV**（领先 4K **+0.86 EV** / ~+2.6 dB） | 基线（`1.0×`） |
| **果冻效应与发热** | 最高（读出 ~2600 行） | 中等（读出 1744 行，负载低约 33%） | 最低（读出 1170 行，支持 60p） |

![理光 GR IV IMX571BQR 三种视频读出模式物理仿真对比](docs/assets/imx571_video_modes_comparison.png)

*由 [`tools/imx571_readout_sim.py`](tools/imx571_readout_sim.py) 生成，可本地复现（`python3 tools/imx571_readout_sim.py --iso 6400 --out docs/assets/imx571_video_modes_comparison.png`）。*

## 仓库目录结构

```text
ricoh-gr4-3k-mod/
├── README.md                      # 英文说明（指向 GRMod Fork 3K 分支）
├── README.zh-CN.md                # 中文说明
├── docs/
│   ├── VIDEO_QUALITY_COMPARISON.zh-CN.md  # 3K 2×2 vs. 4K 1.35× 裁切 vs. 原厂 1080p 3×3 画质与成像原理对比（中/英双语）
│   ├── PHASE_AF_HARDWARE_STUDY.zh-CN.md   # IMX571 Mode 5（2×2）原生相位对焦四轮硬件实测报告（12m-probe1..4，中/英双语）
│   ├── assets/                            # 物理仿真对比图（imx571_video_modes_comparison.png）
│   ├── DEV_LOG_2x2_v121.md                # 完整开发日志（Milestone 0–5：IMX571 ADC 位深阶梯、12a–12k 实测矩阵与 12j/12k 剖析）
│   ├── GR4_MILBEAUT_ISP_MAP.md            # GR IV v1.20/v1.21 IMX571 × SyncSig 时序与 ImageMap 结构体手册
│   ├── IMX571_CROSS_PLATFORM_REFERENCE.md # Pentax K-3 III v2.20、opal_imx571 (0-e-base)、QHY268 与 ToupTek 对照
│   ├── FEAT_4K_VIDEO.md                   # 早期 4K/3K 视频管线逆向记录
│   ├── FEAT_4K_K3_PORT_HEVC.md            # 早期 K-3 III / HEVC 调研笔记
│   ├── v1.20_4K_STANDARD_MOD_REPORT.md
│   └── releases/                          # 历史版本发布说明归档（v1.2.0–v1.5.5）
├── tools/
│   ├── imx571_readout_sim.py              # IMX571 三模式物理画质仿真脚本（3K Mode 5 vs 4K 1.35× vs 1080p Mode 6）
│   ├── verify_3k_mov.py                   # 实拍 .MOV 质检脚本（丢帧检测、Dual-Tile 中缝与右边缘色偏扫描）
│   ├── reverse/                           # GR IV ImageMap / SLVS-EC 只读逆向分析脚本集合
│   └── fw_container.py / *_analyzer.py    # 固件解包、RTOS 与 Linux 分析脚本
├── analysis/
│   ├── 3k_hardware_verification.json      # 12j 实拍 .MOV 量化指标与 12k 待复核清单
│   └── *.json / *.md / *.csv              # 静态分析清单、符号表与审计报告
├── archive/
│   └── README.md                          # 本地私有二进制归档目录说明（固件/RTOS/第三方驱动均由 .gitignore 排除，不推送 GitHub）
└── src/video_4k/                          # 历史独立 Python 补丁与校验脚本（v1.1–v1.5）
```

## 开发日志与经验教训

完整逆向过程与踩坑记录见 [`docs/DEV_LOG_2x2_v121.md`](docs/DEV_LOG_2x2_v121.md)：
- **Milestone 0**：确认 Sony IMX571BQR `Readout mode 5` 2×2 全宽读出，并与 GR IV v1.21 `M0A/M0B` 完成 92/92 共有寄存器零差异核验。
- **Milestone 1–2**：拆解 `UpdateCisMode`、`ImageMapParameterSettingLiveViewKb636`、双 Tile 几何与独立 Step A 构建。
- **Milestone 3–3.1**：将 Step A + Step B、传感器防抖与 FHD 相位对焦整合至 [`cqkking/Ricoh-GRMod` (`feat/3k-2x2-zero-crop`)](https://github.com/cqkking/Ricoh-GRMod/tree/feat/3k-2x2-zero-crop)，完成三层 3K/4K 互斥校验。
- **Milestone 4**：实机二分排障（`bisect` 3×3 干净、`12a`–`12f`）、Unicorn ARM 仿真测试套件与全结构体离线审计。
- **Milestone 5**：**10-bit `0-e-base` 决定性突破（IMX571 ADC 位深 ↔ `reg 0x0002` ↔ `SyncSig XHS` 阶梯）**、`12j` 真机 2×2 3K 实时取景与 `3072×1728` 实拍跑通（`40.3–42.1 Mbps`、0 丢帧）、`12k` 右侧 10px 红边根因修复（`Table C[12]=3126`, `LDIV=1632`），`12l` 触控对焦纵向居中修复，以及**上游 PR [`Maxwooow/Ricoh-GRMod#97`](https://github.com/Maxwooow/Ricoh-GRMod/pull/97) 正式合入 `main`**（`23f9361`，`2027-01-01`）。

## 开源协议

[GPL-2.0](LICENSE)
