# ADR-0003：SolidWorks 1:1 基准面参数化装配策略与 L2 纯 COM 实时驱动路线

- **状态**：已采纳
- **日期**：2026-12-21
- **关联文档**：`docs/eval/phase0-solidworks-sim-feasibility.md`、`docs/eval/scripts/eval02_build_probe_assembly.py`、`docs/eval/scripts/eval02_sw_com_bench.py`、`docs/adr/0001-project-scope-and-architecture.md`

## 背景与问题

在 Phase 0（`Eval-02`）中，我们基于本机 **SOLIDWORKS 2026 SP05.4**（`34.5.4.802`）与 `solidworks` MCP，构建了 1:1 真实工程尺度的最小可动电梯探针装配体（16.5 m 简井道 + 滑动轿厢 + 900 mm 中分双开门，4 零部件、9 基准面配合），全程 **0 次人工介入、0 弹窗、0 崩溃**，测得关键基准数据：

1. **1:1 大尺度参数化建模与装配**：4 个零件实体数均为 1、包围盒误差 `0.00 mm`；9 个 Plane-to-Plane 配合一次装配成功（`5.94 s`）。
2. **50 步连续 COM 位置刷新压测（核心门控：`≥ 2–5 Hz` / `≤ 300–500 ms`）**：
   - **`EditRebuild3`**：单步均值 **`71.26 ms`**（中位 `69.53 ms`，P95 `76.69 ms`，最大 `172.52 ms`），含校验点读取有效刷新率 **`12.94 FPS`**（纯重建约 `14.0 FPS`），超出门控门槛下限 **2.5–6 倍**；
   - **`ForceRebuild3(False)`**：单步均值 **`106.16 ms`**，有效 **`8.94 FPS`**；
   - `Car_Y_Dist = 0.0 mm` 零距离边界检查无配合翻转。
3. **几何真值干涉检查**：1F 全关与 5F 全开均 `0` 干涉（`~950 ms`）；故意碰撞对照（门越界 30 mm 撞井道壁）精准检出 `2` 处干涉，体积 `[2520000.0, 2520000.0] mm³`（与理论值误差 `0.00%`）。
4. **轻量化导出与 Motion 能力**：
   - 装配体支持原生快速导出 **`.glb`**（`75.1 ms`，`13.23 KB`）、**自动按部件分拆的 `.STL`**（`102.0 ms`，4 个独立运动件）与 **`.STEP`**（`225.5 ms`）；
   - `cmotionsw.dll` 通过 `LoadAddIn` 返回 `0` 加载成功，借助 `_oleobj_.Invoke(DISPID=140, DISPATCH_METHOD, True)` 可获取 `MotionStudyManager` 并切换 `Animation` / `BasicMotion` / `SolidWorksMotion`，但直接修改配合 `SystemValue` 不会自动生成 Motion 关键帧。

## 备选方案

1. **方案 A（采纳）：L1 采用 1:1 基准面参数化 COM 装配 + Motion 演示；L2 首选纯 SolidWorks COM 实时驱动（`EditRebuild3`），保留 `.glb`/分件 `.STL` 轻量 3D 视图作为满配超 500 ms 降级退路**
   - **优点**：完全复用 SolidWorks 唯一真源且无需在 Phase 1/2 初期重复开发前端渲染器；最小探针 `12.94 FPS` 为完整装配体（预估 `15–25` 零部件、`150–300 ms`、`3–6 FPS`）留出充裕性能余量；同时降级所需的 `.glb`/分件 `.STL` 导出已实测畅通，退路风险极低。
   - **缺点与风险**：若 Phase 1 完整五层装配体建模过度细化（如过多细碎紧固件/复杂网格），可能导致单步 `EditRebuild3` 超出 `500 ms`。
2. **方案 B（否决）：L2 直接放弃 SW COM 驱动，改为“导出 `.glb`/`.STL` + 轻量 Web/Python 3D 视图”**
   - **优点**：渲染帧率可达 60 FPS，脱离桌面软件运行时依赖。
   - **缺点**：放弃了本项目“直接用 AI + MCP + COM 驱动工业 CAD 软件联合仿真”的核心实验命题，且额外增加前端场景同步维护成本。
3. **方案 C（否决）：L2 同期并行开发双 3D 渲染路线**
   - **缺点**：在首期闭环尚未跑通前引入双倍维护负担，违反克制迭代原则。

## 决策结论

1. **L1 CAD 建模与装配规范**：
   - 坚持 **1:1 真实工程比例**（层高基准 `3000 mm`，世界坐标 `Y = 0` 对齐 1F 层站地坎，毫米坐标与 PLC 虚拟井道 1:1 对齐）；
   - 所有可动机构（轿厢升降、对重反方向联动、中分双开轿门、5 层厅门同步开合、顶置曳引轮旋转）统一通过 **参数化 Python COM 脚本** 构建，优先采用 **基准面-基准面配合（Plane-to-Plane Mates）** 彻底杜绝拓扑面命名漂移；
   - 静态井道骨架、导轨与固定件封装为精简子装配体（避免冗余小特征与紧固件），控制活跃配合数量以保障重建帧率；
   - 成型后必须执行实测脚本核验**实体数、世界包围盒与 `InterferenceDetectionManager` 关键位姿零干涉**；L1 Motion 演示采用 SolidWorks Motion（`Animation` / `Basic Motion`）马达 API 或最小 GUI 录帧导出。
2. **L2 3D 驱动架构锁定**：
   - **首选路线**：**纯 SolidWorks COM 步进/实时驱动**（基于 `EditRebuild3`，由 `bridge/` 周期读取 PLC 仿真运行态位置与门开度并刷新驱动配合）；
   - **客观降级退路**：若 Phase 1 完整五层装配体在实机压测中单步 `EditRebuild3` 均值持续 **> 500 ms**（或 `< 2 FPS`）且轻量化优化后仍无法达标，则无需推翻 CAD 模型，直接启用已验证的 **“SolidWorks 原生导出 `.glb` / 分件 `.STL` + 轻量实时 3D 视图”** 路线，SolidWorks 保持唯一 CAD 真源。

## 影响与后续动作

- **`specs/dimensions.yaml`（Phase 1 冻结）**：明确井道净尺寸、层高（3000 mm）、底坑/顶层、轿厢、中分门净宽/行程、对重包络与曳引轮直径，作为 `cad/` 参数化脚本的唯一输入。
- **`cad/`（Phase 1 创建）**：所有 `.SLDPRT` / `.SLDASM` 均配套可复现参数化生成脚本；每次改动二进制 CAD 文件须按 `GIT.md` 填写 commit body（改动特征/配合、对应契约参数与实体/干涉核验结果）。
- **`.agents/skills/`（Phase 1 沉淀）**：将 `Eval-02` 实测暴露的 **7 条 SolidWorks 2026 Python COM 避坑准则**沉淀为领域技能：
  1. pywin32 晚绑定无参方法（`RevisionNumber`、`GetDocumentCount`、`GetExecutablePath`、`EditRebuild3`）变属性，须用 `callable()` 兼容封装；
  2. `SelectByID2` 第 8 参 `Callout` 须传 `VARIANT(VT_DISPATCH, None)`；
  3. `AddMate5` 须传满 15 个参数且末参 `ErrorStatus` 为 `VARIANT(VT_BYREF | VT_I4, 0)`（返回 `1` 为无错）；
  4. 中文模板基准面通过遍历 `FirstFeature` 筛 `RefPlane` 动态获取，装配模板显式指定 `gb_assembly.asmdot` 避开 MBD 小尺寸模板；
  5. `AddComponent5` 按包围盒中心放置，距离配合 `Flip` 方向必须用 `comp.GetBox(False, False)` 实测校验；
  6. `GetMotionStudyManager` 须经 `_oleobj_.Invoke(dispid, 0, DISPATCH_METHOD, True)` 强制方法分派；
  7. 静默保存优先用 `SaveAs3(path, 0, 1)`，避免 `Save3` ByRef 类型不匹配；已引用零件单独导出前须先 `ActivateDoc`。
