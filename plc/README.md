# plc/ — 西门子 S7-1500（CPU 1511-1 PN）五层全集选电梯 SCL 程序

本目录全部数据块、控制逻辑、运动学参数与验收用例严格派生自冻结契约 [`specs/dimensions.yaml`](../specs/dimensions.yaml)、[`specs/io-map.md`](../specs/io-map.md) 与 [`specs/state-machine.md`](../specs/state-machine.md)，遵循 [`ADR-0002`](../docs/adr/0002-plc-platform-selection.md) 与 [`.agents/skills/tia-portal-s7-1500-scl/SKILL.md`](../.agents/skills/tia-portal-s7-1500-scl/SKILL.md)。

## 工程概况

- **目标平台**：TIA Portal V21.1 + `S7-1500` `CPU 1511-1 PN`（`OrderNumber:6ES7 511-1AK01-0AB0/V2.5`，默认 PROFINET IP `192.168.0.1`）
- **仓库外工程目录**：`<WORKSPACE_DIR>\elevator-tia-workspace\FiveFloorElevator_S7_1500\`（解压工程含编译缓存，不入库；可通过 `plc/archive/FiveFloorElevator_S7_1500.zap21` 一键恢复）
- **编译状态**：TIA Portal 原生 `compile_check(plcName="PLC_1")` 实测 **`overallState: Success`、`0 Error / 0 Warning`**
- **在线仿真验收（2026-12-21，`S7-PLCSIM Advanced V9.0` + `python-snap7`）**：
  - `DB100`（`v1.1.0`，保持 `84 B` 零破坏性兼容）20 次外部往返读写基准：均值 **`0.26 ms`**（中位 `0.22 ms`、P95 `0.42 ms`、最大 `0.48 ms`、丢包 **`0/20`**）；
  - **Tier 1 + Tier 2 验收矩阵 `TC-01 ~ TC-16` 全部 16/16 通过**：全集选顺向截梯、逆向跳过与顶底换向、动态可停/过近插梯、关门重开、5 条硬互锁连续断言、对重/曳引轮运动学一致性、行驶中急复位回 1F、**门防夹光幕重开与保持（`TC-11`）、超载保持与蜂鸣报警（`TC-12`）、消防迫降安全换向直驶 1F 开门待命（`TC-13`）、急停锁止与 `FaultReset` 人工复位（`TC-14`）、上/下越程极限保护锁存（`TC-15`）、检修模式屏蔽自动与互斥低速点动（`TC-16`）**。

## 目录结构与程序块清单

- `src/`：由 TIA Portal V21.1 原生导出的纯文本 `.db` / `.scl` 源码：
  - [`ElevatorIO_DB.db`](./src/ElevatorIO_DB.db)（固定编号 **`DB100`**，非优化 `Standard` 布局）：唯一机电共享接口数据块（`Cmd` / `SimSensor` / `Actuator` / `Telemetry`）
  - [`ElevatorRuntime_DB.db`](./src/ElevatorRuntime_DB.db)（`DB2`）：`OB30` → `OB1` 确定性 `100 ms` 节拍桥接、`SimReset`/`FaultReset` 上升沿缓存与消号脉冲中转
  - [`FB_CallQueue.scl`](./src/FB_CallQueue.scl)（`FB1`，实例 `DB_CallQueue`）：5 层内呼/外呼上升沿锁存、边界防护（忽略 `HallUp[5]` / `HallDown[1]`）、本层呼梯直开门脉冲与停层消号
  - [`FB_Dispatcher.scl`](./src/FB_Dispatcher.scl)（`FB2`，实例 `DB_Dispatcher`）：全集选（Full Collective）方向与目标调度器，支持顺向截梯、顶底换向、动态可停靠插梯（`>= 400 mm` 减速距校验）及防 `RUN_HIGH→RUN_LOW` 切档漏停
  - [`FB_ElevatorFSM.scl`](./src/FB_ElevatorFSM.scl)（`FB3`，实例 `DB_ElevatorFSM`）：主状态机（Tier 1 `0..70` + Tier 2 `90 INSPECTION` / `95 FIRE_RECALL` / `99 FAULT_ESTOP`）、防夹/超载/越程优先级仲裁与 5 条无条件安全硬互锁
  - [`FB_VirtualShaft.scl`](./src/FB_VirtualShaft.scl)（`FB4`，实例 `DB_VirtualShaft`）：1:1 虚拟井道运动学积分（高速 `1000 mm/s`、平层 `200 mm/s`、门速 `300 mm/s`、平层防过冲捕获）及对重/曳引轮遥测计算
  - [`Main.scl`](./src/Main.scl)（`OB1`）：主循环按 `VirtualShaft → CallQueue → Dispatcher → ElevatorFSM` 顺序调度，在故障/检修/消防态自动清空并屏蔽常规呼梯并维护 `Telemetry.Heartbeat`
  - [`Cyclic_100ms.scl`](./src/Cyclic_100ms.scl)（`OB30`，`CyclicInterrupt` `100 ms`）：确定性 `100 ms` 仿真节拍发生器
- `archive/`：TIA Portal 精简归档包（`DiscardRestorableDataAndCompressed`，`FiveFloorElevator_S7_1500.zap21`，`683.6 KB`）
- `scripts/verify_plcsim_tc.py`：基于 `python-snap7` 直连 `S7-PLCSIM Advanced V9.0`（`DB100`）自动执行 `TC-01 ~ TC-16` 全量验收与 20 次往返延迟采样基准

## `ElevatorIO_DB`（`DB100`，`Standard` 非优化）字节偏移表

| 结构体 | 符号路径 | 类型 | 起始偏移 | 长度 |
| --- | --- | --- | --- | --- |
| `Cmd` | `Cmd.CarCall[1..5]` | `Array[1..5] of Bool` | `0.0 .. 0.4` | 2 B（对齐） |
| `Cmd` | `Cmd.HallUp[1..5]` | `Array[1..5] of Bool` | `2.0 .. 2.4` | 2 B（对齐） |
| `Cmd` | `Cmd.HallDown[1..5]` | `Array[1..5] of Bool` | `4.0 .. 4.4` | 2 B（对齐） |
| `Cmd` | `Cmd.DoorOpenBtn` / `DoorCloseBtn` / `SystemEnable` / `SimReset` | `Bool × 4` | `6.0 .. 6.3` | 2 B（对齐） |
| `Cmd` | `Cmd.SimTimeScale` | `Real` | `8.0` | 4 B |
| `Cmd` | `Cmd.UseExternalSensor` .. `InspectionDown` | `Bool × 8` | `12.0 .. 12.7` | 1 B |
| `Cmd` | `Cmd.FaultReset` | `Bool` | `13.0` | 1 B（共 2 B 对齐） |
| `SimSensor` | `SimSensor.CarPos_mm` | `Real` | `14.0` | 4 B |
| `SimSensor` | `SimSensor.DoorOpen_mm` | `Real` | `18.0` | 4 B |
| `SimSensor` | `SimSensor.CurrentFloor` | `Int` | `22.0` | 2 B |
| `SimSensor` | `SimSensor.AtLevel` .. `LowerLimit` | `Bool × 5` | `24.0 .. 24.4` | 2 B（对齐） |
| `Actuator` | `Actuator.MotorUp` .. `DoorCloseCmd` | `Bool × 7` | `26.0 .. 26.6` | 2 B（对齐） |
| `Actuator` | `Actuator.CarCallLamp[1..5]` | `Array[1..5] of Bool` | `28.0 .. 28.4` | 2 B（对齐） |
| `Actuator` | `Actuator.HallUpLamp[1..5]` | `Array[1..5] of Bool` | `30.0 .. 30.4` | 2 B（对齐） |
| `Actuator` | `Actuator.HallDownLamp[1..5]` | `Array[1..5] of Bool` | `32.0 .. 32.4` | 2 B（对齐） |
| `Actuator` | `Actuator.AlarmBuzzer` | `Bool` | `34.0` | 2 B（对齐） |
| `Telemetry` | `Telemetry.CarPos_mm` | `Real` | `36.0` | 4 B |
| `Telemetry` | `Telemetry.CwtPos_mm` | `Real` | `40.0` | 4 B |
| `Telemetry` | `Telemetry.CarDoorOpen_mm` | `Real` | `44.0` | 4 B |
| `Telemetry` | `Telemetry.HallDoorOpen_mm[1..5]` | `Array[1..5] of Real` | `48.0 .. 67.0` | 20 B |
| `Telemetry` | `Telemetry.SheaveAngle_deg` | `Real` | `68.0` | 4 B |
| `Telemetry` | `Telemetry.CurrentFloor` | `Int` | `72.0` | 2 B |
| `Telemetry` | `Telemetry.TargetFloor` | `Int` | `74.0` | 2 B |
| `Telemetry` | `Telemetry.Direction` | `Int` | `76.0` | 2 B |
| `Telemetry` | `Telemetry.StateCode` | `Int` | `78.0` | 2 B |
| `Telemetry` | `Telemetry.Heartbeat` | `DInt` | `80.0` | 4 B |

> 总长度 **`84 bytes`**（`DB100.DBB0 .. DBB83`），可在单次 `snap7.db_read(100, 0, 84)` 中原子快照读取全部状态。

## 在线仿真验收前置配置（`S7-PLCSIM Advanced V9.0`）

1. 在 TIA Portal V21.1 中完成 2 项项目/CPU 通信属性勾选并重新编译保存：
   - 右键项目 **`FiveFloorElevator_S7_1500` → 属性 → 保护**：勾选 **“块编译时支持仿真”**；
   - 打开 **`PLC_1` 设备组态 → 属性 → 防护与安全 → 连接机制**：勾选 **“允许来自远程对象的 PUT/GET 通信访问”**（如需 L2 同步用 OPC UA，可顺手在 `OPC UA → 服务器` 启用 OPC UA 服务器）。
2. 启动 **`S7-PLCSIM Advanced V9.0`**，新建虚拟实例（选择 `PLCSIM Virtual Eth. Adapter`，IP `192.168.0.1` / `255.255.255.0`），从 TIA Portal 下载至该实例并切到 `RUN`。
3. 运行自动化验收与 20 次读写延迟压测：
   ```powershell
   .venv\Scripts\python.exe plc\scripts\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0
   ```
