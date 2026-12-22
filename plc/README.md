# plc/ — 西门子 S7-1500（CPU 1511-1 PN）五层全集选电梯 SCL 程序

本目录全部数据块、控制逻辑、运动学参数与验收用例严格派生自冻结契约 [`specs/dimensions.yaml`](../specs/dimensions.yaml)、[`specs/io-map.md`](../specs/io-map.md) 与 [`specs/state-machine.md`](../specs/state-machine.md)，遵循 [`ADR-0002`](../docs/adr/0002-plc-platform-selection.md) 与 [`.agents/skills/tia-portal-s7-1500-scl/SKILL.md`](../.agents/skills/tia-portal-s7-1500-scl/SKILL.md)。

## 工程概况与实机验证

- **目标平台**：TIA Portal V21.1 + `S7-1500` `CPU 1511-1 PN`（`OrderNumber:6ES7 511-1AK01-0AB0/V2.5`，默认 PROFINET IP `192.168.0.1`）
- **代码规模**：**8 份纯文本源码 / 12 个 TIA Portal 程序与数据块（含 4 个 FB 实例 DB）**，合计 **`1,410 行`** 结构化 `SCL` / `DB` 源码
- **仓库外工程目录**：`<WORKSPACE_DIR>\elevator-tia-workspace\FiveFloorElevator_S7_1500\`（解压工程含编译缓存，不入库；可通过 [`archive/FiveFloorElevator_S7_1500.zap21`](./archive/FiveFloorElevator_S7_1500.zap21) 一键恢复）
- **原生编译状态**：TIA Portal V21.1 原生编译 **`overallState: Success`、`0 Error / 0 Warning`**（实机截图见 [`docs/assets/tia_portal_s7_1500.png`](../docs/assets/tia_portal_s7_1500.png)、[`tia_portal_db100_offset.png`](../docs/assets/tia_portal_db100_offset.png)、[`tia_portal_hw_config.png`](../docs/assets/tia_portal_hw_config.png)）
- **在线仿真验收（`S7-PLCSIM Advanced V9.0` + `python-snap7`）**：
  - `DB100`（`v1.1.0`，保持 `84 B` 零破坏性兼容）20 次外部往返读写基准：均值 **`0.26 ms`**（中位 `0.22 ms`、P95 `0.42 ms`、最大 `0.48 ms`、丢包 **`0/20`**）；
  - **Tier 1 + Tier 2 验收矩阵 `TC-01 ~ TC-16` 全部 16/16 通过**（实机同框截图见 [`docs/assets/plcsim_adv_tc16_pass.png`](../docs/assets/plcsim_adv_tc16_pass.png)）。

---

## 扫描周期流水线与主状态机架构

### 1. 确定性 `OB30 (100 ms)` + `OB1` 扫描流水线

```mermaid
flowchart LR
    OB30["Cyclic_100ms (OB30)<br/>确定性 100 ms 节拍计数"] -->|"Tick100msCount"| Main["Main (OB1) 主循环"]
    Main -->|"1. 节拍差值 &amp; 上升沿"| VS["FB_VirtualShaft (FB4)<br/>1:1 运动学积分 / 外部传感切换"]
    VS -->|"2. 故障/检修/消防清呼门控"| CQ["FB_CallQueue (FB1)<br/>5 层内外呼锁存 / 定向消号"]
    CQ -->|"3. 有效呼梯队列"| DISP["FB_Dispatcher (FB2)<br/>全集选调度 / 400 mm 动态插梯"]
    DISP -->|"4. 目标方向 &amp; 楼层"| FSM["FB_ElevatorFSM (FB3)<br/>11 态状态机 / 7 级仲裁 / 5 条硬互锁"]
    FSM -->|"5. 输出执行 &amp; Heartbeat+1"| DB100["ElevatorIO_DB (DB100 · 84 B)<br/>Standard 非优化共享区"]
```

### 2. 11 态主状态机与 Tier 2 工业安全优先级仲裁

```mermaid
stateDiagram-v2
    [*] --> IDLE : 上电/SimReset (1F, 门闭)
    IDLE --> DOOR_OPENING : 当前层呼梯 / 手动开门
    IDLE --> PREPARE_RUN : 有异层目标且门全闭
    IDLE --> DOOR_CLOSING : 有异层目标但门未闭

    DOOR_OPENING --> DOOR_HOLD : DoorOpenedLimit (>=445mm)
    DOOR_HOLD --> DOOR_CLOSING : 保持3.0s到期 / 手动关门
    DOOR_HOLD --> DOOR_HOLD : 本层再呼 / 手动开门 / 光幕 / 超载

    DOOR_CLOSING --> DOOR_OPENING : 开门键 / 同向本层呼 / DoorSafetyEdge / Overload
    DOOR_CLOSING --> IDLE : DoorClosedLimit 且无目标
    DOOR_CLOSING --> PREPARE_RUN : DoorClosedLimit 且有目标且非超载

    PREPARE_RUN --> RUN_HIGH : 200ms松闸后 距目标 > 400mm
    PREPARE_RUN --> RUN_LOW : 200ms松闸后 距目标 <= 400mm
    RUN_HIGH --> RUN_LOW : 距动态目标 <= 400mm (锁定目标)
    RUN_LOW --> LEVEL_STOP : |CarPos - TargetPos| <= 10mm
    LEVEL_STOP --> DOOR_OPENING : 200ms抱闸停稳并消号

    state "Tier 2 优先级仲裁（SimReset > 99 > 90 > 95 > 超载 > 防夹 > 自动）" as T2 {
        FAULT_ESTOP : 99 急停/上下越程锁存 (FaultReset人工复位)
        INSPECTION : 90 检修屏蔽自动 + 200mm/s 互斥点动
        FIRE_RECALL : 95 消防迫降 (200ms停稳换向直驶1F开门待命)
    }
```

---

## 目录结构与程序块清单（8 份源码 / 12 个 TIA 块 / 1,410 行）

| 源码文件 | TIA 块与编号 | 访问模式 | 代码行数 | 核心工程职责 |
| --- | --- | --- | --- | --- |
| [`src/Cyclic_100ms.scl`](./src/Cyclic_100ms.scl) | `Cyclic_100ms [OB30]` | Optimized | `9` | `100 ms` 循环中断确定性仿真时钟，确保运动学步进不随宿主机扫描波动 |
| [`src/Main.scl`](./src/Main.scl) | `Main [OB1]` | Optimized | `181` | 主扫描 8 步调度：`SimReset`/`FaultReset` 边沿提取、故障清呼门控、四 FB 串联与 `Heartbeat` 维护 |
| [`src/FB_CallQueue.scl`](./src/FB_CallQueue.scl) | `FB_CallQueue [FB1]` / `DB1` | Optimized | `122` | 5 层内呼/上下外呼上升沿锁存、边界屏蔽（忽略 `HallUp[5]`/`HallDown[1]`）、本层直开门脉冲与定向消号 |
| [`src/FB_Dispatcher.scl`](./src/FB_Dispatcher.scl) | `FB_Dispatcher [FB2]` / `DB3` | Optimized | `203` | 全集选调度器：单遍扫描实现顺向截梯、顶底换向、`>=400 mm` 减速距动态插梯与 `LockTarget` 防漏停 |
| [`src/FB_ElevatorFSM.scl`](./src/FB_ElevatorFSM.scl) | `FB_ElevatorFSM [FB3]` / `DB4` | Optimized | `600` | 11 态电梯主状态机 + 7 级安全仲裁（含消防迫降 7 子态防瞬时反转）+ 末段兜底 5 条无条件安全硬互锁 |
| [`src/FB_VirtualShaft.scl`](./src/FB_VirtualShaft.scl) | `FB_VirtualShaft [FB4]` / `DB5` | Optimized | `194` | 1:1 虚拟井道运动学积分（`1000/200/300 mm/s`）、防过冲平层捕获、外部传感切换与对重/曳引轮角遥测 |
| [`src/ElevatorIO_DB.db`](./src/ElevatorIO_DB.db) | `ElevatorIO_DB [DB100]` | **Standard (非优化)** | `80` | 唯一对外机电接口数据块（`84 B` 固定偏移，双通 OPC UA 符号与 S7 PUT/GET 原子读写） |
| [`src/ElevatorRuntime_DB.db`](./src/ElevatorRuntime_DB.db) | `ElevatorRuntime_DB [DB2]` | Optimized | `21` | `OB30 → OB1` 节拍同步、上升沿历史缓存与 FSM 消号脉冲内部中转 |

- `archive/`：TIA Portal 精简归档包（`DiscardRestorableDataAndCompressed`，`FiveFloorElevator_S7_1500.zap21`，`683.6 KB`）
- `scripts/verify_plcsim_tc.py`：基于 `python-snap7` 直连 `S7-PLCSIM Advanced V9.0`（`DB100`）自动执行 `TC-01 ~ TC-16` 全量验收与 20 次往返延迟采样基准

---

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

> 总长度 **`84 bytes`**（`DB100.DBB0 .. DBB83`），可在单次 `snap7.db_read(100, 0, 84)` 中原子快照读取全部状态。`v1.1.0` 升级时巧妙复用原 `12.6 / 12.7 / 13.0` 偶数对齐空闲位新增 `InspectionUp / InspectionDown / FaultReset`，实现对旧版偏移零破坏性兼容。

---

## 在线仿真验收前置配置（`S7-PLCSIM Advanced V9.0`）

1. 在 TIA Portal V21.1 中完成 2 项项目/CPU 通信属性勾选并重新编译保存：
   - 右键项目 **`FiveFloorElevator_S7_1500` → 属性 → 保护**：勾选 **“块编译时支持仿真”**；
   - 打开 **`PLC_1` 设备组态 → 属性 → 防护与安全 → 连接机制**：勾选 **“允许来自远程对象的 PUT/GET 通信访问”**（如需 L2 同步用 OPC UA，可顺手在 `OPC UA → 服务器` 启用 OPC UA 服务器）。
2. 启动 **`S7-PLCSIM Advanced V9.0`**，在 `全局属性 → 通信模式` 选择 **`TCP/IP 单适配器`**（`PLCSIM Virtual Eth. Adapter`，IP `192.168.0.1` / `255.255.255.0`），下载或载入实例并切到绿色 `RUN`。
3. 运行自动化验收与 20 次读写延迟压测：
   ```powershell
   .venv\Scripts\python.exe plc\scripts\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0
   ```
