---
name: tia-portal-s7-1500-scl
description: >-
  西门子 TIA Portal V21.1 Openness + S7-1500 (CPU 1511-1 PN) SCL 工程开发、编译闭环与精简归档指南。
  在创建或修改 plc/ 下 TIA Portal 工程、DB/FB/FC/OB 源码或执行编译验证前必须遵循。
---

# TIA Portal V21.1 + S7-1500 SCL 开发技能（实测沉淀）

本技能沉淀自 `elevator-plc-cad-lab` Phase 0（`Eval-01B`）与 `ADR-0002` 拍板，配套唯一契约 `specs/io-map.md` 与 `specs/state-machine.md`。

## 1. 会话与桌面安全规范

- **预启动与单 IDE 约束**：`tia-portal` MCP 附着到已运行的 TIA Portal V21.1 实例，不自动拉起进程；调用前确认 SolidWorks 已关闭且 TIA Portal 已启动，首次连接若弹出 Openness 授权窗须暂停请用户点击允许。
- **目标硬件订货号**：锁定 `S7-1500` `CPU 1511-1 PN` 固件 `V2.5`：
  - `typeIdentifier`: `OrderNumber:6ES7 511-1AK01-0AB0/V2.5`
  - 原生具备 OPC UA Server、S7 通信与 PLCSIM Advanced 兼容性。

## 2. 契约化块组织与 SCL 写入工作流

1. **统一非优化共享数据块 `ElevatorIO_DB`（DB100）**：
   - 使用 `{ S7_Optimized_Access := 'FALSE' }` 并保持外部访问/可写属性，同时兼容 OPC UA 符号访问与 S7 绝对偏移读写；
   - 通过 XML 将 `GlobalDB` 切换为固定编号 `DB100` + `Standard` 非优化布局时，**必须同时移除 `<MemoryReserve>` 节点**（非优化 DB 对 `MemoryReserve` 只读，不删会触发 `EngineeringTargetInvocationException`）；
   - 严格按 `specs/io-map.md` 划分 `Cmd`、`SimSensor`、`Actuator`、`Telemetry` 四区，楼层数组统一 `ARRAY[1..5]`。
2. **创建与读取顺序**：
   - 批量 `create_block` 创建 `GlobalDB` / `FB` / `FC` / `OB`（`language: "SCL"`，新建 SCL `Main` 前先删除默认 LAD `Main`）；
   - **FB 实例数据块（`InstanceDB`）**：`create_block` 仅枚举 `GlobalDB/FB/FC/OB`，可先建占位 `GlobalDB`，再通过 `update_block_logic(format="xml")` 写入 `<SW.Blocks.InstanceDB>`（带 `<InstanceOfName>` 与 `<InstanceOfType>FB</InstanceOfType>`）无报错转为正式实例 DB；
   - 通过 `plc_read(operation="get_block_content", format="source")` 获取当前官方源码框架与 `contentHash`（`InstanceDB` 仅支持 `format="xml"` 读取）。
   - 若 MCP 处于 `read-write` 模式导致 `create_project` / `save_project` / `archive_project` 等待交互确认超时，可由用户在 TIA GUI 执行工程新建/保存/归档，再由 `bind_project` 接管其余全自动写入与编译。
3. **乐观锁更新与增量补丁**：
   - 整块写入用 `update_block_logic(format="source", expectedContentHash=...)`，多项合并提交时自动触发 `shared-per-plc` 单次全 PLC 编译；
   - 局部迭代修改优先用 `patch_block_logic(format="source", expectedContentHash=...)`，依赖其自带 `rawTextEqual` 逐字符 readback 核验。

## 3. 编译门控与 Git 入库规范

- **0 Error 门控**：每次逻辑变更后须调用 `compile_check(plcName="PLC_1")`，确认 `overallState == "Success"` 且 `totalErrorCount == 0`、`totalWarningCount == 0` 方可宣称通过。
- **Git 资产入库策略（严禁入库解压工程缓存）**：
  - `plc/src/` 入库从 TIA 导出的纯文本 `.scl` / `.db` 源码（便于 GitHub 直接阅读与 diff）；
  - `plc/archive/` 仅入库经 `archive_project(mode="DiscardRestorableDataAndCompressed", saveBeforeArchive=true)` 产出的精简 `.zap21` 归档（约数百 KB）；
  - 实机本地解压工程统一放在仓库外目录（如 `<WORKSPACE_DIR>\elevator-tia-workspace\`），严禁建入仓库；操作结束务必调用 `close_project(saveBeforeClose=true)`。
- **L1/L2 仿真衔接**：在 `S7-PLCSIM Advanced V9.0`（`PLCSIM Virtual Eth. Adapter`，`192.168.0.1`）下使用 `plc/scripts/verify_plcsim_tc.py` 执行 `TC-01 ~ TC-16` 全量在环验收与 `DB100` 读写延迟采样。
