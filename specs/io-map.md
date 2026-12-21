# specs/io-map.md — 机电逻辑 I/O 与 S7-1500 数据契约

> 状态：**v1.1.0 已冻结（Tier 1 + Tier 2 全量工业安全与人机交互激活基线；向后兼容 v1.0.0 全部 DB100 字节偏移）**（更新日期：2026-12-21）
> 关联决策：[`ADR-0002`](../docs/adr/0002-plc-platform-selection.md)（主平台 `S7-1500` `CPU 1511-1 PN` + `SCL`）
> 关联尺寸：[`dimensions.yaml`](./dimensions.yaml)

## 1. 数据接口架构约定

为同时兼容 **TIA Portal V21.1 原生仿真 / OPC UA 符号读写** 与 **S7 协议绝对偏移读写（如 `python-snap7` / `NetToPLCsim`）**，所有跨领域信号统一收敛在单个非优化全局数据块：

- **全局共享数据块**：`ElevatorIO_DB`（固定编号 **`DB100`**，`S7_Optimized_Access := 'FALSE'`，开启外部访问/可写属性）
- **四区划分**：
  1. `Cmd`：外部控制与测试激励输入区（呼梯按钮、开关门指令、仿真参数及 Tier 2 安全触发位，由 HMI / 测试脚本 / L2 桥接层写入）；
  2. `SimSensor`：虚拟井道传感器反馈区（默认由 PLC 内置 `FB_VirtualShaft` 按 `dimensions.yaml` 实时更新；联调时也可切换 `UseExternalSensor` 由外部覆写）；
  3. `Actuator`：PLC 控制逻辑输出指令区（曳引机方向/速度/抱闸、门机开关指令、呼梯登记灯）；
  4. `Telemetry`：标准化遥测与 3D 驱动真值区（**直接供 SolidWorks COM 桥接层读取**，毫米单位与 `dimensions.yaml` 1:1 对齐）。

> 说明：所有楼层数组统一采用 `ARRAY[1..5]`（索引 `1` = 1F，`5` = 5F），避免 0-based 与楼层号错位。

---

## 2. 完整信号点表与 `ElevatorIO_DB`（DB100）映射

### 2.1 `Cmd` 区（外部输入 / 激励指令）

| 逻辑信号名 | DB100 符号路径 | 数据类型 | 层级 | 默认值 | 说明 |
| --- | --- | --- | --- | --- | --- |
| 轿内选层 1F–5F | `Cmd.CarCall[1..5]` | `Array[1..5] of Bool` | Tier 1 | `FALSE` | 轿厢内呼按钮（脉冲或置位，PLC 登记后可由外部清零或保持） |
| 厅外上呼 1F–4F | `Cmd.HallUp[1..5]` | `Array[1..5] of Bool` | Tier 1 | `FALSE` | 厅外上行呼梯（索引 5 恒忽略） |
| 厅外下呼 2F–5F | `Cmd.HallDown[1..5]` | `Array[1..5] of Bool` | Tier 1 | `FALSE` | 厅外下行呼梯（索引 1 恒忽略） |
| 手动开门按钮 | `Cmd.DoorOpenBtn` | `Bool` | Tier 1 | `FALSE` | 平层或关门中触发重开/延长保持 |
| 手动关门按钮 | `Cmd.DoorCloseBtn` | `Bool` | Tier 1 | `FALSE` | 开门保持期间提前结束等待进入关门 |
| 系统使能 | `Cmd.SystemEnable` | `Bool` | Tier 1 | `TRUE` | `TRUE` 允许自动全集选运行；`FALSE` 暂停调度 |
| 仿真复位回 1F | `Cmd.SimReset` | `Bool` | Tier 1 | `FALSE` | 上升沿清空所有登记，复位轿厢至 `0 mm`、门闭合、状态 `IDLE` |
| 仿真倍速系数 | `Cmd.SimTimeScale` | `Real` | Tier 1 | `1.0` | 虚拟井道速度倍率，内部限幅 `[0.5, 3.0]` |
| 使用外部传感器 | `Cmd.UseExternalSensor` | `Bool` | Tier 2/L2 | `FALSE` | `FALSE`=内置虚拟井道；`TRUE`=接受外部注入 `SimSensor` |
| 光幕/防夹触发 | `Cmd.DoorSafetyEdge` | `Bool` | Tier 2 | `FALSE` | 关门中为 `TRUE` 立即重开门；开门保持期间阻止关门并重置保持计时 |
| 超载信号 | `Cmd.Overload` | `Bool` | Tier 2 | `FALSE` | 平层超载保持开门、点亮/拉响 `AlarmBuzzer`，禁止关门与松闸启车 |
| 消防迫降开关 | `Cmd.FireRecall` | `Bool` | Tier 2 | `FALSE` | 清除并屏蔽常规呼梯，进入 `FIRE_RECALL (95)` 直驶 1F 开门待命 |
| 急停按钮 | `Cmd.EmergencyStop` | `Bool` | Tier 2 | `FALSE` | 立即切曳引/抱闸/门机输出并锁存 `FAULT_ESTOP (99)`，拉响 `AlarmBuzzer` |
| 检修模式开关 | `Cmd.InspectionMode` | `Bool` | Tier 2 | `FALSE` | 屏蔽自动集选并清空呼梯，进入 `INSPECTION (90)`，仅响应低速点动 |
| 检修点动上行 | `Cmd.InspectionUp` | `Bool` | Tier 2 | `FALSE` | `InspectionMode=TRUE` 且门全闭时按住低速（`200 mm/s`）上行，与下点动互斥（占用原 `12.6` 对齐空位） |
| 检修点动下行 | `Cmd.InspectionDown` | `Bool` | Tier 2 | `FALSE` | `InspectionMode=TRUE` 且门全闭时按住低速（`200 mm/s`）下行，与上点动互斥（占用原 `12.7` 对齐空位） |
| 故障人工复位 | `Cmd.FaultReset` | `Bool` | Tier 2 | `FALSE` | 上升沿在 `EmergencyStop`/`UpperLimit`/`LowerLimit` 均消除后退出 `FAULT_ESTOP (99)` 回 `IDLE`（占用原 `13.0` 对齐空位） |

### 2.2 `SimSensor` 区（井道与门机传感器反馈）

| 逻辑信号名 | DB100 符号路径 | 数据类型 | 层级 | 说明 |
| --- | --- | --- | --- | --- |
| 轿厢位置（mm） | `SimSensor.CarPos_mm` | `Real` | Tier 1 | 范围 `[0.0, 12000.0]`，与 `dimensions.yaml` 1:1 对齐 |
| 门开度（mm） | `SimSensor.DoorOpen_mm` | `Real` | Tier 1 | 单扇门开度 `[2.0, 450.0]`（`<=5` 判关门到位，`>=445` 判开门到位） |
| 当前最近楼层 | `SimSensor.CurrentFloor` | `Int` | Tier 1 | `1..5`，按 `ROUND(CarPos_mm / 3000.0) + 1` 计算 |
| 平层区信号 | `SimSensor.AtLevel` | `Bool` | Tier 1 | 距任意楼层标高 `<= 10 mm` 时为 `TRUE` |
| 门全关限位 | `SimSensor.DoorClosedLimit` | `Bool` | Tier 1 | `DoorOpen_mm <= 5.0` |
| 门全开限位 | `SimSensor.DoorOpenedLimit` | `Bool` | Tier 1 | `DoorOpen_mm >= 445.0` |
| 上极限保护 | `SimSensor.UpperLimit` | `Bool` | Tier 2 | `CarPos_mm >= 12150.0`（触发立即锁存 `FAULT_ESTOP (99)`） |
| 下极限保护 | `SimSensor.LowerLimit` | `Bool` | Tier 2 | `CarPos_mm <= -150.0`（触发立即锁存 `FAULT_ESTOP (99)`） |

### 2.3 `Actuator` 区（PLC 输出控制指令）

| 逻辑信号名 | DB100 符号路径 | 数据类型 | 层级 | 说明 |
| --- | --- | --- | --- | --- |
| 曳引上行指令 | `Actuator.MotorUp` | `Bool` | Tier 1 | 与 `MotorDown` 严格软件互锁 |
| 曳引下行指令 | `Actuator.MotorDown` | `Bool` | Tier 1 | 与 `MotorUp` 严格软件互锁 |
| 高速档使能 | `Actuator.SpeedHigh` | `Bool` | Tier 1 | `1000 mm/s` 额定运行；`FALSE` 且电机使能时为低速 `200 mm/s` |
| 低速平层使能 | `Actuator.SpeedLow` | `Bool` | Tier 1 | 距目标 `<= 400 mm` 时置位 |
| 抱闸松闸指令 | `Actuator.BrakeRelease` | `Bool` | Tier 1 | `TRUE` 松闸允许运行；`FALSE` 机械抱闸锁止 |
| 开门电机指令 | `Actuator.DoorOpenCmd` | `Bool` | Tier 1 | 仅允许在停稳且 `AtLevel=TRUE` 时置位，与 `DoorCloseCmd` 互锁 |
| 关门电机指令 | `Actuator.DoorCloseCmd` | `Bool` | Tier 1 | 关门驱动指令，与 `DoorOpenCmd` 互锁 |
| 轿内登记灯 1F–5F | `Actuator.CarCallLamp[1..5]` | `Array[1..5] of Bool` | Tier 1 | 反映内部锁存的轿内呼梯队列 |
| 厅外上呼灯 1F–5F | `Actuator.HallUpLamp[1..5]` | `Array[1..5] of Bool` | Tier 1 | 反映内部锁存的厅外上呼队列 |
| 厅外下呼灯 1F–5F | `Actuator.HallDownLamp[1..5]` | `Array[1..5] of Bool` | Tier 1 | 反映内部锁存的厅外下呼队列 |
| 超载/故障蜂鸣器 | `Actuator.AlarmBuzzer` | `Bool` | Tier 2 | 平层超载或 `FAULT_ESTOP (99)` 期间置 `TRUE` 告警输出 |

### 2.4 `Telemetry` 区（供 SolidWorks 3D 驱动与监控直读）

| 逻辑信号名 | DB100 符号路径 | 数据类型 | 单位 / 枚举 | SolidWorks 驱动映射 |
| --- | --- | --- | --- | --- |
| 轿厢垂直位置 | `Telemetry.CarPos_mm` | `Real` | `mm` (`0..12000`) | 直接写入 `Car_Y_Dist` |
| 对重垂直位置 | `Telemetry.CwtPos_mm` | `Real` | `mm` (`0..12000`) | 直接写入 `Cwt_Y_Dist`（`= 12000 - CarPos_mm`） |
| 轿门单扇开度 | `Telemetry.CarDoorOpen_mm` | `Real` | `mm` (`2..450`) | 直接写入 `CarDoorLeft_Dist` / `CarDoorRight_Dist` |
| 5 层厅门单扇开度 | `Telemetry.HallDoorOpen_mm[1..5]` | `Array[1..5] of Real` | `mm` (`2..450`) | 直接写入 `HallDoorLeft_F{n}_Dist` / `HallDoorRight_F{n}_Dist`（非当前平层恒为 `2.0`） |
| 曳引轮旋转角度 | `Telemetry.SheaveAngle_deg` | `Real` | `deg` (`0..360`) | 直接写入 `Sheave_Angle`（`(CarPos_mm / 300.0) * 57.29578 mod 360`） |
| 当前楼层 | `Telemetry.CurrentFloor` | `Int` | `1..5` | 看板/日志显示 |
| 目标楼层 | `Telemetry.TargetFloor` | `Int` | `0..5`（`0`=无目标） | 看板/日志显示 |
| 运行方向 | `Telemetry.Direction` | `Int` | `0=IDLE, 1=UP, -1=DOWN` | 看板与全集选方向指示 |
| 状态机编码 | `Telemetry.StateCode` | `Int` | 见 `state-machine.md` | 状态诊断与联合仿真断言 |
| 心跳计数 | `Telemetry.Heartbeat` | `DInt` | 每周期 `+1` | L2 桥接层检测 PLC 仿真存活与丢包 |

---

## 3. S7-1500 程序块组织规范（Phase 1）

| 块名称 | 类型 | 语言 | 职责 |
| --- | --- | --- | --- |
| `ElevatorIO_DB` | `GlobalDB`（`DB100`） | `DB`（非优化） | 唯一机电共享数据区（`Cmd`/`SimSensor`/`Actuator`/`Telemetry`） |
| `FB_CallQueue` | `FB` | `SCL` | 锁存 5 层轿内呼梯与厅外上下呼梯，输出活动队列与登记灯，提供停层消号接口 |
| `FB_Dispatcher` | `FB` | `SCL` | **全集选（Full Collective）调度器**：确定方向（顺向优先截梯、无顺向再换向）与最近下一目标楼层 |
| `FB_ElevatorFSM` | `FB` | `SCL` | 主状态机（待机、关门、松闸启车、高速运行、低速平层、停稳抱闸、开门、保持）与硬互锁输出 |
| `FB_VirtualShaft` | `FB` | `SCL` | 按 `dimensions.yaml` 运动学参数积分计算轿厢位置、门开度、对重位置与曳引轮转角，回填 `SimSensor` 与 `Telemetry` |
| `Main` | `OB1` | `SCL` | 主循环按固定顺序调用上述 FB 并维护 `Heartbeat` |
| `Cyclic_100ms` | `OB30`（`CyclicInterrupt`，`100 ms`） | `SCL` | 确定性 `100 ms` 仿真步进时钟（或由 `OB1` 读取节拍标志，保证仿真速度不随宿主机 CPU 扫描波动） |
