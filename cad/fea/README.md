# cad/fea/ — Phase 3A SolidWorks Simulation 关键受力件静力学 FEA 闭环

本目录存放 Phase 3A（L3 结构仿真）派生的单实体受力结构件、全自动参数化建模/求解脚本及应力/位移云图，严格遵守 [`ADR-0004`](../../docs/adr/0004-phase3-fea-and-3d-print.md) 的物理目录隔离约定（**零改动**已通过 L2 验收的 `cad/parts/` 与 `cad/assemblies/`），全部尺寸包络、载荷分解、材料属性与量化门控均从 [`specs/dimensions.yaml`](../../specs/dimensions.yaml) 与 [`specs/structural-and-print.yaml`](../../specs/structural-and-print.yaml)（`v1.2.0`）唯一派生。

完整实机求解数据、粗/细网格收敛表、优化前后对比与避坑复盘详见：[`docs/eval/phase3a-fea-report.md`](../../docs/eval/phase3a-fea-report.md)。

## 终态交付零件清单（全部单实体 `bodies = 1`，5/5 工况 ALL PASS）

| 零件文件 | 终态构型 | SolidWorks 材料 | 质量 (kg) | 包围盒尺寸 (mm) | 覆盖工况 | 最严苛细网格结果 |
| --- | --- | --- | --- | --- | --- | --- |
| [`parts/FEA_TractionBedframe.SLDPRT`](./parts/FEA_TractionBedframe.SLDPRT) | `reinforced`（优化后加筋箱梁底座） | `ASTM A36 Steel` ($S_y=250\text{ MPa}$) | `432.36` | `1340 × 195 × 800` | `LC-1A` 满载 / `LC-1B` 125% 超载 | `35.67 MPa`、`0.1086 mm`、`FOS = 7.01`（收敛 `0.54%`） |
| [`parts/FEA_CarSling.SLDPRT`](./parts/FEA_CarSling.SLDPRT) | `baseline`（圣维南 `75 mm` `R30` 颈部龙门架） | `ASTM A36 Steel` ($S_y=250\text{ MPa}$) | `419.78` | `1422 × 2650 × 140` | `LC-2A` 125% 悬吊 / `LC-2B` 2.5g 冲击 | `34.49 MPa`、`0.8985 mm`、`FOS = 7.25`（收敛 `1.62%/3.80%`） |
| [`parts/FEA_SafetyGearBody.SLDPRT`](./parts/FEA_SafetyGearBody.SLDPRT) | `baseline`（`R15` 半圆钳口锻造 C 型钳体） | `Alloy Steel` ($S_y=620.42\text{ MPa}$) | `8.47` | `103 × 180 × 96` | `LC-3A` 单侧 2.5g 夹轨制动冲击 | `152.61 MPa`、`0.1112 mm`、`FOS = 4.07`（收敛 `2.21%`） |

## 脚本与目录说明

- `parts/`：3 个带终态细网格静力学算例的 `.SLDPRT` 源文件（`.CWR` / `.gsz` / `.GVL` / `PerformanceLog.txt` 等求解缓存按 `.gitignore` 规则不入库）。
- `renders/`：14 张高清 Von Mises 应力与 URES 合位移云图（含 `FEA_TractionBedframe` 优化前后对比 8 张、`FEA_CarSling` 4 张、`FEA_SafetyGearBody` 2 张）。
- `scripts/`：
  - [`build_fea_parts.py`](./scripts/build_fea_parts.py)：读取 `specs/dimensions.yaml` 与 `specs/structural-and-print.yaml`，参数化生成单实体 `baseline` / `reinforced` 零件并校核实体数、包围盒、材料与质量；
  - [`run_fea_studies.py`](./scripts/run_fea_studies.py)：自动驱动 SOLIDWORKS 2026 Simulation (`cosworks`) 执行全部 5 工况的粗/细两档网格划分、静力学求解、逐面反力平衡校核（`< 0.02%`）、不达标自动触发结构加强闭环及高清云图导出。

## 本地复现方式（确保 SOLIDWORKS 2026 + Simulation 已启动且无模态弹窗）

```powershell
# 1. 单独构建 3 个初始构型或加强构型单实体零件
.venv\Scripts\python.exe cad\fea\scripts\build_fea_parts.py --variant baseline

# 2. 一键执行全套 3 件 × 5 工况粗/细网格收敛求解、优化闭环与云图导出
.venv\Scripts\python.exe -u cad\fea\scripts\run_fea_studies.py

# 3. 按单件复现（例如单独复验曳引底座优化闭环）
.venv\Scripts\python.exe -u cad\fea\scripts\run_fea_studies.py --part traction_bedframe
```
