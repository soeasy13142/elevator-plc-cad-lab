# 架构决策记录（ADR）

本目录记录 `elevator-plc-cad-lab` 的关键技术拍板及其依据，便于回溯“为什么选这个平台、为什么采用这套联动方案、为什么定这个尺寸比例”。

## 索引

| 编号 | 标题 | 状态 | 日期 |
| --- | --- | --- | --- |
| [0000](./0000-template.md) | ADR 标准模板 | 模板 | 2026-12-18 |
| [0001](./0001-project-scope-and-architecture.md) | 项目定位、交付层级与契约驱动多 Agent 架构 | 已采纳 | 2026-12-18 |
| [0002](./0002-plc-platform-selection.md) | 主选 PLC 平台锁定西门子 TIA Portal V21.1（S7-1500 + SCL）与 L1/L2 仿真衔接策略 | 已采纳 | 2026-12-21 |
| [0003](./0003-solidworks-assembly-and-l2-drive.md) | SolidWorks 1:1 基准面参数化装配策略与 L2 纯 COM 实时驱动路线 | 已采纳 | 2026-12-21 |

## 后续预期决策（Phase 1/2 按需补充）

- 若 Phase 1 完整装配体压测触发 `> 500 ms` 降级门控，或 `S7-PLCSIM` 补装路线发生变化，按需新增 ADR 记录修订依据。
