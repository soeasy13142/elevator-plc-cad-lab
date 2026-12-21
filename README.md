# elevator-plc-cad-lab

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Stage: Phase 2 Complete](https://img.shields.io/badge/Stage-Phase%202%20Complete-brightgreen.svg)](./docs/eval/phase2-l2-cosim-report.md)
[![Domain: PLC × SolidWorks](https://img.shields.io/badge/Domain-PLC%20%C3%97%20SolidWorks-0A66C2.svg)](#核心架构契约驱动contract-first)
[![Workflow: AI Agent + MCP](https://img.shields.io/badge/Workflow-AI%20Agent%20%2B%20MCP-6E40C9.svg)](./AGENTS.md)

> **AI Agent + MCP 跨界驱动机电一体化（PLC × SolidWorks）的五层电梯工程实验与可行性评估**

本项目探索一个真实的工业自动化与机械工程跨界命题：**能否让 AI Agent 借助 MCP 工具链，围绕同一套机电契约，协同完成五层电梯的 PLC 控制程序开发、SolidWorks 1:1 机构三维装配建模，并打通软件在环（SIL）联合仿真？**

本项目不包装为“生产级工业方案”，而是面向 GitHub 公开记录**架构决策、实测能力矩阵、工程边界与踩坑复盘**。

---

## 当前状态

- **阶段**：`Phase 2（L2 联合仿真闭环）已通过实机全量验收`（[`Phase 2 实测报告`](./docs/eval/phase2-l2-cosim-report.md)；Phase 0 架构拍板详见 [`ADR-0002`](./docs/adr/0002-plc-platform-selection.md) 与 [`ADR-0003`](./docs/adr/0003-solidworks-assembly-and-l2-drive.md)）
- **核心拍板**：主 PLC 平台锁定 **西门子 TIA Portal V21.1（`S7-1500` `CPU 1511-1 PN` + `SCL`）**；3D 侧锁定 **SolidWorks 2026 1:1 基准面参数化 COM 装配 + L2 纯 COM 实时驱动（满配含动态钢丝绳真机闭环 `4.28–4.58 FPS`、11 处世界坐标对齐最大误差 `0.005 mm`，保留 `.glb` 轻量视图退路）**。
- **已完成实机闭环**：
  - [`specs/`](./specs/README.md) 机电共享契约 `v1.1.0`（`dimensions.yaml`、`io-map.md`、`state-machine.md`）已冻结（零破坏性兼容 `DB100` `84 B` 偏移，补齐检修点动/故障复位点位与全套人机交互/安全机构包络）；
  - [`plc/`](./plc/README.md) S7-1500 **Tier 1 全集选 + Tier 2 五项工业安全**（门防夹光幕、超载报警、消防迫降、急停与上下越程保护+人工复位、检修低速点动）SCL 程序已完成，TIA Portal 原生编译 **`0 Error / 0 Warning`**，在 **`S7-PLCSIM Advanced V9.0`** 上通过 **`TC-01 ~ TC-16` 全部 16/16 实机验收**，`DB100` 20 次往返读写均值 **`0.26 ms`**（`0/20` 丢包），并导出最新源码与 `683.6 KB` 精简 `.zap21` 归档；
  - [`cad/`](./cad/README.md) SolidWorks 2026 1:1 五层电梯 **13 零件 / 21 实例**顶层扁平参数化装配体已完成 **PLC↔CAD 1:1 功能全量对齐**（5 层厅外呼梯盒 LOP `1F单上/2–4F双键/5F单下`、轿内操纵箱 COP、1F 消防迫降盒、轿顶检修盒、底坑急停、5 层平层隔磁板与光电感应器、上下越程极限开关与撞弓、机房西门子风格 PLC 电控柜、轿门门刀与厅门机械门锁、机房限速器+轿底安全钳+底坑张紧轮与限速器绳，以及动态伸缩钢丝绳），实机通过 `1F/3F/5F` 世界坐标断言与 **全装配 `0` 干涉** 核验，50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）**，原生 `.glb` 导出 `1371.2 KB`（`103.2 ms`），已产出 6 张多视角高清图与 `9.0 s` H.264 演示视频并核验 `cmotionsw.dll` Motion 算例；
  - [`bridge/`](./bridge/README.md) & [`sim/`](./sim/README.md) **Phase 2 L2 实时联调桥接与工业 Web HMI 控制台**已完成实机闭环：打通 `S7-PLCSIM Advanced (DB100, 25 Hz) ↔ SolidWorks 2026 COM (STA EditRebuild3)`，提供零新增三方依赖的工业控制台（1:1 2D 井道剖面 + 不锈钢 COP + 5 层 LOP + 黄色检修盒/红色消防盒/急停复位/越程注入 + LED 矩阵与事件日志），并支持 `--no-sw` 与 1:1 SCL 同构 `--mock-plc`（离线 `pytest` `20/20` 通过含 `TC-01~16`）；真机端到端验收 **`L2-01 ~ L2-06` 6/6 全量通过**（`47.04 s`，11 处实机世界包围盒最大误差 **`0.005 mm`**，含动态钢丝绳闭环 **`4.28 FPS` / `233.74 ms`**，`PLC RTT 0.28 ms`，`0` 硬互锁违规、`0` COM 重试），浏览器实测 `0` 前端错误。
- **后续路线**：**Phase 3（L3 未来规划）**——SolidWorks Simulation 关键受力件（曳引底座/轿架/安全钳）静力学分析与缩比 3D 打印实物探索。

---

## 目标与路线图

| 阶段 | 层级 | 核心目标 | 状态 |
| --- | --- | --- | --- |
| **Phase 0** | 评估门控 | 实测对比三菱 GX Works2 (`gxworks-agent`) 与西门子博途 (`tia-portal`) 的 MCP 与仿真读写能力；用最小装配体探针实测 SolidWorks 装配体配合与 COM 刷新性能，并写入 ADR 拍板 | ✅ 已完成（有条件退出） |
| **Phase 1** | **L1（必做）** | 冻结 `specs/` 机电共享契约（1:1 真实工程比例，层高基准 3000 mm）；实现 **Tier 1 核心全集选** S7-1500 SCL 控制（编译 0 Error + 仿真通过）与 SolidWorks 五层电梯参数化机构装配体及 Motion 演示 | ✅ 已完成（PLC + CAD 双闭环验收通过） |
| **Phase 2** | **L2（必做）** | 打通 **PLC 仿真 ↔ 3D 模型联动**（SolidWorks COM 实时/步进驱动 + Web HMI 控制台 + 同构离线 MockPLC）；同步补齐 **Tier 2 工业安全逻辑** 并通过端到端闭环实机验收 | ✅ 已完成（L2-01~06 全通过，最大误差 `0.005 mm`） |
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
├── specs/                     # 机电共享契约（v1.1.0 已冻结）
│   ├── README.md
│   ├── dimensions.yaml        # 1:1 五层电梯机械尺寸、标高、运动学、驱动配合名与安全硬件包络
│   ├── io-map.md              # 逻辑 I/O 与 S7-1500 ElevatorIO_DB (DB100, 84 B) 契约
│   └── state-machine.md       # 全集选状态机、Tier 1/2 安全互锁与 TC-01 ~ TC-16 验收用例
├── plc/                       # 西门子 S7-1500 五层全集选 + Tier 2 安全 SCL 程序与验收脚本
│   ├── README.md              # 程序块说明、DB100 84B 偏移表与 PLCSIM Advanced 验收指南
│   ├── src/                   # TIA Portal 原生导出纯文本 .db / .scl 源码（8 份）
│   ├── archive/               # 精简压缩归档 FiveFloorElevator_S7_1500.zap21 (683.6 KB)
│   └── scripts/               # python-snap7 自动化 TC-01~TC-16 与 L2 延迟压测脚本
├── cad/                       # SolidWorks 2026 五层电梯 1:1 装配体与实测验收
│   ├── README.md              # 13 零件说明、零干涉/50 步 COM 压测数据与驱动接口表
│   ├── parts/                 # 13 个 1:1 参数化 .SLDPRT 零件（全套工业分色、面板与安全硬件）
│   ├── assemblies/            # 21 实例顶层扁平装配体 FiveFloorElevator.SLDASM
│   ├── renders/               # 6 张多视角高清实机渲染图（.mp4 演示视频由脚本本地生成）
│   └── scripts/               # 构建、零干涉/50 步压测与高清渲染/Motion 演示脚本
├── bridge/                    # Phase 2 L2 实时联调桥接层与工业 Web HMI 控制台
│   ├── README.md              # 架构、三模式启动命令与 REST/SSE 接口说明
│   ├── protocol.py            # DB100 (84 B) 编解码与 5 条安全硬互锁断言
│   ├── plc_client.py          # Snap7PLCBackend (PLCSIM Advanced) + 1:1 SCL 同构 MockPLCBackend
│   ├── sw_driver.py           # SolidWorks 2026 STA COM 实时驱动（自动切模型页签、死区与限幅）
│   ├── engine.py              # 25 Hz PLC 轮询、脉冲/死人开关看门狗与 SSE 广播编排器
│   ├── web_server.py          # 零三方依赖标准库 HTTP + SSE 服务
│   ├── run_l2.py              # 统一 CLI 启动入口（支持 --mock-plc / --no-sw / --no-ropes）
│   └── web/                   # 工业风单页 Web HMI（2D 井道剖面 + COP/LOP + Tier 2 安全台）
├── sim/                       # Phase 2 L2 端到端闭环自动化验收
│   ├── README.md              # L2-01 ~ L2-06 场景矩阵与执行说明
│   └── verify_l2_cosim.py     # 真机闭环验收脚本（17 运动件 SW 世界坐标 <= 1 mm 对齐断言）
├── tests/                     # 离线 pytest 回归套件（20/20 通过，含 DB100 + MockPLC TC-01~16 + Web API）
└── docs/
    ├── environment.md         # 桌面软件前置、Python .venv、MCP 接入清单与只读参考边界
    ├── adr/                   # 架构决策记录（ADR-0001 ~ ADR-0003）
    └── eval/                  # Phase 0 评估矩阵、压测脚本与 Phase 2 L2 真机闭环验收报告
```

---

## 多 Agent 协作与环境接入

本仓库支持 Antigravity、Claude Code、Codex、Cursor 等多 AI Agent 协作：

1. 接入本机外部 MCP Server（`solidworks`、`gxworks-agent`、`tia-portal`），详见 [`.mcp.json.example`](./.mcp.json.example) 与 [`docs/environment.md`](./docs/environment.md)；
2. 协作红线、阶段门控与按需查阅指针见 [`AGENTS.md`](./AGENTS.md)；
3. 细粒度提交与二进制 CAD/PLC 文件入库规范见 [`GIT.md`](./GIT.md)。

---

## 许可证

本项目采用 [MIT License](./LICENSE) 开源。
