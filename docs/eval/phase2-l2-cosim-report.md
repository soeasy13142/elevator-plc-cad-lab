# Phase 2（L2）联合仿真闭环实机验收报告

- **验收日期**：2026-12-21
- **机电契约基线**：[`specs/`](../../specs/README.md) `v1.1.0`（`DB100` 84 B 非优化偏移 + 15 个 SolidWorks 驱动配合 + 2 组动态钢丝绳）
- **关联决策**：[`ADR-0002`](../adr/0002-plc-platform-selection.md)、[`ADR-0003`](../adr/0003-solidworks-assembly-and-l2-drive.md)
- **验收结论**：**✅ ALL PASS（通过 Phase 2 全部门控）**

---

## 1. 实机运行环境与内存占用

关闭 TIA Portal 界面后，仅保留仿真运行时与 CAD 本体，16 GB 内存主机下运行平稳无低内存弹窗：

| 组件 | 版本 / 端点 | 联调期实测内存 | 职责 |
| --- | --- | --- | --- |
| **PLC 仿真器** | `S7-PLCSIM Advanced V9.0` (`192.168.0.1`, R0/S1) | `~530 MB`（总计） | 运行已下载的 `FiveFloorElevator_S7_1500` Tier 1+2 程序 |
| **三维 CAD 本体** | `SOLIDWORKS 2026 SP05.4` (`34.5.4`) | `~371 MB` | 打开 21 实例 `FiveFloorElevator.SLDASM`，接受 COM `EditRebuild3` 驱动 |
| **L2 桥接与 Web HMI** | `Python 3.11.15` (`bridge/run_l2.py`) | `< 45 MB` | `25 Hz` S7 轮询 + 独占 COM STA 驱动 + HTTP/SSE 控制台 |

---

## 2. 离线单元测试回归（`pytest`）

执行 `.venv\Scripts\python.exe -m pytest -v tests/`：

- **结果**：**`20 / 20 PASSED`（`3.55 s`）**
  - `tests/test_protocol.py`（3 项）：`DB100` 84 B 逐字节/位偏移对齐、往返序列化、5 条硬互锁违规检测；
  - `tests/test_mock_plc_tc.py`（16 项）：`MockPLCBackend` 与 S7-1500 SCL 全量对齐，完整通过 `TC-01 ~ TC-16`（全程 `0` 硬互锁违规）；
  - `tests/test_web_api.py`（2 项）：静态资源、`/api/state`、SSE `/api/events`、越界呼梯 `400` 拦截、急停/故障复位、`0.45 s` 检修点动死人开关自动释放、越程注入与恢复。

---

## 3. 真机 L2 端到端闭环验收（`sim/verify_l2_cosim.py`）

执行命令：`.venv\Scripts\python.exe sim\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5`（总耗时 **`47.04 s`**）

### 3.1 六大联调场景结果（6/6 PASS）

| 场景编号 | 耗时 | 结论 | 核心实机观测 |
| --- | --- | --- | --- |
| **L2-01 全集选多站往返 (`1F→3F→5F→2F`)** | `17.56 s` | ✅ PASS | 停靠序列 `[3, 5, 2]`；4 个站位 17 个运动件及多圈曳引轮（`0°→65.9°→131.8°→213.0°`）与 PLC 误差 `<= 0.005 mm` |
| **L2-02 门防夹光幕重开 (`DoorSafetyEdge`)** | `3.33 s` | ✅ PASS | 2F 关门中途触发光幕立即重开至 `450.0 mm`，SW 同步对齐后自动关门归 `IDLE` |
| **L2-03 超载报警保持与恢复 (`Overload`)** | `7.41 s` | ✅ PASS | 2F 超载触发 `AlarmBuzzer=TRUE`、禁松闸保持开门；撤除后自动赴 `4F` 平层开门对齐 |
| **L2-04 行驶中消防迫降 (`FireRecall`)** | `7.65 s` | ✅ PASS | 上行过 `4000 mm` 触发后清空呼梯、安全换向直驶 `1F (0.0 mm)` 开门待命并正常退出 |
| **L2-05 急停锁止与越程保护 (`EStop` + `TC-15`)** | `3.81 s` | ✅ PASS | 半途 `3500 mm` 急停锁存 `99` 且 SW 精准停位；注入 `+12200 mm` 触发 PLC `UpperLimit` 且 SW 安全限幅在 `12000 mm` 无配合翻转；`FaultReset` 恢复 `IDLE` |
| **L2-06 轿顶检修点动与动态钢丝绳热切换** | `6.39 s` | ✅ PASS | 抑制钢丝绳切入 `INSPECTION (90)`，低速点动至半空 `900.0 mm` 与回降均精准同步，恢复钢丝绳与 `1F` 关门基准 |

### 3.2 SolidWorks 世界包围盒 vs PLC `Telemetry` 实时对齐精度（11 处抽检）

| 抽检位姿 | 校验运动件数 | PLC 坐标 `(Y, 门开度, 轮角)` | SW 实测最大误差 | 最差项 |
| --- | --- | --- | --- | --- |
| `L2-01_1F_Closed` | 17 | `(0.0 mm, 2.0 mm, 0.0°)` | **`0.000 mm`** | — |
| `L2-01_3F_Open` | 17 | `(6000.0 mm, 450.0 mm, 65.92°)` | **`0.002 mm`** | `TractionSheave` |
| `L2-01_5F_Open` | 17 | `(12000.0 mm, 450.0 mm, 131.83°)` | **`0.005 mm`** | `TractionSheave` |
| `L2-01_2F_Open` | 17 | `(3000.0 mm, 450.0 mm, 212.96°)` | **`0.002 mm`** | `TractionSheave` |
| `L2-02_SafetyEdge_Reopened` | 17 | `(3000.0 mm, 450.0 mm, 212.96°)` | **`0.002 mm`** | `TractionSheave` |
| `L2-03_4F_Open_AfterOverload` | 17 | `(9000.0 mm, 450.0 mm, 278.87°)` | **`0.005 mm`** | `TractionSheave` |
| `L2-04_FireRecall_1F_Open` | 17 | `(0.0 mm, 450.0 mm, 0.0°)` | **`0.000 mm`** | — |
| `L2-05_MidShaft_EStop` | 17 | `(3500.0 mm, 2.0 mm, 308.45°)` | **`0.005 mm`** | `TractionSheave` |
| `L2-05_Overtravel_Clamped12000` | 17 | `(12200.0 mm→SW限幅12000, 2.0 mm, 170.03°)` | **`0.005 mm`** | `TractionSheave` |
| `L2-06_Inspection_MidJog_NoRopes` | 15 | `(900.0 mm, 2.0 mm, 171.89°)` | **`0.004 mm`** | `TractionSheave` |
| `L2-06_Final_1F_Restored` | 17 | `(0.0 mm, 2.0 mm, 0.0°)` | **`0.000 mm`** | — |

### 3.3 实时通信与帧率性能指标（对比 `ADR-0003` 门控）

| 指标项 | 实测数据 | 门控要求 | 判定 |
| --- | --- | --- | --- |
| **PLC `DB100` 读写 RTT** | 均值 **`0.28 ms`**，P95 **`0.36 ms`**（`1025` 次读，`0` 错） | `< 10 ms` | ✅ 强通过 |
| **硬安全互锁违规** | **`0`** 次（全程 `1025` 采样逐帧断言） | `= 0` | ✅ 通过 |
| **SW 闭环重建（含动态钢丝绳 21 件）** | `126` 帧，均值 **`233.74 ms`**，P95 **`275.81 ms`**，有效 **`4.28 FPS`** | `<= 500 ms`（`>= 2 FPS`） | ✅ 强通过 |
| **SW 闭环重建（全程含无绳热切换）** | `148` 帧，均值 **`218.34 ms`**，P95 **`274.83 ms`**，有效 **`4.58 FPS`** | `<= 500 ms` | ✅ 强通过 |
| **静止死区跳过无效重建** | **`181`** 次（停层保持期零 SW 占用） | 静止不阻塞视口 | ✅ 通过 |
| **SW COM 重试 / 崩溃** | **`0` 重试 / `0` 崩溃** | 稳定无中断 | ✅ 通过 |
| **SW vs PLC 坐标误差** | 最大 **`0.005 mm`**（11 处抽检） | `<= 1.0 mm` | ✅ 远超指标 |

---

## 4. 浏览器实时 HMI 交互验收（`http://127.0.0.1:8765/`）

挂载实时 `S7-PLCSIM Advanced + SolidWorks 2026` 后在内置浏览器实测：
- **前端错误**：`0` 控制台错误、`0` 未捕获异常；
- **布局与视觉**：`1440×900` 桌面视图三栏（2D 井道剖面 / 不锈钢 COP + 5 层 LOP / 黄色检修盒 + 红色消防盒 + 安全控制 + LED 矩阵与事件日志）清晰对齐无截断，窄窗自动响应式堆叠；
- **全链路手点验证**：点击 COP `3F` 呼梯键亮琥珀灯 → 轿厢升至 `3F (6000.0 mm)` 同步开门 `450.0 mm`（SW 重建帧数实时增长、`RTT 0.25–0.30 ms`、`SW 4.2 FPS`）→ 拍下红色蘑菇头急停切入 `FAULT_ESTOP (99)` 并点亮蜂鸣器 → 释放急停并点击 `故障人工复位` 回 `IDLE (0)` → 点击 `复位回 1F` 恢复 `0.0 mm` 关门待机。

---

## 5. 实机踩坑与工程沉淀

1. **SolidWorks 停留在 Motion 算例页签导致 COM 改写不移动**：
   - *现象*：Phase 1.5 的 Motion 演示脚本将文档停留在“运动算例 1”页签；随后 L2 驱动改写 `Car_Y_Dist.SystemValue = 3.0` 且 `EditRebuild3` 返回 `True`，但 `CarFrame` 包围盒仍锁死在 `Y = 0.0 mm`。
   - *根因与修复*：运动算例页签会锁定视口在 `t = 0`。在 [`bridge/sw_driver.py`](../../bridge/sw_driver.py) 附着装配体时通过 `ModelViewManager._oleobj_.Invoke(GetIDsOfNames("ActivateModelTab"), 0, DISPATCH_METHOD, True)` 自动切回模型页签，问题彻底消除，并已沉淀至 [`.agents/skills/solidworks-elevator-com/SKILL.md`](../../.agents/skills/solidworks-elevator-com/SKILL.md)。
2. **越程极限故障注入（`TC-15`）防止 SolidWorks 距离配合翻转**：
   - *做法*：PLC 接收外部注入 `CarPos_mm = 12200 mm`（对应 `CwtPos_mm = -200 mm`）时，SolidWorks 距离配合若直接写入负数会引发翻转报错；`SolidWorksDriver` 在 COM 写入层自动限幅在 `[0, 12000] mm` 并向上位机上报 `clamped=True`，既完整触发 PLC `FAULT_ESTOP (99)` 又保证 CAD 零报错。
3. **16 GB 内存双工业软件协同**：
   - *结论*：`S7-PLCSIM Advanced` 与 `SolidWorks 2026` 合计仅占 `~900 MB`，关闭 TIA Portal 界面后长期 L2 联合仿真极为顺畅，无需触发 `ADR-0003` 的 `.glb` 轻量化降级路线。
