# Eval-01：PLC 平台可行性对比矩阵（GX Works2 vs TIA Portal）

> 状态：**双平台均已完成首轮实测**（实测日期：2026-12-18）
> 临时二进制探针路径（仓库外）：
> - 三菱：`C:\Users\V_qiz\Downloads\elevator-phase0-probes\gxw-probe\`
> - 西门子：`C:\Users\V_qiz\Downloads\elevator-phase0-probes\tia-probe\`

## 1. 实测环境记录

| 项目 | 三菱 GX Works2 链路 | 西门子 TIA Portal 链路 |
| --- | --- | --- |
| IDE 与仿真器版本 | `GX Works2 1.635.00001`（`GD2.exe`）+ 内置 `GX Simulator2`（另装 `GX Works3 1.130`；**未安装 MX Component**） | `TIA Portal V21.1`（STEP 7 / Safety / WinCC RT Advanced / Openness PublicAPI `V21` & `V21.1`；**未安装 S7-PLCSIM / S7-PLCSIM Advanced**） |
| MCP Server | `gxworks-agent`（`context_schema_version=4`，独立进程） | `tia-portal`（Openness 附着运行中的 TIA 实例） |
| 参考目标 CPU | `Q06UDEH`（结构化工程 + 全局标签，ST 语言） | `S7-1500`：`CPU 1511-1 PN`（`6ES7 511-1AK01-0AB0/V2.5`，原生支持 OPC UA / S7 通信，SCL 语言） |
| 实测日期 | `2026-12-18` | `2026-12-18` |
| 全程人工介入次数 | `0 次`（无头/离线 MCP 实测；若需 GUI 启停 Simulator2 则需人工介入） | `1 次`（手动启动 TIA Portal V21.1 实例，附着后建程/加 CPU/写 SCL/编译/归档/关闭全自动零弹窗） |

## 2. 核心能力实测矩阵

评分标准：`✅ 可用` / `⚠️ 受限（附绕过成本）` / `❌ 不可用`

| 评估维度 | 权重 | GX Works2 (`gxworks-agent`) | TIA Portal (`tia-portal`) | 实测证据 / 备注 |
| --- | --- | --- | --- | --- |
| **1. 工程新建/打开与结构读取** | 高 | ✅ 可用 | ✅ 可用 | **三菱**：`list_gxworks2_sessions` 识别 `GD2.exe`；`create_project(direct, Q06UDEH, st)` 毫秒级创建；`inspect_gxw_project` 完整解析 `POU_01.Program.pou` 与 `Global1.gh` 全部 7 条标签及 IEC 地址（`%MX0.0`~`%MW0.1`）。默认 `get_generation_context` 分 5 页游标分页。<br>**西门子**：需先手动启动 TIA 实例（1 次介入）；附着后 `create_project`（`14 s`）、`search_equipment_catalog`（`37 s`）、`add_network_device`（`14 s`）、`browse_project_tree` 与 `list_tag_tables` 均结构清晰无报错。 |
| **2. 代码写入（ST/SCL/LD）与修改迭代** | 高 | ⚠️ 受限（写入完整，未激活版需离线读） | ✅ 极佳 | **三菱**：`create_st_candidate(generate)` 约 `11 s` 无基底生成 `913,920 B` `.gxw`、`program.st` 与 `global_labels.csv`，并完成 `v0001`→`v0002` 改写；但因原生激活阻断（`active_version_id=null`），`read_st_project` 拒绝读取未激活版，须改用 `inspect_gxw_project`。<br>**西门子**：原生 `create_block` / `delete_block` / `update_block_logic` / `patch_block_logic`（支持 `GlobalDB` + `FC/FB/OB` SCL 源码），带 `contentHash` 乐观锁与逐字符 readback 校验（`rawTextEqual=true`），迭代体验极佳。 |
| **3. 自动化编译与诊断回读（0 Error 闭环）** | 高 | ⚠️ 受限（静态与 IEC 编译可用，原生激活被阻断） | ✅ 完全闭环 | **三菱**：静态检查 `0 Error / 0 Warning`；无头编译在 `v0001` 精准检出双线圈 `0x050c9300`，改写 `v0002` 后清零（`compilation=accepted`、`findings=[]`）；**但因 `unverified_native_validation_module: ECCompiler_IEC.dll` 导致 `public_check=incomplete`、`gx_compile="failed"`、`activation_blocked=true`**，无法自动完成原生保存激活。<br>**西门子**：故意在 `FC_ElevatorProbe` 注入未定义标签后，原生编译精准返回行级错误 `FC_ElevatorProbe (FC1) Line 25: Tag "ElevatorProbeDB".DeliberateMissingTag not defined.`（`errors: 1`）；经 `patch_block_logic` 修复后 `compile_check` 立即返回 `overallState: Success`、**`0 Error / 0 Warning`**。 |
| **4. 官方仿真器启动与基本运行验证（L1）** | 高 | ⚠️ 受限（本机已有 GX Simulator2，需人工 GUI 启停） | ❌ 当前缺件（本机无 S7-PLCSIM） | **三菱**：本机已内置 `GX Simulator2`，可人工打开 `.gxw` 在 GUI 中启动仿真完成 L1 逻辑验证；但 MCP 不提供下载/RUN/启停接口。<br>**西门子**：本机仅装有 `WinCC Runtime Advanced Simulator 21.01`，**未安装 `S7-PLCSIM V21` 或 `S7-PLCSIM Advanced V21`**，当前无法运行 PLC L1 在线仿真；补装任意其一即可打通。 |
| **5. 外部程序读写运行态变量（L2 核心）** | **关键** | ❌ 当前不可用（缺 MX Component；且 MCP 仅只读） | ❌ 当前不可用（缺 S7-PLCSIM Advanced / NetToPLCsim） | **三菱**：实测 `connect_simulator(plc_model="Q06UDEH")` 直接报错 **`MX_COMPONENT_UNAVAILABLE`**（`MX Component ActProgType is not installed for this gateway architecture`）。即便补装 MX Component，`gxworks-agent` 也仅提供只读观察，L2 双向写入需另写 Python COM 直接调用 `ActProgType`（受 32/64 位 COM 匹配约束）。<br>**西门子**：当前缺仿真器组件；但 **`CPU 1511-1 PN V2.5` 原生支持 OPC UA Server 与 S7 通信**，一旦补装 `S7-PLCSIM Advanced V21`（支持原生 API 与虚拟以太网 OPC UA/S7 协议）或 `S7-PLCSIM + NetToPLCsim`，Python 桥接层可通过标准 `asyncua` / `python-snap7` 跨位数直连双向读写，工程整洁度显著高于 MX Component COM。 |
| **6. Git 文本化友好度与可复现性** | 中 | ⚠️ 中等（`.gxw` 二进制 + 伴生 ST/CSV） | ✅ 极佳 | **三菱**：`program.gxw` `913.9 KB` 二进制；伴生 `program.st`（`715 B`）与 `global_labels.csv`（`1130 B`）文本可读。<br>**西门子**：支持原生纯文本 SCL 导出及 V21.1 `.s7dcl` 声明式文本（单块约 `~1.4 KB`，Git diff 极清晰）；解压工程目录 `963.8 KB`，而经 `archive_project(DiscardRestorableDataAndCompressed)` 产出的精简归档 `.zap21` 仅 **`357.56 KB`**（小于 `.gxw`）。 |
| **7. 复用既有五层电梯规格的迁移成本** | 中 | ✅ 低（已有只读参考工程） | ⚠️ 中等（需按 `specs/` 重写为结构化 SCL） | **三菱**：本机已有只读参考工程 `FiveFloorElevator_Q06UDEH`（FBD 结构化，28 版本），可直接对照软元件与全集选逻辑。<br>**西门子**：需按 Phase 1 冻结的 `specs/` 用结构化 `SCL + FB + DB` 重写；考虑到 `tia-portal` 的 SCL 写入与 `0 Error` 编译闭环极顺畅，重写成本可控且更契合公开仓库演示。 |

## 3. L2 运行态通信实测记录（最小探针）

最小探针设计目标：外部 Python 脚本向 PLC 仿真器写入 1 个触发位（`Call_3F`）并回读 1 个整型位置寄存器（`CurrentPos_mm`），连续 20 次采样记录往返耗时与丢包情况。

- **GX Works2 探针结果（2026-12-18 实测）**：
  - `list_simulator_targets` 返回 `available=false`（`WinError 10061`）；
  - `connect_simulator(plc_model="Q06UDEH")` 返回 `MX_COMPONENT_UNAVAILABLE`（本机未安装 Mitsubishi **MX Component / ActProgType**）；
  - **结论**：当前无法完成 20 次外部采样；补齐 L2 需安装 **MX Component** 并在桥接层直接调 32/64-bit `ActProgType` COM。
- **TIA Portal 探针结果（2026-12-18 离线首测 + 2026-12-21 补装 `S7-PLCSIM Advanced V9.0` 后实机回填）**：
  - 离线工程创建、硬件组态（`CPU 1511-1 PN V2.5`）、`GlobalDB + SCL FC + SCL OB1` 编写、行级引错编译与修复至 `0 Error / 0 Warning`、精简 `.zap21` 归档均全链路通过；
  - **2026-12-21 补测回填（履行 `ADR-0002` 退出条件）**：补装 `SIMATIC S7-PLCSIM Advanced V9.0`（虚拟网卡 `192.168.0.1`）后，使用 `plc/scripts/verify_plcsim_tc.py`（`python-snap7`）对 `ElevatorIO_DB (DB100, 84 bytes)` 连续执行 20 次外部写入 + 全量回读往返压测，实测均值 **`0.18 ms`**、中位 **`0.16 ms`**、P95 **`0.26 ms`**、最大 **`0.35 ms`**、丢包 **`0/20`**，且完整 10 项全集选验收用例 **`TC-01 ~ TC-10` 全部 10/10 通过**；
  - **结论**：西门子 L1 在线仿真与 L2 高频低延迟双向通信链路已彻底打通，实测往返延迟远低于毫秒级，为 L2 与 SolidWorks 实时联动提供极大余量。
- **关键对比（均缺 1 个官方仿真通信组件时的权衡）**：
  1. **路线 A（推荐，需补装 `S7-PLCSIM Advanced V21` 或 `S7-PLCSIM V21 + NetToPLCsim`）**：主选 **西门子 TIA Portal V21.1（`S7-1500` + `SCL`）**。AI 编码、行级编译 `0 Error` 闭环、Git 纯文本可读性、精简 `.zap21` 体积及 L2 标准通信协议（OPC UA / S7）全面胜出；仅需一次性补装仿真器即可同时打通 L1 与 L2。
  2. **路线 B（若本机不便获取西门子 PLCSIM 安装包，但可安装 MX Component 或先保 L1 零安装）**：主选 **三菱 GX Works2（`Q06UDEH` + `ST`/`FBD`）**。优点是本机已有 `GX Simulator2` 可立即人工跑通 L1，且可直接只读对照既有 `FiveFloorElevator_Q06UDEH`；代价是无头原生激活被 `ECCompiler_IEC.dll` 阻断（需 GUI 复核编译），且 L2 仍需补装 MX Component（或改走协议/状态桥接过渡方案）。

## 4. 综合结论与推荐（输入 ADR-0002）

- **推荐主平台**：**首选西门子 TIA Portal V21.1（`S7-1500` `CPU 1511-1 PN` + `SCL`）**（前提：用户确认可补装 `S7-PLCSIM Advanced V21` 或 `S7-PLCSIM V21`）；若西门子仿真器补装受限，则切换备选 **三菱 GX Works2（`Q06UDEH`）**。
- **核心理由**：
  1. `tia-portal` MCP 是两条链路中唯一完整打通“AI 建程 → 写代码 → 精准行级编译报错 → 补丁修复 → 原生 `0 Error / 0 Warning` 编译闭环”的平台；
  2. 两端目前均缺 L2 外部读写组件（西门子缺 PLCSIM、三菱缺 MX Component），既然 L2 终归要补装 1 个官方组件，补装 `S7-PLCSIM Advanced` / `S7-PLCSIM` 后可直接对接标准 OPC UA / S7 协议，长期维护成本与 GitHub 开源展示价值均显著高于三菱 32 位 COM + `ECCompiler_IEC.dll` 激活受阻链路。
- **已接受的已知局限**：
  - 西门子侧需人工预先启动 TIA Portal V21.1 实例，并在 L1/L2 运行前完成仿真器补装；
  - 既有 `FiveFloorElevator_Q06UDEH` 工程作为纯只读行为规格对照，不再绑定旧平台实现细节，按 `specs/` 重新以结构化 SCL 工程化落地。
