# elevator-plc-cad-lab

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Stage: Phase 1 Ready](https://img.shields.io/badge/Stage-Phase%201%20Ready-brightgreen.svg)](./docs/adr/README.md)
[![Domain: PLC × SolidWorks](https://img.shields.io/badge/Domain-PLC%20%C3%97%20SolidWorks-0A66C2.svg)](#核心架构契约驱动contract-first)
[![Workflow: AI Agent + MCP](https://img.shields.io/badge/Workflow-AI%20Agent%20%2B%20MCP-6E40C9.svg)](./AGENTS.md)

> **AI Agent + MCP 跨界驱动机电一体化（PLC × SolidWorks）的五层电梯工程实验与可行性评估**

本项目探索一个真实的工业自动化与机械工程跨界命题：**能否让 AI Agent 借助 MCP 工具链，围绕同一套机电契约，协同完成五层电梯的 PLC 控制程序开发、SolidWorks 1:1 机构三维装配建模，并打通软件在环（SIL）联合仿真？**

本项目不包装为“生产级工业方案”，而是面向 GitHub 公开记录**架构决策、实测能力矩阵、工程边界与踩坑复盘**。

---

## 当前状态

- **阶段**：`Phase 1 进行中（PLC L1 闭环已实机验收，待推进 SolidWorks 1:1 CAD 全装配）`（Phase 0 实机评估与架构拍板详见 [`ADR-0002`](./docs/adr/0002-plc-platform-selection.md) 与 [`ADR-0003`](./docs/adr/0003-solidworks-assembly-and-l2-drive.md)）
- **核心拍板**：主 PLC 平台锁定 **西门子 TIA Portal V21.1（`S7-1500` `CPU 1511-1 PN` + `SCL`）**；3D 侧锁定 **SolidWorks 2026 1:1 基准面参数化 COM 装配 + L2 纯 COM 实时驱动优先（实测最小探针 `12.94 FPS`，保留 `.glb`/分件 `.STL` 轻量视图退路）**。
- **Phase 1 已完成**：
  - [`specs/`](./specs/README.md) 机电共享契约 `v1.0.0`（`dimensions.yaml`、`io-map.md`、`state-machine.md`）已冻结；
  - [`plc/`](./plc/README.md) S7-1500 Tier 1 五层全集选 SCL 程序已完成（`DB100` 非优化接口块 + 4 个核心 FB + `OB1`/`OB30`），TIA Portal 原生编译 **`0 Error / 0 Warning`**，在 **`S7-PLCSIM Advanced V9.0`** 上通过 **`TC-01 ~ TC-10` 全部 10 项实机验收**，`DB100` 20 次外部往返读写均值 **`0.18 ms`**（`0/20` 丢包），并导出源码与 `624.7 KB` 精简 `.zap21` 归档。
- **下一步**：推进 **Phase 1 CAD 主线**——关闭 TIA Portal 切至 SolidWorks 2026，构建 1:1 五层电梯 18 部件参数化装配体，完成关键位姿零干涉核验、50 步满配 COM 帧率压测与 Motion 演示，随后进入 Phase 2 打通 `S7-PLCSIM Advanced ↔ SolidWorks COM` 联合仿真。

---

## 目标与路线图

| 阶段 | 层级 | 核心目标 | 状态 |
| --- | --- | --- | --- |
| **Phase 0** | 评估门控 | 实测对比三菱 GX Works2 (`gxworks-agent`) 与西门子博途 (`tia-portal`) 的 MCP 与仿真读写能力；用最小装配体探针实测 SolidWorks 装配体配合与 COM 刷新性能，并写入 ADR 拍板 | ✅ 已完成（有条件退出） |
| **Phase 1** | **L1（必做）** | 冻结 `specs/` 机电共享契约（1:1 真实工程比例，层高基准 3000 mm）；实现 **Tier 1 核心全集选** S7-1500 SCL 控制（编译 0 Error + 仿真通过）与 SolidWorks 五层电梯参数化机构装配体及 Motion 演示 | 🚧 进行中（PLC 已闭环，待做 CAD） |
| **Phase 2** | **L2（必做）** | 打通 **PLC 仿真 ↔ 3D 模型联动**（SolidWorks COM 实时/步进优先；若触及性能/阻塞门控则切换为“SolidWorks 导出 3D 网格 + 轻量实时 3D 视图”，SolidWorks 保持 CAD 真源）；同步补齐 **Tier 2 工业安全逻辑**（门防夹、超载、消防迫降、急停/检修） | ⬜ 未开始 |
| **Phase 3** | **L3（未来计划）** | SolidWorks Simulation 关键部件受力分析与缩比 3D 打印实物化探索 | 🗓️ 未来规划 |

---

## 核心架构：契约驱动（Contract-First）

为了防止跨领域迭代中 PLC 坐标、I/O 点位与 SolidWorks 机械行程脱节，所有工程产物均从 `specs/` 唯一真源派生：

```mermaid
flowchart TD
    Specs["specs/ 机电共享契约\n(dimensions / io-map / state-machine)"]
    Specs --> PLC["PLC 控制侧\n(西门子 TIA Portal V21.1 · S7-1500 + SCL)"]
    Specs --> CAD["SolidWorks 1:1 装配体\n(井道 / 5层厅门 / 导轨 / 轿厢双开门 / 对重 / 曳引机)"]
    PLC -->|"运行态读写\n(官方仿真接口优先)"| Bridge["L2 联调桥接层"]
    CAD -->|"COM 实时/步进驱动\n或导出网格至轻量 3D 视图"| Bridge
```

- **SolidWorks 建模定位**：1:1 真实工程比例、仿真与机构验证级参数化装配体（井道骨架、5 层厅门、导轨、轿厢与中分双开轿门、对重、顶置曳引机构），毫米坐标与 PLC 虚拟井道 1:1 对齐。
- **PLC 选型与基线**：Phase 0 先以实测决定主平台；既有五层全集选电梯 Q06UDEH 工程仅作为只读行为参考，不反向修改外部参考仓库。

---

## 目录结构

```text
elevator-plc-cad-lab/
├── README.md                  # 项目总览与路线图
├── LICENSE                    # MIT 许可证
├── CHANGELOG.md               # 版本与里程碑变更记录
├── CONTRIBUTING.md            # 贡献与协作指南
├── AGENTS.md                  # 多 Agent 唯一通用规范真源（契约规则、阶段门控、MCP 安全）
├── CLAUDE.md                  # Claude Code 桥接入口（@AGENTS.md）
├── GIT.md                     # 细粒度原子提交规范与二进制资产入库规则
├── .gitattributes             # LF 换行统一与 CAD/PLC 二进制防转换保护（含 .zap21）
├── .mcp.json.example          # 外部 MCP Server 接入模板（本仓库不 vendoring 任何 MCP）
├── requirements.txt           # Python 3.11 工具链依赖（pyyaml / pywin32 / asyncua / python-snap7 / pytest）
├── .github/                   # Issue 表单与 PR 模板
├── .agents/skills/            # Phase 0 实测沉淀的领域技能（SolidWorks COM / TIA S7-1500 SCL）
├── specs/                     # 机电共享契约（v1.0.0 已冻结）
│   ├── README.md
│   ├── dimensions.yaml        # 1:1 五层电梯机械尺寸、标高、运动学与驱动配合名
│   ├── io-map.md              # 逻辑 I/O 与 S7-1500 ElevatorIO_DB (DB100) 契约
│   └── state-machine.md       # 全集选状态机、安全互锁与 TC-01 ~ TC-10 验收用例
├── plc/                       # 西门子 S7-1500 五层全集选 SCL 程序与验收脚本（L1 已通过）
│   ├── README.md              # 程序块说明、DB100 84B 偏移表与 PLCSIM Advanced 验收指南
│   ├── src/                   # TIA Portal 原生导出纯文本 .db / .scl 源码（8 份）
│   ├── archive/               # 精简压缩归档 FiveFloorElevator_S7_1500.zap21 (624.7 KB)
│   └── scripts/               # python-snap7 自动化 TC-01~TC-10 与 L2 延迟压测脚本
└── docs/
    ├── environment.md         # 桌面软件前置、Python .venv、MCP 接入清单与只读参考边界
    ├── adr/                   # 架构决策记录（ADR-0001 ~ ADR-0003）
    └── eval/                  # Phase 0 实机评估矩阵、压测脚本与 Go/No-Go 记录
```

> 规划中的其余下游工程目录（`cad/`、`bridge/`、`sim/`）将在完成对应阶段实机构建与验证后陆续入库，保持主分支始终可复现。

---

## 多 Agent 协作与环境接入

本仓库支持 Antigravity、Claude Code、Codex、Cursor 等多 AI Agent 协作：

1. 接入本机外部 MCP Server（`solidworks`、`gxworks-agent`、`tia-portal`），详见 [`.mcp.json.example`](./.mcp.json.example) 与 [`docs/environment.md`](./docs/environment.md)；
2. 协作红线、阶段门控与按需查阅指针见 [`AGENTS.md`](./AGENTS.md)；
3. 细粒度提交与二进制 CAD/PLC 文件入库规范见 [`GIT.md`](./GIT.md)。

---

## 许可证

本项目采用 [MIT License](./LICENSE) 开源。
