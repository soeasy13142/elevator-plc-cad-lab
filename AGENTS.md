# AGENTS.md — elevator-plc-cad-lab 多 Agent 总控宪章

本文件是 `elevator-plc-cad-lab` 面向所有 AI 编码代理（Antigravity、Claude Code、Codex、Cursor 等）的**唯一通用规范真源**。

## 核心工作原则

1. **不确定先问，事实自己查**：遇到需求模糊、工程取舍（尺寸、平台选型、联动架构降级）、覆盖已有工程文件或跨阶段切换时，优先使用交互式选项工具（`ask_question` / `AskUserQuestion`，无则用带推荐项的编号列表）让用户拍板。纯事实查证（读文件、只读命令、只读 MCP 查询）直接执行。
2. **契约优先（Contract-First）**：`specs/` 是机械尺寸、楼层标高、I/O 点表与电梯状态机的唯一真源。PLC 程序、SolidWorks 装配体与联调桥接层均从 `specs/` 派生；改动跨领域参数时先更新 `specs/`，再同步下游实现。
3. **阶段门控（Phase Gate）**：严格按阶段推进，未通过当前阶段门控并由用户确认前，不跳入下一阶段实现：
   - **Phase 0（可行性评估）**：实测对比 GX Works2 与西门子博途（TIA Portal）MCP/仿真能力，并验证 SolidWorks 装配体与 COM 实时驱动边界；产出评估结论并写入 ADR 拍板。
   - **Phase 1（L1 闭环）**：冻结 `specs/` 机电契约；实现核心全集选 PLC 控制（编译 0 Error + 仿真通过）与 1:1 比例 SolidWorks 机构装配体及 Motion 演示。
   - **Phase 2（L2 联动与安全补齐）**：打通 PLC 仿真 ↔ 3D 模型联动（SolidWorks COM 实时/步进优先；不达门控则启用“SW 导出模型 + 轻量 3D 视图”路线，SolidWorks 保持 CAD 真源），并对齐补齐防夹、超载、消防迫降、急停/检修逻辑。
   - **Phase 3（L3 未来扩展）**：SolidWorks Simulation 受力分析与缩比 3D 打印（当前仅保留路线图，不提前实施）。
4. **实测取证**：声称编译通过、模型成型、配合无干涉或仿真跑通前，必须以对应工具的实时输出（编译器诊断、几何/实体检查、仿真观测日志）作为依据。

## MCP 工具链路由与工业软件安全

本仓库为**纯项目仓库**，不内置（vendoring）外部 MCP Server 源码或二进制。按任务领域严格隔离工具链：

| 领域 | 对应 MCP Server | 工程边界与安全规则 |
| --- | --- | --- |
| 三菱 PLC | `gxworks-agent` | 仅处理 `.gxw` / GX Works2 工程；执行写入现有工程、导入或原生保存前必须经用户确认。外部历史参考仓库（如 `gxworks-by-claude`）保持**只读参考**。 |
| 西门子 PLC | `tia-portal` | 仅处理 TIA Portal 工程；修改块代码、编译或保存前确认目标工程与备份状态；大型解压工程目录避免直接全量入库。 |
| SolidWorks CAD | `solidworks` | 仅处理 `.SLDPRT` / `.SLDASM` 建模与仿真；覆盖已有模型前先确认；复杂草图采用参数化脚本 + COM 构建并在成型后校验实体数、包围盒与配合状态。 |

- **同一时间仅由一个 Agent 客户端操作同一个工业桌面 IDE 实例**，操作前确认无未关闭的模态弹窗。
- **技能渐进沉淀**：待 Phase 0 拍板最终 PLC 平台与联动路线后，再在 `.agents/skills/` 沉淀经实测验证的领域技能（如装配体 COM 避坑、选定 PLC 平台工作流），不预先编写猜想式空壳技能。

## 按需查阅指针

遇到以下场景时，先读取对应文档再行动：

- **提交代码、拆分改动或处理二进制 CAD/PLC 文件**：读 [`GIT.md`](./GIT.md)
- **定义或修改尺寸、楼层标高、I/O 点表与控制状态机**：读 [`specs/README.md`](./specs/README.md)
- **配置本机 MCP、核查软件前置版本或参考外部旧工程边界**：读 [`docs/environment.md`](./docs/environment.md)
- **执行 Phase 0 平台选型或 SolidWorks 仿真可行性评估**：读 [`docs/eval/README.md`](./docs/eval/README.md)
- **记录或查阅架构决策（选型、降级路线、契约变更依据）**：读 [`docs/adr/README.md`](./docs/adr/README.md)
