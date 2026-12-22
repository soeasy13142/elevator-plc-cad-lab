<div align="center">

# elevator-plc-cad-lab

**5-Floor Full-Collective Elevator · Siemens S7-1500 PLC × SOLIDWORKS 2026 CAD / FEA × Real-Time Co-Simulation**

[简体中文](./README.md) | **English**

[![Release: v1.2.0](https://img.shields.io/badge/Release-v1.2.0-2ea44f.svg)](./CHANGELOG.md)
[![PLC: Siemens S7-1500 SCL](https://img.shields.io/badge/PLC-Siemens%20TIA%20V21.1%20%7C%20S7--1500%20SCL-009999.svg)](./plc/README.md)
[![CAD & FEA: SOLIDWORKS 2026](https://img.shields.io/badge/CAD%20%26%20FEA-SOLIDWORKS%202026%20%7C%20Simulation-E31837.svg)](./cad/README.md)
[![Co-Sim: PLCSIM Adv ↔ SW COM](https://img.shields.io/badge/Co--Sim-PLCSIM%20Adv%20V9%20%E2%86%94%20SW%20COM-0A66C2.svg)](./docs/eval/phase2-l2-cosim-report.md)
[![Tests: 23/23 pytest](https://img.shields.io/badge/Offline%20Tests-23%2F23%20Passed-brightgreen.svg)](./tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

<br />

<img src="./docs/assets/elevator_demo.gif" alt="SOLIDWORKS 2026 1:1 5-Floor Elevator Assembly Motion Demo" width="88%" />

<sub>SOLIDWORKS 2026 1:1 parametric 5-floor elevator assembly (13 parts / 21 instances / 0 interferences) demonstrating car travel, synchronized center-opening doors, and live telescoping hoist ropes</sub>

</div>

---

## Overview

`elevator-plc-cad-lab` is an end-to-end **mechatronics & industrial automation portfolio project** modeled around a **1:1 real-scale 5-floor passenger elevator (800 kg rated load, 3000 mm floor pitch, 12,000 mm travel)**. It delivers a complete, hardware-verified engineering loop:

1. **Single-Source Electromechanical & Structural Contract (`specs/` v1.2.0)** — dimensions, shaft elevations, non-optimized S7 `DB100` byte layout, full-collective + industrial safety FSM, and GB 7588 / EN 81-20 load cases.
2. **Siemens S7-1500 PLC Control (`plc/`)** — modular `SCL` built in **TIA Portal V21.1** (`0 Error / 0 Warning`), verified **16/16** in **S7-PLCSIM Advanced V9.0**.
3. **1:1 Parametric 3D Mechanical Assembly (`cad/`)** — **SOLIDWORKS 2026** 21-instance flat assembly with zero interference (`7.90 FPS` COM rebuild benchmark).
4. **Real-Time L2 Co-Simulation & Industrial Web HMI (`bridge/` & `sim/`)** — live **`S7-PLCSIM Advanced ↔ SOLIDWORKS 2026 COM`** closed-loop synchronization (`<= 0.005 mm` world bbox accuracy, `4.28–4.58 FPS` with live ropes) + zero-dependency SSE dashboard.
5. **Structural Static FEA & Stiffener Optimization (`cad/fea/`)** — **SOLIDWORKS Simulation 2026** coarse-to-fine mesh convergence (`0.54%–3.80%`) and automated box-beam stiffening optimization (`-69.1%` stress, `-94.4%` deflection).

Built with a **Contract-First + ADR (Architecture Decision Records) + AI Agent / MCP** workflow, every decision and benchmark is backed by reproducible scripts, plain-text exports, and live verification reports.

### Verified Engineering KPIs

| Domain | Verified Benchmark | Evidence |
| --- | --- | --- |
| **PLC Control & Safety** | TIA Portal V21.1 native compile **`0 Error / 0 Warning`**; **`TC-01 ~ TC-16` 16/16 PASS** on `S7-PLCSIM Advanced V9.0`; `DB100` (84 B) RTT **`0.26 ms`** (`0/20` drops) | [`plc/src/`](./plc/src/) · [`.zap21` archive](./plc/archive/FiveFloorElevator_S7_1500.zap21) |
| **1:1 Parametric CAD** | SOLIDWORKS 2026 **13 parts / 21 instances**, **`0` interferences** across 1F/3F/5F poses; 50-step COM `EditRebuild3` mean **`126.51 ms` (`7.90 FPS`)** with live ropes | [`cad/assemblies/`](./cad/assemblies/) · [`cad/scripts/`](./cad/scripts/) |
| **L2 Live Co-Simulation** | **`L2-01 ~ L2-06` 6/6 PASS** (`47.04 s`); max 3D world-coordinate error **`0.005 mm`** across 11 checkpoints; **`4.28 FPS`** closed-loop; **`0`** safety interlock violations | [`bridge/`](./bridge/README.md) · [`Phase 2 Report`](./docs/eval/phase2-l2-cosim-report.md) |
| **Static FEA & Optimization** | **3 load-bearing parts × 5 load cases ALL PASS** (`<= 0.0102%` reaction force error); traction bedframe optimized: stress **`115.49 → 35.67 MPa (-69.1%)`**, deflection **`1.927 → 0.109 mm (-94.4%)`**, `FOS` **`2.17 → 7.01`** | [`cad/fea/`](./cad/fea/README.md) · [`Phase 3A FEA Report`](./docs/eval/phase3a-fea-report.md) |
| **Offline Regression Suite** | Zero-industrial-software `pytest` covering `DB100` protocol, 1:1 SCL-mirror `MockPLC` (`TC-01~16`), Web API/watchdog & structural contracts: **`23 / 23 PASSED`** | [`tests/`](./tests/) |

---

## Software & Engineering Proficiency Matrix

| Discipline | Industrial Software / Stack | Applied Scope & Verified Deliverables | Entry Points |
| --- | --- | --- | --- |
| **PLC Programming** | **Siemens TIA Portal V21.1**<br>(`S7-1500` `CPU 1511-1 PN`, `SCL`, Openness) | Modular `SCL` (`OB1`, `OB30`, 4 `FB`s, non-optimized `DB100` 84 B); full-collective scheduling, 5 hard safety interlocks, door safety edge, overload, fire recall, E-stop/overtravel latch + manual reset, and inspection jog; `0 Error / 0 Warning` compile & `.zap21` archive | [`plc/`](./plc/README.md)<br>[`FB_ElevatorFSM.scl`](./plc/src/FB_ElevatorFSM.scl) |
| **PLC SIL Testing** | **S7-PLCSIM Advanced V9.0**<br>(Virtual Ethernet · S7 PUT/GET) | Configured virtual Ethernet PLC (`192.168.0.1`), automated `python-snap7` black-box verification (`TC-01 ~ TC-16` 16/16 PASS) and round-trip latency benchmarking (`0.26–0.28 ms`) | [`verify_plcsim_tc.py`](./plc/scripts/verify_plcsim_tc.py) |
| **3D CAD & Motion** | **SOLIDWORKS 2026 SP5.4**<br>(Parametric Assembly / Motion / Python COM) | 100% Python COM parametric generation of 13 parts / 21 instances (plane-to-plane mates, live ropes, COP/LOP, PLC cabinet, door coupler/interlocks, overspeed governor & safety gear), automated interference detection (`0`), Motion study verification & `.glb` export | [`cad/`](./cad/README.md)<br>[`build_elevator_assembly.py`](./cad/scripts/build_elevator_assembly.py) |
| **Structural FEA** | **SOLIDWORKS Simulation 2026**<br>(Static FEA / Mesh Convergence / Redesign) | GB 7588 800 kg load derivation, analytical cantilever calibration (`0.008%` error), automated `cosworks` COM coarse/fine mesh convergence (`0.54%–3.80%`), Saint-Venant boundary singularity elimination, and bedframe box-beam stiffening optimization | [`cad/fea/`](./cad/fea/README.md)<br>[`run_fea_studies.py`](./cad/fea/scripts/run_fea_studies.py) |
| **Co-Sim & Web HMI** | **Python 3.11** (`python-snap7`, `pywin32`, `pytest`) + **Web HMI** (`HTML/CSS/JS`, `SSE`) | Decoupled `25 Hz` PLC polling + dedicated STA COM driver engine, 1:1 SCL-equivalent offline `MockPLC`, zero-dependency HTTP+SSE 3-column industrial dashboard, and world-AABB closed-loop verifier | [`bridge/`](./bridge/README.md)<br>[`sim/verify_l2_cosim.py`](./sim/verify_l2_cosim.py) |
| **Platform Benchmark (Secondary)** | **Mitsubishi GX Works2 / GX Simulator2** (`Q06UDEH`, `ST`) | Benchmarked head-to-head against TIA Portal in Phase 0 using an isomorphic elevator probe (compile loop, L2 I/O API, Git friendliness); documented selection rationale in `ADR-0002` | [`Eval-01 Matrix`](./docs/eval/phase0-plc-platform-matrix.md)<br>[`ADR-0002`](./docs/adr/0002-plc-platform-selection.md) |

---

## Visual Deliverables & Live Software Captures

### 1. Siemens TIA Portal V21.1 · S7-1500 Modular SCL & Zero-Error Build

<p align="center">
  <img src="./docs/assets/tia_portal_s7_1500.png" alt="Siemens TIA Portal V21.1 project tree, FB_ElevatorFSM SCL editor, and 0 Error / 0 Warning compile output" width="96%" />
  <br />
  <sub><b>TIA Portal V21.1 Live Capture</b>: <code>PLC_1 [CPU 1511-1 PN]</code> 12-block hierarchy, <code>FB_ElevatorFSM [FB3]</code> SCL state machine, and native compiler verification (<code>0 Errors, 0 Warnings</code>)</sub>
</p>

---

### 2. SOLIDWORKS 2026 · 1:1 Parametric Assembly (21 Instances, 0 Interferences)

<p align="center">
  <img src="./docs/assets/solidworks_assembly_ui.png" alt="SOLIDWORKS 2026 SP5.4 assembly UI with 21-instance FeatureManager tree and 1:1 5-floor elevator" width="96%" />
  <br />
  <sub><b>SOLIDWORKS 2026 SP5.4 Live Capture</b>: Complete 21-instance flat FeatureManager tree, <code>Fully Defined</code> mates, and full 18.25 m 1:1 elevator (3F doors open)</sub>
</p>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/renders/03_machine_room_closeup.png" alt="Machine room PM traction motor, Siemens-style PLC cabinet, and overspeed governor" width="100%" /><br />
      <sub><b>Machine Room</b>: Gearless PM traction machine, 4-groove sheaves, overspeed governor &amp; PLC cabinet</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/02_landing_3F_closeup.png" alt="3F landing open doors, car interior, counterweight, and floor indicator" width="100%" /><br />
      <sub><b>3F Landing Open</b>: Center-opening glass car/hall doors, 3D <code>3F</code> header, inspection box &amp; 12-layer counterweight</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/renders/05_cop_lop_interlock_closeup.png" alt="COP buttons, 3F LOP, and door coupler detail" width="100%" /><br />
      <sub><b>HMI &amp; Door Coupler</b>: Car Operating Panel (COP), 3F Landing Operating Panel (LOP) &amp; mechanical door coupler</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/04_pit_and_1F_closeup.png" alt="1F fire recall box, pit spring buffers, and governor tension sheave" width="100%" /><br />
      <sub><b>1F &amp; Pit Safety</b>: 1F Fire Recall box, pit E-stop, dual spring buffers &amp; governor tension sheave</sub>
    </td>
  </tr>
</table>

---

### 3. Live L2 Co-Simulation · Industrial Web HMI × SOLIDWORKS 2026 COM

<p align="center">
  <img src="./docs/assets/l2_cosim_split_screen.png" alt="Split-screen live L2 co-simulation: Industrial Web HMI synced with SOLIDWORKS 2026" width="96%" />
  <br />
  <sub><b>Live Split-Screen L2 Co-Simulation</b>: Left industrial Web HMI displays live <code>SolidWorks 34.5.4</code> COM sync (<code>8.7 FPS / 84 ms</code>), 3F leveling (<code>6000.0 mm</code>), <code>450.0 mm</code> open doors, queued <code>4F/5F</code> calls, and <code>0</code> interlock violations; right SOLIDWORKS 2026 viewport tracks 3F open pose 1:1</sub>
</p>

<details>
<summary>View standalone 1440×900 Web HMI dashboard screenshot</summary>
<br />
<p align="center">
  <img src="./docs/assets/web_hmi_dashboard.png" alt="Standalone 3-column Industrial Web HMI Dashboard" width="96%" />
</p>
</details>

---

### 4. SOLIDWORKS Simulation 2026 · Static FEA & Stiffener Optimization Loop

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_baseline_stress.png" alt="Traction bedframe baseline LC-1B 125% overload Von Mises stress" width="100%" /><br />
      <sub><b>Before · Traction Bedframe (20 mm flat plate)</b><br /><code>LC-1B</code> (125% Overload): <code>115.49 MPa</code> · <code>1.927 mm</code> (&gt; L/1000) · <code>FOS = 2.17</code> ❌</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_reinforced_stress.png" alt="Traction bedframe reinforced box-beam LC-1B 125% overload Von Mises stress" width="100%" /><br />
      <sub><b>After · Traction Bedframe (Reinforced box-beam)</b><br /><code>LC-1B</code>: <code>35.67 MPa (-69.1%)</code> · <code>0.109 mm (-94.4%)</code> · <code>FOS = 7.01</code> · conv. <code>0.54%</code> ✅</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/car_sling_lc2a_baseline_stress.png" alt="Car sling LC-2A 125% overload suspension Von Mises stress" width="100%" /><br />
      <sub><b>Car Sling (<code>FEA_CarSling</code> · <code>LC-2A</code>)</b><br />Saint-Venant <code>75 mm R30</code> neck eliminated boundary singularity: conv. <code>19.35% → 1.62%</code>, <code>FOS = 7.35</code> ✅</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/safety_gear_body_lc3a_baseline_stress.png" alt="Safety gear body LC-3A 2.5g emergency clamp impact Von Mises stress" width="100%" /><br />
      <sub><b>Safety Gear Body (<code>FEA_SafetyGearBody</code> · <code>LC-3A</code>)</b><br /><code>Alloy Steel</code> <code>R15</code> throat under <code>2.5g</code> emergency clamp impact: <code>152.61 MPa</code>, <code>FOS = 4.07</code>, conv. <code>2.21%</code> ✅</sub>
    </td>
  </tr>
</table>

---

## 30-Second Offline Quick Start (No Industrial Software Required)

An exact 1:1 Python mirror of the five S7-1500 SCL function blocks (`MockPLCBackend`) is included so reviewers can run the entire regression suite and interactive Web HMI out of the box:

```powershell
# 1. Install lightweight Python dependencies (Python 3.11 / 3.12 recommended)
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt

# 2. Run all 23 offline tests (DB100 codec + TC-01~16 elevator safety + Web API + FEA/print contracts)
.venv\Scripts\python.exe -m pytest -v tests/

# 3. Launch the interactive 3-column Web HMI (try calls, door safety edge, overload, fire recall, E-stop & jog)
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --no-sw --open-browser
```

For full hardware-in-the-loop (`S7-PLCSIM Advanced V9.0 ↔ SOLIDWORKS 2026 COM`) and FEA commands, see [`bridge/README.md`](./bridge/README.md), [`cad/fea/README.md`](./cad/fea/README.md), and [`docs/environment.md`](./docs/environment.md).

---

## Architecture & Engineering Methodology

```mermaid
flowchart TD
    Specs["specs/ Single Source of Truth v1.2.0<br/>(dimensions / DB100 io-map / state-machine / structural-and-print)"]
    Specs --> PLC["plc/ Siemens S7-1500 (TIA Portal V21.1)<br/>Modular SCL · 0 Error · PLCSIM Adv V9.0"]
    Specs --> CAD["cad/ SOLIDWORKS 2026 1:1 Assembly<br/>13 Parts / 21 Instances · 0 Interferences · 7.90 FPS"]
    Specs --> FEA["cad/fea/ SOLIDWORKS Simulation FEA<br/>3 Structural Parts × 5 Load Cases · Mesh Conv. <=3.8%"]
    PLC -->|"S7 DB100 (84 B)<br/>25 Hz · 0.28 ms RTT"| Bridge["bridge/ Real-Time Engine &amp; Web HMI<br/>(Snap7 / MockPLC + STA COM + HTTP/SSE)"]
    CAD -->|"COM EditRebuild3<br/>4.28–4.58 FPS · 0.005 mm"| Bridge
    Bridge --> Sim["sim/ &amp; tests/<br/>L2-01~06 E2E + 23/23 pytest"]
```

- **Contract-First Engineering**: [`specs/`](./specs/README.md) eliminates cross-discipline drift between PLC coordinates, I/O offsets, 3D mates, and structural load models.
- **Evidence-Driven ADRs**: [`ADR-0001`](./docs/adr/0001-project-scope-and-architecture.md) through [`ADR-0004`](./docs/adr/0004-phase3-fea-and-3d-print.md) document platform benchmarks (including Mitsubishi GX Works2 vs Siemens TIA Portal), COM refresh rate gates, and FEA isolation.
- **AI Agent & MCP Tooling**: Industrial software pitfalls discovered on real hardware are codified into reusable skills ([`solidworks-elevator-com`](./.agents/skills/solidworks-elevator-com/SKILL.md), [`tia-portal-s7-1500-scl`](./.agents/skills/tia-portal-s7-1500-scl/SKILL.md)), governed by [`AGENTS.md`](./AGENTS.md) and [`GIT.md`](./GIT.md).

---

## Roadmap

- **Phase 0** — Platform Evaluation (`GX Works2` vs `TIA Portal`, `SOLIDWORKS` COM benchmark): ✅ Completed
- **Phase 1 (L1)** — Frozen Contract + S7-1500 Full-Collective & Tier 2 Safety + 1:1 21-Instance CAD Assembly: ✅ Completed
- **Phase 2 (L2)** — Real-Time `PLCSIM Adv ↔ SOLIDWORKS COM` Co-Simulation + Industrial Web HMI (`L2-01~06` PASS): ✅ Completed
- **Phase 3A (L3)** — SOLIDWORKS Simulation Static FEA, Mesh Convergence & Stiffener Optimization (`5/5` Load Cases PASS): ✅ Completed
- **Phase 3B (L3)** — `1:25` Modular Hand-Cranked Desktop FDM 3D-Printable Elevator (`256³ mm` build plate, `cad/print3d/`): 🔜 Planned

---

## License

Released under the [MIT License](./LICENSE). See [`CHANGELOG.md`](./CHANGELOG.md) for milestone details.
