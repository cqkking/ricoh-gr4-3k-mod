# Ricoh GR IV v1.21 — 零裁切 2×2 真 3K (`3072×1728`) 开发里程碑与经验记录

> 基线固件：`gr4_v121_fwdc248b.bin`（`BASE=0x53000000`, `RTOS_OFFSET=0x17d28`, `RTOS_LEN=0x140ce00`）  
> 目标架构：在 Map `0x12`（原厂 4K 双 Tile 管线 Plan 3）上启用 Sony IMX571BQR 原生 2×2 全宽读出（`Readout mode 5`, `3122×2084`, 12-bit, 37.55 fps），接已验证的 3K (`3072×1728`) 编码后端，实现 28mm 零裁切光学真 3K，并保留合入 `Maxwooow/Ricoh-GRMod` 的洁净结构。

---

## Milestone 0（Phase 1）：推翻“IMX571 无片上 2×2”假设，锁定 `Readout mode 5`

### 关键发现
1. **GR IV v1.21 / K-3 III v2.20 审计**：两款原厂固件的 `GetPixelPitchSizeH/V` 与 `ImageMapParameterSettingLiveViewKb636` 均只配置了 `1×1` 与 `3×N`（`3×3/5/7/9/13`），**原厂未启用 2×2**。
2. **Sony 官方 IMX571BQR Flyer (2018) + 工业彩色相机实测交叉验证**：
   - Sony 官方明确列出 **`Readout mode 5`：`3122 (H) × 2084 (V)`、12-bit、37.55 fps**（精确为 `6244×4168` 的 2×2 全宽）。
   - RisingCam `MTR3CMOS26000KPA`（IMX571BQR 彩色）实测 `37 fps @ 3104×2084`，帧率翻倍至 37 fps，证实为**硅片原生 2×2 彩色读出**（非 FPGA 后期合并）。
3. **开源 Ambarella Linux 驱动（`Opal-Camera/tadpole-gpl2` `imx571_table.c`）+ GR IV v1.21 0 差异验证**：
   - **重要纠偏（经验教训 #1）**：早期仅看 GR4 的 5 个 `SetMode` 分支，曾误判 `reg 0x0002`（`0x54`/`0x3d`/`0x80`）是读出模式号；对照 `imx571_table.c` 并反汇编 `0x5397db80..0x5397dbf0` 后证实：
     - `reg 0x0002` 控制 **ADC 位深与时钟基准**（`0x54` = 12-bit c-base、`0x3d` = 10-bit e-base、`0x80` = 14-bit）。
     - **`reg 0x0001` bits `[4:0]`（mask `0x1f`）** 才是 Sony Readout Mode 编号，通过 `SetRegBitField`（`0x5397bf64`）写入。
   - **0 差异验证**：GR IV v1.21 的 `M0A/M0B`（`0x5397c074`，12-bit 3×3）与开源 `Opal mode 0`（12-bit 1×1 全像素）的 **92 个共有模拟/ADC/时序寄存器完全 100% 一致（Diffs = 0）**。切出 `Readout mode 5` 不需要猜测模拟时序寄存器。

---

## Milestone 1（Phase 2）：完整拆解 `UpdateCisMode`、`ImageMap` 结构体与双 Tile / SLVS-EC 位深

### 1. `IMX571ControlService::UpdateCisMode` (`0x53975bc4`) `0x2c` 字节结构体
- `+0x00 (u8)`: `GR4_mode` → `SetMode` (`0x5397c000`)（`0x06`=10b 4K, `0x0b`=12b 3×3 `reg 0x0001 = 6`）
- `+0x01 (u8)`: `reg 0x0003` (`IMX571_SMD`)
- `+0x02/+0x04/+0x06 (u16)`: `reg 0x0014` (`SVR`), `0x0016` (`SPL`), `0x0018/0x0019` (`SHR`)
- `+0x1b (u8)`: `reg 0x0007`（垂直裁窗使能）
- `+0x1c/+0x1e (u16)`: `reg 0x0008/0x0009`（`Win0` 起始行）、`reg 0x000a/0x000b`（`Win1` 高度）
- `+0x20/+0x24 (u8)`: `reg 0x0162`/`0x01d8`（水平裁窗使能；2×2 全宽必须置 `0`）

### 2. `UpdateCisMode` 路由 (`0x53883DEC` / `0x53882EA4`)
- `DriveMode 5/6`（4K 30p/24p）→ `r7 = 0x0b` → `0x538843e0`：原厂写 `GR4_mode = 6`（10-bit `0x3ff0`）、开水平裁窗（`+0x20=1, +0x24=1`）、开垂直裁窗（`+0x1b=1`）。
- `DriveMode 2/3/4`（FHD 3×3）→ `r7 = 0x0d` → `0x53884200`：原厂写 `GR4_mode = 0x0b`（12-bit `0x3ffc`）、关水平裁窗、开垂直裁窗（`+0x1b=1`）。

### 3. `ImageMapParameterSettingLiveViewKb636::InitializeImageMapParameter` (`0x538A9DE8`)
- **关键架构结论（经验教训 #2）**：整个 LiveView/ISP 主管线（`0x53650000..0x53680000`）中**没有任何硬编码的 `4592`/`4736`/`2064`/`2112`**，全部尺寸均从 `ImageMapParameterSettingLiveViewKb636` 动态读取！
- **选择复用 Map `0x12`（双 Tile Plan 3）而非强改 Map `0x03`（单 Tile Plan 2）的理由**：
  1. `3122 px` 超过 `deVIS` 4K 分界阈值（`> 2704 px`）；复用 Map `0x12` 双 Tile（`+0x16 = 2`, `+0x14 = 0x16` `SetLineBufOutputPattern` 动态 6-strip 分配）可彻底规避 M10V 单 Tile 行缓存上限，同时 100% 保持原厂拍照 LiveView 与 1080p60（Map `0x02/0x03`）不受影响。
  2. 可直接复用 `Maxwooow/Ricoh-GRMod` 在 v1.21 上已验证的 4K 基础设施（`IsDebug4KMovie` `0x538AE1A8`、Kind-5 相位缓冲 `0x536509C0` 扩容至 `#0x10` = 614 KB、Sensor-Shift Movie SR）。

#### Map `0x12` 关键结构体地址（v1.21）
- **Struct A (`+0x1c0`, `0x14` bytes)**：
  - `+0x1c0` total H = `4736 (0x1280)` @ `0x538aa078` → **2×2 目标 `3136 (0x0c40)`**
  - `+0x1c2/+0x1c6/+0x1ca` active V = `2584 (0x0a18)` @ `0x538a9f98` → **2×2 目标 `1760 (0x06e0)`**（或 `1752`）
  - `+0x1c4/+0x1c8` active H = `4592 (0x11f0)` @ `0x538aa080` → **2×2 目标 `3104 (0x0c20)`**
  - `+0x1d0` H-start offset = `0` @ `0x538aa0a0` → **2×2 目标 `14 (0x000e)`**（对照 1×1=28, 3×3=10）
- **Struct B (`+0x734`, `0x26` bytes)**：
  - `+0x734` tile_w = `2304 (0x0900)` @ `0x538aa570` → **2×2 目标 `1536 (0x0600)`**
  - `+0x736/+0x74e` total V = `2592 (0x0a20)` @ `0x538aa614` → **2×2 目标 `1760 (0x06e0)`**
  - `+0x74c` total H = `4736 (0x1280)` @ `0x538aa5dc` → **2×2 目标 `3136 (0x0c40)`**
  - `+0x73c/+0x73e/+0x740` crop start `800/796/821` → **2×2 全宽水平 `0`、垂直居中 `162/187`**
  - `+0x748` LineBuf pattern = `0x16`（保持不变）、`+0x74a` tiles = `2`（保持不变）

### 4. M10V SLVS-EC 接收器位深 (`SetupSlvsEcInput` `0x53a88f48`)
- `[ip, #0x42]` 控制硬件位深：`1`→10-bit (`sl=1`), `4`→12-bit (`sl=2`), `6`→14-bit (`sl=3`)。
- 在 `ImageMapParameterSettingLiveView` (`0x538a6b48` / `0x538a73ac`) 填充至 `[r4, #0x42]`。

---

## 下一步计划（Milestone 2：Step A 2×2 LiveView 点亮验证版）
1. 核实 `0x538a73ac` 确认 Map `0x12` 的 SLVS-EC 位深字节（确保 12-bit 匹配 `Readout mode 5`）。
2. 在 `~/dev/gr4-workspace/scripts/build_v121_2x2_stepA.py` 中生成 **Step A（仅点亮 2×2 全宽取景，暂不改 3K 录制编码）** 补丁：
   - 启用 `IsDebug4KMovie = 1` (`0x538AE1A8`) + Kind-5 缓冲 `#0x10` (`0x536509C0`)；
   - `IMX571Driver::SetMode` 增加/复用 `Readout mode 5`（12-bit `0x54` 基底 + `reg 0x0001 = 5`）；
   - `UpdateCisMode` (`0x538843e0`) 将 4K 路由切至 `Readout mode 5`（12-bit `0x3ffc` + 关水平裁窗）；
   - `ImageMapParameterSettingLiveViewKb636` 更新 Map `0x12` 尺寸为 `3136×1760`（active `3104×1760`）、`GetPixelPitchSizeH/V` 更新 Map `0x12` 为 `2×2`。
3. 离线完成双 `word_sum`、Capstone 反汇编、寄存器/地址完整性自动校验，输出可供实机验证的 `fwdc248b.bin`。

---

## Milestone 3 — Ricoh-GRMod 集成（Step A + Step B 合一，与 4K 严格互斥）

- **仓库与分支**：`~/dev/gr4-workspace/Ricoh-GRMod`（分支 `feat/3k-2x2-zero-crop`）
- **核心设计**：
  1. **复用 GRMod 原生菜单开关架构**：`movie3k.ts` 复用 `installMovie4k` 的「帧速率 / 分辨率」子菜单、`MOVIE_BYTE` bit 1、`MOVIE4K_LATCH` 与 60p 自动回落 FHD 逻辑，但将选项文案替换为 `3K` / `3K 30p` / `3K 24p`。选择 `FHD` 或 `60p` 时走 100% 原厂管线，零干扰；即使 2×2 实机测试遇到异常也可直接在相机菜单切回 `FHD`。
  2. **Step A + Step B 完整合一（支持 GR IV 1.20 与 1.21）**：
     - **Step A（传感器与取景 2×2 全宽）**：通过 `patch.append()` 动态追加 ARM stub（无需覆写 dead code cave），完成 `IMX571Driver::SetMode`（`GR4_mode=0x05` → `M0A/M0B` 12-bit `0x54` + `reg 0x0001=5`）、`UpdateCisMode` 4K 分支去 H-crop + 12-bit 掩码、`ImageMapParameterSettingLiveViewKb636` Map `0x12`（`3136×1760` 总宽 / `3104×1744` 有效 / Dual-Tile `1536` / `Win0=187`）、`GetPixelPitchSizeH/V` Map `0x12` 仅改为 `2×2`、Kind-5 phase buf 扩至 `0x10`。
     - **Step B（3K `3072×1728` 录制后端）**：仅作用于 `movie_size=3`（3K 槽位），涵盖 Width/Height/YUV Getters（Y `0x510000` + UV `0x288000` = `0x798000`）、`CodecParamInit`、Milbeaut VPU `0x0d -> 0x530fbea4`（`192×108` MBs / `0x5100` alloc）、回放分辨率检查、静态分辨率表及真实 H.264 码控（`75,000 -> 40,000 kbps`，即 30p 40M/48M、24p 32M/38.4M）。
  3. **三层严格互斥（与 4K 补丁绝不打架）**：
     - **Core 构建层**：`engine.ts` 与 `gr4v120/aspect/build.ts` 同时开启 `movie3k` 与 `movie4k` 直接抛出 `FirmwareError('bad-edit')`。
     - **固件回读层**：`package.ts` 使用 `f5` 第 7 位（`FEATURE5_MOVIE_3K = 128`）记录 3K 标志，并在 `decodeRecord` 中拒绝 `movie3k && movie4k`。
     - **UI 交互层**：`ui/src/pages/features.tsx` 新增独立开关「3K 零裁切视频 (28mm 2×2)」，与「视频录制增强 (4K)」自动互斥联动（开 3K 自动关 4K，开 4K 自动关 3K）。
- **验证结果**：
  - `npm run typecheck`（`core` + `ui`）：通过
  - `npx vite build`（`ui/dist/`）：通过（14.5s）
  - `npm -w ui test -- test/video-plus.test.mjs test/inspect.test.mjs`：20/20 通过（含 3K/4K UI 互斥单测）
  - `npm -w core test -- test/movie3k.test.ts`：GR IV 1.21 与 1.20 真机官方固件均通过（单独构建 3K + 合并 HLG/电量百分比/视频曝光/HDR/闪光灯构建 + 全量 `selfcheck` + 回读校验 + `movie3k && movie4k` 互斥报错校验）
- **本阶段经验教训**：
  - GRMod 的 `selfcheck` (`changes_inside_planned_ranges`) 会严格审计 RTOS 区域内的每一个改动字节是否全部记录在 `patch.words` 中；修改 16-bit 静态分辨率表时不可直接调 `patch.write()`，必须按 4 字节对齐读改后通过 `patch.setWord()` 写入。
## Milestone 3.1 — 合入传感器防抖（Sensor SR）与 FHD 相位对焦、输出独立单文件

- **新增提交**：`Ricoh-GRMod` 分支 `feat/3k-2x2-zero-crop` 提交 `3d315e3`
- **关键改动**：
  1. **联动传感器防抖（`movieSr`）**：开启「3K 零裁切视频」时自动启用物理传感器防抖（`[Movie SR]` 变为 `[关闭] / [传感器SR]`），彻底移除原厂电子防抖 10% 裁切余量，在 3K 与 FHD 下均支持无裁切五轴物理防抖。
  2. **联动视频相位对焦（`videoAf`）并规避 `movie4kaf` 几何冲突**：FHD / 60p 下启用完整相位对焦；3K（2×2 `3104×1744`、`H_start=0`）刻意不启用针对 4K 1×1 裁切（`4592×2584`、列 `800..5535`、`width=4728`）硬编码的 `movie4kaf`，在 3K 下安全回退原厂反差对焦，避免 PDSP 窗口越界卡死或 SEN DMA 报错。
  3. **单文件 Windows 构建**：使用 Go `1.24.7` 交叉编译生成独立单文件 `GRMod-0.9.10-3k.exe`（`21,975,552` bytes，SHA-256 `f0f83c393cb58511240af1016b085beef40d9316265dca1dce2ae12ef154554a`），并实测 GR IV v1.21 / v1.20 全套组合打包（`movie3k + movieSr + videoAf + movieExposure + HLG + batteryPercent + hdrGainMap + directFlash`）通过 `selfcheck` 与元信息回读。

---

## Milestone 4 — 实机二分排障（`bisect` / `12a–12f`）、`12g` 备选与全量离线审计

- **对应 GRMod 提交**：`cqkking/Ricoh-GRMod` 分支 `feat/3k-2x2-zero-crop`（`478e032` .. `a95239a`）

### 1. 硬件实测矩阵与根因收敛

| 版本 | 核心配置 | 实机表现 | 结论 |
| :--- | :--- | :--- | :--- |
| `bisect` | `M11` 3×3 (`reg 0x0001=6`) + `M0A_BASE (0x54/0x88)` + `SyncSig 0x20 (f4=2)` + `SLVS-EC #4` | **100% 画面干净** | 验证 3K 管线、Map `0x12` 主体与双 Tile 框架本身无问题 |
| `12a/b/c` | `M5` 2×2 (`reg 0x0001=5`) + `M2_BASE (0x6a/0x22)` + `SyncSig 0x1f (XHS=680, f4=1)` + `#4` + `0x3ffc` | **出 28mm 实景** + 周期白/洋红竖纹 + ~15% 右侧黑边 | 证明 2×2 12-bit 读出已点亮，但存在约 13–15% 行尾截断 |
| `12d` | `M5` + `M0A_BASE (0x54/0x88)` + `SyncSig 0x1f (XHS=680, f4=1)` + `#4` | 黑屏 + 双 Tile 各一条洋红竖带（~70–86%） | 证实 `M0A_BASE` 不能直接配 `f4=1 / XHS=680` |
| `12e` | `M5` + `M2_BASE` + `SyncSig 0x1f` + `SLVS-EC #6 (14-bit)` + `0x3fff` | **100% 全黑屏** | 证伪 14-bit 假说，钉死 `M2_BASE + reg 0x0001=5` 输出 **12-bit (`#4`)** |
| **`12f`（待测）** | `12a` + `SyncSig 0x1f XHS: 680 → 782` (`0x30e`, `32.63 fps`) | 已打包 `GRMod-0.9.10-3k-12f.exe`（待实测） | 匹配 `M2_BASE` 内部 24 个 ADC/列时序寄存器 `+0x1e` 偏移，修复 `1 - 680/782 = 13.04%` 行尾截断 |
| **`12g`（备选）** | `M5` + `M0A_BASE` + `SyncSig 0x1f (XHS=1360, f4=2, fA=346)` | 1.20/1.21 精确 1-word 补丁已离线审计就绪 | 若 `12f` 仍有列竖纹，切换至 `bisect` 同源 `f4=2` 路线（`37.53 fps`） |

### 2. 全量离线验证与跨机型查证（P0–P2）
- **Unicorn ARM 仿真（`tools/movie3k/check.py`）**：扩充至 15 组（36 条断言），新增 `SyncSig 0x1f` 仿真校验（`1.20: 0x5398508c`、`1.21: 0x53986654`，`XHS: 680 → 782`），GR IV `1.21` 与 `1.20` 均 **100% PASS**。
- **核心与组合 Vitest 回归**：`movie3k.test.ts`（独立、4K 互斥、8 项特性组合）、`moviemenu.test.ts`（1.21/1.20 原生 4K 与 Movie SR 零回归）、`aspect.test.ts`、`aspect-asm.test.ts` 全部通过。
- **Milbeaut 全结构体与硬件链路审计**：
  - 对 `ImageMapParameterSettingLiveViewKb636` 写出的整段 `ImageMap` 结构体（`0x000..0xf00`）做了 `12f` vs 原厂 4K vs 原厂 3×3 `Map 0x03` 逐半字 diff，确认 0 个遗漏的 4K 残留值（`+0x7c2/+0x7ce/+0x7da = 1812` 为辅助测光/对焦窗，已在 `bisect` 验证无害）。
  - 复核 `SetupLdiv`（`0x5387ad2c` → `0x5387aac8`）与 `SetupSlvsec`（`0x53a88f48`）：`pf4+0x02 = 1600`、`fullH = 3136`（4 像素 & 8-lane 整除）、Pipe 1 终点 `1472 + 1600 = 3072 <= 3136`、12-bit 打包行步长 `2400` 字节严格 32 字节对齐。
  - 逆向曝光/同步换算（`0x53987d00`）：`12f` 下 `XHS=782` 算得 `14 ms`（原厂 `12 ms`），无溢出截断；`12g` 下 `fA × f4 = 346 × 2 = 692` 严格等价。
  - 排查 `UpdateCisMode` 另一 `mov r2, #6` 分支（`0x53884424`）：确认属于 `r7 = 0x0a` 非 4K/3K 路径，无遗漏分支。
- **跨机型参考查证**：
  - 反汇编 **Pentax K-3 Mark III v2.20**（`05_RTOS.bin`，基址 `0x52500000`）：确认其与 GR IV 共用同源 `ImageSensorIMX571Driver.cpp`，且 `jt1[5]`（`0x53189dd4`）与 `jt2[5]`（`0x53189da4`）同样是 assert 占位桩，未启用 `mode 5`。
  - 检查本地 `ref_imx571`（`opal_imx571/imx571_table.c`、`QHY268`）：仅含全像素 6K（`0x00`）与 DOL HDR（`0x03`），无原生 `mode 5` 表。
- **一键防呆构建脚本**：在 `Ricoh-GRMod` 新增 `tools/movie3k/build-win.sh`，自动完成 `npm run build` → `ui/dist` 同步到 `shell/web`（`//go:embed all:web`）→ `-H windowsgui` 编译 → 自动校验 PE `Subsystem == 2` 与内嵌 JS 指纹。

### 3. 关键经验教训
1. **传感器基线与 `SyncSig` 强耦合**：`M2/M8` 的 24 个内部 ADC/列时序寄存器（`0x0559..0x0642`）整体后移 `+0x1e`，对应 `XHS = 782`；套用 `XHS = 680` 会直接截断行尾 13.04%。而 `M0A/M0B` 必须配 `f4 = 2`，混配 `f4 = 1` 会失步黑屏。
2. **单变量硬件证伪最快**：`12e`（`#6` 14-bit 全黑）对照 `12a`（`#4` 12-bit 出图），一轮即排除位深嫌疑，迅速锁定 `XHS` 行周期根因。
3. **复用字段切勿按字面盲改**：`Table B[2] = 2064` 同时服务 `PPUCaptureIspDriver::SetSizeH`，必须保留原厂值；真正需要收紧的是 `pf4+0x02`（LDIV 宽）、`pc4_8+0x00` 与 SRO 双 Tile 边界。
4. **打包链路必须自动化校验**：`shell/main.go` 嵌入的是 `shell/web` 而非 `shell/dist`，通过脚本强制同步并检查 `.exe` 内嵌 JS 字符串，彻底杜绝打入旧前端代码。

---

## Milestone 5 — 10-bit `0-e-base` 核心突破、真机 2×2 3K 实拍跑通（`12j`）与右侧 10px 红边修复（`12k`）

- **对应 GRMod 整理后提交**：`cqkking/Ricoh-GRMod` 分支 `feat/3k-2x2-zero-crop`（`e19a7ca` + `0ed47a1` + `23f9361` / `12l`），已于 `2027-01-01T08:29:02Z` 正式合入上游 `Maxwooow/Ricoh-GRMod` `main`（PR #97，合并提交 `23f93614ce8f20e716864966ed31391b540f3b7f`，合并者 `@Maxwooow`）。

### 1. 决定性根因突破：IMX571BQR ADC 位深 ↔ `reg 0x0002` ↔ `SyncSig XHS` 阶梯

在 `12f`、`12g`、`12h` 连续出现花屏、`12i` 出现“干净全黑屏且 AE 将快门/光圈/ISO 全部拉满（证明帧同步有效但像素全零）”之后，通过仿真 GR IV v1.21 全部 `SyncSignalDriver` 初始化块，并与 `opal_imx571`（`0-c-base` 12-bit vs `0-e-base` 10-bit）逐寄存器交叉比对，彻底解开了 IMX571BQR 在 GR IV 上的 ADC 位深与行周期阶梯关系：

| ADC 位深 | GR IV 传感器基线 | `reg 0x0002` | 对应 `SyncSig` | `XHS` / `VMAX` / `f4` / `fA` | 关键特征与实测结论 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **16-bit** | `M1` (`jt1[1]`) | `0x80` | `SyncSig 0x01` | `XHS = 1872`, `fA = 1736` | 独有 `0x0069=0x30, 0x006c=0xe6, 0x006d=0x00, 0x00df=0x01`；硬套 `XHS=680`（`12i`）有效帧同步但全零黑屏 |
| **14-bit** | `M2/M8` (`jt1[2]`) | `0x6a` | `SyncSig 0x08` | `XHS = 1562`, `fA = 1452` | 24 个 ADC 时序寄存器整体后移；硬套 `XHS=680/782`（`12a/e/f`）必出竖纹或全黑 |
| **12-bit** | `M10/M11` (`jt1[10]`, `0-c-base`) | `0x54` | `SyncSig 0x20/0x21` | `XHS = 900`, `VMAX = 1480`, `f4 = 2`, `fA = 692` | 原厂 3×3 (`bisect`) 基线；硬配 `SyncSig 0x1f`（`12d/g/h`）均出现黑屏 + 3 条彩色竖带 |
| **10-bit（正解）** | **`M6` (`jt1[6]`, `0-e-base`)** | **`0x3d`** | **`SyncSig 0x1f`（`GR4_mode 5` 原厂）** | **`XHS = 680`, `VMAX = 2116`, `f4 = 1`, `fA = 692` (`37.53 fps`)** | **`SyncSig 0x1f` 本身就是 Sony/Ricoh 为 10-bit 2×2 设计的行周期**；`M6` 与 `0-e-base` 在 88/92 个共有寄存器上字节一致，仅 `0x005a/5b`（`1044` vs `150`）和 `0x0062/63`（`1087` vs `492`）超出 `XHS=680` |

**核心结论**：此前 `12a`–`12i` 一直在尝试用 12/14/16-bit 传感器基线去迁就 `SyncSig 0x1f`（`XHS=680`），方向正好相反——**`SyncSig 0x1f` 原厂就是 10-bit 2×2 时序**。只要将 `IMX_JT1_5` 路由至 `IMX_M6_BASE`（`0x3d`），并在 `IMX_M0A_FLUSH` 仅针对 `GR4_mode == 5` 将 `0x005a/5b` 恢复为 `0x0096`（150）、`0x0062/63` 恢复为 `0x01ec`（492），92/92 共有寄存器即与 Sony `0-e-base` 100% 字节一致，同时保留原厂 10-bit `Map 0x12 SLVS-EC = #1`、`UpdateCisMode mask = 0x3ff0` 与原厂 `SyncSig 0x1f` 无需任何魔改。

### 2. 硬件实测矩阵续表（`12f` → `12k`）

| 版本 | 核心配置 | 实机表现 | 结论 |
| :--- | :--- | :--- | :--- |
| `12f` | `M2 (0x6a)` + `SyncSig 0x1f XHS=782` + `#4` (12b) | 仍有周期竖条花屏 | 确认 `M2` 实为 14-bit (`XHS=1562`)，`782` 仍远不足 |
| `12g` | `M0A (0x54)` + `SyncSig 0x1f f4=2, XHS=1360, fA=346` + `#4` | 黑屏 + 3 条彩色竖带 | 排除 `M0A + f4=2` 套 `mode 5` 路线 |
| `12h` | `M0A (0x54)` + `mode-5-only 0x22-family` + `#4` | 与 `12g` 基本一致的花屏 | 排除 12-bit `0x54` 路线 |
| `12i` | `M1 (0x80, 16-bit)` + `SyncSig 0x1f XHS=680` + `#4` | 干净全黑屏 + AE 推满曝光（最低快门/最大光圈/最高 ISO） | 关键线索：帧同步正常但像素全零，触发对 ADC 位深 ↔ `XHS` 阶梯的完整逆向 |
| **`12j`（突破）** | **`M6 (0x3d, 10-bit)` + `0-e-base 0x5a/5b/62/63` + 原厂 `#1` (10b) + `0x3ff0` + 原厂 `SyncSig 0x1f`** | **实时取景完全正常，成功录制原生 `3072×1728` 28mm 零裁切 3K 视频（无防抖/有防抖均通过）** | **2×2 零裁切 3K 硬件主链路正式跑通**；唯一瑕疵为画面最右边缘存在固定 10px 红色竖条 |
| **`12k`（已打包待复核）** | `12j` + **`Table C[12]: 3136 → 3126 (0xc36)`** + **`LDIV pf4/pc4: 1600 → 1632 (0x660)`** | 双版本 Unicorn 15 组/36 断言、Vitest、Windows GUI 打包全绿；**待实机最终复核** | 对齐 2×2 物理半宽 `6252/2=3126`，并为右边缘 `OX 24+3072=3096` 提供 `+8px` LDIV 余量 |

### 3. `12j` 真机实拍 `.MOV` 量化验证（GR IV v1.21）

对 `12j` 固件在真机上录制的 4 段 `.MOV` 原片进行了 `ffprobe` 帧级时间戳与原始 RGB 像素级核验：

| 文件 | 拍摄模式 | 编码分辨率 / 规格 | 帧率与丢帧 | 实测码率 | 关键画质与接缝指标 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R0000264.MOV` | 3K 30p（2×2 零裁切） | `3072×1728` H.264 High@L5.1 | `30000/1001`（`405/405` 帧精确 `0.033367s`，**0 丢帧**） | `41.0 Mbps` (`13.51s`) | Dual-Tile 中心接缝 `x=1536` RGB 差值仅 `(0.1, 0.1, 0.1)`；右侧 `x=3062..3071` 存在 10px 红边 |
| `R0000265.MOV` | 1080p 30p 无防抖（对照） | `1920×1080` H.264 | `29.97 fps` | `22.6 Mbps` (`4.00s`) | 右边缘完全干净（`R-G ≈ +3.2`） |
| `R0000266.MOV` | 3K 30p 无防抖 | `3072×1728` H.264 High@L5.1 | `29.97 fps` | `42.1 Mbps` (`6.51s`) | 解析力肉眼明显优于 1080p；`t=1s/3s/5s` 均稳定出现 `x=3062..3071` 10px 红边 |
| `R0000267.MOV` | 3K 30p 传感器防抖（SR） | `3072×1728` H.264 High@L5.1 | `29.97 fps` | `40.3 Mbps` (`8.51s`) | 物理传感器防抖工作正常；`t=1s/3s/5s` 同样稳定出现 `x=3062..3071` 10px 红边 |

### 4. 右侧 10px 红边根因定位与 `12k` 修复推导

1. **像素级症状特征**：提取 `R0000264/266/267` 在 `t=1s/3s/5s` 的原始 `rgb24` 帧做逐列统计，确认异常严格锁定在最右侧 **10 列（`x = 3062..3071`）**：`R` 偏高约 `+60`、`G` 偏低约 `-30`、`B` 偏高约 `+18`（亮度 `ΔY ≈ 0`，色度 `ΔCr ≈ +42`，典型 Bayer 边界缺绿/右端截断插值偏色），且在无防抖与开防抖下位置纹丝不动。
2. **对照原厂全宽 `Table C` 锁定双因**：
   - 原厂 `Map 0x00/0x0a`（1×1 全宽）：`OX = 54`，`TotW (Table C[12]) = 6252`，`fullH = 6272`。
   - 原厂 `Map 0x02/0x03`（3×3 全宽）：`OX = 18`，`TotW (Table C[12]) = 2082`（`≈ 6252 / 3`），`fullH = 2112`。
   - `12j` 的 `Map 0x12`（2×2 全宽）：
     - **`Table C[12] = 3136`** 超出了 2×2 传感器物理半宽 `6252 / 2 = 3126` 整整 **10 像素**（与观测到的 10px 红边宽度完全吻合）。
     - **`LDIV` 宽度（`pf4+0x02` / `pc4_8+0x00`）= `1600`** 相比原厂 4K 少了 `+40px` 右余量，导致 Pipe 1 覆盖终点 `1472 + 1600 = 3072` 小于有效右边界 `OX 24 + 3072 = 3096`。
3. **`12k` 修复参数**：
   - `Table C[12]`：`3136 → 3126`（`0x0c36`，严格对齐 `6252 / 2`）。
   - `LDIV` 宽度（`pf4+0x02` 与 `pc4_8+0x00`）：`1600 → 1632`（`0x0660`，Pipe 1 终点 `1472 + 1632 = 3104`，覆盖 `3096` 并留出 `+8px` 边界余量，同时满足 `3104 <= 3126`）。

### 5. GR IV `1.20` / `1.21` 关键固件地址速查（Base `0x53000000`）

| 符号 / 挂钩点 | GR IV v1.20 | GR IV v1.21 | 作用说明 |
| :--- | :--- | :--- | :--- |
| `IMX_SETMODE` | `0x5397aa38` | `0x5397c000` | `IMX571Driver::SetMode` 入口 |
| `IMX_JT1_5` | `0x5397aa70` | `0x5397c038` | `GR4_mode 5` 分支表项，改跳至 `IMX_M6_BASE` |
| `IMX_M6_BASE` (`jt1[6]`) | `0x5397c270` | `0x5397d838` | 10-bit `0x3d` 传感器寄存器基线 |
| `IMX_M0A_FLUSH` | `0x5397ae84` | `0x5397c44c` | 仅对 `mode == 5` 覆写 `0x005a/5b = 0x0096` 与 `0x0062/63 = 0x01ec` |
| `Map 0x12 Table C[12]` | `3126 (0x0c36)` | `3126 (0x0c36)` | 2×2 全宽水平总宽（`6252 / 2`） |
| `Map 0x12 LDIV pf4/pc4` | `1632 (0x0660)` | `1632 (0x0660)` | Dual-Tile Pipe 1 右缘覆盖 `1472 + 1632 = 3104` |

### 6. 待实机最终复核清单（`12k`）

- [ ] 复测 `12k` 录制原片 `x = 3056..3071` 列 RGB，确认 10px 右侧红边彻底消失
- [ ] 验证 `3K 24p` 录制帧率、码率（`~32–38.4 Mbps`）与画质
- [ ] 验证机内回放、连续录制温控、AF/SR 稳定性，以及 `3K ↔ FHD ↔ 静态拍照` 反复切换

### 7. 核心工程方法论总结

1. **先读懂时序发生器（`SyncSig XHS`），再匹配传感器基线**：`XHS` 决定了每行 ADC 转换的时间预算。从 `SyncSig 0x01/0x08/0x20/0x1f` 反推 `16b(1872) / 14b(1562) / 12b(900) / 10b(680)` 阶梯，远比盲目组合寄存器表高效。
2. **用原始像素列统计替代肉眼猜测**：将 `.MOV` 解成 `rgb24` 做逐列均值与 `ΔY/ΔCr` 扫描，直接把“最右边好像有条红线”精确量化为“恒定 `x = 3062..3071` 宽 10px 的色度偏移”，瞬间对应到 `3136 - 3126 = 10` 的几何差值。
3. **上游 PR 与研究归档分离**：上游 `Ricoh-GRMod` PR 保持精简、零个人路径、通过 `npm run check`（含 `tools/port/gr4-120.patch` 同步）与 CI-safe 单测；所有逆向推导、失败版本矩阵与实拍数据系统化沉淀在本仓库，方便后续维护与社区查阅。
