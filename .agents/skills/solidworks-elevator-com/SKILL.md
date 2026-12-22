---
name: solidworks-elevator-com
description: >-
  SolidWorks 2026 Python COM 参数化建模、1:1 电梯装配体构建、基准面配合与实时位置驱动避坑指南。
  在构建或修改 cad/ 下零件、装配体、干涉校验或 L2 COM 驱动脚本前必须遵循。
---

# SolidWorks 2026 Python COM 工程技能（实测沉淀）

本技能沉淀自 `elevator-plc-cad-lab` Phase 0（`Eval-02`）在 **SOLIDWORKS 2026 SP05.4 (`34.5.4`) + Python 3.11 `pywin32`** 下的实机验证，配套唯一尺寸真源 `specs/dimensions.yaml`。

## 1. 坐标系与模板约定

- **坐标系**：SolidWorks 右手坐标系，**`+Y` 竖直向上**（`Y = 0` 对齐 1F 层站地坎），`+X` 向右（右侧布置对重），`+Z` 朝向厅门正面。
- **Top Plane 草图坐标映射**：在 `上视基准面`（Top Plane）草绘时，草图 `X = 模型 X`，但**草图 `Y = -模型 Z`**；所有 COM 长度参数单位一律为 **米（`mm / 1000.0`）**。
- **显式模板路径**：切勿直接依赖 `sw.GetUserPreferenceStringValue(9)`（本机指向了 `MBD\assembly 0250mm and smaller.asmdot`），须显式传入：
  - 零件：`C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot`
  - 装配体：`C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_assembly.asmdot`
- **基准面动态发现**：勿硬编码 `"Front Plane"`/`"Top Plane"`，遍历 `model.FirstFeature` 筛 `GetTypeName2 == "RefPlane"` 获取 `[前视基准面, 上视基准面, 右视基准面]`。

## 2. 经实测验证的 7 条 pywin32 晚绑定 COM 避坑红线

1. **无参方法变属性**：`sw.RevisionNumber`、`sw.GetDocumentCount`、`sw.GetExecutablePath`、`asm.EditRebuild3`、`body.GetBodyBox`、`idm.GetInterferenceCount` 在晚绑定下不可直接加 `()`，统一封装：
   ```python
   def com_get(obj, attr):
       v = getattr(obj, attr)
       return v() if callable(v) else v
   ```
2. **`SelectByID2` 空 Callout 参数**：第 8 参传 Python `None` 报 `类型不匹配`，必须传 `win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)`。
3. **`AddMate5` 完整 15 参数签名**：须传满 15 参，末参 `ErrorStatus` 必须为 `VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)`；返回 `err.value == 1`（`swAddMateError_NoError`）表示无错。
4. **`AddComponent5` 放置中心与 `Flip` 方向校核**：`AddComponent5(..., X, Y, Z)` 按零件**包围盒中心**放置而非零件原点；创建距离/角度配合后**必须读取 `comp.GetBox(False, False)` 核对世界坐标**以确认 `Flip` 正负向正确。
5. **Plane-to-Plane 基准面配合优先**：可动机构全部使用组件基准面（`comp.FeatureByName(plane_name).Select2(append, 1)`）建立配合，彻底消除拓扑面命名漂移；距离配合驱动名严格对齐 `specs/dimensions.yaml` 的 `cad_mate_drivers`。
6. **静默保存用 `SaveAs3`**：`Save3` 需 ByRef 错误/警告参数，无痛静默保存优先用 `model.SaveAs3(path, 0, 1)`（返回 `0` 为成功）。已由打开的装配体引用的零件单独导出前，须先 `sw.ActivateDoc(part_doc.GetTitle)`。
7. **`GetMotionStudyManager` 与 `GetFirstDisplayDimension` 强制方法分派**：在拉伸特征上访问 `GetFirstDisplayDimension` 或在扩展对象上访问 `GetMotionStudyManager` 时，晚绑定直接属性访问会报 `找不到成员`，均须通过底层 `Invoke(..., DISPATCH_METHOD, True)` 调用：
   ```python
   dispid = obj._oleobj_.GetIDsOfNames("GetMotionStudyManager")  # 或 "GetFirstDisplayDimension"
   res = win32com.client.Dispatch(
       obj._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
   )
   ```
8. **新建零件必开 `SketchManager.AddToDB = True`（禁用 GUI 自动捕捉）**：默认 `AddToDB = False` 会让 SolidWorks 自动捕捉引擎吸附精细草图线段（如小尺寸数字笔段、小半径圆弧）导致拓扑变形或拉伸失败；建零件时统一设 `sm.AddToDB = True`、`sm.DisplayWhenAdded = False`，既保几何零畸变又提速 3–5×。
9. **`FeatureCut4` 默认切除方向与 `MidPlane` 防坑**：`FeatureCut4(..., Dir=False)` 在上视/前视基准面上默认沿 **负法向（`-Y` / `-Z`）** 切除，极易切入空气导致孔洞/门洞未贯通；跨板厚切除统一采用 **`T1 = 6`（`swEndCondMidPlane`）** 以中点对称切除，彻底消除方向翻转隐患。
10. **视口显示模式、相机矩阵与 Motion 页签隔离**：
    - `ModelView.DisplayMode = 5` 为带边线上色（`3` 是隐藏线移除 HLR 线框！）；
    - 调整视角可直接改写现有 `view.Orientation3.ArrayData` 与 `view.Translation3.ArrayData`（绕过 `sw.GetMathUtility` 晚绑定分派坑）；
    - `MotionStudy.Activate` 会把 UI 切入运动算例页签并锁定 `t=0` 视口（此时修改距离配合 `SystemValue` + `EditRebuild3` 虽返回 `True` 但零件不动！），COM 位姿步进与录屏须在模型页签下完成；在 L2 桥接层附着已打开装配体时，**务必先通过 `ModelViewManager` 强制调用 `ActivateModelTab` 切回模型页签**：
      ```python
      mvm = asm.ModelViewManager
      dispid = mvm._oleobj_.GetIDsOfNames("ActivateModelTab")
      mvm._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD, True)
      ```
    - **L2 越程故障注入保护**：当 PLC 在 `UseExternalSensor=TRUE` 下测试越程极限（如 `12200 mm` / `-200 mm`）导致对重或轿厢位置越出 `[0, 12000]` 时，COM 驱动写入 `Car_Y_Dist` / `Cwt_Y_Dist` 前必须限幅至 `[0, 12000] mm`，防止负距离触发 SolidWorks 配合方向翻转。
    - 本机 `cmotionsw.dll` 位于 `C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\cmotionsw.dll`。

## 3. 成型验收与性能门控

- **零件校验**：每个 `.SLDPRT` 保存前须检查 `len(model.GetBodies2(0, True)) >= 1` 并核对包围盒尺寸与 `specs/dimensions.yaml` 误差 `<= 0.1 mm`。
- **装配体校验**：在 `1F 关门`、`3F 开门`、`5F 全开` 等关键位姿调用 `InterferenceDetectionManager` 确认 **0 干涉**。
- **L2 驱动性能门控**：实时刷新使用 `EditRebuild3`（快于 `ForceRebuild3` 约 33%）；完整五层装配体需在 50 步压测中守住单步均值 `<= 500 ms`（`>= 2 FPS`），否则按 `ADR-0003` 启用原生 `.glb` / 分件 `.STL` 轻量化 3D 视图退路。

## 4. SolidWorks 2026 Simulation (`cosworks`) COM 实战避坑红线（Phase 3A 实测沉淀）

1. **禁止重复调用 `LoadAddIn(cosworks.dll)`**：插件已加载时再次调用会返回 `-1` 并破坏句柄，导致后续 `GetAddInObject("SldWorks.Simulation")` 返回 `None`。务必先 `sw.GetAddInObject("SldWorks.Simulation")`，仅在返回 `None` 时调用 `sw.LoadAddIn(cosworks_dll)`。
2. **`cosworks` 晚绑定无 `ITypeInfo`，属性读取须强制 `DISPATCH_PROPERTYGET`**：`CosmosWorks`、`ActiveDoc`、`StudyManager`、`LoadsAndRestraintsManager`、`Mesh`、`Results`、`NodeCount`、`ElementCount` 等属性直接走 `getattr(...)()` 会报 `找不到成员`，须用 `_oleobj_.Invoke(dispid, 0, DISPATCH_PROPERTYGET/PUT/METHOD, True, ...)` 封装 `cw_get`/`cw_set`/`cw_call`。
3. **`AddRestraint` / `AddForce` 严格的 VARIANT 类型**：`DispArray` 面数组必须为 `VARIANT(VT_ARRAY | VT_VARIANT, faces)`（传 `VT_ARRAY | VT_DISPATCH` 会触发 `RPC_E_SERVERFAULT`）；空 `RefGeom`/`DispPlane` 必须为 `VARIANT(VT_DISPATCH, None)`（传 Python `None` 报类型不匹配）。
4. **`GetReactionForcesAndMomentsWithSelections` 须逐面单选累加**：单次传入 `>= 2` 个面会触发 `cosworks.dll` 进程崩溃（`RPC_S_CALL_FAILED`）；循环逐面传入 `[face_i]` 并累加 `(Fx, Fy, Fz)` 既零崩溃又比遍历全节点 `GetReactionForcesAndMoments` 快 100 倍以上。
5. **粗/细网格收敛防算例串读**：创建新算例后须显式设 `cw_set(smgr, "ActiveStudy", idx)`，并在建细网格算例前删除临时粗网格算例，同时断言 `fine_nodes > coarse_nodes`。
6. **FEA 几何无奇异与无零厚度细长面原则**：加强筋与宿主实体须重叠 `>= 5 mm`（禁止圆角边沿 `0.0 mm` 齐平相切引发网格器死循环）；固定约束端若紧贴受弯翼缘，须按圣维南原理加设足够高度的过渡颈部与相切圆角（如 `75 mm` + `R30`），否则网格加密会因 Bogy 边界奇异持续发散。
