<div align="center">

# elevator-plc-cad-lab

**五层全集选电梯 · 西门子 S7-1500 PLC × SOLIDWORKS 2026 1:1 装配 / FEA × 实时联合仿真全链路工程项目**

**简体中文** | [English](./README.en.md)

[![Release: v1.2.0](https://img.shields.io/badge/Release-v1.2.0-2ea44f.svg)](./CHANGELOG.md)
[![PLC: Siemens S7-1500 SCL](https://img.shields.io/badge/PLC-Siemens%20TIA%20V21.1%20%7C%20S7--1500%20SCL-009999.svg)](./plc/README.md)
[![CAD & FEA: SOLIDWORKS 2026](https://img.shields.io/badge/CAD%20%26%20FEA-SOLIDWORKS%202026%20%7C%20Simulation-E31837.svg)](./cad/README.md)
[![Co-Sim: PLCSIM Adv ↔ SW COM](https://img.shields.io/badge/Co--Sim-PLCSIM%20Adv%20V9%20%E2%86%94%20SW%20COM-0A66C2.svg)](./docs/eval/phase2-l2-cosim-report.md)
[![Tests: 23/23 pytest](https://img.shields.io/badge/Offline%20Tests-23%2F23%20Passed-brightgreen.svg)](./tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

<br />

<img src="./docs/assets/elevator_demo.gif" alt="SolidWorks 2026 1:1 五层电梯运动演示" width="88%" />

<sub>SOLIDWORKS 2026 1:1 参数化五层电梯装配体（13 零件 / 21 实例 / 全装配 0 干涉）动态升降、中分双开门与伸缩钢丝绳实机演示</sub>

</div>

---

## 项目简介

`elevator-plc-cad-lab` 是一个围绕**五层侧置对重客梯（800 kg / 1:1 真实工程比例 / 层高 3000 mm）**打造的端到端机电一体化工程仓库，完整覆盖工业项目从**需求契约冻结 → PLC 控制编程与在环验收 → 三维参数化装配建模 → PLC × CAD 实时联合仿真与 Web HMI → 关键受力件有限元分析（FEA）与结构加筋优化**的闭环落地。

本项目采用 **契约驱动（Contract-First）+ 架构决策留痕（ADR）+ AI Agent / MCP 自动化工程工作流**：所有机械尺寸、标高、I/O 字节偏移与力学载荷统一收敛至 [`specs/`](./specs/README.md) 唯一真源，每一项技术选型与性能结论均附带可复现脚本、源码与实机验收报告。

### 核心实测指标速览（Engineering KPIs）

| 工程维度 | 实机验收指标 | 交付与证据 |
| --- | --- | --- |
| **PLC 控制与安全逻辑** | TIA Portal V21.1 原生编译 **`0 Error / 0 Warning`**；`S7-PLCSIM Advanced V9.0` 通过 **`TC-01 ~ TC-16` 16/16** 全集选+五项工业安全验收，`DB100`（84 B）读写 RTT **`0.26 ms`**（`0/20` 丢包） | [`plc/src/`](./plc/src/) · [`FiveFloorElevator_S7_1500.zap21`](./plc/archive/FiveFloorElevator_S7_1500.zap21) |
| **1:1 参数化三维装配** | SOLIDWORKS 2026 **13 零件 / 21 实例**顶层扁平装配体，1F/3F/5F 世界坐标 100% 对齐、**全装配 `0` 干涉**；50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）** | [`cad/assemblies/`](./cad/assemblies/) · [`cad/scripts/`](./cad/scripts/) |
| **L2 实时联合仿真与 HMI** | `S7-PLCSIM Advanced ↔ SOLIDWORKS 2026 COM` 真机闭环 **`L2-01 ~ L2-06` 6/6 通过**；11 处 3D 世界坐标最大误差 **`0.005 mm`**，含绳闭环 **`4.28 FPS`**，硬安全互锁 **`0` 违规** | [`bridge/`](./bridge/README.md) · [`Phase 2 验收报告`](./docs/eval/phase2-l2-cosim-report.md) |
| **结构静力学 FEA 与优化** | SOLIDWORKS Simulation **3 件 × 5 工况全通过**（反力平衡误差 `<= 0.0102%`，粗/细网格收敛 `0.54%–3.80%`）；曳引底座加筋优化后应力 **`-69.1%`**、挠度 **`-94.4%`**、`FOS` **`2.17 → 7.01`** | [`cad/fea/`](./cad/fea/README.md) · [`Phase 3A FEA 报告`](./docs/eval/phase3a-fea-report.md) |
| **自动化离线回归** | 零工业软件依赖离线 `pytest` 套件（`DB100` 字节编解码 + 同构 S7-1500 状态机 `TC-01~16` + Web API/看门狗 + 力学契约）**`23 / 23 PASSED`** | [`tests/`](./tests/) |

---

## 核心软件与工程能力矩阵（Software & Engineering Stack）

| 领域 | 使用软件 / 工具链 | 本项目实操深度与工程产出 | 验证入口 |
| --- | --- | --- | --- |
| **工业 PLC 编程** | **Siemens TIA Portal V21.1**<br>(`S7-1500` `CPU 1511-1 PN`, `SCL`, Openness) | 独立完成模块化 `SCL` 架构（`OB1`/`OB30` + 4 个核心 `FB` + 非优化共享 `DB100` 84 B）；实现全集选调度、5 条无条件硬互锁及光幕防夹/超载/消防迫降/急停越程/轿顶检修五大工业安全模式；原生编译 `0 Error / 0 Warning` 并导出纯文本源码与 `.zap21` 归档 | [`plc/`](./plc/README.md)<br>[`FB_ElevatorFSM.scl`](./plc/src/FB_ElevatorFSM.scl) |
| **PLC 在环仿真** | **S7-PLCSIM Advanced V9.0**<br>(Virtual Ethernet · S7 PUT/GET) | 配置虚拟以太网实例（`192.168.0.1`）与仿真编译保护，编写 `python-snap7` 自动化验收脚本完成 `TC-01 ~ TC-16` 16 项黑盒测试与实时延迟基准压测（`0.26–0.28 ms`） | [`verify_plcsim_tc.py`](./plc/scripts/verify_plcsim_tc.py) |
| **三维 CAD 与运动仿真** | **SOLIDWORKS 2026 SP5.4**<br>(参数化装配 / Motion / Python COM) | 以 100% Python COM 脚本实现 1:1 五层客梯 13 零件/21 实例扁平装配体（基准面配合防拓扑漂移、动态伸缩钢丝绳、COP/LOP/门刀门锁/限速器安全钳全量齐套）、自动零干涉检查、Motion 算例验证与 `.glb` 轻量化导出 | [`cad/`](./cad/README.md)<br>[`build_elevator_assembly.py`](./cad/scripts/build_elevator_assembly.py) |
| **有限元分析（FEA）** | **SOLIDWORKS Simulation 2026**<br>(静力学 / 网格收敛 / 优化闭环) | 对标 GB 7588 / EN 81-20 构建 800 kg 客梯载荷模型与悬臂梁解析标定（`0.008%` 误差）；经 `cosworks` COM 自动化完成 3 大受力件 × 5 工况粗/细网格收敛分析、圣维南原理消奇异及曳引底座箱梁加筋优化闭环 | [`cad/fea/`](./cad/fea/README.md)<br>[`run_fea_studies.py`](./cad/fea/scripts/run_fea_studies.py) |
| **上位机联调与 Web HMI** | **Python 3.11** (`python-snap7`, `pywin32`, `pytest`) + **Web HMI** (`HTML/CSS/JS`, `SSE`) | 设计 `25 Hz` S7 轮询与独占 COM STA 线程解耦的实时联调桥接引擎、1:1 SCL 同构离线 `MockPLC` 镜像、零三方依赖 HTTP+SSE 三栏工业控制台及端到端世界坐标校验脚本 | [`bridge/`](./bridge/README.md)<br>[`sim/verify_l2_cosim.py`](./sim/verify_l2_cosim.py) |
| **平台选型对比（次级）** | **Mitsubishi GX Works2 / GX Simulator2** (`Q06UDEH`, `ST`) | Phase 0 阶段基于同构电梯探针完成 GX Works2 vs TIA Portal 双平台实测对比（编译闭环、L2 通信接口、文本化归档），依据实测门控在 `ADR-0002` 中锁定西门子主线 | [`Eval-01 实测矩阵`](./docs/eval/phase0-plc-platform-matrix.md)<br>[`ADR-0002`](./docs/adr/0002-plc-platform-selection.md) |

---

## 工程成果与实机截图展示

### 1. 西门子 S7-1500 PLC 控制系统（TIA Portal V21.1 + S7-PLCSIM Advanced V9.0）

- **模块化 SCL 架构**：`Main (OB1)` 按 `FB_VirtualShaft → FB_CallQueue → FB_Dispatcher → FB_ElevatorFSM` 顺序调度，由 `Cyclic_100ms (OB30)` 提供确定性 `100 ms` 仿真节拍；所有内外交互汇聚于非优化标准布局数据块 **`ElevatorIO_DB (DB100, 84 B)`**，单次 S7 读包即可获取全量遥测与执行器状态。
- **全集选 + 五项工业安全**：覆盖顺向截梯、顶底换向、动态可停插梯、光幕门防夹重开（`TC-11`）、超载报警保持（`TC-12`）、行驶中消防迫降直驶 1F（`TC-13`）、急停/上下越程锁存 `FAULT_ESTOP (99)` + 人工复位（`TC-14/15`）及轿顶检修低速点动（`TC-16`），5 条硬安全互锁全程 `0` 违规。

<p align="center">
  <img src="./docs/assets/tia_portal_s7_1500.png" alt="TIA Portal V21.1 S7-1500 项目树、FB_ElevatorFSM SCL 源码与 0 Error 编译通过实拍" width="96%" />
  <br />
  <sub><b>TIA Portal V21.1 实机界面</b>：左侧 <code>PLC_1 [CPU 1511-1 PN]</code> 12 个程序/数据块结构清晰，中部展示 <code>FB_ElevatorFSM [FB3]</code> SCL 状态机代码，底部编译栏实测 <code>编译完成 (错误: 0; 警告: 0)</code></sub>
</p>

---

### 2. SOLIDWORKS 2026 1:1 参数化五层电梯机构装配体

- **顶层扁平参数化装配**：由 [`build_elevator_assembly.py`](./cad/scripts/build_elevator_assembly.py) 直接读取 `specs/dimensions.yaml` 构建 **13 零件 / 21 实例**（`FiveFloorElevator.SLDASM`），全部 15 处驱动自由度采用**基准面-基准面配合（Plane-to-Plane Mates）**规避拓扑面漂移，并配齐 4 股动态伸缩钢丝绳、5 层厅外呼梯盒 LOP、无遮挡轿内操纵箱 COP、1F 消防迫降盒、轿顶检修盒、机房西门子风格 PLC 电控柜、门刀/门锁机械联锁（`6 mm` 间隙）及限速器-张紧轮-安全钳完整机械链路。
- **实机零干涉与帧率验真**：`1F/3F/5F` 全装配 `InterferenceDetectionManager` **`0` 干涉**；50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）**，原生 `.glb` 导出 `1371.2 KB`（`103.2 ms`）。

<p align="center">
  <img src="./docs/assets/solidworks_assembly_ui.png" alt="SOLIDWORKS 2026 装配体界面与 21 实例 FeatureManager 特征树" width="96%" />
  <br />
  <sub><b>SOLIDWORKS 2026 SP5.4 实机界面</b>：完整呈现 21 实例扁平装配特征树、<code>Fully Defined</code> 完全定义状态与 18.25 m 全高 1:1 电梯（3F 开门位姿）</sub>
</p>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/renders/03_machine_room_closeup.png" alt="机房永磁曳引机、西门子风格 PLC 电控柜与限速器特写" width="100%" /><br />
      <sub><b>机房总成</b>：工业蓝永磁无齿轮曳引机、4 槽曳引/导向轮、限速器与西门子风格 PLC 电控柜</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/02_landing_3F_closeup.png" alt="3F 厅门开启、轿厢对重与楼层指示特写" width="100%" /><br />
      <sub><b>3F 站位开门</b>：中分双开玻璃厅/轿门、门楣立体 <code>3F</code> 标识、轿顶检修盒与 12 层对重</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/renders/05_cop_lop_interlock_closeup.png" alt="轿内操纵箱 COP、3F 厅外呼梯盒 LOP 与门刀特写" width="100%" /><br />
      <sub><b>人机交互与门联锁</b>：轿内 COP（楼层/开关门/超载/红蘑菇急停）与 3F 厅外双键 LOP</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/04_pit_and_1F_closeup.png" alt="1F 消防迫降盒、底坑双弹簧缓冲器与限速器张紧轮特写" width="100%" /><br />
      <sub><b>1F 与底坑安全</b>：1F 红色消防迫降盒、底坑急停、轿厢/对重双弹簧缓冲器与限速器张紧轮</sub>
    </td>
  </tr>
</table>

<details>
<summary>展开查看更多 1:1 装配体渲染图（整梯等轴测全景 &amp; 左侧安全钳/限位开关特写）</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/renders/01_full_isometric_3F_open.png" alt="五层电梯整梯 1:1 等轴测全景" width="100%" /><br />
      <sub>全高 18.25 m 等轴测全景（3F 停靠开门）</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/06_safety_governor_sensors_closeup.png" alt="限速器钢丝绳、安全钳提拉臂与平层/越程传感器特写" width="100%" /><br />
      <sub>左侧安全链路：双股限速器绳、安全钳楔块、平层光电隔磁板与越程极限开关</sub>
    </td>
  </tr>
</table>
</details>

---

### 3. L2 实时联合仿真与工业 Web HMI（PLC ↔ SOLIDWORKS 2026 COM）

- **解耦实时联调架构**：`bridge/engine.py` 以 **`25 Hz`** 独立线程轮询/写入 PLC `DB100`（实测 `S7-PLCSIM Advanced` RTT 均值 **`0.28 ms`**），并将最新位姿投递至独占 COM STA 线程的 `SolidWorksDriver`（内置自动退出 Motion 页签锁定、`0.25 mm` 静止死区抑制、`[0, 12000] mm` 越程防配合翻转限幅与动态钢丝绳热切换）。
- **毫米级同步实测**：端到端脚本 [`sim/verify_l2_cosim.py`](./sim/verify_l2_cosim.py) 在真机 `S7-PLCSIM Advanced V9.0 ↔ SOLIDWORKS 2026` 闭环下通过 **`L2-01 ~ L2-06` 全部 6 项场景（`47.04 s`）**，11 处世界包围盒抽检最大误差仅 **`0.005 mm`**（远优于 `1.0 mm` 门控），含 4 股动态钢丝绳全程稳定 **`4.28–4.58 FPS`**、`0` COM 重试、`0` 互锁违规。

<p align="center">
  <img src="./docs/assets/l2_cosim_split_screen.png" alt="工业 Web HMI 与 SOLIDWORKS 2026 同屏 L2 实时联动实拍" width="96%" />
  <br />
  <sub><b>Web HMI × SOLIDWORKS 2026 同屏 L2 实时联动实拍</b>：左侧控制台显示 <code>SolidWorks 34.5.4</code> 实时重建（<code>8.7 FPS / 84 ms</code>）、轿厢平层 <code>3F (6000.0 mm)</code> 开门 <code>450.0 mm</code>、待响应 <code>4F/5F</code> 呼梯与 <code>硬互锁: 0 违规</code>；右侧 SOLIDWORKS 2026 三维模型同步驱动至 3F 双开门位姿</sub>
</p>

<details>
<summary>展开查看工业 Web HMI 独立高清大图（1440×900 完整三栏控制台）</summary>
<br />
<p align="center">
  <img src="./docs/assets/web_hmi_dashboard.png" alt="零三方依赖 HTTP+SSE 三栏工业 Web HMI 控制台" width="96%" />
  <br />
  <sub><b>三栏工业 Web HMI</b>：1:1 实时 2D 井道剖面 | 不锈钢 COP + 5 层 LOP | 轿顶检修盒 + 1F 消防盒 + 防夹/超载/急停复位/越程故障注入 + 执行器 LED 矩阵与实时事件流</sub>
</p>
</details>

---

### 4. SOLIDWORKS Simulation 关键受力件静力学 FEA 与优化闭环

严格依据 `specs/dimensions.yaml` 轿厢净面积 `1.6764 m²` 对标 **GB 7588 / EN 81-20** 冻结 `800 kg` 额定载重载荷模型（先用 `ASTM A36` 悬臂梁标定 COM 求解链路，挠度与 Timoshenko 解析解误差仅 **`0.008%`**，反力误差 `0.00 N`），通过 [`cad/fea/scripts/run_fea_studies.py`](./cad/fea/scripts/run_fea_studies.py) 完成 **3 件核心受力结构 × 5 大工况** 的粗/细网格收敛（`h → h/2`）与自动结构优化闭环：

| 受力结构件与构型 | 考核工况 | 细网格单元数 | 细网格 Von Mises 应力 | 最大位移 / 限值 | 最小 FOS / 门控 | 粗/细网格收敛偏差 | 反力平衡误差 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **曳引底座** (`baseline` `20 mm` 平板) | `LC-1B` 125% 超载 | `128,108` | `115.49 MPa` | `1.9273 / 1.10 mm` ❌ | `2.17 / >=3.0` ❌ | `4.53%` | `0.0034%` | ❌ **触发优化** |
| **曳引底座** (`reinforced` 加筋箱梁) | **`LC-1B` 125% 超载** | `271,321` | **`35.67 MPa` (`-69.1%`)** | **`0.1086 / 1.10 mm` (`-94.4%`)** | **`7.01 / >=3.0`** | **`0.54%`** | **`0.0015%`** | **✅ PASS** |
| **轿厢龙门架** (`圣维南 75mm R30 颈部`) | **`LC-2A` 125% 悬吊** | `263,555` | **`34.03 MPa`** | **`0.8985 / 1.35 mm`** | **`7.35 / >=3.0`** | **`1.62%`** | **`0.0005%`** | **✅ PASS** |
| **轿厢龙门架** (`圣维南 75mm R30 颈部`) | **`LC-2B` 2.5g 冲击** | `263,555` | **`34.49 MPa`** | `0.2277 mm` | **`7.25 / >=1.5`** | **`3.80%`** | **`0.0017%`** | **✅ PASS** |
| **安全钳钳体** (`Alloy Steel`, `R15` 钳口) | **`LC-3A` 2.5g 夹轨** | `134,215` | **`152.61 MPa`** | `0.1112 mm` | **`4.07 / >=1.5`** | **`2.21%`** | **`0.0102%`** | **✅ PASS** |

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_baseline_stress.png" alt="曳引底座优化前 LC-1B 125% 超载应力云图" width="100%" /><br />
      <sub><b>优化前 · 曳引底座 (`baseline`, 20 mm 平板)</b><br /><code>LC-1B</code>：<code>115.49 MPa</code> · 挠度 <code>1.927 mm</code>（超限）· <code>FOS = 2.17</code> ❌</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_reinforced_stress.png" alt="曳引底座加筋箱梁优化后 LC-1B 125% 超载应力云图" width="100%" /><br />
      <sub><b>优化后 · 曳引底座 (`reinforced`, 纵横加筋箱梁)</b><br /><code>LC-1B</code>：<code>35.67 MPa (-69.1%)</code> · 挠度 <code>0.109 mm (-94.4%)</code> · <code>FOS = 7.01</code> ✅</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/car_sling_lc2a_baseline_stress.png" alt="轿厢龙门架 LC-2A 125% 超载悬吊应力云图" width="100%" /><br />
      <sub><b>轿厢龙门架 (`FEA_CarSling` · `LC-2A`)</b><br />引入圣维南 <code>75 mm R30</code> 颈部消除边界奇异：收敛 <code>19.35% → 1.62%</code>，<code>FOS = 7.35</code> ✅</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/safety_gear_body_lc3a_baseline_stress.png" alt="渐进式安全钳钳体 LC-3A 2.5g 夹轨冲击应力云图" width="100%" /><br />
      <sub><b>安全钳钳体 (`FEA_SafetyGearBody` · `LC-3A`)</b><br /><code>Alloy Steel</code> <code>R15</code> 半圆钳口抗 <code>2.5g</code> 夹轨冲击：<code>152.61 MPa</code>，<code>FOS = 4.07</code> ✅</sub>
    </td>
  </tr>
</table>

> 完整 14 张应力/位移云图、曳引包角解析推导与 6 条 SolidWorks Simulation COM 避坑记录详见 [`Phase 3A FEA 验收报告`](./docs/eval/phase3a-fea-report.md) 与 [`cad/fea/README.md`](./cad/fea/README.md)。

---

## 30 秒离线快速体验（无需安装任何工业软件）

本仓库内置与西门子 S7-1500 五份 SCL 功能块 **1:1 逻辑同构**的离线 `MockPLCBackend` 与零三方依赖 Web HMI，任意安装 Python 3.11+ 的机器均可在 30 秒内完成测试与交互体验：

```powershell
# 1. 安装依赖（推荐 Python 3.11 / 3.12）
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt

# 2. 运行全部 23 项离线自动化回归测试（DB100 偏移 + TC-01~16 全集选/安全 + Web API + FEA/打印契约）
.venv\Scripts\python.exe -m pytest -v tests/

# 3. 一键启动工业 Web HMI 交互控制台（离线体验全集选呼梯、防夹、超载、消防迫降、急停复位与检修点动）
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --no-sw --open-browser
```

<details>
<summary>展开查看完整真机联调命令（需本机安装 S7-PLCSIM Advanced V9.0 / SOLIDWORKS 2026）</summary>

```powershell
# A. 完整真机 L2 闭环（S7-PLCSIM Advanced 192.168.0.1 + SOLIDWORKS 2026 COM + Web HMI）
.venv\Scripts\python.exe bridge\run_l2.py --host 192.168.0.1 --port 8765 --open-browser

# B. 自动化端到端 L2 闭环验真（L2-01 ~ L2-06 + 17 运动件 SW 世界包围盒 <= 1 mm 断言）
.venv\Scripts\python.exe sim\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5

# C. 复现 PLC 在环 16 项自动化验收与 20 次 DB100 读写延迟基准
.venv\Scripts\python.exe plc\scripts\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0

# D. 复现 SOLIDWORKS 2026 1:1 建模、零干涉检查与 Phase 3A FEA 自动求解
.venv\Scripts\python.exe cad\scripts\verify_and_bench_elevator.py
.venv\Scripts\python.exe -u cad\fea\scripts\run_fea_studies.py
```

详细软件版本与外部 MCP 配置见 [`docs/environment.md`](./docs/environment.md) 与 [`.mcp.json.example`](./.mcp.json.example)。
</details>

---

## 工程方法论：契约驱动 + ADR 决策 + AI Agent / MCP 自动化闭环

为解决机电跨专业协同中常见的**尺寸漂移、点位错位与口头拍板**问题，本项目建立了一套可审计的工程治理体系，并借助 **AI Agent + MCP（`tia-portal` / `solidworks` / `gxworks-agent`）** 将建模、编译、联调与 FEA 求解收敛为可重复执行的自动化闭环：

```mermaid
flowchart TD
    Specs["specs/ 唯一机电与结构契约 v1.2.0<br/>(dimensions / io-map DB100 / state-machine / structural-and-print)"]
    Specs --> PLC["plc/ 西门子 S7-1500 (TIA Portal V21.1)<br/>SCL 模块化程序 · 0 Error · PLCSIM Adv V9.0"]
    Specs --> CAD["cad/ SOLIDWORKS 2026 1:1 装配体<br/>13 零件 / 21 实例 · 0 干涉 · 7.90 FPS"]
    Specs --> FEA["cad/fea/ SOLIDWORKS Simulation FEA<br/>3 关键受力件 × 5 工况 · 收敛 <=3.8% · 加筋优化"]
    PLC -->|"S7 协议 DB100 (84 B)<br/>25 Hz · 0.28 ms RTT"| Bridge["bridge/ 实时联调引擎 &amp; 工业 Web HMI<br/>(Snap7 / MockPLC + STA COM + HTTP/SSE)"]
    CAD -->|"COM EditRebuild3<br/>4.28–4.58 FPS · 0.005 mm 对齐"| Bridge
    Bridge --> Sim["sim/ &amp; tests/<br/>L2-01~06 端到端闭环 + 23/23 pytest"]
```

- **契约优先（Contract-First）**：所有楼层标高、门行程、驱动配合名、`DB100` 84 B 绝对偏移与 GB 7588 力学参数冻结于 [`specs/`](./specs/README.md)，下游改参先改契约、再同步验收。
- **架构决策记录（ADR）**：完整沉淀 4 份可回溯决策文档（[`ADR-0001`](./docs/adr/0001-project-scope-and-architecture.md) 范围边界、[`ADR-0002`](./docs/adr/0002-plc-platform-selection.md) 三菱 vs 西门子实测拍板、[`ADR-0003`](./docs/adr/0003-solidworks-assembly-and-l2-drive.md) COM 实时驱动门控与退路、[`ADR-0004`](./docs/adr/0004-phase3-fea-and-3d-print.md) FEA 与打印物理隔离策略）。
- **实战避坑知识库沉淀**：将实机暴露的 SolidWorks 2026 COM / Motion / Simulation 与 TIA Openness 避坑准则沉淀为可复用领域技能（[`.agents/skills/solidworks-elevator-com`](./.agents/skills/solidworks-elevator-com/SKILL.md)、[`.agents/skills/tia-portal-s7-1500-scl`](./.agents/skills/tia-portal-s7-1500-scl/SKILL.md)），并制定跨工具协作宪章 [`AGENTS.md`](./AGENTS.md) 与原子提交规范 [`GIT.md`](./GIT.md)。

---

## 目录导航

| 目录 / 文件 | 职责与核心内容 |
| --- | --- |
| [`specs/`](./specs/README.md) | 冻结版 `v1.2.0` 机电与力学共享契约（`dimensions.yaml`、`io-map.md`、`state-machine.md`、`structural-and-print.yaml`） |
| [`plc/`](./plc/README.md) | 西门子 S7-1500 导出纯文本源码（8 份 `.scl`/`.db`）、`683.6 KB` 精简归档 `.zap21` 及 `TC-01~16` 在环验收脚本 |
| [`cad/`](./cad/README.md) | SOLIDWORKS 2026 1:1 装配体（13 `.SLDPRT` + 1 `.SLDASM`）、参数化建模/零干涉/渲染脚本与 6 张高清图 |
| [`cad/fea/`](./cad/fea/README.md) | Phase 3A 单实体受力件（3 `.SLDPRT`）、全自动 Simulation 求解与收敛脚本及 14 张应力/位移云图 |
| [`bridge/`](./bridge/README.md) | Phase 2 L2 实时联调桥接层（`DB100` 编解码、Snap7 + 同构 MockPLC、STA COM 驱动、HTTP+SSE 工业 Web HMI） |
| [`sim/`](./sim/README.md) & [`tests/`](./tests/) | `L2-01 ~ L2-06` 真机闭环验收脚本与 23 项离线 `pytest` 回归测试套件 |
| [`docs/`](./docs/environment.md) | 运行环境配置、[`docs/adr/`](./docs/adr/README.md) 决策记录、[`docs/eval/`](./docs/eval/README.md) 全阶段实机报告与 [`docs/assets/`](./docs/assets/) 展示素材 |

---

## 阶段进展与后续规划（Roadmap）

| 阶段 | 范围 | 状态与关键交付 |
| --- | --- | --- |
| **Phase 0** | 平台可行性实测评估 | ✅ 已完成 — GX Works2 vs TIA Portal 实测矩阵与 SolidWorks COM 探针压测（`ADR-0002` / `ADR-0003`） |
| **Phase 1** | **L1 机电双闭环** | ✅ 已完成 — S7-1500 全集选+五项安全（`0 Error`、`TC-01~16` 全过）+ 1:1 21 实例零干涉装配体与 Motion 演示 |
| **Phase 2** | **L2 实时联合仿真** | ✅ 已完成 — `PLCSIM Adv ↔ SolidWorks COM` 实时闭环（`L2-01~06` 全过、误差 `<= 0.005 mm`）+ 工业 Web HMI |
| **Phase 3A** | **L3 关键件静力学 FEA** | ✅ 已完成 — 3 受力件 × 5 工况网格收敛与曳引底座箱梁加筋优化闭环（应力 `-69.1%`、挠度 `-94.4%`） |
| **Phase 3B** | **L3 缩比 3D 打印（规划中）** | 🔜 后续规划 — 面向 `256³ mm` 桌面 FDM 的 `1:25` 模块化手摇可动电梯打印件、公差校准片与 DFM 校验（`cad/print3d/`） |

---

## 许可证

本项目基于 [MIT License](./LICENSE) 开源，变更里程碑详见 [`CHANGELOG.md`](./CHANGELOG.md)。
