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
