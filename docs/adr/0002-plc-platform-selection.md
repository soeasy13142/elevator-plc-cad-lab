# ADR-0002：主选 PLC 平台锁定西门子 TIA Portal V21.1（S7-1500 + SCL）与 L1/L2 仿真衔接策略

- **状态**：已采纳
- **日期**：2026-12-21
- **关联文档**：`docs/eval/phase0-plc-platform-matrix.md`、`docs/eval/phase0-execution-plan.md`、`docs/adr/0001-project-scope-and-architecture.md`、`specs/README.md`

## 背景与问题

在 Phase 0（`Eval-01`）中，我们在本机对三菱 **GX Works2 1.635.00001**（`gxworks-agent` MCP，`Q06UDEH` + `ST`）与西门子 **TIA Portal V21.1**（`tia-portal` MCP，`CPU 1511-1 PN V2.5` + `SCL`）执行了完全同构的最小电梯探针实测，获取了以下关键实证：

1. **自动化编译与迭代闭环差异显著**：
   - 三菱链路虽可无基底产出 `.gxw` 与 `program.st`/`global_labels.csv`，并检出 `v0001` 双线圈诊断 `0x050c9300`（`v0002` 单赋值清零后 `compilation=accepted`），但因 `unverified_native_validation_module: ECCompiler_IEC.dll` 导致 `public_check=incomplete`、`gx_compile="failed"`、`activation_blocked=true`，无法在无头链路完成原生保存激活（并连带导致 `read_st_project` 拒读未激活版本）；
   - 西门子链路经 1 次人工启动 TIA Portal 实例附着后，全自动完成 `create_project`（`14 s`）、添加 `CPU 1511-1 PN V2.5`（`14 s`）、创建 `GlobalDB + SCL FC + SCL OB1`、故意注入未定义标签并精准捕获行级编译报错（`FC_ElevatorProbe Line 25`）、经 `patch_block_logic`（含 `contentHash` 乐观锁与逐字符 readback）修复后即刻返回 **`0 Error / 0 Warning`**。
2. **Git 文本可读性与产物形态**：
   - 西门子支持原生纯文本 SCL 与 V21.1 `.s7dcl` 声明式文本，且 `archive_project(DiscardRestorableDataAndCompressed)` 产出的精简归档 `.zap21` 仅 **`357.56 KB`**（小于三菱 `.gxw` 的 `913.9 KB`）。
3. **本机 L2 运行态仿真组件均存在缺件**：
   - 三菱侧实测 `connect_simulator(Q06UDEH)` 直接报错 `MX_COMPONENT_UNAVAILABLE`（缺 MX Component，且 `gxworks-agent` 仅提供只读观察，L2 双向写入需另写 32/64-bit COM 调 `ActProgType`）；
   - 西门子侧本机仅装有 `WinCC Runtime Advanced Simulator 21.01`，当前缺少 `S7-PLCSIM V21` / `S7-PLCSIM Advanced V21`；但 `CPU 1511-1 PN V2.5` 原生具备 OPC UA Server 与 S7 通信能力，补装仿真器后 Python 桥接层可通过标准 `asyncua` / `python-snap7` 跨位数直连双向读写。

## 备选方案

1. **方案 A（采纳）：主选西门子 TIA Portal V21.1（`S7-1500` `CPU 1511-1 PN` + `SCL`），有条件退出 Phase 0 并分阶段补装仿真器**
   - **优点**：唯一完整打通 AI 建程→写入→精准行级诊断→补丁修复→原生 `0 Error` 编译闭环；SCL / `.s7dcl` 纯文本与 `357 KB` `.zap21` 极适合 GitHub 公开展示；L2 补装 `S7-PLCSIM Advanced V21`（或 `S7-PLCSIM V21 + NetToPLCsim`）后支持标准 OPC UA / S7 双向协议。
   - **缺点与风险**：本机尚需补装 `S7-PLCSIM Advanced V21`（或 `S7-PLCSIM V21`）才可完成 L1 在线仿真验收与 L2 实机 20 次读写采样；需按 `specs/` 重写既有五层全集选逻辑。
2. **方案 B（否决）：主选三菱 GX Works2（`Q06UDEH` + `ST`/`FBD`）**
   - **优点**：本机已有 `GX Simulator2` 可立即人工 GUI 跑 L1，且已有同平台只读参考工程 `FiveFloorElevator_Q06UDEH`。
   - **缺点与风险**：无头原生激活被 `ECCompiler_IEC.dll` 阻断导致迭代受阻；L2 同样缺件（缺 MX Component），且即便补装后仍受 `gxworks-agent` 只读限制与 32/64-bit COM 桥接复杂度制约。
3. **方案 C（否决）：暂缓退出 Phase 0，等待补装仿真器并补测 20 次采样后再拍板**
   - **缺点**：会阻塞当前即可推进的 `specs/` 契约冻结、SolidWorks 1:1 完整建模与 TIA 离线 `0 Error` SCL 开发。

## 决策结论

1. **锁定唯一主 PLC 平台**：**西门子 TIA Portal V21.1**，目标 CPU 锁定 **`S7-1500` `CPU 1511-1 PN`**（`OrderNumber:6ES7 511-1AK01-0AB0/V2.5`），核心控制程序采用结构化 **`SCL`（`FB` + `GlobalDB` + `OB1`）**。
2. **有条件退出 Phase 0 的衔接策略**：
   - 允许即刻进入 Phase 1，依次完成 `specs/` 机电契约冻结、SolidWorks 1:1 装配体构建、以及 S7-1500 Tier 1 全集选 SCL 程序开发并达成 TIA Portal 原生 **`0 Error / 0 Warning`** 编译；
   - 在进入 **L1 在线仿真验收** 与 **Phase 2（L2 联合仿真）** 之前，补装 **`S7-PLCSIM Advanced V21`**（首选，支持虚拟以太网 OPC UA / S7 / 官方 API）或 **`S7-PLCSIM V21` + `NetToPLCsim`**，并补跑 `Eval-01` 第 3 节的 20 次外部往返读写基准采样回填存档。
3. **只读参考与入库策略**：
   - 既有外部三菱 `FiveFloorElevator_Q06UDEH` 工程严格保持**只读行为参考**，不修改原仓库；
   - 本仓库 `plc/` 目录优先入库导出的纯文本 **SCL / `.s7dcl` 源码与变量表**，辅以经 `DiscardRestorableDataAndCompressed` 压缩的精简 `.zap21` 归档（严禁入库解压工程缓存目录）。

## 影响与后续动作

- **`specs/`**：`io-map.md` 定义厂商无关逻辑信号表后，物理/符号映射区按 `S7-1500` 规范映射到 `DB` 符号结构体（启用外部可访问/可写属性以适配 OPC UA / S7 通信）与 `I/Q/M` 映射。
- **`plc/`（Phase 1 创建）**：组织模块化 `SCL` 块（如楼层呼梯队列、方向与集选调度、虚拟井道运动学/平层、门控时序、全局共享 `ElevatorIO_DB`），每次修改均以 `compile_check` 的 `0 Error / 0 Warning` 为准入。
- **`.agents/skills/`（Phase 1 沉淀）**：沉淀经过实测验证的 `tia-portal` Openness 工作流要点（实例预启动、硬件目录订货号、`contentHash` 乐观锁与 `patch_block_logic`、`.zap21` 精简归档）。
- **降级/重审触发条件**：若后续因安装包或授权原因长期无法获取 `S7-PLCSIM` / `S7-PLCSIM Advanced V21`，需重新召开决策评审（新增 ADR 修订本决策：切换至三菱链路或明确审批过渡仿真方案）。
