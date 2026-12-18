# ADR-0001：项目定位、交付层级与契约驱动多 Agent 架构

- **状态**：已采纳
- **日期**：2026-12-18
- **关联文档**：`AGENTS.md`、`specs/README.md`、`docs/eval/README.md`

## 背景与问题

本项目旨在探索用 AI Agent + MCP 同时跨越 **工业 PLC 控制编程** 与 **SolidWorks 三维机械建模/仿真** 两大桌面工程领域，并以“五层电梯”为载体做成面向 GitHub 的公开实验展示项目。

前期预研暴露出三个关键不确定性：
1. 三菱 `gxworks-agent` MCP 在原生后台编译激活与 Simulator2 写入能力上存在局限，而西门子 `tia-portal` MCP 尚未经本机实测；
2. SolidWorks MCP 在零件建模上已验证成熟，但在多部件五层电梯装配体、Motion 运动算例以及 COM 实时刷新帧率上尚未实测；
3. PLC、CAD 与联调桥接横跨三个领域，缺乏单一真源会导致楼层标高、行程与 I/O 点位迅速漂移。

## 决策结论

1. **公开展示定位**：定位为“AI Agent + MCP 跨界机电一体化（PLC × SolidWorks）工程实验与可行性评估”，文档以中文为主，采用 MIT 协议，如实记录实测数据、能力边界与踩坑复盘。
2. **三层递进目标**：
   - **L1（必做）**：同一机电契约下独立跑通 PLC 编译仿真与 SolidWorks 1:1 比例机构装配体及 Motion 演示；
   - **L2（必做）**：打通 PLC 仿真 ↔ 3D 模型联动。3D 侧以 **SolidWorks COM 实时/步进驱动优先**，若帧率或阻塞不达标则启用“SolidWorks 导出 3D 网格 + 轻量实时 3D 视图”路线（SolidWorks 仍为 CAD 真源）；PLC 侧以 **官方仿真器标准接口优先**（MX Component / PLCSIM Advanced / OPC UA / NetToPLCsim），若本机缺组件允许评估协议桥接或录包回放作为过渡；
   - **L3（未来计划）**：SolidWorks Simulation 受力分析与缩比 3D 打印实物，当前不纳入首期范围。
3. **Phase 0 先评估后选型**：暂不锁死三菱 GX Works2 或西门子博途（TIA Portal），通过 `docs/eval/` 的实测矩阵拍板最终主平台；既有 `gxworks-by-claude` 的 Q06UDEH 五层电梯工程作为只读行为基线参考。
4. **机械与控制分档基线**：
   - CAD 采用 **1:1 真实工程比例**（简化标准五层客梯，层高基准 3000 mm，PLC 位置变量与 SolidWorks 毫米坐标 1:1 对齐），建模精细度定为“仿真与机构验证级参数化装配体”（井道、5 层厅门、导轨、轿厢+双开轿门、对重、顶置曳引机构）；
   - PLC 控制分两档演进：先以核心全集选（5 层内外呼、顺向截梯、高低速平层、开关门）跑通 L1+L2 闭环，再对齐补齐防夹、超载、消防迫降、急停/检修逻辑。
5. **契约驱动 + 纯项目多 Agent 架构**：
   - 设立 `specs/` 作为唯一机电规格真源；
   - 保持纯项目仓库，不 vendoring 任何 MCP Server；
   - 采用精炼 `AGENTS.md` + `CLAUDE.md` 桥接 + 领域化 `GIT.md`；领域 `.agents/skills/` 待 Phase 0 定案后基于实测再沉淀。

## 影响与后续动作

- 初始化完成后，下一步工作必须从 **Phase 0 可行性评估** 开始，填完 `docs/eval/` 中的两份实测报告并以新 ADR 拍板平台与联动路线后，才进入 Phase 1 契约冻结与工程实现。
