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
| **PLC Control & Safety** | **`1,410 LOC`** modular S7-1500 `SCL` (8 sources / 12 TIA blocks), TIA Portal V21.1 native compile **`0 Error / 0 Warning`**; **`TC-01 ~ TC-16` 16/16 PASS** on `S7-PLCSIM Advanced V9.0`; `DB100` (84 B) RTT **`0.26 ms`** (`0/20` drops) | [`plc/src/`](./plc/src/) · [`.zap21` archive](./plc/archive/FiveFloorElevator_S7_1500.zap21) |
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

### 1. Siemens S7-1500 PLC Control System Deep-Dive (TIA Portal V21.1 · 1,410 LOC Modular SCL + S7-PLCSIM Advanced V9.0)

Designed from scratch for **`CPU 1511-1 PN` (`6ES7 511-1AK01-0AB0/V2.5`)**, the PLC program comprises **8 plain-text sources / 12 TIA Portal blocks (including 4 Instance DBs) totaling `1,410 lines` of structured `SCL` / `DB`**, compiling cleanly with **`0 Error / 0 Warning`** in TIA Portal V21.1 and passing all **16 automated Software-in-the-Loop (SIL) acceptance tests (`TC-01 ~ TC-16`)** on **`S7-PLCSIM Advanced V9.0`** over virtual PROFINET (`192.168.0.1`).

#### 1.1 Deterministic Scan-Cycle Pipeline & Block Architecture (`OB30` + `OB1`)

```mermaid
flowchart LR
    OB30["Cyclic_100ms (OB30)<br/>Deterministic 100 ms Tick"] -->|"Tick100msCount"| OB1["Main (OB1) Sweep<br/>Tick Delta &amp; Rising Edges"]
    OB1 -->|"1. Kinematics / Ext Sensor"| VS["FB_VirtualShaft (FB4 · 194 LOC)<br/>1:1 Shaft Integration &amp; Telemetry"]
    VS -->|"2. Fault/Insp/Fire Call Inhibit"| CQ["FB_CallQueue (FB1 · 122 LOC)<br/>5-Floor Call Latch &amp; Clear"]
    CQ -->|"3. Active Call Queue"| DISP["FB_Dispatcher (FB2 · 203 LOC)<br/>Full-Collective &amp; 400mm Insert"]
    DISP -->|"4. Direction &amp; Target"| FSM["FB_ElevatorFSM (FB3 · 600 LOC)<br/>11-State FSM / 7-Tier Priority / 5 Interlocks"]
    FSM -->|"5. Outputs &amp; Heartbeat+1"| DB100["ElevatorIO_DB (DB100 · 84 B)<br/>Standard Non-Optimized DB"]
```

| Source File | TIA Block / Instance DB | Access Mode | LOC | Core Engineering Responsibilities |
| --- | --- | --- | --- | --- |
| [`Cyclic_100ms.scl`](./plc/src/Cyclic_100ms.scl) | `Cyclic_100ms [OB30]` | Optimized | `9` | Deterministic `100 ms` cyclic interrupt tick preventing host-scan timing drift |
| [`Main.scl`](./plc/src/Main.scl) | `Main [OB1]` | Optimized | `181` | 8-step main sweep: first-scan tick sync, `SimReset`/`FaultReset` rising edges, `[0.5, 3.0]` scale clamp, safety call inhibit & live `Heartbeat` |
| [`FB_CallQueue.scl`](./plc/src/FB_CallQueue.scl) | `FB_CallQueue [FB1]` / `DB1` | Optimized | `122` | 5-floor car/hall call latching, boundary guards (ignores `HallUp[5]` & `HallDown[1]`), same-floor reopen pulse & directional stop clearing |
| [`FB_Dispatcher.scl`](./plc/src/FB_Dispatcher.scl) | `FB_Dispatcher [FB2]` / `DB3` | Optimized | `203` | Single-pass O(5) **Full-Collective** scheduler: same-direction intercept, peak/bottom reversal, `>= 400 mm` dynamic stoppable insertion & `LockTarget` anti-skip |
| [`FB_ElevatorFSM.scl`](./plc/src/FB_ElevatorFSM.scl) | `FB_ElevatorFSM [FB3]` / `DB4` | Optimized | `600` | **11-state main FSM + 7-level safety arbitration**: 7-substate fire recall (safe brake stop before reversing), `200 ms` brake timing & 5 unconditional hard interlocks |
| [`FB_VirtualShaft.scl`](./plc/src/FB_VirtualShaft.scl) | `FB_VirtualShaft [FB4]` / `DB5` | Optimized | `194` | Built-in 1:1 kinematics (`1000 / 200 / 300 mm/s`), anti-overshoot leveling capture, `UseExternalSensor` fault-injection switch & counterweight/sheave telemetry |
| [`ElevatorIO_DB.db`](./plc/src/ElevatorIO_DB.db) | `ElevatorIO_DB [DB100]` | **Standard (Non-Opt.)** | `80` | Unified `84 B` electromechanical interface supporting both OPC UA symbolic access and single-packet S7 PUT/GET atomic snapshots |
| [`ElevatorRuntime_DB.db`](./plc/src/ElevatorRuntime_DB.db) | `ElevatorRuntime_DB [DB2]` | Optimized | `21` | `OB30 → OB1` tick synchronization, edge history flags & FSM call-clear handoff |

<p align="center">
  <img src="./docs/assets/tia_portal_s7_1500.png" alt="Siemens TIA Portal V21.1 project tree, FB_ElevatorFSM SCL editor, and 0 Error / 0 Warning compile output" width="96%" />
  <br />
  <sub><b>TIA Portal V21.1 Live Capture (Blocks &amp; Zero-Error Build)</b>: <code>PLC_1 [CPU 1511-1 PN]</code> 12-block hierarchy, <code>FB_ElevatorFSM [FB3]</code> SCL editor, and native compiler verification (<code>0 Errors, 0 Warnings</code>)</sub>
</p>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./docs/assets/tia_portal_db100_offset.png" alt="TIA Portal ElevatorIO_DB DB100 non-optimized byte offset table" width="100%" /><br />
      <sub><b>DB100 Non-Optimized Layout</b>: Absolute byte/bit offsets (<code>Cmd 0.0</code>, <code>SimSensor 14.0</code>, <code>Actuator 26.0</code>, <code>Telemetry 36.0</code>) with full HMI/OPC UA accessibility</sub>
    </td>
    <td width="50%" align="center">
      <img src="./docs/assets/tia_portal_hw_config.png" alt="TIA Portal CPU 1511-1 PN hardware rack and PROFINET Ethernet IP 192.168.0.1" width="100%" /><br />
      <sub><b>S7-1500 Hardware &amp; PROFINET Config</b>: Rack Slot 1 <code>CPU 1511-1 PN</code> device view and <code>PROFINET [X1]</code> IPv4 <code>192.168.0.1 / 255.255.255.0</code></sub>
    </td>
  </tr>
</table>

#### 1.2 11-State Elevator FSM, 7-Level Safety Priority & 5 Mandatory Hard Interlocks

> **Safety Priority Hierarchy**: `SimReset` > `FAULT_ESTOP (99)` (E-Stop / Overtravel Latch) > `INSPECTION (90)` (200 mm/s Exclusive Jog) > `FIRE_RECALL (95)` (7-Substate Safe Reversal to 1F) > Level `Overload` (Hold Open + Buzzer) > `DoorSafetyEdge` (Light Curtain Reopen) > **Automatic Full-Collective**

```mermaid
stateDiagram-v2
    [*] --> IDLE : Power-up / SimReset (1F, Closed)
    IDLE --> DOOR_OPENING : Same-Floor Call / DoorOpenBtn
    IDLE --> PREPARE_RUN : Remote Target &amp; DoorClosedLimit
    IDLE --> DOOR_CLOSING : Remote Target &amp; Door Open

    DOOR_OPENING --> DOOR_HOLD : DoorOpenedLimit (>=445mm)
    DOOR_HOLD --> DOOR_CLOSING : 3.0s Timeout / DoorCloseBtn
    DOOR_HOLD --> DOOR_HOLD : Same-Floor / OpenBtn / SafetyEdge / Overload

    DOOR_CLOSING --> DOOR_OPENING : OpenBtn / Same-Dir Call / SafetyEdge / Overload
    DOOR_CLOSING --> IDLE : DoorClosedLimit &amp; No Target
    DOOR_CLOSING --> PREPARE_RUN : DoorClosedLimit &amp; Target &amp; !Overload

    PREPARE_RUN --> RUN_HIGH : 200ms Brake Delay &amp; Dist > 400mm
    PREPARE_RUN --> RUN_LOW : 200ms Brake Delay &amp; Dist <= 400mm
    RUN_HIGH --> RUN_LOW : Dynamic Dist <= 400mm (LockTarget)
    RUN_LOW --> LEVEL_STOP : |CarPos - TargetPos| <= 10mm
    LEVEL_STOP --> DOOR_OPENING : 200ms Brake Settle &amp; Clear Call

    state "Tier 2 Industrial Safety Modes (Preemptive)" as T2 {
        FAULT_ESTOP : 99 E-Stop / Overtravel Latch — Cut All Outputs + Buzzer, Manual FaultReset Required
        INSPECTION : 90 Inspection — Auto Inhibited, Exclusive 200mm/s Up/Down Jog
        FIRE_RECALL : 95 Fire Recall — 200ms Brake Stabilize Before Reversing Express to 1F Open
    }
```

<details>
<summary>View Core SCL Excerpt ①: <code>FB_ElevatorFSM.scl</code> — 5 Unconditional Final-Stage Hard Safety Interlocks (L540–L578)</summary>

```iecst
// 1. MotorUp & MotorDown strict mutual exclusion
IF #cmdMotorUp AND #cmdMotorDown THEN
    #cmdMotorUp := FALSE; #cmdMotorDown := FALSE;
    #cmdSpeedHigh := FALSE; #cmdSpeedLow := FALSE; #cmdBrakeRelease := FALSE;
END_IF;

// 2. Travel soft limits [0.0, 12000.0] mm
IF #CarPos_mm <= #TRAVEL_MIN_MM THEN #cmdMotorDown := FALSE; END_IF;
IF #CarPos_mm >= #TRAVEL_MAX_MM THEN #cmdMotorUp := FALSE; END_IF;

// 3. Door-closed interlock: never release brake or drive traction unless door is closed
IF NOT #DoorClosedLimit THEN
    #cmdMotorUp := FALSE; #cmdMotorDown := FALSE;
    #cmdSpeedHigh := FALSE; #cmdSpeedLow := FALSE; #cmdBrakeRelease := FALSE;
END_IF;

// 4. DoorOpenCmd & DoorCloseCmd strict mutual exclusion
IF #cmdDoorOpen AND #cmdDoorClose THEN #cmdDoorClose := FALSE; END_IF;

// 5. Never open door while moving, brake released, or outside leveling zone
IF #cmdMotorUp OR #cmdMotorDown OR #cmdBrakeRelease OR (NOT #AtLevel) THEN
    #cmdDoorOpen := FALSE;
END_IF;
```
</details>

<details>
<summary>View Core SCL Excerpt ②: <code>FB_Dispatcher.scl</code> — Full-Collective 400 mm Deceleration-Distance Dynamic Insertion (L89–L152)</summary>

```iecst
#floorPos := INT_TO_REAL(#i - 1) * #FLOOR_HEIGHT_MM;

// Already-committed target stays eligible; newly inserted calls require >= 400 mm braking distance
IF NOT #IsMoving THEN
    #canStopUp := #i > #CurrentFloor;
    #canStopDown := #i < #CurrentFloor;
ELSE
    IF (#CurrentDirection = 1) AND (#i = #CurrentTargetFloor) AND (#floorPos >= (#CarPos_mm - #LEVEL_TOL_MM)) THEN
        #canStopUp := TRUE;
    ELSE
        #canStopUp := (#floorPos - #CarPos_mm) >= #DECEL_DIST_MM;  // >= 400.0 mm
    END_IF;

    IF (#CurrentDirection = -1) AND (#i = #CurrentTargetFloor) AND (#floorPos <= (#CarPos_mm + #LEVEL_TOL_MM)) THEN
        #canStopDown := TRUE;
    ELSE
        #canStopDown := (#CarPos_mm - #floorPos) >= #DECEL_DIST_MM;
    END_IF;
END_IF;

// Target locked during RUN_LOW / LEVEL_STOP to prevent floor skip on deceleration handoff
IF #LockTarget THEN
    #outDir := #CurrentDirection;
    #outTarget := #CurrentTargetFloor;
END_IF;
```
</details>

#### 1.3 `ElevatorIO_DB (DB100, 84 Bytes)` Non-Optimized Memory Layout & Zero-Breaking Alignment Upgrade

Configured with `{ S7_Optimized_Access := 'FALSE' }` (`Standard` layout) for dual compatibility with OPC UA and single-packet `84 B` S7 PUT/GET reads (`0.26 ms` RTT). When upgrading from `v1.0` to `v1.1` (adding Tier 2 safety controls), **`InspectionUp / InspectionDown / FaultReset` reclaimed unused even-byte alignment padding bits `12.6 / 12.7 / 13.0`**, preserving all downstream offsets and the exact `84 B` frame size with zero breaking changes:

| Section | Symbolic Path | S7 Data Type | Absolute Offset | Size | Purpose |
| --- | --- | --- | --- | --- | --- |
| **`Cmd`** (14 B) | `CarCall[1..5]` / `HallUp[1..5]` / `HallDown[1..5]` | `Array[1..5] of Bool × 3` | `0.0` / `2.0` / `4.0` | 6 B | 1F–5F car & hall call inputs (invalid ends ignored) |
| `Cmd` | `DoorOpenBtn` / `DoorCloseBtn` / `SystemEnable` / `SimReset` | `Bool × 4` | `6.0 .. 6.3` | 2 B | Manual door controls, auto enable & hard simulation reset |
| `Cmd` | `SimTimeScale` | `Real` | `8.0` | 4 B | Simulation speed multiplier (clamped `[0.5, 3.0]`) |
| `Cmd` | `UseExternalSensor` .. `InspectionMode` | `Bool × 6` | `12.0 .. 12.5` | 6 bits | Ext-sensor switch + SafetyEdge / Overload / Fire / E-Stop / Inspection |
| `Cmd` | **`InspectionUp` / `InspectionDown` / `FaultReset`** *(v1.1 zero-breaking)* | `Bool × 3` | **`12.6 / 12.7 / 13.0`** | Reclaimed pad | Exclusive low-speed jog & manual E-Stop/overtravel fault reset |
| **`SimSensor`** (12 B) | `CarPos_mm` / `DoorOpen_mm` / `CurrentFloor` | `Real / Real / Int` | `14.0` / `18.0` / `22.0` | 10 B | Internal `FB_VirtualShaft` state or external fault-injection input |
| `SimSensor` | `AtLevel` / `DoorClosedLimit` / `DoorOpenedLimit` / `UpperLimit` / `LowerLimit` | `Bool × 5` | `24.0 .. 24.4` | 2 B | Leveling zone (`±10 mm`), door limits & overtravel (`>=12150`/`<=-150`) |
| **`Actuator`** (10 B) | `MotorUp` .. `DoorCloseCmd` | `Bool × 7` | `26.0 .. 26.6` | 2 B | Final interlock-verified traction, brake & door commands |
| `Actuator` | `CarCallLamp[1..5]` / `HallUpLamp[1..5]` / `HallDownLamp[1..5]` / `AlarmBuzzer` | `Bool[5]×3 + Bool` | `28.0`..`34.0` | 8 B | Latched call registration lamps & overload/fault alarm buzzer |
| **`Telemetry`** (48 B) | `CarPos_mm` / `CwtPos_mm` / `CarDoorOpen_mm` / `HallDoorOpen_mm[1..5]` / `SheaveAngle_deg` | `Real × 9` | `36.0 .. 68.0` | 36 B | 1:1 millimeter & degree pose fed directly to SOLIDWORKS COM |
| `Telemetry` | `CurrentFloor` / `TargetFloor` / `Direction` / `StateCode` / `Heartbeat` | `Int×4 + DInt` | `72.0 .. 80.0` | 12 B | Live HMI status, FSM diagnostics & scan liveness counter (`84 B` total) |

#### 1.4 `S7-PLCSIM Advanced V9.0` Live SIL Verification (`TC-01 ~ TC-16` 16/16 ALL PASS)

<p align="center">
  <img src="./docs/assets/plcsim_adv_tc16_pass.png" alt="S7-PLCSIM Advanced V9.0 running in green RUN mode side-by-side with all 16 TC-01~TC-16 SIL tests passing" width="96%" />
  <br />
  <sub><b>Live SIL Acceptance on S7-PLCSIM Advanced V9.0</b>: Left virtual S7-1500 (<code>X1: 192.168.0.1</code>) in green <code>RUN</code> mode; right terminal executing <code>verify_plcsim_tc.py</code> with sub-millisecond <code>DB100</code> benchmark and <b><code>TC-01 ~ TC-16</code> (16/16 ALL PASS)</b></sub>
</p>

| Test ID | Tier | Scenario & Stimulus | Verified Hardware-in-Loop Assertions |
| --- | --- | --- | --- |
| **TC-01** | Tier 1 | Single upward trip & door cycle (1F → 3F) | `PREPARE_RUN → RUN_HIGH → RUN_LOW @5600 mm → LEVEL_STOP @6000±10 mm`; only 3F hall/car doors open `450 mm` ✅ |
| **TC-02** | Tier 1 | Upward same-direction collective intercept (`CarCall[5]` + `HallUp[3]`) | Exact stop sequence `[3, 5]`; clears 3F HallUp before continuing to 5F ✅ |
| **TC-03** | Tier 1 | Upward bypass opposite call & peak reversal (`CarCall[5]` + `HallDown[3]`) | Bypasses 3F going UP; reverses `DOWN` after 5F to serve & clear `HallDown[3]` ✅ |
| **TC-04** | Tier 1 | Downward collective & bottom clear (`HallDown[4]` + `CarCall[2]` + `HallUp[1]`) | Maintains `DOWN` serving `4F → 2F → 1F` and clears `HallUp[1]` at 1F ✅ |
| **TC-05** | Tier 1 | Dynamic mid-flight stoppable insertion (`HallUp[3]` at `2000 mm`) | Remaining distance `4000 mm >= 400 mm`; dynamically intercepts 3F then 5F ✅ |
| **TC-06** | Tier 1 | Dynamic too-close call skipped then served (`HallUp[3]` at `5750 mm`) | Distance `250 mm < 400 mm`; skips without harsh brake, serves 5F then returns to 3F ✅ |
| **TC-07** | Tier 1 | Mid-closing reopen via `DoorOpenBtn` | Immediately reverses `DOOR_CLOSING → DOOR_OPENING` to `450 mm` and resets `3.0 s` hold ✅ |
| **TC-08** | Tier 1 | Continuous 5 hard safety interlocks stress test | Zero violations across hundreds of samples (no traction if door open; no door open in motion; exclusive directions) ✅ |
| **TC-09** | Tier 1 | Counterweight & sheave kinematic consistency | Continuous invariant `CwtPos = 12000 - CarPos` and exact `Ø600` sheave angle modulo `360°` ✅ |
| **TC-10** | Tier 1 | Mid-flight `SimReset` recovery to 1F | Clears all call lamps and resets car cleanly to `1F (0 mm)`, closed `2 mm`, `IDLE` ✅ |
| **TC-11** | Tier 2 | **Light curtain reopen & hold** (`DoorSafetyEdge`) | Reopens during closing, inhibits `DoorCloseBtn` while obstructed, resumes cleanly when cleared ✅ |
| **TC-12** | Tier 2 | **Overload alarm & departure block** (`Overload`) | Holds doors open, activates `AlarmBuzzer`, blocks brake release; departs to 4F once cleared ✅ |
| **TC-13** | Tier 2 | **Mid-flight Fire Recall safe reversal** (`FireRecall`) | Clears normal calls, enters `StateCode=95`, performs `200 ms` brake stop before descending express to 1F open ✅ |
| **TC-14** | Tier 2 | **E-Stop latch, buzzer & manual reset** (`EmergencyStop` + `FaultReset`) | Latches `StateCode=99` cutting all actuators; remains latched after release until `FaultReset` rising edge ✅ |
| **TC-15** | Tier 2 | **Upper/Lower overtravel limits** (`+12200 mm` / `-200 mm` ext injection) | `UpperLimit`/`LowerLimit` latch `FAULT_ESTOP (99)` + buzzer; recovers via safe pos + `FaultReset` ✅ |
| **TC-16** | Tier 2 | **Inspection mode auto-inhibit & exclusive low-speed jog** | Enters `StateCode=90` ignoring calls; `200 mm/s` Up/Down jog, stops immediately if both pressed simultaneously ✅ |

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
