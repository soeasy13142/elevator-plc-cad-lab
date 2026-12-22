# 运行环境与外部 MCP 工具链边界

本仓库为**纯项目仓库**，不包含任何外部 MCP Server 的源码、虚拟环境或二进制发行包。本文件说明运行与复现本项目所需的本机桌面环境、MCP 接入方式以及外部参考工程边界。

## 1. 桌面软件前置条件（Windows x64）

本项目涉及工业级桌面软件的本地 COM / Openness / 仿真交互，运行环境要求：

- **操作系统**：Windows 10 / 11 x64，桌面保持解锁且前台无阻塞性模态弹窗；同一时间仅操作一个工业桌面 IDE 实例。
- **CAD 侧（已锁定，详见 `ADR-0003`、`ADR-0004`）**：`SOLIDWORKS 2026 SP05.4`（显式使用中文国标模板 `gb_part.prtdot` / `gb_assembly.asmdot`，包含装配体、SolidWorks Motion 运动算例与 SolidWorks Simulation 静力学 FEA 模块）。
- **PLC 侧（已锁定西门子主线，详见 `ADR-0002`）**：
  - **主平台（西门子）**：`TIA Portal V21.1` + `TIA Openness PublicAPI V21/V21.1`，目标 CPU 锁定 `S7-1500` `CPU 1511-1 PN V2.5`；在线仿真验收与 L2 联动采用 **`S7-PLCSIM Advanced V9.0`**（`PLCSIM Virtual Eth. Adapter`，默认 IP `192.168.0.1`，实测 `DB100` 往返读写均值 `0.26–0.28 ms`；亦兼容 `S7-PLCSIM V21` + `NetToPLCsim`）。
  - **历史对比平台（三菱，仅作只读参考）**：`GX Works2` + `GX Simulator2`（Phase 0 评估后未作为主平台，不修改既有参考仓库）。
- **Python 虚拟环境与依赖（推荐 CPython 3.11 / 3.12 x64）**：
  - 建议使用 `uv` 基于 **Python 3.11**（与 `solidworks` MCP 运行时保持一致，避免 Python 3.15 等前沿版本缺少 `pywin32` / `python-snap7` 预编译 wheel）创建本地 `.venv`（已被 `.gitignore` 忽略）：
    ```powershell
    uv venv --python 3.11 .venv
    uv pip install --python .venv\Scripts\python.exe -r requirements.txt
    ```
  - 依赖涵盖契约解析（`pyyaml`）、SolidWorks COM 驱动（`pywin32`）、L2 西门子运行态通信（`asyncua`、`python-snap7`）与自动化测试（`pytest`）。
- **仓库外本地工程目录约定**：
  - TIA Portal 本地解压工程包含海量编译缓存，严禁建在 Git 仓库内；统一存放于仓库外工作目录（如 `<WORKSPACE_DIR>\elevator-tia-workspace\`），仅将导出的纯文本 `.scl` / `.db` 源码（`plc/src/`）与精简压缩归档 `.zap21`（`plc/archive/`）提交入库。

## 2. 外部 MCP Server 接入

参考根目录 [`.mcp.json.example`](../.mcp.json.example)，将占位符替换为本机绝对路径后，在对应 Agent 客户端中注册为 `stdio` Server：

| MCP 名称 | 职责范围 | 已知注意事项（来自前期预研） |
| --- | --- | --- |
| `solidworks` | SolidWorks 零件/装配体、草图、特征、COM Python 执行与 Simulation 接口 | 上游依赖安装需锁定 `"mcp<2"` 并避免直接安装不存在的 `asyncio-compat`；复杂轮廓优先采用参数化脚本 + `execute_python` 批量建图，且注意模态弹窗阻塞 COM。 |
| `gxworks-agent` | GX Works2 离线 `.gxw`/CSV 读写、指令 RAG、ST/LD/FBD/SFC 生成与 Simulator2 只读观察 | 前期实测表明部分原生后台编译/激活链路在共存环境下存在局限，且 Simulator2 仅提供只读观察，L2 实时双向交互需在 Phase 0 专项评估。 |
| `tia-portal` | TIA Portal 工程读写、PLC/HMI/网络/库管理与编译检查 | 需在 Phase 0 实测本机 TIA Openness 权限、块生成完整度、编译速度以及与 PLCSIM 运行态通信的衔接方式。 |

各 AI 客户端常见配置位置：

- **Antigravity**：全局 `~/.gemini/config/mcp_config.json`（原生读取根目录 `AGENTS.md`）。
- **Claude Code**：全局 `~/.claude.json`，或将 `.mcp.json.example` 复制为仓库根目录 `.mcp.json`（已被 `.gitignore` 忽略；通过 `CLAUDE.md` 自动加载 `@AGENTS.md`）。
- **Codex / Cursor / 其他 MCP 客户端**：按 `.mcp.json.example` 注册对应 `stdio` 服务并加载 `AGENTS.md`。

## 3. 外部参考基线与只读边界

本项目继承自前期两个独立预研仓库的工程经验，但与之保持**严格仓库隔离**：

- **PLC 行为参考基线（只读）**：前期三菱预研仓库中的 Q06UDEH 五层全集选电梯工程（`FiveFloorElevator_Q06UDEH.gxw` 及其 GX Simulator2 调试报告、Runbook）。本仓库仅将其控制逻辑、用例设计与排错经验作为参考，**绝不反向修改原参考仓库中的任何文件**；如需复用或移植，均在本仓库内独立新建或按契约重制。
- **SolidWorks 建模经验参考（只读）**：前期 SolidWorks 预研仓库沉淀的 COM 避坑与参数化建模实践。本仓库面向 1:1 机构装配体与运动仿真，待 Phase 0 验证后在本仓库按需沉淀专属技能，不直接耦合旧的 3D 打印规则。
