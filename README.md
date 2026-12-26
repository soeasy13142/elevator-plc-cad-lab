<div align="center">

# elevator-plc-cad-lab

**五层全集选客梯 · 西门子 S7-1500 PLC × SOLIDWORKS 2026 1:1 装配 / FEA × 实时联合仿真**

**简体中文** | [English](./README.en.md)

[![Release: v1.2.0](https://img.shields.io/badge/Release-v1.2.0-2ea44f.svg)](./CHANGELOG.md)
[![PLC: Siemens S7-1500 SCL](https://img.shields.io/badge/PLC-Siemens%20S7--1500%20SCL-009999.svg)](./plc/README.md)
[![CAD & FEA: SOLIDWORKS 2026](https://img.shields.io/badge/CAD%20%26%20FEA-SOLIDWORKS%202026%20%7C%20Simulation-E31837.svg)](./cad/README.md)
[![Co-Sim: PLCSIM Adv ↔ SW COM](https://img.shields.io/badge/Co--Sim-PLCSIM%20Adv%20V9%20%E2%86%94%20SW%20COM-0A66C2.svg)](./docs/eval/phase2-l2-cosim-report.md)
[![Tests: 23/23 pytest](https://img.shields.io/badge/Offline%20Tests-23%2F23%20Passed-brightgreen.svg)](./tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

<br />

<img src="./docs/assets/elevator_demo.gif" alt="SOLIDWORKS 2026 1:1 五层电梯动态演示" width="88%" />

<sub>SOLIDWORKS 2026 1:1 参数化五层电梯（13 零件 / 21 实例 / 0 干涉）动态升降、中分双开门与伸缩钢丝绳实机演示</sub>

</div>

---

## 项目概览与核心实测指标

面向 **1:1 真实工程比例五层客梯（800 kg 载重 / 3000 mm 层高 / 12 m 行程）** 的端到端机电一体化工程仓库，完整跑通 **机电契约定义 → 西门子 S7-1500 控制与在环验收 → SOLIDWORKS 1:1 参数化装配 → PLC × CAD 实时联合仿真与 Web HMI → 关键受力件静力学 FEA 优化** 全链路闭环。所有尺寸、标高、`DB100` 字节偏移与 GB 7588 载荷收敛至 [`specs/`](./specs/README.md) 唯一真源，并结合 **ADR 架构决策**与 **AI Agent / MCP 自动化工程链路**，确保每项指标均附带可复现源码、脚本与实机验收证据。

| 工程模块 | 核心软件与技术栈 | 实机验收指标（Verified KPIs） | 深度文档与源码 |
| --- | --- | --- | --- |
| **PLC 控制与安全逻辑** | `TIA Portal V21.1` · `S7-1500 (CPU 1511-1 PN)` · `SCL` · `PLCSIM Adv V9.0` | **`1,410 行`** 模块化 SCL（12 块），原生编译 **`0 Error / 0 Warning`**；全集选 + 5 项安全模式 **`TC-01~16` 16/16 通过**；`DB100`（84 B）RTT **`0.26 ms`**（`0/20` 丢包） | [`plc/README.md`](./plc/README.md) · [`plc/src/`](./plc/src/) · [`.zap21`](./plc/archive/FiveFloorElevator_S7_1500.zap21) |
| **1:1 参数化三维装配** | `SOLIDWORKS 2026 SP5.4` · Python COM (`pywin32`) | **13 零件 / 21 实例**扁平装配，1F/3F/5F 世界坐标 100% 对齐、全装配 **`0` 干涉**；50 步含动态钢丝绳 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）** | [`cad/README.md`](./cad/README.md) · [`cad/scripts/`](./cad/scripts/) |
| **L2 实时联调 & Web HMI** | `python-snap7` · 独占 STA COM · 标准库 `HTTP + SSE` | `PLCSIM Adv ↔ SW 2026 COM` 真机闭环 **`L2-01~06` 6/6 通过**（`47.04 s`）；11 处 3D 世界坐标最大误差 **`0.005 mm`**；含绳 **`4.28–4.58 FPS`**；硬互锁 **`0` 违规** | [`bridge/README.md`](./bridge/README.md) · [`Phase 2 报告`](./docs/eval/phase2-l2-cosim-report.md) |
| **结构静力学 FEA 与优化** | `SOLIDWORKS Simulation 2026` · `cosworks` COM | 对标 GB 7588，悬臂梁解析标定误差 **`0.008%`**；**3 件 × 5 工况全过**（收敛 `0.54%–3.80%`、反力误差 `<= 0.0102%`）；曳引底座加筋优化应力 **`-69.1%`**、挠度 **`-94.4%`**、`FOS 2.17 → 7.01` | [`cad/fea/README.md`](./cad/fea/README.md) · [`Phase 3A 报告`](./docs/eval/phase3a-fea-report.md) |
| **自动化离线回归** | `Python 3.11+` · `pytest`（零工业软件依赖） | 覆盖 `DB100` 编解码、1:1 SCL 同构 `MockPLC`（`TC-01~16`）、Web API/看门狗与力学契约：**`23 / 23 PASSED`** | [`tests/`](./tests/) |

---

## 实机演示与工程成果

### 1. L2 实时联合仿真与工业 Web HMI

- **线程解耦架构**：`bridge/engine.py` 以 `25 Hz` 独立轮询 `DB100`（真机 `PLCSIM Adv` RTT **`0.28 ms`**），将位姿投递至独占 COM STA 线程的 `SolidWorksDriver`（自动退出 Motion 锁定、`0.25 mm` 静止死区、`[0, 12000] mm` 越程限幅与 `1.5 s` 点动死人开关看门狗）。
- **端到端毫米级验真**：[`verify_l2_cosim.py`](./sim/verify_l2_cosim.py) 在真机 `S7-PLCSIM Advanced V9.0 ↔ SOLIDWORKS 2026` 下跑通 **`L2-01 ~ L2-06` 6/6**，11 处世界包围盒最大误差 **`0.005 mm`**，硬安全互锁 **`0` 违规**。

<p align="center">
  <img src="./docs/assets/l2_cosim_split_screen.png" alt="Web HMI 与 SOLIDWORKS 2026 同屏实时联动实拍" width="94%" />
  <br />
  <sub><b>Web HMI × SOLIDWORKS 2026 同屏实时联动实拍</b>：左侧零依赖三栏控制台（1:1 2D 井道、COP/5 层 LOP、检修/消防/故障注入与 LED 矩阵）驱动右侧 SOLIDWORKS 2026 三维装配体实时同步至 3F 双开门位姿（<code>8.7 FPS / 84 ms</code>，<code>硬互锁: 0 违规</code>）</sub>
</p>

### 2. 西门子 S7-1500 PLC 控制系统（TIA Portal V21.1 · 1,410 行 SCL）

- **确定性模块化架构**：`OB30 (100 ms)` 循环中断消除宿主机扫描抖动，`OB1` 串联 4 个解耦功能块（`FB_VirtualShaft` → `FB_CallQueue` → `FB_Dispatcher` → `FB_ElevatorFSM`），对外统一暴露非优化共享块 `DB100`（`84 B` 固定偏移，双通 OPC UA 与 S7 PUT/GET 单包原子读写）。
- **全集选与工业安全闭环**：实现顺向截梯、`>= 400 mm` 动态插梯与切档锁目标；**11 态主状态机 + 7 级安全仲裁**覆盖光幕防夹、超载保持报警、消防迫降（7 子态先落闸 `200 ms` 停稳再换向直驶 1F）、急停/上下越程锁存人工复位与轿顶 `200 mm/s` 互斥检修点动，末段内置 **5 条无条件安全硬互锁**。
- **详细技术证据**：完整扫描流水线、11 态状态机图、`DB100` 字节偏移表与 8 份纯文本源码见 [`plc/README.md`](./plc/README.md)。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./docs/assets/tia_portal_s7_1500.png" alt="TIA Portal V21.1 S7-1500 程序块与 0 Error 编译实拍" width="100%" /><br />
      <sub><b>TIA Portal V21.1 实拍</b>：<code>CPU 1511-1 PN</code> 12 个程序/数据块、<code>FB_ElevatorFSM</code> SCL 源码与原生编译 <b><code>0 Error / 0 Warning</code></b></sub>
    </td>
    <td width="50%" align="center">
      <img src="./docs/assets/plcsim_adv_tc16_pass.png" alt="S7-PLCSIM Advanced V9.0 绿色 RUN 与 TC-01~TC-16 16/16 验收实拍" width="100%" /><br />
      <sub><b>PLCSIM Advanced V9.0 在环验收</b>：虚拟 S7-1500（<code>192.168.0.1</code>）绿色 <code>RUN</code> 态，实跑通过 <b><code>TC-01 ~ TC-16</code> (16/16 PASS)</b></sub>
    </td>
  </tr>
</table>

### 3. SOLIDWORKS 2026 1:1 参数化五层电梯装配体

- **脚本全自动参数化构建**：[`build_elevator_assembly.py`](./cad/scripts/build_elevator_assembly.py) 直接解析 `specs/dimensions.yaml` 生成 **13 零件 / 21 实例**扁平装配体（18.25 m 全高），15 处活动自由度全部采用**基准面配合**消除拓扑漂移，并齐套配置 4 股动态伸缩钢丝绳、5 层 LOP、COP、1F 消防盒、轿顶检修盒、西门子风格 PLC 电控柜、门刀/门锁（`6 mm` 间隙）及限速器-安全钳完整机械链路。
- **零干涉与帧率验真**：1F/3F/5F 全装配 `InterferenceDetectionManager` **`0` 干涉**；含绳 50 步 `EditRebuild3` 均值 **`126.51 ms`（`7.90 FPS`）**，原生 `.glb` 导出 `1371.2 KB`（`103.2 ms`）。零件清单与驱动配合见 [`cad/README.md`](./cad/README.md)。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./docs/assets/solidworks_assembly_ui.png" alt="SOLIDWORKS 2026 21 实例装配体与特征树界面" width="100%" /><br />
      <sub><b>SOLIDWORKS 2026 实机界面</b>：21 实例顶层扁平特征树、<code>Fully Defined</code> 完全定义与 18.25 m 全高 1:1 整梯</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/03_machine_room_closeup.png" alt="机房永磁曳引机、限速器与西门子风格 PLC 电控柜特写" width="100%" /><br />
      <sub><b>机房总成特写</b>：永磁无齿轮曳引机、4 槽曳引/导向轮、限速器与西门子风格 PLC 电控柜</sub>
    </td>
  </tr>
</table>

### 4. SOLIDWORKS Simulation 关键受力件静力学 FEA 与优化闭环

- **对标国标与网格收敛**：依据 GB 7588 / EN 81-20 冻结 `800 kg` 载荷工况（先以 `ASTM A36` 悬臂梁标定 COM 求解链路，误差仅 **`0.008%`**），由 [`run_fea_studies.py`](./cad/fea/scripts/run_fea_studies.py) 全自动完成 **3 件关键受力件 × 5 工况**的粗/细网格收敛（`0.54%–3.80%`）与反力校核（`<= 0.0102%`）。
- **结构优化定量闭环**：曳引底座 `20 mm` 平板在 `LC-1B` 125% 超载下挠度与安全系数超限（`1.927 mm`、`FOS = 2.17`），改为纵横加筋箱梁后峰值应力降至 **`35.67 MPa`（`-69.1%`）**、挠度降至 **`0.109 mm`（`-94.4%`）**、**`FOS = 7.01`**；轿厢龙门架通过圣维南 `75 mm R30` 颈部消除奇异（`FOS = 7.35`），安全钳钳体抗 `2.5g` 夹轨冲击（`FOS = 4.07`）。详表与 14 张云图见 [`Phase 3A FEA 报告`](./docs/eval/phase3a-fea-report.md)。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_baseline_stress.png" alt="曳引底座优化前 LC-1B 125% 超载应力云图" width="100%" /><br />
      <sub><b>优化前 · 20 mm 平板底座 (<code>LC-1B</code>)</b>：<code>115.49 MPa</code> · 挠度 <code>1.927 mm</code>（超限）· <code>FOS = 2.17</code> ❌</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_reinforced_stress.png" alt="曳引底座加筋箱梁优化后 LC-1B 125% 超载应力云图" width="100%" /><br />
      <sub><b>优化后 · 加筋箱梁底座 (<code>LC-1B</code>)</b>：<code>35.67 MPa (-69.1%)</code> · 挠度 <code>0.109 mm (-94.4%)</code> · <code>FOS = 7.01</code> ✅</sub>
    </td>
  </tr>
</table>

<details>
<summary>展开查看完整高清图库（DB100 偏移 / 硬件组态 / 3F·底坑·COP·安全钳特写 / 龙门架与安全钳 FEA / Web HMI 全景）</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center"><img src="./docs/assets/tia_portal_db100_offset.png" alt="DB100 绝对偏移表" width="100%" /><br /><sub>TIA Portal <code>DB100</code>（84 B）非优化内存绝对偏移</sub></td>
    <td width="50%" align="center"><img src="./docs/assets/tia_portal_hw_config.png" alt="CPU 1511-1 PN 硬件组态" width="100%" /><br /><sub><code>CPU 1511-1 PN</code> 设备组态与 PROFINET <code>192.168.0.1</code></sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/renders/02_landing_3F_closeup.png" alt="3F 站位开门特写" width="100%" /><br /><sub>3F 中分双开门、立体 <code>3F</code> 标识、轿顶检修盒与 12 层对重</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/05_cop_lop_interlock_closeup.png" alt="COP、LOP 与门刀特写" width="100%" /><br /><sub>轿内 COP、3F 厅外 LOP 与左轿门门刀/门锁机械联锁</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/renders/04_pit_and_1F_closeup.png" alt="1F 消防盒与底坑缓冲器" width="100%" /><br /><sub>1F 消防迫降盒、底坑急停、双弹簧缓冲器与限速器张紧轮</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/06_safety_governor_sensors_closeup.png" alt="安全钳与越程限位开关" width="100%" /><br /><sub>双股限速器绳、安全钳楔块、平层隔磁板与越程限位开关</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/fea/renders/car_sling_lc2a_baseline_stress.png" alt="轿厢龙门架 FEA 应力云图" width="100%" /><br /><sub>轿厢龙门架 <code>LC-2A</code>：圣维南 <code>R30</code> 颈部消奇异，<code>FOS = 7.35</code> ✅</sub></td>
    <td width="50%" align="center"><img src="./cad/fea/renders/safety_gear_body_lc3a_baseline_stress.png" alt="安全钳钳体 FEA 应力云图" width="100%" /><br /><sub>安全钳钳体 <code>LC-3A</code>：<code>Alloy Steel</code> 2.5g 夹轨，<code>FOS = 4.07</code> ✅</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./docs/assets/web_hmi_dashboard.png" alt="Web HMI 完整三栏控制台" width="100%" /><br /><sub>零三方依赖 HTTP+SSE 三栏工业 Web HMI 高清全景</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/01_full_isometric_3F_open.png" alt="五层电梯整梯等轴测全景" width="100%" /><br /><sub>18.25 m 全高 1:1 整梯等轴测全景（3F 开门位姿）</sub></td>
  </tr>
</table>
</details>

---

## 系统闭环架构

```mermaid
flowchart LR
    Specs["specs/ v1.2.0 唯一契约<br/>尺寸 · DB100 · 状态机 · GB7588 载荷"]
    Specs --> PLC["plc/ 西门子 S7-1500<br/>1,410 行 SCL · 0 Error · TC-01~16"]
    Specs --> CAD["cad/ SOLIDWORKS 2026<br/>13 零件/21 实例 · 0 干涉 · 7.90 FPS"]
    Specs --> FEA["cad/fea/ SW Simulation<br/>3 件×5 工况 · 加筋优化 FOS 7.01"]
    PLC -->|"S7 DB100 (84 B)<br/>25 Hz · 0.28 ms RTT"| Bridge["bridge/ 实时联调引擎 &amp; Web HMI<br/>Snap7 / MockPLC + STA COM + SSE"]
    CAD -->|"COM EditRebuild3<br/>4.28–4.58 FPS · 0.005 mm"| Bridge
    Bridge --> Verify["sim/ &amp; tests/<br/>L2-01~06 闭环 + 23/23 pytest"]
    FEA -->|"收敛 &amp; 力学契约"| Verify
```

---

## 30 秒离线体验（无需工业软件）

内置与 S7-1500 五份 SCL 块 **1:1 逻辑同构**的离线 `MockPLCBackend` 与 Web HMI，任意 Python 3.11+ 环境 30 秒即可跑完测试并交互体验全集选与五大安全模式：

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\python.exe -m pytest -v tests/
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --no-sw --open-browser
```

<details>
<summary>展开查看真机联调、PLC 在环验收与 FEA 复现命令（需 S7-PLCSIM Advanced V9.0 / SOLIDWORKS 2026）</summary>

```powershell
# 完整真机 L2 闭环（S7-PLCSIM Advanced 192.168.0.1 + SOLIDWORKS 2026 COM + Web HMI）
.venv\Scripts\python.exe bridge\run_l2.py --host 192.168.0.1 --port 8765 --open-browser

# 端到端真机闭环验收（L2-01 ~ L2-06 + 3D 世界包围盒 <= 1 mm 断言）
.venv\Scripts\python.exe sim\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5

# PLC 在环 16 项自动化验收与 20 次 DB100 延迟基准
.venv\Scripts\python.exe plc\scripts\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0

# SOLIDWORKS 2026 零干涉/帧率压测 & Phase 3A 静力学 FEA 全自动求解
.venv\Scripts\python.exe cad\scripts\verify_and_bench_elevator.py
.venv\Scripts\python.exe -u cad\fea\scripts\run_fea_studies.py
```

环境与外部 MCP 配置见 [`docs/environment.md`](./docs/environment.md) 与 [`.mcp.json.example`](./.mcp.json.example)。
</details>

---

## 目录与深度文档索引

| 目录 | 核心内容与深度入口 |
| --- | --- |
| [`specs/`](./specs/README.md) | `v1.2.0` 机电与力学唯一契约（`dimensions.yaml`、`io-map.md`、`state-machine.md`、`structural-and-print.yaml`） |
| [`plc/`](./plc/README.md) | S7-1500 纯文本源码（8 份 `.scl`/`.db`）、`683.6 KB` 精简归档 `.zap21`、状态机/偏移详表与 `TC-01~16` 脚本 |
| [`cad/`](./cad/README.md) | 1:1 参数化装配体（13 `.SLDPRT` + 1 `.SLDASM`）、COM 建模/压测/渲染脚本与 6 张多角度渲染图 |
| [`cad/fea/`](./cad/fea/README.md) | 3 个单实体受力件（`.SLDPRT`）、`cosworks` 自动网格收敛与优化脚本及 14 张应力/位移云图 |
| [`bridge/`](./bridge/README.md) & [`sim/`](./sim/README.md) | `DB100` 协议栈、Snap7/MockPLC、STA COM 驱动、HTTP+SSE Web HMI、`L2-01~06` 验收脚本与 [`tests/`](./tests/)（23/23） |
| [`docs/`](./docs/eval/README.md) | 4 份架构决策 [`ADR-0001~0004`](./docs/adr/README.md)（含三菱 vs 西门子选型实测 [`ADR-0002`](./docs/adr/0002-plc-platform-selection.md)）、全阶段验收报告与领域技能 [`.agents/skills/`](./.agents/skills/) |

---

基于 [MIT License](./LICENSE) 开源 · 版本里程碑见 [`CHANGELOG.md`](./CHANGELOG.md)
