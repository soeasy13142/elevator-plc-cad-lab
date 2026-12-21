# Phase 0 实机可行性评估执行计划

> 状态：**已完成（已产出 ADR-0002 与 ADR-0003，有条件退出 Phase 0）**（完成日期：2026-12-21）
> 关联模板：[`phase0-solidworks-sim-feasibility.md`](./phase0-solidworks-sim-feasibility.md)（Eval-02）、[`phase0-plc-platform-matrix.md`](./phase0-plc-platform-matrix.md)（Eval-01）、[`docs/eval/README.md`](./README.md)

本文件将 Phase 0 的目标转化为**可逐项执行的实机探针 Runbook**，明确环境基线、目录隔离、人机协同边界、探针规格、量化门控与 Git 提交拆分。**未完成本计划全部阶段并经用户确认 `ADR-0002` 与 `ADR-0003` 前，不进入 Phase 1 正式建模与 PLC 编码。**

---

## 1. 本机实查环境基线（2026-12-18 核查）

| 领域 | 已安装软件与关键组件 | MCP Server 状态 | 已知缺件 / 风险点 |
| --- | --- | --- | --- |
| **CAD 侧** | `SOLIDWORKS 2026 SP05.4`（含 CAM / Flow Simulation / Visualize 等） | `solidworks` 已配置 | 需实测 Motion 插件可用性及 COM 创建/重建耗时 |
| **三菱 PLC** | `GX Works2 1.635M` + `GX Simulator2`（另装有 `GX Works3 1.130`） | `gxworks-agent` 运行中 | **未安装 MX Component**（`C:\MELSEC\Act` 不存在）；前期已知 `gxworks-agent` 对 Simulator2 偏重只读观察 |
| **西门子 PLC** | `TIA Portal V21.1`（STEP 7 / Safety / WinCC RT Advanced / PublicAPI Openness `V21` & `V21.1`） | `tia-portal` 运行中 | **未安装 S7-PLCSIM / S7-PLCSIM Advanced**（仅装有 `WinCC Runtime Advanced Simulator 21.01`） |
| **脚本与工具** | `Python 3.15.2` | — | 需在脚本运行前验证 `pywin32` 等 COM 依赖 |

### 缺件处理策略

- **先按现状完成首轮摸底**：不因缺少 `S7-PLCSIM` 或 `MX Component` 而阻塞评估启动，先围绕本机已有官方工具链完成实测，如实记录能力上限、延迟与缺件阻塞点。
- **不引入第三方软 PLC**：Phase 0 聚焦三菱与西门子两大官方链路现状，不临时搭建 OpenPLC/CODESYS/Python 软 PLC 偏离既定评估范围。
- **以数据拍板后续动作**：拿到 `Eval-01` 实测结果后，在产出 `ADR-0002` 前由用户拍板是否补装关键组件（如 `S7-PLCSIM Advanced V21` 或 `MX Component`）或启用过渡桥接路线。

---

## 2. 目录隔离与人机协同安全红线

### 2.1 产物目录隔离

| 产物类型 | 存放路径 | 是否入库 |
| --- | --- | --- |
| SolidWorks 临时探针零件/装配体/导出网格 | `C:\Users\V_qiz\Downloads\elevator-phase0-probes\sw-probe\` | 否（仓库外） |
| GX Works2 临时探针工程（`.gxw`） | `C:\Users\V_qiz\Downloads\elevator-phase0-probes\gxw-probe\` | 否（仓库外） |
| TIA Portal V21.1 临时探针工程 | `C:\Users\V_qiz\Downloads\elevator-phase0-probes\tia-probe\` | 否（仓库外） |
| 可复现评估测试脚本（Python 等） | `docs/eval/scripts/` | **是**（按需沉淀，不提前建 `cad/`、`plc/`、`bridge/`） |
| 实测报告与决策记录 | `docs/eval/*.md`、`docs/adr/0002-*.md`、`docs/adr/0003-*.md` | **是** |

### 2.2 严格串行 + 人工守门规则

1. **单桌面 IDE 原则**：同一时间仅运行 **1 个** 工业桌面软件（`SOLIDWORKS 2026`、`GX Works2`、`TIA Portal V21.1` 绝不同时操控）。
2. **启动前确认**：每进入一个新阶段启动桌面软件前，先向用户确认桌面空闲且无残留弹窗。
3. **遇阻即停**：凡触发模板选择、授权/许可提示、TIA Openness 首次信任弹窗、GX Works2 激活或 Simulator2 启停确认等需人工点击的节点，Agent 立即暂停并明确告知用户需要点击什么。
4. **人工介入量化留痕**：每个阶段实际发生的**人工介入次数、具体原因与耗时**，必须如实写入 `Eval-01` / `Eval-02` 报告，作为自动化可行性的核心实测指标。

---

## 3. 分阶段执行路线（严格串行）

```mermaid
flowchart LR
    S0A["Stage 0A: Eval-02\nSolidWorks 2026 探针"] --> S0B["Stage 0B: Eval-01A\nGX Works2 + Simulator2"]
    S0B --> S0C["Stage 0C: Eval-01B\nTIA Portal V21.1 + Openness"]
    S0C --> S0D["Stage 0D: Exit Gate\nADR-0002 & ADR-0003 拍板"]
```

---

### Stage 0A：Eval-02 — SolidWorks 2026 最小装配与 COM 联动探针

**前置动作**：确认桌面无运行中的 PLC IDE，请用户确认后启动/连接 `SOLIDWORKS 2026 SP05.4`。

#### 探针几何规格（1:1 真实工程比例，单位 `mm`）

所有探针文件输出至 `C:\Users\V_qiz\Downloads\elevator-phase0-probes\sw-probe\`：

| 零部件文件 | 简化几何与 1:1 尺寸（mm） | 配合与自由度 |
| --- | --- | --- |
| `Shaft_Probe.SLDPRT` | 简化井道框体：`2000 × 2000 × 16500`（覆盖 5 层 × `3000 mm` 层高 + 底坑/顶层余量） | 固定（Fixed）作为装配基准 |
| `Car_Probe.SLDPRT` | 简化轿厢箱体：`1400 × 1400 × 2300` | 与井道保持 X/Y 对齐；沿垂直方向建立可驱动距离配合 `Car_Z_Dist`（行程 `0 → 12000 mm`） |
| `DoorLeft_Probe.SLDPRT` | 左中分轿门板：`450 × 40 × 2100` | 挂接于轿厢前框；沿开门方向建立距离配合 `DoorLeft_Dist`（行程 `0 → 450 mm`） |
| `DoorRight_Probe.SLDPRT` | 右中分轿门板：`450 × 40 × 2100` | 挂接于轿厢前框；沿反向开门建立距离配合 `DoorRight_Dist`（行程 `0 → 450 mm`） |
| `Elevator_Probe.SLDASM` | 上述 4 零件组成最小可动装配体 | 验证装配稳定性、重建帧率与干涉检查 |

#### 6 项实测步骤与记录要求

1. **1:1 大尺度零件生成与实体校验**：生成 4 个零件，检查实体数（均为 1）、包围盒尺寸（核对 ~16.5 m 总高无单位/缩尺异常）与视图缩放显示。
2. **自动装配与机械配合（Mate）**：通过 `solidworks` MCP / COM 脚本验证 `AddComponent5` 与 `AddMate5`（重合/平行/距离配合）创建成功率、报错码及重建状态。
3. **50 步连续 COM 位置更新压测（核心门控）**：
   - 编写可复现脚本落盘至 `docs/eval/scripts/eval02_sw_com_bench.py`；
   - 连续执行 50 步运动（模拟 1F `0 mm` → 5F `12000 mm` 匀速采样 30 步 + 开门 `0 → 450 mm` 10 步 + 关门 `450 → 0 mm` 10 步）；
   - 分别记录 `EditRebuild3` 与 `ForceRebuild3` 的单步均值/P95/最大耗时（ms）、有效 FPS、窗口刷新流畅度及是否发生 COM 异常或弹窗阻塞；
   - **对照门控**：无崩溃、无弹窗，有效刷新率 ≥ `2–5 Hz`（单步 ≤ `300–500 ms`）为纯 SW COM 通过门槛；否则标记需触发 L2 轻量化 3D 视图降级路线。
4. **干涉检查 API 验证**：在轿厢 `1F`/`5F` 及门 `全关`/`全开` 关键位姿下调用 COM 干涉检查接口，记录 API 可用性、误报情况与单次耗时。
5. **轻量化 3D 网格分组导出（L2 备选路线前置验证）**：测试按运动部件（静态井道、轿厢、左门、右门）分别导出 `STL` / `STEP`（及核查 SW 2026 是否支持直接导出 `glTF`/`GLB`）的可行性、文件体积与导出耗时。
6. **SolidWorks Motion 运动算例验证**：
   - 先实测 COM API 创建/访问 Motion 算例与线性马达的能力边界；
   - 若 COM 侧受限，如实记录限制，并请用户配合执行 **1 次最小手动 GUI 验证**（验证 Motion 插件在当前许可下可用，能完成“升降 + 开关门”基础演示与视频导出）。

**阶段收口**：保存实测数据至 [`phase0-solidworks-sim-feasibility.md`](./phase0-solidworks-sim-feasibility.md)，关闭 SolidWorks 释放桌面，执行原子提交。

---

### Stage 0B：Eval-01A — 三菱 GX Works2 + GX Simulator2 实测

**前置动作**：确认 SolidWorks 已关闭、桌面空闲，再开始三菱链路测试。**严格只读边界**：既有外部 `gxworks-by-claude` 仓库绝不写入或修改任何文件。

#### 同构最小电梯探针规格（目标 CPU：`Q06UDEH`，主语言：`ST`）

在 `C:\Users\V_qiz\Downloads\elevator-phase0-probes\gxw-probe\` 从零新建最小工程，实现最小电梯位姿步进探针：
- **输入信号**：`Call_3F`（Bool，模拟 3F 呼梯触发）、`Reset_1F`（Bool，回 1F 复位）；
- **状态与输出**：`CurrentPos_mm`（Int/DInt，初始 `0`，对应 1F；3F 目标 `6000 mm`；触发后按步长递增至目标并置位平层/开门）、`TargetPos_mm`、`Motor_Up`、`Motor_Down`、`Door_Open`。

#### 7 项维度实测清单

1. **工程新建/打开与结构读取**：通过 `gxworks-agent` 创建/读取 `Q06UDEH` 探针工程，记录所需工具链路与人工介入点。
2. **ST 代码写入与迭代修改**：写入上述最小电梯 ST 逻辑并做 1 次修改迭代（如调整目标楼层标高或步长），核查全局/局部标签生成完整度。
3. **自动化编译与诊断回读（0 Error 闭环）**：实测 `validate` / `compile` 与导入 GX Works2 原生编译流程，如实记录是否存在后台激活阻断或需人工点击“转换+全编译”。
4. **GX Simulator2 启动与 L1 运行验证**：启动 `GX Simulator2`，验证探针程序处于 `RUN` 状态且内部逻辑可正确运行。
5. **L2 外部程序读写运行态探针（核心门控）**：
   - 实测通过 `gxworks-agent`（`read_simulator_devices` / `start_simulator_trace`）连续 20 次读取 `CurrentPos_mm` 等软元件的往返延迟（ms）与稳定性；
   - 明确核验在**无 MX Component** 的当前环境下，外部 Python 脚本/MCP 能否向 `GX Simulator2` 写入 `Call_3F`（以及记录若需写入时的补装 MX Component 成本或替代方案）。
6. **Git 文本化友好度**：检查 `.gxw` 体积、CSV/ST 导出可读性与复现步骤。
7. **既有工程迁移成本**：以**只读方式**对照既有 Q06UDEH 五层电梯工程规格与结构，评估迁移至本项目 `specs/` 契约的工作量。

**阶段收口**：填写 [`phase0-plc-platform-matrix.md`](./phase0-plc-platform-matrix.md) 三菱列，关闭 GX Works2 / GX Simulator2 释放桌面。

---

### Stage 0C：Eval-01B — 西门子 TIA Portal V21.1 + Openness 实测

**前置动作**：确认 GX Works2 与 GX Simulator2 已完全关闭、桌面空闲，请用户确认后启动/连接 `TIA Portal V21.1`（注意首次 Openness 连接可能弹出 Windows/TIA 安全授权窗，需人工点击允许）。

#### 同构最小电梯探针规格（目标 CPU：`S7-1500`，推荐 `CPU 1511-1 PN`，主语言：`SCL`）

在 `C:\Users\V_qiz\Downloads\elevator-phase0-probes\tia-probe\` 从零新建最小工程，实现与 Stage 0B **完全同构**的最小电梯探针 FB/DB（`Call_3F`、`Reset_1F`、`CurrentPos_mm`、`TargetPos_mm`、`Motor_Up`、`Motor_Down`、`Door_Open`）。

#### 7 项维度实测清单

1. **工程新建/打开与结构读取**：实测 `tia-portal` MCP 新建/绑定 TIA V21.1 工程、添加 `CPU 1511-1 PN` 设备及读取项目树，记录 Openness 连接耗时与授权弹窗情况。
2. **SCL 代码写入与迭代修改**：通过 `plc_write` 写入最小电梯 `FB`/`DB`/`OB1` 调用并执行 1 次逻辑修改迭代，核查符号表、DB 变量与块接口生成完整度。
3. **自动化编译与诊断回读（0 Error 闭环）**：调用 `compile_check` 获取精确编译诊断，验证“故意引入 1 个语法错 → 回读报错 → 修复 → 编译 `0 Error`”完整闭环。
4. **官方仿真器运行验证（L1）**：如实记录本机未安装 `S7-PLCSIM` / `S7-PLCSIM Advanced` 导致的 L1 在线仿真阻塞状态，核查补装 `S7-PLCSIM V21` 或 `PLCSIM Advanced V21` 的前置版本匹配要求。
5. **L2 外部程序读写运行态评估（核心门控）**：基于本机现状明确记录当前 L2 阻塞点，并对照评估补装 `S7-PLCSIM Advanced V21`（支持原生 C#/Python API 与 OPC UA Server）或 `S7-PLCSIM + NetToPLCsim` 两种路线的可行性与运维成本。
6. **Git 文本化友好度**：实测导出 SCL 源码 / XML / PLC 标签表的完整度与体积，对比 `.zap*` 精简归档方案的可复现性。
7. **既有工程迁移成本**：评估将五层全集选电梯逻辑按 `specs/` 重写为结构化 `SCL + FB + DB` 的开发与验证工作量。

**阶段收口**：补全 [`phase0-plc-platform-matrix.md`](./phase0-plc-platform-matrix.md) 西门子列与综合对比结论，关闭 TIA Portal 释放资源，执行原子提交。

---

### Stage 0D：Phase 0 退出门控与 ADR 拍板

汇总 `Eval-01` 与 `Eval-02` 全部实测证据，由用户拍板以下两项不可逆架构决策并落盘：

1. **`docs/adr/0002-plc-platform-selection.md`**（基于 `Eval-01`）：
   - 锁定唯一主 PLC 平台（三菱 GX Works2 或西门子 TIA Portal）；
   - 明确 L1 编译仿真闭环与 L2 运行态通信方案（包括是否补装缺失组件及补装清单）。
2. **`docs/adr/0003-solidworks-assembly-and-l2-drive.md`**（基于 `Eval-02`）：
   - 锁定 L1 1:1 参数化装配与 Motion 演示实施策略；
   - 锁定 L2 3D 驱动最终路线（纯 SolidWorks COM 实时/步进驱动，或 SolidWorks 导出网格 + 轻量 3D 视图）；
   - 列出需在 Phase 1 沉淀至 `.agents/skills/` 的实测避坑清单。

仅当上述两份 ADR 提交并获用户确认后，正式退出 Phase 0 并启动 Phase 1（冻结 `specs/` 机电契约）。

---

## 4. 原子提交拆分清单（遵循 `GIT.md`）

Phase 0 全程按“计划 → 脚本与 Eval-02 → 脚本与 Eval-01 → ADR 拍板”拆分独立原子提交：

1. `docs(eval): 制定 Phase 0 实机评估执行计划`（本文件 + [`docs/eval/README.md`](./README.md) 索引）
2. `test(eval): 添加 SolidWorks 最小探针与 COM 帧率压测脚本`（`docs/eval/scripts/`）
3. `docs(eval): 记录 Eval-02 SolidWorks 装配与 COM 联动实测结果`（更新 `phase0-solidworks-sim-feasibility.md`）
4. `test(eval): 添加 PLC 运行态探针采样脚本`（若 Stage 0B/0C 产出可复现脚本）
5. `docs(eval): 记录 Eval-01 双平台 PLC 能力矩阵实测结果`（更新 `phase0-plc-platform-matrix.md`）
6. `docs(adr): 产出 ADR-0002 主选 PLC 平台与仿真通信决策`
7. `docs(adr): 产出 ADR-0003 SolidWorks 装配与 L2 3D 驱动路线决策`
