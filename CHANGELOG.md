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
- 向下兼容更新 `specs/dimensions.yaml` 至 `v1.0.1`（零破坏性变更，追加可选动态钢丝绳驱动键），并沉淀 `AddToDB`、`FeatureCut4` 中面切除、视口显示模式与 Motion 页签隔离等 4 条 SolidWorks 2026 COM 实战避坑准则至 `.agents/skills/solidworks-elevator-com`。
- 完成 Phase 1 SolidWorks CAD 主线（`cad/`）：以 100% Python COM 参数化脚本构建 1:1 五层电梯 **13 零件 / 21 实例**顶层扁平装配体 `FiveFloorElevator.SLDASM`（含 T 型导轨、底坑双弹簧缓冲器、散热筋工业蓝永磁主机、4 槽曳引/导向轮、中空不锈钢轿厢与 U 型导靴、12 层铸铁对重、分体半透明蓝玻璃双开门、`1F–5F` 门楣立体数字牌、4 股动态伸缩钢丝绳及机房过绳孔），实机通过 `1F/3F/5F` 世界坐标断言与 **全装配 `0` 干涉** 核验，50 步含动态钢丝绳 `EditRebuild3` 实测均值 **`246.85 ms`（`4.05 FPS`）** 强通过 `ADR-0003` 门控，原生 `.glb` 导出 `766.7 KB`（`92.7 ms`），生成 4 张多角度高清图与 `9.0 s` H.264 演示视频并通过 `cmotionsw.dll` Motion 算例核验。
- 完成 `v1.1.0` **PLC × SolidWorks 全量机电功能对照审计与双端同步补齐**：
  - 升级 `specs/` 契约至 `v1.1.0`（零破坏性利用 `DB100` `12.6`/`12.7`/`13.0` 对齐空闲位新增 `InspectionUp`/`InspectionDown`/`FaultReset`，总长维持 `84 B`；新增 Tier 2 五项安全优先级仲裁与 `TC-11 ~ TC-16`；冻结人机交互面板/传感器/电控柜/门刀门锁/限速器安全钳包络）；
  - 在 TIA Portal V21.1 中补齐 S7-1500 **Tier 2 五项工业安全逻辑**（门防夹光幕重开与保持、超载保持与 `AlarmBuzzer`、消防迫降安全换向直驶 1F 开门待命、急停及 `UpperLimit`/`LowerLimit` 越程锁存 `FAULT_ESTOP (99)` + 人工 `FaultReset`、检修模式 `INSPECTION (90)` 屏蔽自动集选与互斥低速点动），原生编译 **`0 Error / 0 Warning`**，导出最新源码与 `683.6 KB` `.zap21` 归档，并在 **`S7-PLCSIM Advanced V9.0`** 上通过 **`TC-01 ~ TC-16` 全部 16/16 实机验收**（`DB100` 20 次读写均值 `0.26 ms`、`0/20` 丢包）；
  - 在 SolidWorks 2026 1:1 装配体中以**零新增活动配合**方式全量补建 5 层厅外呼梯盒 LOP（`1F单上/2–4F双键/5F单下`）、无遮挡轿内操纵箱 COP（显屏/超载灯/蜂鸣格栅/1F–5F/开关门/红蘑菇急停）、1F 带玻璃罩红色消防迫降盒、轿顶检修操作盒、底坑急停开关、5 层平层隔磁板与轿顶 U 型光电感应器、上/下越程极限开关与轿厢撞弓、机房西门子 S7-1500 风格 PLC 电控柜、轿门门刀与 5 层厅门机械门锁双滚轮（`6 mm` 零干涉间隙）、机房限速器+底坑张紧轮+双股限速器绳+轿底双侧安全钳；实机复验 `1F/3F/5F` 全 **0 干涉**、50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）**、原生 `.glb` `1371.2 KB`（`103.2 ms`），更新 6 张多角度高清图与 `9.0 s` 演示视频（同时优化构建脚本支持低内存逐件插入与 `--assemble-only`）。
