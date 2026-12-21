# specs/state-machine.md — 五层电梯控制状态机与验收用例基线

> 状态：**v1.1.0 已冻结（Tier 1 全集选 + Tier 2 五项工业安全与越程故障全量激活基线）**（更新日期：2026-12-21）
> 关联契约：[`dimensions.yaml`](./dimensions.yaml)、[`io-map.md`](./io-map.md)

## 1. 主状态机定义（`Telemetry.StateCode`）

```mermaid
stateDiagram-v2
    [*] --> IDLE : 上电/复位 (1F, 门闭)
    IDLE --> DOOR_OPENING : 当前层呼梯 或 手动开门
    IDLE --> PREPARE_RUN : 存在异层目标且门全闭
    IDLE --> DOOR_CLOSING : 存在异层目标但门未闭

    DOOR_OPENING --> DOOR_HOLD : DoorOpenedLimit
    DOOR_HOLD --> DOOR_CLOSING : 保持3.0s到期 或 手动关门
    DOOR_HOLD --> DOOR_HOLD : 当前层再呼 或 手动开门 (重置计时)

    DOOR_CLOSING --> DOOR_OPENING : 手动开门 或 当前层同向呼梯 或 DoorSafetyEdge 或 Overload
    DOOR_CLOSING --> IDLE : DoorClosedLimit 且无目标
    DOOR_CLOSING --> PREPARE_RUN : DoorClosedLimit 且有异层目标且非超载

    PREPARE_RUN --> RUN_HIGH : 抱闸松闸延时(200ms)结束 且 距目标 > 400mm
    PREPARE_RUN --> RUN_LOW : 抱闸松闸延时(200ms)结束 且 距目标 <= 400mm

    RUN_HIGH --> RUN_LOW : 距动态目标 <= 400mm
    RUN_LOW --> LEVEL_STOP : |CarPos - TargetPos| <= 10mm

    LEVEL_STOP --> DOOR_OPENING : 抱闸锁止延时(200ms)结束并消号

    state "Tier 2 激活安全态（优先级：99 > 90 > 95 > 超载 > 自动）" as T2 {
        FAULT_ESTOP : 99 急停/越程锁存（FaultReset复位）
        INSPECTION : 90 检修低速点动（InspectionUp/Down）
        FIRE_RECALL : 95 消防迫降直驶1F开门待命
    }
```

### 状态编码表

| `StateCode` | 状态名称 | 层级 | 核心动作与允许输出 |
| --- | --- | --- | --- |
| `0` | `IDLE` | Tier 1 | 停层抱闸（`BrakeRelease=FALSE`），无电机与门机输出，等待呼梯 |
| `10` | `PREPARE_RUN` | Tier 1 | 校验门全闭（`DoorClosedLimit=TRUE`），置位方向与 `BrakeRelease=TRUE`，等待 `200 ms` 松闸建立力矩 |
| `20` | `RUN_HIGH` | Tier 1 | 额定高速运行（`SpeedHigh=TRUE`, `1000 mm/s`），实时支持全集选顺向动态插入更近目标 |
| `30` | `RUN_LOW` | Tier 1 | 距目标 `<= 400 mm` 切入平层爬行（`SpeedLow=TRUE`, `200 mm/s`），锁定当前停靠目标不再跳过 |
| `40` | `LEVEL_STOP` | Tier 1 | 到位（`<= 10 mm`）切断曳引、落抱闸（`BrakeRelease=FALSE`），延时 `200 ms` 停稳后消除对应楼层呼梯登记 |
| `50` | `DOOR_OPENING` | Tier 1 | 仅停稳且 `AtLevel=TRUE` 时输出 `DoorOpenCmd=TRUE`，轿门与当前层厅门同步开至 `450 mm` |
| `60` | `DOOR_HOLD` | Tier 1 | 门全开保持 `3000 ms`；期间收到 `DoorOpenBtn` 或本层呼梯则重置计时；收到 `DoorCloseBtn` 提前切入 `DOOR_CLOSING` |
| `70` | `DOOR_CLOSING` | Tier 1 | 输出 `DoorCloseCmd=TRUE` 同步关门至 `2 mm`；期间按 `DoorOpenBtn` 立即中断并切回 `DOOR_OPENING` |
| `90` | `INSPECTION` | Tier 2 | 检修模式：清空并屏蔽自动呼梯；门全闭后仅响应 `InspectionUp` / `InspectionDown` 互斥低速（`200 mm/s`）点动（未全闭时允许 `DoorCloseBtn` 关门）；撤销 `InspectionMode` 后回 `IDLE` |
| `95` | `FIRE_RECALL` | Tier 2 | 消防迫降：清空并屏蔽常规呼梯，非 1F 平层时先落闸停稳/关门后以额定速度直驶 `1F (0 mm)` 平层并开门至 `450 mm` 保持待命；撤销 `FireRecall` 后切回 `DOOR_HOLD` 或 `IDLE` |
| `99` | `FAULT_ESTOP` | Tier 2 | 最高优先级锁存态：由 `EmergencyStop` / `UpperLimit` / `LowerLimit` 触发，立即切全部曳引/抱闸/门机输出、清空呼梯并置 `AlarmBuzzer=TRUE`；须全部故障源消除且收到 `FaultReset`（或 `SimReset`）上升沿后回 `IDLE` |

---

## 2. 全集选（Full Collective）调度规则（`FB_Dispatcher`）

1. **呼叫登记**：
   - 轿内选层 `CarCall[1..5]`、厅外上呼 `HallUp[1..4]`、厅外下呼 `HallDown[2..5]` 均在 `FB_CallQueue` 锁存并点亮对应登记灯；
   - 若呼叫楼层等于当前平层且处于 `IDLE` / `DOOR_HOLD` / `DOOR_CLOSING`，直接触发开门或延长开门，不启动曳引。
2. **方向决策与顺向截梯**：
   - **当前 `Direction = UP (1)`**：
     - 优先查找上方（`floor > CurrentFloor` 且减速距离足够，即 `floor_pos - CarPos_mm >= 400 mm` 或尚未启车时 `floor > CurrentFloor`）最近的 **轿内选层 `CarCall[f]` 或厅外上呼 `HallUp[f]`**；
     - 若上方无 `CarCall`/`HallUp`，但存在上方 **厅外下呼 `HallDown[f]`**，则选择上方**最高层**的 `HallDown`（先到顶再统一向下顺接）；
     - 若上方彻底无任何呼梯，则检查下方呼梯并切换 `Direction = DOWN (-1)`；上下均无呼梯则置 `Direction = IDLE (0)`。
   - **当前 `Direction = DOWN (-1)`**：严格对称：
     - 优先查找下方最近的可停靠 **`CarCall[f]` 或 `HallDown[f]`**；
     - 若下方无 `CarCall`/`HallDown`，但存在下方 **`HallUp[f]`**，则选择下方**最底层**的 `HallUp`；
     - 若下方无呼梯，再切换 `Direction = UP (1)` 或 `IDLE (0)`。
   - **当前 `Direction = IDLE (0)`**：
     - 选择距离 `CurrentFloor` 最近的待服务楼层确定初始方向（等距时优先上行）。
3. **停层消号规则（在 `LEVEL_STOP` 完成时执行）**：
   - 始终清除当前楼层的 `CarCall[f]`；
   - 若当前运行方向为 `UP`，清除 `HallUp[f]`；若上方已无更高呼梯（即将换向或待机），同时清除 `HallDown[f]`；
   - 若当前运行方向为 `DOWN`，清除 `HallDown[f]`；若下方已无更低呼梯（即将换向或待机），同时清除 `HallUp[f]`。

---

## 3. 安全硬互锁（Tier 1 必做，Tier 2 补齐）

- **Tier 1 必做硬互锁**：
  1. `MotorUp` 与 `MotorDown` 严格互斥（永不同时为 `TRUE`）；
  2. `DoorOpenCmd` 与 `DoorCloseCmd` 严格互斥；
  3. **门锁互锁**：任何时刻只要 `DoorClosedLimit = FALSE`（门未全闭），禁止 `BrakeRelease` 与 `MotorUp`/`MotorDown` 输出；
  4. **运行禁开门**：任何时刻只要 `MotorUp` / `MotorDown` / `BrakeRelease` 为 `TRUE` 或 `AtLevel = FALSE`，禁止 `DoorOpenCmd` 输出；
  5. **防越界软限位**：`CarPos_mm <= 0` 禁止下行，`CarPos_mm >= 12000` 禁止上行。
- **Tier 2 全量激活安全与优先级仲裁（v1.1.0）**：
  1. **优先级顺序**：`SimReset` > `FAULT_ESTOP (99)`（急停/上下越程） > `INSPECTION (90)`（检修低速点动） > `FIRE_RECALL (95)`（消防迫降） > 平层 `Overload` 超载保持与蜂鸣 > `DoorSafetyEdge` 门防夹重开 > 自动全集选；
  2. **防夹光幕/触板（`DoorSafetyEdge`）**：`DOOR_CLOSING` 中置位立即切入 `DOOR_OPENING`；`DOOR_HOLD` 中置位持续重置保持计时并屏蔽 `DoorCloseBtn`；
  3. **超载保护（`Overload`）**：平层停稳期间（`IDLE`/`DOOR_OPENING`/`DOOR_HOLD`/`DOOR_CLOSING`/`PREPARE_RUN`）置位即点亮 `AlarmBuzzer=TRUE`，强制开门/保持开门并禁止关门与启车，撤销后自动恢复；
  4. **消防迫降（`FireRecall`）**：行驶中触发若处于上行，先经 `200 ms` 落闸停稳再安全换向直驶 1F（绝不单扫描瞬时反转方向），到 1F 开门待命；
  5. **急停与越程（`EmergencyStop` / `UpperLimit` / `LowerLimit`）**：无条件锁存 `StateCode=99`、立即断开全部输出并置 `AlarmBuzzer=TRUE`，故障消除后必须由 `FaultReset` 上升沿人工复位；
  6. **检修点动（`InspectionMode` + `InspectionUp` / `InspectionDown`）**：`InspectionUp` 与 `InspectionDown` 同时按下时互斥停机，严守门锁与 `[0, 12000]` 软限位，仅输出 `SpeedLow`（`200 mm/s`）。

---

## 4. Tier 1 核心验收用例矩阵（L1 仿真与 L2 联调共用）

| 用例编号 | 初始条件 | 激励操作 | 期望状态轨迹与结果断言 |
| --- | --- | --- | --- |
| **TC-01：单程上行平层与自动开关门** | 1F (`0 mm`), 门闭, `IDLE` | 触发 `Cmd.HallUp[3]`（或 `CarCall[3]`） | `PREPARE_RUN` → `RUN_HIGH` → `5600 mm` 切 `RUN_LOW` → `6000 ±10 mm` `LEVEL_STOP` 消号 → `DOOR_OPENING`（3F 厅门与轿门同步开至 `450 mm`，其余 4 层厅门恒 `2 mm`）→ `DOOR_HOLD (3s)` → `DOOR_CLOSING` → `IDLE` |
| **TC-02：上行顺向截梯** | 1F (`0 mm`), `IDLE` | 同时触发 `CarCall[5]` 与 `HallUp[3]` | 先在 3F 平层停靠开关门并消 3F 上呼，关门后自动继续上行至 5F 停靠开关门 |
| **TC-03：上行不响应逆向厅呼（顶层换向）** | 1F (`0 mm`), `IDLE` | 同时触发 `CarCall[5]` 与 `HallDown[3]` | 上行经过 3F **不停靠**，直达 5F 服务完后自动换向 `DOWN`，下行至 3F 停靠并消 `HallDown[3]` |
| **TC-04：下行顺向截梯与最底层换向** | 5F (`12000 mm`), `IDLE` | 同时触发 `HallDown[4]`、`CarCall[2]`、`HallUp[1]` | 依次停靠 4F → 2F → 1F，全程方向保持 `DOWN`，到达 1F 后清 `HallUp[1]` |
| **TC-05：动态行驶中插入可停靠顺向呼梯** | 1F 出发去 5F，运行至 `2000 mm` | 触发 `HallUp[3]`（距 3F `4000 mm > 400 mm`） | 动态改目标为 3F，平层停靠 3F 后再赴 5F |
| **TC-06：动态行驶中插入不可停靠过近呼梯** | 1F 出发去 5F，运行至 `5750 mm` | 触发 `HallUp[3]`（距 3F `250 mm < 400 mm`） | 不急刹跳过，先赴 5F 服务完毕后再反向回 3F 服务 |
| **TC-07：关门中按开门键重开** | 3F `DOOR_CLOSING`（门开度 `~200 mm`） | 触发 `Cmd.DoorOpenBtn` | 立即切 `DoorOpenCmd=TRUE` 重开至 `450 mm` 并重新进入 `3.0 s` 保持 |
| **TC-08：硬互锁安全断言** | 任意状态 | 门开状态强置呼梯；高速运行中强按 `DoorOpenBtn` | 门未全闭绝不松闸动车；运行中绝不开门；`MotorUp` 与 `MotorDown` 全程互斥 |
| **TC-09：对重与曳引轮运动学一致性** | 1F → 5F 全程 | 采样 `Telemetry` | 任意时刻满足 `CwtPos_mm = 12000 - CarPos_mm`，`SheaveAngle_deg = (CarPos_mm / 300 * 180 / pi) mod 360` |
| **TC-10：仿真复位回 1F** | 4F 运行中 | 触发 `Cmd.SimReset` | 清空所有登记灯，复位至 `1F (0 mm)`、门闭合（`2 mm`）、`IDLE` |
| **TC-11：门防夹光幕重开与保持** | 1F `DOOR_CLOSING`（开度 `~200 mm`） | 置位 `Cmd.DoorSafetyEdge=TRUE` 后保持并按 `DoorCloseBtn`，再撤销 | 立即中断关门重开至 `450 mm`；保持期间屏蔽关门指令；撤除后自动关门回 `IDLE` |
| **TC-12：超载保持、蜂鸣报警与禁启车** | 1F `IDLE` 或 `DOOR_HOLD` | 置位 `Cmd.Overload=TRUE` 并触发 `CarCall[4]`，待观察后再撤除 `Overload` | 强制开门/保持开门、`AlarmBuzzer=TRUE`、绝不关门与松闸；撤除后蜂鸣器熄灭、自动关门启车赴 4F |
| **TC-13：消防迫降（上行中安全换向直驶 1F）** | 1F 赴 5F 上行至 `~4500 mm` | 置位 `Cmd.FireRecall=TRUE`（期间追加无效 `CarCall[4]`），到位后再撤除 | 清所有常规呼梯灯、切入 `StateCode=95`、平稳落闸换向下行至 `1F (0 mm)` 开门待命；撤除后自动关门回 `IDLE` |
| **TC-14：急停锁止、报警与人工复位** | 1F 赴 5F `RUN_HIGH` | 置位 `Cmd.EmergencyStop=TRUE`，释放后再给 `Cmd.FaultReset` 上升沿 | 立即锁存 `StateCode=99`、全输出归 `FALSE`、清空呼梯、`AlarmBuzzer=TRUE`；释放急停仍锁止；`FaultReset` 后归 `IDLE` 且报警熄灭 |
| **TC-15：上/下越程极限保护锁存急停** | 任意状态 | 置 `UseExternalSensor=TRUE` 注入 `CarPos_mm=12200`（与 `-200`），恢复后 `FaultReset` | `UpperLimit`/`LowerLimit` 立即锁存 `StateCode=99` + `AlarmBuzzer=TRUE`；恢复正常坐标并触发 `FaultReset` 后退出至 `IDLE` |
| **TC-16：检修模式屏蔽自动与低速点动** | 1F `IDLE` 门闭 | 置 `InspectionMode=TRUE`，试发 `CarCall[5]`；点动 `InspectionUp` → 双按互斥 → `InspectionDown` → 退出 | 进入 `StateCode=90`、忽略 `CarCall[5]`；`InspectionUp` 仅以 `SpeedLow` 上移，双按停机，`InspectionDown` 慢降，退出归 `IDLE` |
