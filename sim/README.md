# sim/ — Phase 2 L2 端到端联合仿真自动化验收

本目录存放面向 Phase 2（L2）的端到端闭环自动化验收脚本，用于在真实 **`S7-PLCSIM Advanced ↔ SolidWorks 2026 COM`**（或 `--mock-plc` / `--no-sw`）环境下自动驱动完整业务与安全场景，并校验 3D 装配体实际世界坐标与 PLC `DB100` 遥测的毫米级一致性。

## 验收场景矩阵（`verify_l2_cosim.py`）

| 场景编号 | 验证目标 | 关键实机断言 |
| --- | --- | --- |
| **L2-01** | 全集选多站往返闭环（`1F → 3F → 5F → 2F`） | 停靠序列严格为 `[3, 5, 2]`；1F/3F/5F/2F 四处 17 个可动件（含多圈旋转曳引轮与动态钢丝绳）SW 世界包围盒与 PLC 误差 `<= 1.0 mm` |
| **L2-02** | 门防夹光幕实时重开（`DoorSafetyEdge`） | 关门中触发立即重开至 `450 mm`，SW 轿门与 2F 厅门同步全开，撤除后归 `IDLE` |
| **L2-03** | 超载报警保持与禁启车恢复（`Overload`） | `AlarmBuzzer=TRUE`、开门保持且 `BrakeRelease=FALSE`；撤除后自动关门赴 `4F` 且 SW 对齐 |
| **L2-04** | 行驶中消防迫降直驶 1F（`FireRecall`） | 上行 `>= 4000 mm` 触发后清空呼梯、安全换向回 `1F (0 mm)` 开门待命，撤除后归 `IDLE` |
| **L2-05** | 急停锁止 + 越程注入 SW 限幅 + 人工复位 | 半途急停锁存 `99` 且 SW 停位对齐；注入 `+12200 mm` 触发 `UpperLimit` 且 SW 安全限幅在 `12000 mm` 无配合翻转；`FaultReset` 恢复 `IDLE` |
| **L2-06** | 轿顶检修低速点动 + 有绳/无绳热切换 | 切入 `INSPECTION (90)` 并抑制钢丝绳，低速点动至半空 `900 mm` 与下行校验 SW 世界坐标对齐，恢复钢丝绳与 1F 关门基准 |

## 运行命令

```powershell
# 真机 L2 闭环验收（需运行 S7-PLCSIM Advanced + SolidWorks 2026）
.venv\Scripts\python.exe sim\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5

# 无西门子/SW 离线全场景回归
.venv\Scripts\python.exe sim\verify_l2_cosim.py --mock-plc --no-sw --scale 3.0
```

最新真机实测结果详见 [`docs/eval/phase2-l2-cosim-report.md`](../docs/eval/phase2-l2-cosim-report.md)。
