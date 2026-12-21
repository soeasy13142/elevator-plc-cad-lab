# cad/ — SolidWorks 2026 五层电梯 1:1 参数化装配体

本目录所有尺寸、标高、间隙、驱动配合名与可选动态钢丝绳驱动键均严格派生自 [`specs/dimensions.yaml`](../specs/dimensions.yaml)（`v1.0.1` 唯一真源），并遵循 [`ADR-0003`](../docs/adr/0003-solidworks-assembly-and-l2-drive.md) 与 [`.agents/skills/solidworks-elevator-com/SKILL.md`](../.agents/skills/solidworks-elevator-com/SKILL.md)。

## 实机验收结果（SOLIDWORKS 2026 SP05.4）

- **建模规模**：**13 个 1:1 参数化零件（`.SLDPRT`）→ 21 实例顶层扁平装配体（`FiveFloorElevator.SLDASM`）**，100% Python COM 自动构建、零柔性子装配体、全套工业功能分色 + 半透明玻璃视窗。
- **关键位姿世界坐标与零干涉校验**：`1F 全关`、`3F 全开`、`5F 全开` 三组位姿世界包围盒断言 **`100% PASS`**（含曳引轮旋转展开校验），`InterferenceDetectionManager` 全装配 **`0` 处干涉**（单次检查 `~930 ms`）。
- **50 步满配 COM 帧率压测（ADR-0003 门控：`≤ 500 ms` / `≥ 2 FPS`）**：
  - **21 部件含动态伸缩钢丝绳（`EditRebuild3`）**：单步均值 **`246.85 ms`**（中位 `268.13 ms`、P95 `309.55 ms`、最大 `335.91 ms`），有效 **`4.05 FPS`** → **强通过**（L2 可直接全程开启实时伸缩钢丝绳）；
  - **19 部件抑制钢丝绳对比（`EditRebuild3`）**：单步均值 **`193.88 ms`**，有效 **`5.16 FPS`**；
  - **`ForceRebuild3` 对照**：`1321.63 ms`（`0.76 FPS`），再次印证 L2 实时驱动必须使用 `EditRebuild3`。
- **L2 退路与 Motion 演示核验**：
  - 原生二进制 **`.glb`** 导出：**`92.7 ms`、`766.7 KB`、`err=0`**（按 `.gitignore` 规则不入库）；
  - **`cmotionsw.dll`** 加载成功，`运动算例 1` 切换 `Animation` 通过；
  - 已生成 4 张多角度高清渲染图（`cad/renders/*.png`）与 135 帧 `1F→3F→5F→1F` H.264 演示视频（`cad/renders/elevator_l1_demo.mp4`，`9.0 s`，按 `.gitignore` 规则不入库）。

## 目录结构与 13 零件清单

- `parts/`（13 个 1:1 参数化 `.SLDPRT` 零件）：
  1. `ShaftFrame.SLDPRT`（47 实体）：开放式钢井道骨架（底坑、机房板含 **2 处精准过绳孔**、四角立柱、5 层圈梁/门框、厅门地坎、门头导轨箱、`1F–5F` 门楣立体数字楼层指示牌，内置静态 `Landing_Center_X` 基准面）
  2. `PitBuffers.SLDPRT`（4 实体）：底坑轿厢/对重双弹簧缓冲器（`Y = -1500..-200 mm`，安全黄 + 暗色橡胶防撞帽）
  3. `GuideRails.SLDPRT`（14 实体）：轿厢 2 根 + 对重 2 根全高 **标准 T 型截面导轨** 及井道侧 10 处楼层安装支架
  4. `TractionBase.SLDPRT`（9 实体）：**永磁同步无齿轮主机**（7 散热筋工业蓝圆柱定子 + 接线盒）、电磁抱闸鼓与双钳、带过绳槽铸铁承重底座、加强筋轴承座、**4 槽 `Ø400` 导向轮** 及曳引轮↔导向轮 **4 股机房静态包角绳段**
  5. `TractionSheave.SLDPRT`（2 实体）：**4 槽 `Ø600` 可转动曳引轮**（凹陷辐板、6 减重孔、中心轴孔键槽与安全黄旋转标识辐条）
  6. `CarFrame.SLDPRT`（8 实体）：中空不锈钢轿厢（`1350×1400×2300 mm`）+ 轿内后壁扶手 + 顶上梁/门机盒（严守 `2480 mm`）+ **4 组 U 型导靴**（抱合 T 型导轨留 `5 mm` 运行间隙）
  7. `Counterweight.SLDPRT`（17 实体）：安全黄 C 型钢外框 + **12 层铸铁配重块**（带 `10 mm` 分层缝）+ **4 组 U 型导靴**
  8. `CarDoorLeft.SLDPRT` / `CarDoorRight.SLDPRT`（各 3 实体）：拉丝不锈钢轿门 + 长条半透明浅蓝玻璃观察窗 + 中缝橡胶防撞条
  9. `HallDoorLeft.SLDPRT` / `HallDoorRight.SLDPRT`（各 2 实体，5 层共 10 实例）：浅工业灰喷涂厅门 + 窄竖条半透明浅蓝玻璃观察窗，参考静态 `Landing_Center_X` 与轿厢运动解耦
  10. `CarRopes.SLDPRT` / `CwtRopes.SLDPRT`（各 4 实体）：4 股 `Ø10 mm` 动态伸缩钢丝绳，显式拉伸长度驱动（零 In-Context 外部参考，两端各留 `2 mm` 零干涉间隙）
- `assemblies/FiveFloorElevator.SLDASM`：21 实例顶层扁平可动装配体
- `renders/`：4 张实机多视角高清截图（`01_full_isometric_3F_open.png`、`02_landing_3F_closeup.png`、`03_machine_room_closeup.png`、`04_pit_and_1F_closeup.png`）与本地可重建演示视频 `elevator_l1_demo.mp4`
- `scripts/`：
  - `build_elevator_assembly.py`：解析 `specs/dimensions.yaml` 端到端构建全部 13 个零件与 21 实例装配体
  - `verify_and_bench_elevator.py`：执行 1F/3F/5F 世界包围盒断言、全装配零干涉检查、含绳/无绳 50 步 COM 压测与 `.glb` 导出核验
  - `render_and_demo_elevator.py`：导出 4 张多角度高清图、验证 `cmotionsw.dll` Motion 算例并录屏编码 H.264 MP4

## 运行方式（关闭 TIA Portal 并确保 SOLIDWORKS 2026 可用）

```powershell
# 1. 从 specs/dimensions.yaml 一键构建 13 个零件与 21 实例装配体
.venv\Scripts\python.exe cad\scripts\build_elevator_assembly.py

# 2. 执行 1F/3F/5F 坐标断言、零干涉核验、含绳/无绳 50 步 COM 压测与 .glb 导出检查
.venv\Scripts\python.exe cad\scripts\verify_and_bench_elevator.py

# 3. 导出 4 张多角度高清截图、核验 Motion 算例并生成 1F->3F->5F->1F 演示 MP4
.venv\Scripts\python.exe cad\scripts\render_and_demo_elevator.py
```

## 暴露给 L2 COM 桥接层的驱动接口

| 驱动标识 | 物理含义 | 有效行程 | 对应 `ElevatorIO_DB` 遥测 |
| --- | --- | --- | --- |
| `Car_Y_Dist` | 轿厢底面距 1F 地坎高度 | `0 .. 12000 mm` | `Telemetry.CarPos_mm` |
| `Cwt_Y_Dist` | 对重底面距 1F 基准高度 | `0 .. 12000 mm`（`= 12000 - Car_Y`） | `Telemetry.CwtPos_mm` |
| `CarDoorLeft_Dist` / `CarDoorRight_Dist` | 轿门左/右扇开度 | `2 .. 450 mm` | `Telemetry.CarDoorOpen_mm` |
| `HallDoorLeft_F{1..5}_Dist` / `HallDoorRight_F{1..5}_Dist` | 1F–5F 各层厅门左/右扇开度 | `2 .. 450 mm` | `Telemetry.HallDoorOpen_mm[1..5]` |
| `Sheave_Angle` | 顶置曳引轮转角 | `0 .. 360 deg` | `Telemetry.SheaveAngle_deg` |
| `CarRopes-1::CarRope_Extrude`（可选） | 轿厢侧 4 股钢丝绳动态长度 | `2566 .. 14566 mm` | 由 `Telemetry.CarPos_mm` 派生 |
| `CwtRopes-1::CwtRope_Extrude`（可选） | 对重侧 4 股钢丝绳动态长度 | `2046 .. 14046 mm` | 由 `Telemetry.CwtPos_mm` 派生 |
