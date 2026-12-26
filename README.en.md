<div align="center">

# elevator-plc-cad-lab

**5-Floor Full-Collective Elevator · Siemens S7-1500 PLC × SOLIDWORKS 2026 1:1 CAD / FEA × Real-Time Co-Simulation**

[简体中文](./README.md) | **English**

[![Release: v1.2.0](https://img.shields.io/badge/Release-v1.2.0-2ea44f.svg)](./CHANGELOG.md)
[![PLC: Siemens S7-1500 SCL](https://img.shields.io/badge/PLC-Siemens%20S7--1500%20SCL-009999.svg)](./plc/README.md)
[![CAD & FEA: SOLIDWORKS 2026](https://img.shields.io/badge/CAD%20%26%20FEA-SOLIDWORKS%202026%20%7C%20Simulation-E31837.svg)](./cad/README.md)
[![Co-Sim: PLCSIM Adv ↔ SW COM](https://img.shields.io/badge/Co--Sim-PLCSIM%20Adv%20V9%20%E2%86%94%20SW%20COM-0A66C2.svg)](./docs/eval/phase2-l2-cosim-report.md)
[![Tests: 23/23 pytest](https://img.shields.io/badge/Offline%20Tests-23%2F23%20Passed-brightgreen.svg)](./tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

<br />

<img src="./docs/assets/elevator_demo.gif" alt="SOLIDWORKS 2026 1:1 5-Floor Elevator Motion Demo" width="88%" />

<sub>SOLIDWORKS 2026 1:1 parametric 5-floor elevator assembly (13 parts / 21 instances / 0 interferences) demonstrating car travel, center-opening doors, and live telescoping hoist ropes</sub>

</div>

---

## Overview & Verified Engineering KPIs

An end-to-end **mechatronics and industrial automation engineering project** modeled around a **1:1 real-scale 5-floor passenger elevator (800 kg rated load, 3000 mm floor pitch, 12 m travel)** — closing the full loop from **electromechanical contract definition → Siemens S7-1500 PLC programming & SIL verification → 1:1 parametric SOLIDWORKS assembly → real-time PLC × CAD co-simulation & Web HMI → structural static FEA & stiffening optimization**. All dimensions, elevations, `DB100` byte offsets, and GB 7588 load cases converge into [`specs/`](./specs/README.md), backed by **ADRs** and an **AI Agent / MCP-assisted automation pipeline** so every benchmark is reproducible from source code, scripts, and live test logs.

| Domain | Industrial Stack | Verified Live Benchmarks (KPIs) | Deep-Dive & Source |
| --- | --- | --- | --- |
| **PLC Control & Safety** | `TIA Portal V21.1` · `S7-1500 (CPU 1511-1 PN)` · `SCL` · `PLCSIM Adv V9.0` | **`1,410 LOC`** modular SCL (12 TIA blocks), native compile **`0 Error / 0 Warning`**; full-collective + 5 safety modes **`TC-01~16` 16/16 PASS**; `DB100` (84 B) RTT **`0.26 ms`** (`0/20` drops) | [`plc/README.md`](./plc/README.md) · [`plc/src/`](./plc/src/) · [`.zap21`](./plc/archive/FiveFloorElevator_S7_1500.zap21) |
| **1:1 Parametric 3D CAD** | `SOLIDWORKS 2026 SP5.4` · Python COM (`pywin32`) | **13 parts / 21 instances** flat assembly, 100% 1F/3F/5F world-coordinate alignment, **`0` interferences**; 50-step `EditRebuild3` with live ropes mean **`126.51 ms` (`7.90 FPS`)** | [`cad/README.md`](./cad/README.md) · [`cad/scripts/`](./cad/scripts/) |
| **L2 Co-Sim & Web HMI** | `python-snap7` · Dedicated STA COM · Stdlib `HTTP + SSE` | Live `PLCSIM Adv ↔ SW 2026 COM` **`L2-01~06` 6/6 PASS** (`47.04 s`); max 3D world-bbox error **`0.005 mm`** across 11 checkpoints; **`4.28–4.58 FPS`** with ropes; **`0`** interlock violations | [`bridge/README.md`](./bridge/README.md) · [`Phase 2 Report`](./docs/eval/phase2-l2-cosim-report.md) |
| **Static FEA & Redesign** | `SOLIDWORKS Simulation 2026` · `cosworks` COM | GB 7588 load model, analytical cantilever calibration **`0.008%`** error; **3 parts × 5 load cases PASS** (mesh conv. `0.54%–3.80%`, reaction error `<= 0.0102%`); bedframe stress **`-69.1%`**, deflection **`-94.4%`**, `FOS 2.17 → 7.01` | [`cad/fea/README.md`](./cad/fea/README.md) · [`Phase 3A Report`](./docs/eval/phase3a-fea-report.md) |
| **Offline Regression** | `Python 3.11+` · `pytest` (zero industrial software required) | Covers `DB100` codec, 1:1 SCL-mirror `MockPLC` (`TC-01~16`), Web API/watchdog & structural contracts: **`23 / 23 PASSED`** | [`tests/`](./tests/) |

---

## Live Demonstrations & Engineering Evidence

### 1. Real-Time L2 Co-Simulation & Industrial Web HMI

- **Decoupled Real-Time Architecture**: `bridge/engine.py` polls `DB100` at `25 Hz` (live `PLCSIM Adv` RTT **`0.28 ms`**) and dispatches pose updates to a dedicated STA COM `SolidWorksDriver` thread (automatic `ActivateModelTab()`, `0.25 mm` deadband, `[0, 12000] mm` clamp, and `1.5 s` jog dead-man watchdog).
- **Sub-Millimeter Closed-Loop Verification**: [`verify_l2_cosim.py`](./sim/verify_l2_cosim.py) passes **`L2-01 ~ L2-06` (6/6)** on live `S7-PLCSIM Advanced V9.0 ↔ SOLIDWORKS 2026`, with **`0.005 mm`** peak 3D world-coordinate error across 11 checkpoints and **`0`** safety interlock violations.

<p align="center">
  <img src="./docs/assets/l2_cosim_split_screen.png" alt="Live Web HMI and SOLIDWORKS 2026 split-screen co-simulation" width="94%" />
  <br />
  <sub><b>Web HMI × SOLIDWORKS 2026 Live Split-Screen Capture</b>: zero-dependency 3-column dashboard (1:1 2D shaft, COP / 5-floor LOP, inspection/fire/fault injection &amp; actuator LEDs) driving the SOLIDWORKS 2026 3D assembly to 3F open-door pose in real time (<code>8.7 FPS / 84 ms</code>, <code>0</code> interlock violations)</sub>
</p>

### 2. Siemens S7-1500 PLC Control System (TIA Portal V21.1 · 1,410 LOC SCL)

- **Deterministic Modular Pipeline**: `OB30 (100 ms)` cyclic interrupt eliminates host scan jitter while `OB1` orchestrates 4 decoupled function blocks (`FB_VirtualShaft` → `FB_CallQueue` → `FB_Dispatcher` → `FB_ElevatorFSM`) over a single non-optimized `DB100` (`84 B`, supporting both OPC UA symbols and atomic S7 PUT/GET reads).
- **Full-Collective & Industrial Safety**: Implements same-direction intercept, `>= 400 mm` dynamic stoppable insertion with `LockTarget`, an **11-state FSM + 7-level safety priority arbiter** covering light-curtain reopen, overload hold + alarm, 7-substate fire recall (`200 ms` brake stop before reversing to 1F), E-stop/overtravel latch + manual reset, and `200 mm/s` mutually-exclusive inspection jog — backed by **5 unconditional hard safety interlocks**.
- **Full Technical Breakdown**: Scan pipeline, 11-state diagram, `DB100` offset map, and all 8 plain-text sources in [`plc/README.md`](./plc/README.md).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./docs/assets/tia_portal_s7_1500.png" alt="TIA Portal V21.1 S7-1500 blocks and 0 Error compile output" width="100%" /><br />
      <sub><b>TIA Portal V21.1 Live Capture</b>: <code>CPU 1511-1 PN</code> 12-block project tree, <code>FB_ElevatorFSM</code> SCL editor &amp; native compile <b><code>0 Errors / 0 Warnings</code></b></sub>
    </td>
    <td width="50%" align="center">
      <img src="./docs/assets/plcsim_adv_tc16_pass.png" alt="S7-PLCSIM Advanced V9.0 green RUN and TC-01~TC-16 16/16 PASS" width="100%" /><br />
      <sub><b>PLCSIM Advanced V9.0 SIL Suite</b>: virtual S7-1500 (<code>192.168.0.1</code>) in green <code>RUN</code> passing <b><code>TC-01 ~ TC-16</code> (16/16 PASS)</b></sub>
    </td>
  </tr>
</table>

### 3. SOLIDWORKS 2026 1:1 Parametric 5-Floor Elevator Assembly

- **100% Parametric Python COM Generation**: [`build_elevator_assembly.py`](./cad/scripts/build_elevator_assembly.py) parses `specs/dimensions.yaml` to build **13 parts / 21 instances** (`18.25 m` full height) using **Plane-to-Plane mates** across all 15 driven DOFs (zero topological face drift), complete with 4 live telescoping hoist ropes, 5-floor LOPs, COP, 1F fire box, car-top inspection box, Siemens-style PLC cabinet, door coupler/interlocks (`6 mm` gap), and overspeed governor-to-safety-gear linkage.
- **Zero-Interference & Rebuild Benchmark**: `InterferenceDetectionManager` verified **`0` interferences** across 1F/3F/5F poses; 50-step `EditRebuild3` with live ropes averages **`126.51 ms` (`7.90 FPS`)**; native `.glb` export `1371.2 KB` (`103.2 ms`). Part list & mate interface in [`cad/README.md`](./cad/README.md).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./docs/assets/solidworks_assembly_ui.png" alt="SOLIDWORKS 2026 21-instance flat assembly UI" width="100%" /><br />
      <sub><b>SOLIDWORKS 2026 UI Capture</b>: 21-instance flat FeatureManager tree, <code>Fully Defined</code> status &amp; 18.25 m 1:1 tower</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/renders/03_machine_room_closeup.png" alt="Machine room traction drive, governor, and PLC cabinet closeup" width="100%" /><br />
      <sub><b>Machine Room Closeup</b>: gearless traction machine, 4-groove sheave/deflector, overspeed governor &amp; Siemens-style PLC cabinet</sub>
    </td>
  </tr>
</table>

### 4. SOLIDWORKS Simulation Static FEA & Stiffening Optimization

- **Code-Compliant Loads & Mesh Convergence**: Derived `800 kg` load cases from GB 7588 / EN 81-20 and calibrated the `cosworks` COM pipeline against an analytical Timoshenko cantilever (**`0.008%`** error). [`run_fea_studies.py`](./cad/fea/scripts/run_fea_studies.py) executes coarse-to-fine (`h → h/2`) convergence (`0.54%–3.80%`) and reaction-force checks (`<= 0.0102%`) across **3 load-bearing parts × 5 load cases**.
- **Automated Redesign Loop**: The baseline `20 mm` flat traction bedframe failed `LC-1B` (125% overload: `1.927 mm` deflection, `FOS = 2.17`); upgrading to a longitudinal/transverse box-beam stiffened bedframe cut peak stress to **`35.67 MPa` (`-69.1%`)**, deflection to **`0.109 mm` (`-94.4%`)**, and boosted **`FOS = 7.01`**. Car sling (`75 mm R30` Saint-Venant neck, `FOS = 7.35`) and `Alloy Steel` safety gear body (`2.5g` clamp, `FOS = 4.07`) all passed. Full data & 14 plots in [`Phase 3A FEA Report`](./docs/eval/phase3a-fea-report.md).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_baseline_stress.png" alt="Traction bedframe baseline LC-1B stress contour" width="100%" /><br />
      <sub><b>Baseline · 20 mm Flat Plate (<code>LC-1B</code>)</b>: <code>115.49 MPa</code> · <code>1.927 mm</code> (fail) · <code>FOS = 2.17</code> ❌</sub>
    </td>
    <td width="50%" align="center">
      <img src="./cad/fea/renders/traction_bedframe_lc1b_reinforced_stress.png" alt="Traction bedframe reinforced box-beam LC-1B stress contour" width="100%" /><br />
      <sub><b>Optimized · Box-Beam Stiffened (<code>LC-1B</code>)</b>: <code>35.67 MPa (-69.1%)</code> · <code>0.109 mm (-94.4%)</code> · <code>FOS = 7.01</code> ✅</sub>
    </td>
  </tr>
</table>

<details>
<summary>Expand full HD visual gallery (DB100 offsets / HW config / 3F, Pit, COP-LOP &amp; Safety CAD closeups / Car Sling &amp; Safety Gear FEA / Full Web HMI)</summary>
<br />
<table>
  <tr>
    <td width="50%" align="center"><img src="./docs/assets/tia_portal_db100_offset.png" alt="DB100 absolute byte offsets" width="100%" /><br /><sub>TIA Portal <code>DB100</code> (84 B) non-optimized absolute byte offsets</sub></td>
    <td width="50%" align="center"><img src="./docs/assets/tia_portal_hw_config.png" alt="CPU 1511-1 PN hardware config" width="100%" /><br /><sub><code>CPU 1511-1 PN</code> device view &amp; PROFINET <code>192.168.0.1</code></sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/renders/02_landing_3F_closeup.png" alt="3F landing open doors closeup" width="100%" /><br /><sub>3F center-opening glass doors, <code>3F</code> header, inspection box &amp; 12-block counterweight</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/05_cop_lop_interlock_closeup.png" alt="COP, LOP and door coupler closeup" width="100%" /><br /><sub>Car COP, 3F LOP &amp; mechanical door coupler / interlock</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/renders/04_pit_and_1F_closeup.png" alt="1F fire box and pit buffers" width="100%" /><br /><sub>1F fire recall box, pit E-stop, dual spring buffers &amp; governor tensioner</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/06_safety_governor_sensors_closeup.png" alt="Safety gear and overtravel limit switches" width="100%" /><br /><sub>Overspeed governor ropes, safety gear wedges, leveling &amp; limit switches</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./cad/fea/renders/car_sling_lc2a_baseline_stress.png" alt="Car sling LC-2A FEA stress contour" width="100%" /><br /><sub>Car sling <code>LC-2A</code>: Saint-Venant <code>R30</code> neck eliminates singularity, <code>FOS = 7.35</code> ✅</sub></td>
    <td width="50%" align="center"><img src="./cad/fea/renders/safety_gear_body_lc3a_baseline_stress.png" alt="Safety gear body LC-3A FEA stress contour" width="100%" /><br /><sub>Safety gear body <code>LC-3A</code>: <code>Alloy Steel</code> 2.5g clamping impact, <code>FOS = 4.07</code> ✅</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="./docs/assets/web_hmi_dashboard.png" alt="Full 3-column industrial Web HMI" width="100%" /><br /><sub>Zero-dependency HTTP+SSE 3-column industrial Web HMI (1440×900)</sub></td>
    <td width="50%" align="center"><img src="./cad/renders/01_full_isometric_3F_open.png" alt="Full 18.25 m isometric view" width="100%" /><br /><sub>Full 18.25 m 1:1 isometric elevator view (3F open-door pose)</sub></td>
  </tr>
</table>
</details>

---

## Closed-Loop System Architecture

```mermaid
flowchart LR
    Specs["specs/ v1.2.0 Single Source<br/>Dimensions · DB100 · FSM · GB7588 Loads"]
    Specs --> PLC["plc/ Siemens S7-1500<br/>1,410 LOC SCL · 0 Error · TC-01~16"]
    Specs --> CAD["cad/ SOLIDWORKS 2026<br/>13 Parts/21 Inst · 0 Interf · 7.90 FPS"]
    Specs --> FEA["cad/fea/ SW Simulation<br/>3 Parts×5 Cases · Bedframe FOS 7.01"]
    PLC -->|"S7 DB100 (84 B)<br/>25 Hz · 0.28 ms RTT"| Bridge["bridge/ Real-Time Engine &amp; Web HMI<br/>Snap7 / MockPLC + STA COM + SSE"]
    CAD -->|"COM EditRebuild3<br/>4.28–4.58 FPS · 0.005 mm"| Bridge
    Bridge --> Verify["sim/ &amp; tests/<br/>L2-01~06 Live + 23/23 pytest"]
    FEA -->|"Convergence &amp; Contracts"| Verify
```

---

## 30-Second Offline Quick Start (Zero Industrial Software Required)

Includes an offline `MockPLCBackend` that mirrors all 5 S7-1500 SCL blocks **1:1** plus the zero-dependency Web HMI — run the full test suite and interactively test collective dispatch & all 5 safety modes on any Python 3.11+ machine:

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\python.exe -m pytest -v tests/
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --no-sw --open-browser
```

<details>
<summary>Expand live hardware-in-the-loop, PLC SIL &amp; FEA commands (requires S7-PLCSIM Advanced V9.0 / SOLIDWORKS 2026)</summary>

```powershell
# Full live L2 loop (S7-PLCSIM Advanced 192.168.0.1 + SOLIDWORKS 2026 COM + Web HMI)
.venv\Scripts\python.exe bridge\run_l2.py --host 192.168.0.1 --port 8765 --open-browser

# End-to-end live L2 acceptance (L2-01 ~ L2-06 + <= 1 mm 3D world-bbox assertions)
.venv\Scripts\python.exe sim\verify_l2_cosim.py --host 192.168.0.1 --scale 2.5

# PLC SIL 16-case verification & 20-sample DB100 RTT benchmark
.venv\Scripts\python.exe plc\scripts\verify_plcsim_tc.py --host 192.168.0.1 --scale 2.0

# SOLIDWORKS 2026 interference/FPS benchmark & Phase 3A automated static FEA suite
.venv\Scripts\python.exe cad\scripts\verify_and_bench_elevator.py
.venv\Scripts\python.exe -u cad\fea\scripts\run_fea_studies.py
```

See [`docs/environment.md`](./docs/environment.md) and [`.mcp.json.example`](./.mcp.json.example) for software versions and MCP setup.
</details>

---

## Repository & Documentation Index

| Directory | Contents & Deep-Dive Entry Points |
| --- | --- |
| [`specs/`](./specs/README.md) | Frozen `v1.2.0` electromechanical & structural contracts (`dimensions.yaml`, `io-map.md`, `state-machine.md`, `structural-and-print.yaml`) |
| [`plc/`](./plc/README.md) | Plain-text S7-1500 sources (8 `.scl`/`.db`), `683.6 KB` `.zap21` archive, full FSM/`DB100` docs & `TC-01~16` script |
| [`cad/`](./cad/README.md) | 1:1 parametric assembly (13 `.SLDPRT` + 1 `.SLDASM`), COM build/benchmark/render scripts & 6 multi-angle renders |
| [`cad/fea/`](./cad/fea/README.md) | 3 single-body load-bearing parts (`.SLDPRT`), automated `cosworks` mesh convergence/redesign scripts & 14 FEA plots |
| [`bridge/`](./bridge/README.md) & [`sim/`](./sim/README.md) | `DB100` codec, Snap7/MockPLC, STA COM driver, HTTP+SSE Web HMI, `L2-01~06` verifier & [`tests/`](./tests/) (23/23) |
| [`docs/`](./docs/eval/README.md) | 4 Architecture Decision Records [`ADR-0001~0004`](./docs/adr/README.md) (incl. Mitsubishi vs. Siemens benchmark [`ADR-0002`](./docs/adr/0002-plc-platform-selection.md)), phase reports & domain skills [`.agents/skills/`](./.agents/skills/) |

---

Open-sourced under the [MIT License](./LICENSE) · Release history in [`CHANGELOG.md`](./CHANGELOG.md)
