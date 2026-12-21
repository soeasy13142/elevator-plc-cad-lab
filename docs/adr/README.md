# 架构决策记录（ADR）

本目录记录 `elevator-plc-cad-lab` 的关键技术拍板及其依据，便于回溯“为什么选这个平台、为什么采用这套联动方案、为什么定这个尺寸比例”。

## 索引

| 编号 | 标题 | 状态 | 日期 |
| --- | --- | --- | --- |
| [0000](./0000-template.md) | ADR 标准模板 | 模板 | 2026-12-18 |
| [0001](./0001-project-scope-and-architecture.md) | 项目定位、交付层级与契约驱动多 Agent 架构 | 已采纳 | 2026-12-18 |
| [0002](./0002-plc-platform-selection.md) | 主选 PLC 平台锁定西门子 TIA Portal V21.1（S7-1500 + SCL）与 L1/L2 仿真衔接策略 | 已采纳 | 2026-12-21 |
| [0003](./0003-solidworks-assembly-and-l2-drive.md) | SolidWorks 1:1 基准面参数化装配策略与 L2 纯 COM 实时驱动路线 | 已采纳 | 2026-12-21 |
| [0004](./0004-phase3-fea-and-3d-print.md) | Phase 3（L3）双轨隔离架构——SolidWorks Simulation FEA 闭环与 1:25 缩比 FDM 打印方案 | 已采纳 | 2026-12-21 |

## 后续预期决策

- 若 Phase 3A 求解或 Phase 3B 打印 DFM 校验发现需修订契约或调整五金/工艺边界，按需补充新 ADR 或修订对应契约版本。
