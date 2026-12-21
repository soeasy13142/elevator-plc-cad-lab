# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格记录阶段里程碑与关键工程变更。

## [Unreleased]

### Added
- 完成 `elevator-plc-cad-lab` 仓库初始化（MIT 协议、`.gitignore`、`.gitattributes`、`.mcp.json.example`）。
- 建立面向 PLC × SolidWorks 跨界项目的定制多 Agent 治理体系（`AGENTS.md`、`CLAUDE.md`、`GIT.md`）。
- 定义契约驱动目录（`specs/README.md`）与运行环境边界文档（`docs/environment.md`）。
- 建立架构决策记录机制（`docs/adr/`）并落地 `ADR-0001`（项目定位、L1/L2/L3 目标层级与架构边界）。
- 创建 Phase 0 可行性评估与退出门控框架（`docs/eval/`：GX Works2 vs TIA Portal 评估矩阵与 SolidWorks 装配/COM 联动评估模板）。
- 补齐 GitHub 社区规范与模板（`CONTRIBUTING.md`、`.github/` Issue 与 PR 模板）。
- 制定并完成 Phase 0 实机评估（`Eval-01`、`Eval-02` 及 SolidWorks 1:1 探针/50 步 COM 压测脚本，实测 `EditRebuild3` 达 `12.94 FPS`、TIA Portal V21.1 SCL 编译 `0 Error / 0 Warning` 闭环）。
- 落地 [`ADR-0002`](./docs/adr/0002-plc-platform-selection.md)（主选西门子 TIA Portal V21.1 `S7-1500` + `SCL` 与 L1/L2 仿真补装衔接策略）与 [`ADR-0003`](./docs/adr/0003-solidworks-assembly-and-l2-drive.md)（SolidWorks 1:1 基准面参数化 COM 装配与 L2 纯 COM 实时驱动路线），有条件退出 Phase 0。
- 冻结 Phase 1 五层电梯机电共享契约 `v1.0.0`（`specs/dimensions.yaml`、`specs/io-map.md`、`specs/state-machine.md`）。
- 沉淀经 Phase 0 实测验证的领域技能（`.agents/skills/solidworks-elevator-com` 与 `.agents/skills/tia-portal-s7-1500-scl`）。
- 补齐 Phase 1/2 工程前置准备：`requirements.txt`（锁定 Python 3.11/3.12 工具链依赖）、`.gitattributes` 增加 `*.zap21` / `*.glb` 二进制保护、`.gitignore` 排除可重建 `.glb`/`.step` 导出产物，并明确仓库外 TIA Portal 工作目录约定。
- 完成 Phase 1 PLC 主线（`plc/`）：在 TIA Portal V21.1 中实现 S7-1500 `CPU 1511-1 PN` 五层全集选电梯控制程序（`ElevatorIO_DB DB100` 非优化共享区 + `FB_CallQueue` / `FB_Dispatcher` / `FB_ElevatorFSM` / `FB_VirtualShaft` + `OB1` / `OB30`），原生编译 `0 Error / 0 Warning`，导出 8 份纯文本源码与 `624.7 KB` `.zap21` 精简归档；在 `S7-PLCSIM Advanced V9.0` 上通过 `TC-01 ~ TC-10` 全部 10 项实机验收并回填 `Eval-01` 20 次 `DB100` 往返读写基准（均值 `0.18 ms`、`0/20` 丢包）。
