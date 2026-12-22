# docs/eval/ — Phase 0 可行性评估与门控框架

本目录用于记录 **Phase 0（技术可行性评估）** 的实测证据与 Go/No-Go 门控结论。在未完成本目录两份实测并形成对应 ADR 拍板前，**不开始正式 PLC 编码与五层电梯全装配建模**。

## 评估清单

| 评估项 | 文档 | 目标问题 | 门控输出 |
| --- | --- | --- | --- |
| **执行总览与 Runbook** | [`phase0-execution-plan.md`](./phase0-execution-plan.md) | 本机环境基线、探针规格、目录隔离、严格串行步骤与原子提交计划 | 指导 Eval-02 → Eval-01 分步实测执行 |
| **Eval-01：PLC 平台对比** | [`phase0-plc-platform-matrix.md`](./phase0-plc-platform-matrix.md) | GX Works2（`gxworks-agent`）与西门子博途（`tia-portal`）谁更适合作为主平台完成 L1 编译仿真与 L2 运行态读写？ | 产出 `ADR-0002`，锁定唯一主 PLC 平台与仿真读写方案 |
| **Eval-02：SolidWorks 装配与联动评估** | [`phase0-solidworks-sim-feasibility.md`](./phase0-solidworks-sim-feasibility.md) | SolidWorks MCP + COM 能否稳定构建多部件可动装配体？COM 实时驱动帧率能否满足 L2？若不能，降级路线如何落地？ | 产出 `ADR-0003`，锁定 L1 装配策略与 L2 3D 驱动架构 |
| **Phase 2：L2 联合仿真闭环实测报告** | [`phase2-l2-cosim-report.md`](./phase2-l2-cosim-report.md) | `S7-PLCSIM Advanced ↔ SolidWorks 2026 COM` 实时闭环坐标精度、帧率、互锁安全性与 Web HMI 交互实测验证 | 确认 Phase 2 门控全部通过（`6/6 PASS`，最大误差 `0.005 mm`，`4.28 FPS`） |
| **Phase 3A：关键受力件静力学 FEA 验收报告** | [`phase3a-fea-report.md`](./phase3a-fea-report.md) | 曳引承重底座、轿厢龙门架、渐进式安全钳在满载/`125%` 超载/`2.5g` 冲击下的静力学强度、刚度、粗/细网格收敛与加筋优化闭环验证 | 确认 Phase 3A 全部 `3 件 × 5 工况` 通过（`FOS 4.07–7.40`，收敛 `0.54%–3.80%`，反力误差 `<= 0.0102%`） |

## Phase 0 退出门控（Exit Gate）

满足以下全部条件后，方可经用户确认进入 Phase 1：

1. 两份评估矩阵中的每项实测条目均有**本机可复现的操作记录与实测结论**（禁止凭文档猜测填表）；
2. 已明确选定单一主 PLC 平台，并验证了“AI 写入 → 官方 IDE 编译 0 Error → 仿真运行态可观测/可交互”的最小闭环；
3. 已用最小双滑块/单层简化装配体验证 SolidWorks 装配配合创建、重建耗时与 COM 位移刷新实测 FPS；
4. `ADR-0002` 与 `ADR-0003` 已提交并获用户确认。
