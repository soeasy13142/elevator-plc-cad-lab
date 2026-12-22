# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格记录阶段里程碑与关键工程变更。

## [Unreleased]

### Planned
- Phase 3B：面向 `256³ mm` 桌面 FDM 的 `1:25` 开放式五层模块化手摇可动电梯打印件、公差校准片与 DFM 导出校验（`cad/print3d/`）。

---

## [1.2.0] - 2026-12-22

里程碑版本：完成 **Phase 0 平台选型 → Phase 1 PLC/CAD 双闭环 → Phase 2 L2 实时联合仿真与 Web HMI → Phase 3A SolidWorks Simulation 关键受力件 FEA 与优化闭环**，同步完成对外双语展示页、实机界面视觉素材整理与隐私路径脱敏。

### Added
- **仓库治理与共享契约（`specs/` `v1.0.0` → `v1.2.0`）**：
  - 完成仓库初始化（MIT 协议、`.gitignore`、`.gitattributes`、`.mcp.json.example`、`requirements.txt`、`.github/` Issue/PR 模板、多 Agent 治理规范 `AGENTS.md`/`CLAUDE.md`/`GIT.md`）。
  - 冻结机电与结构共享契约（`specs/dimensions.yaml`、`specs/io-map.md`、`specs/state-machine.md`、`specs/structural-and-print.yaml`），涵盖 1:1 井道尺寸、`DB100`（84 B）非优化映射、全集选+Tier 2 安全状态机及 GB 7588 `800 kg` 力学载荷规格。
- **Phase 0 平台实测评估与架构决策（`docs/eval/`、`docs/adr/`、`.agents/skills/`）**：
  - 完成三菱 GX Works2 vs 西门子 TIA Portal V21.1 双平台评估矩阵（`Eval-01`）与 SolidWorks 2026 装配/COM 联动实测（`Eval-02`，50 步 `EditRebuild3` 达 `12.94 FPS`）。
  - 落地 `ADR-0001 ~ ADR-0004`，锁定西门子 `S7-1500 (CPU 1511-1 PN) + SCL` 与 `SolidWorks 2026` 参数化 COM 装配/实时驱动/物理隔离 FEA 路线，并沉淀实测领域技能。
- **Phase 1 西门子 S7-1500 PLC 控制程序（`plc/`）**：
  - 在 TIA Portal V21.1 中实现五层全集选 + Tier 2 五项工业安全（防夹光幕、超载报警、消防迫降、急停/上下越程锁存+人工复位、检修低速点动）模块化 SCL 程序（`DB100`、`DB2`、`FB_CallQueue`、`FB_Dispatcher`、`FB_ElevatorFSM`、`FB_VirtualShaft`、`OB1`、`OB30`），原生编译 **`0 Error / 0 Warning`**，导出 8 份纯文本源码与 `683.6 KB` `.zap21` 归档。
  - 在 **`S7-PLCSIM Advanced V9.0`** 上通过 `TC-01 ~ TC-16` 全部 **16/16** 自动化在环验收，`DB100` 20 次读写均值 **`0.26 ms`**（`0/20` 丢包）。
- **Phase 1 SolidWorks 2026 1:1 机构装配体（`cad/`）**：
  - 通过 Python COM 参数化脚本构建 **13 零件 / 21 实例**顶层扁平装配体 `FiveFloorElevator.SLDASM`（含井道、T 型导轨、缓冲器、永磁曳引机与 4 槽轮、中空不锈钢轿厢、12 层对重、玻璃双开门、动态伸缩钢丝绳、COP/LOP/消防盒/检修盒、PLC 电控柜、门刀门锁及限速器安全钳）。
  - 实机通过 `1F/3F/5F` 世界坐标断言与 **全装配 `0` 干涉** 核验，50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）**，原生 `.glb` 导出 `1371.2 KB`（`103.2 ms`），生成 6 张多视角高清渲染图与 `9.0 s` 演示视频。
- **Phase 2 L2 实时联合仿真桥接与工业 Web HMI（`bridge/`、`sim/`、`tests/`）**：
  - 实现 `S7-PLCSIM Advanced (DB100, 25 Hz) ↔ SolidWorks 2026 COM (STA EditRebuild3)` 解耦桥接引擎、1:1 SCL 同构离线 `MockPLCBackend` 及零三方依赖 HTTP+SSE 工业 Web HMI 控制台。
  - 真机端到端验收 **`L2-01 ~ L2-06` 6/6 全量通过**（`47.04 s`），11 处实机世界包围盒最大误差仅 **`0.005 mm`**，含动态钢丝绳闭环 **`4.28 FPS`（`233.74 ms`）**，`PLC RTT 0.28 ms`，`0` 硬互锁违规、`0` COM 重试。
- **Phase 3A SolidWorks Simulation 关键受力件静力学 FEA 与优化闭环（`cad/fea/`）**：
  - 构建 3 个单实体核心受力件（`FEA_TractionBedframe`、`FEA_CarSling`、`FEA_SafetyGearBody`）与全自动 `cosworks` 求解/网格收敛/云图导出脚本，通过全部 **3 件 × 5 工况**实机验收（反力平衡误差 `<= 0.0102%`），产出 14 张应力/位移云图。
  - `FEA_TractionBedframe` 经纵横加筋箱梁优化后 `LC-1B` 应力由 `115.49 → 35.67 MPa`（`-69.1%`）、挠度由 `1.9273 → 0.1086 mm`（`-94.4%`）、`FOS` 由 `2.17 → 7.01`（收敛 `0.54%`）；`FEA_CarSling` 通过圣维南颈部消除边界奇异将收敛偏差由 `19.35%` 降至 `1.62%`/`3.80%`（`FOS 7.25–7.35`）；`FEA_SafetyGearBody` 抗 `2.5g` 夹轨冲击 `152.61 MPa` / `FOS 4.07`（收敛 `2.21%`）。
  - 离线 `pytest` 回归套件覆盖 `DB100`、`TC-01 ~ TC-16`、Web API/看门狗及 Phase 3 力学/打印契约，合计 **`23/23 PASSED`**。
- **对外展示与 PLC 深度文档整理（`docs/assets/`、`README.md`、`README.en.md`、`plc/README.md`）**：
  - 补齐首屏演示 GIF、Web HMI 高清界面图、TIA Portal V21.1 编译/DB100 偏移/CPU 1511-1 PN 硬件组态三连实拍、S7-PLCSIM Advanced V9.0 `TC-01 ~ TC-16` 16/16 实机验收同框图、SolidWorks 2026 装配界面与 Web HMI × SolidWorks 同屏 L2 联动实拍，重构中英双语简历级 README（含 1,410 行 SCL 扫描架构图、11 态状态机与 7 级安全仲裁图、完整 `DB100` 84 B 偏移表与 `TC-01~16` 验收矩阵）。

### Changed
- 清除全部 12 处追踪文件中的本机绝对用户路径硬编码（脚本改为相对路径/环境变量回退，文档改为通用占位符），并修正子文档过时描述。
