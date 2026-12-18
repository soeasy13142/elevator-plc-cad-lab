# Eval-02：SolidWorks 装配体建模与 L2 仿真联动可行性评估

> 状态：**已完成实测**（实测日期：2026-12-18）
> 复现脚本：[`eval02_build_probe_assembly.py`](./scripts/eval02_build_probe_assembly.py)、[`eval02_sw_com_bench.py`](./scripts/eval02_sw_com_bench.py)
> 临时二进制探针路径（仓库外）：`C:\Users\V_qiz\Downloads\elevator-phase0-probes\sw-probe\`

## 1. 实测环境记录

| 项目 | 实测值 |
| --- | --- |
| SolidWorks 版本与附加模块 | `SOLIDWORKS 2026 SP05.4`（`34.5.4.802`）；本机具备 **SolidWorks Motion**（`cmotionsw.dll` 通过 `LoadAddIn` 返回 `0` 加载成功，支持 `Animation` / `Basic Motion` / `SolidWorks Motion` 三种算例类型）及 Simulation 目录 |
| MCP Server 与运行时 | `solidworks`（COM + `execute_python`，内嵌 `Python 3.11.15` + `pywin32`） |
| 使用模板 | `gb_part.prtdot`、`gb_assembly.asmdot`（**注意**：系统默认装配体模板指向了 `MBD\assembly 0250mm and smaller.asmdot`，显式指定 `gb_assembly.asmdot` 可避免大尺度 MBD 模板隐患） |
| 实测日期 | `2026-12-18` |
| 全程人工介入次数 | **0 次**（无模板弹窗、无许可阻塞、无 COM 崩溃） |

---

## 2. 能力边界实测矩阵

| 评估维度 | 结论（`✅ / ⚠️ / ❌`） | 实测数据与避坑记录 |
| --- | --- | --- |
| **1. 参数化零件批量生成（1:1 尺寸，如 3000 mm 层高）** | ✅ 可用 | 生成 4 个 1:1 探针零件均一次通过（实体数均为 1，包围盒精确到 `0.00 mm`）：<br>- `Shaft_Probe.SLDPRT`：`2000 × 16500 × 2000 mm`（`3228.4 ms`）<br>- `Car_Probe.SLDPRT`：`1400 × 2300 × 1400 mm`（`2759.7 ms`）<br>- `DoorLeft_Probe.SLDPRT` / `DoorRight_Probe.SLDPRT`：`450 × 2100 × 40 mm`（`2735.1 ms` / `2767.1 ms`）<br>16.5 m 总高在毫米单位下草图、拉伸与缩放正常无裁剪异常。 |
| **2. 装配体自动插入零部件与机械配合（Mate）** | ✅ 可用 | 4 个零部件插入 + 9 个基准面配合（`Car_X_Center`/`Car_Z_Center`/`Car_Y_Dist` 及双门各 3 个配合）全部成功（`err=1` 即 `swAddMateError_NoError`，总装配+保存耗时 `5940.9 ms`）。<br>**关键避坑**：<br>① `AddComponent5` 按包围盒中心放置零件（井道需置于 `Y=8.25 m` 才使 1F 井道底与世界 `Y=0` 对齐）；<br>② `AddMate5` 必须传满 **15 个参数**且末参 `ErrorStatus` 为 `VT_BYREF \| VT_I4`；<br>③ 距离配合的 `Flip` 方向必须通过世界包围盒实测校验。 |
| **3. SolidWorks Motion 运动算例（L1 交付）** | ⚠️ 受限（COM 可控框架，关键帧/马达建议结合 GUI 核验） | `LoadAddIn(cmotionsw.dll)` 返回 `0` 成功；`ModelDocExtension.GetMotionStudyManager` 必须通过底层 `_oleobj_.Invoke(DISPID=140, DISPATCH_METHOD, True)` 获取（直接属性访问会因 `DISPATCH_PROPERTYGET` 报 `找不到成员`）。已实测获取 `运动算例 1` 并成功切换 `StudyType = 1 (Animation) / 2 (BasicMotion) / 4 (SolidWorksMotion)`，`Play`/`Calculate`/`SaveToAVI`/`CreateFeature` 均暴露 DISPID；但直接修改配合 `SystemValue` 不会自动写入关键帧（`Duration` 保持 `0.0 s`），L1 演示需用 `CreateFeature` 线性马达或配合 GUI 录关键帧导出视频。 |
| **4. COM 实时/步进更新配合尺寸（L2 首选路线）** | ✅ **远超门槛** | 50 步连续轨迹压测（1F `1 mm` → 5F `12000 mm` + 开门 `2→450 mm` + 关门 `450→2 mm`）实测零报错、零弹窗：<br>- **`EditRebuild3`**：单步均值 **`71.26 ms`**（中位 `69.53 ms`，P95 `76.69 ms`，最大 `172.52 ms`），含校验点读取有效刷新率 **`12.94 FPS`**（纯重建约 **`14.0 FPS`**）；<br>- **`ForceRebuild3(False)`**：单步均值 **`106.16 ms`**（P95 `113.72 ms`），有效 **`8.94 FPS`**；<br>- 零距离边界检查通过：`Car_Y_Dist = 0.0 mm` 回到 `500.0 mm` 无配合翻转。 |
| **5. 干涉检查与几何真值校验** | ✅ 可用 | 实测 `InterferenceDetectionManager` 3 组位姿（含故意撞墙负对照）：<br>- `1F 全关 (Y=0, D=2mm)`：`0` 处干涉（`923.3 ms`）；<br>- `5F 全开 (Y=12000, D=450mm)`：`0` 处干涉（`976.4 ms`）；<br>- **故意碰撞对照 (`Y=12000, D=500mm`，门外沿超出井道内壁 30 mm)**：精准检出 **`2` 处干涉**，体积 **`[2520000.0, 2520000.0] mm³`**（理论值 `30×40×2100 = 2,520,000 mm³`，误差 `0.00%`，`982.2 ms`）。 |
| **6. 导出轻量化 3D 网格供外部视图联动（L2 备选路线）** | ✅ 可用 | 装配体导出实测：<br>- **STL**（`102.0 ms`）：自动按零部件分拆为 4 个独立 `.STL`（`Shaft` `1.45 KB`、`Car`/`DoorL`/`DoorR` 各 `0.67 KB`），天然适配按运动体分组驱动；<br>- **GLB**（`75.1 ms`，`13.23 KB`）：SolidWorks 2026 原生支持直接导出二进制 `.glb`；<br>- **STEP**（`225.5 ms`，`84.53 KB`）：完整导出。<br>**避坑**：若零件已被打开的装配体引用，`OpenDoc` 不会自动切换激活窗口，单独导出零件前需先 `ActivateDoc`。 |

---

## 3. L2 实时驱动门控判据与实测基准数据

基准场景：最小探针装配体（4 零部件、9 配合，1:1 真实 16.5 m 井道尺度），连续执行 50 步位置更新（30 步 1F→5F 升降 + 10 步开门 + 10 步关门），并在第 `0 / 29 / 39 / 49` 步校验各零件世界包围盒真值。

- **首选路线门控门槛**：无 COM 崩溃、无弹窗阻塞、有效刷新率 ≥ `2–5 Hz`（单步耗时 ≤ `300–500 ms`）。
- **实测结果**：**强通过**（最小探针 `EditRebuild3` 达到 **`12.94 FPS` / `71.26 ms`**，超出门槛下限 **2.5–6 倍**）。

### 实测基准数据

| 场景 | 零部件数 | 重建模式 | 单步均值 / P95 / 最大 (ms) | 实测有效 FPS | 稳定性 |
| --- | --- | --- | --- | --- | --- |
| 最小探针装配体（井道+轿厢+双门） | 4 | `EditRebuild3` | `71.26 / 76.69 / 172.52` | **`12.94 FPS`** | 50/50 步零异常、零弹窗、零翻转 |
| 最小探针装配体（井道+轿厢+双门） | 4 | `ForceRebuild3(False)` | `106.16 / 113.72 / 119.27` | `8.94 FPS` | 50/50 步零异常、零弹窗、零翻转 |
| 预期完整五层电梯装配体估算（静态结构合并子装配/轻化，仅驱动轿厢+对重+活跃层门） | ~15–25 | `EditRebuild3`（按部件复杂度预留 2–4× 余量） | 估算 `150–300 ms` | 估算 `3–6 FPS` | **仍落在纯 SW COM 达标区间**；且原生 `.glb`/分件 `.STL` 导出已验证畅通，保留随时无缝增配轻量 3D 视图的退路 |

#### 关键位姿世界包围盒实测真值（验证几何确实运动）

| 检查点 | `Car_Probe-1` Y 范围 (mm) | `DoorLeft_Probe-1` X 范围 (mm) | `DoorRight_Probe-1` X 范围 (mm) |
| --- | --- | --- | --- |
| `step_0`（1F 关门） | `[1.0, 2301.0]` | `[-452.0, -2.0]` | `[2.0, 452.0]` |
| `step_29`（5F 关门） | `[12000.0, 14300.0]` | `[-452.0, -2.0]` | `[2.0, 452.0]` |
| `step_39`（5F 全开，净宽 900 mm） | `[12000.0, 14300.0]` | `[-900.0, -450.0]` | `[450.0, 900.0]` |
| `step_49`（5F 复关） | `[12000.0, 14300.0]` | `[-452.0, -2.0]` | `[2.0, 452.0]` |

---

## 4. 综合结论与推荐（输入 ADR-0003）

- **L1 装配与 Motion 方案**：
  - 采用 **1:1 真实工程比例 + 参数化 Python COM 脚本构建**，所有关键运动副优先采用**基准面-基准面配合（Plane-to-Plane Mates）**以彻底消除拓扑面命名漂移；静态井道骨架与导轨尽量封装为轻量子装配以降低重建开销；
  - L1 运动验证除 COM 脚本驱动录制外，可结合已验证可用的 SolidWorks Motion（`Animation` / `Basic Motion`）制作完整“上行→平层→开门→关门”演示。
- **L2 3D 驱动最终路线推荐**：
  - **首选并维持纯 SolidWorks COM 步进/实时驱动**（基于 `EditRebuild3`，预计完整装配体仍可保持 `3–6 FPS` 可视联动）；
  - 同时保留 **“SolidWorks 原生导出 `.glb` / 分件 `.STL` + 轻量 3D 视图”** 作为已验证可用的低风险备选方案（若 Phase 1 完整五层装配体在实测中 `EditRebuild3` 超过 `500 ms`，再按门控触发切换）。
- **需在 Phase 1 沉淀至 `.agents/skills/` 的实测 COM 避坑清单**：
  1. **pywin32 晚绑定无参方法变属性**：`sw.RevisionNumber`、`sw.GetDocumentCount`、`sw.GetExecutablePath`、`asm.EditRebuild3` 在晚绑定下不可加 `()`，需用 `callable()` 兼容封装。
  2. **`SelectByID2` 空对象参数**：第 8 参 `Callout` 传 `None` 报类型不匹配，须传 `VARIANT(VT_DISPATCH, None)`。
  3. **`AddMate5` 完整签名**：须传满 **15 个参数**，末参 `ErrorStatus` 须为 `VARIANT(VT_BYREF | VT_I4, 0)`，成功返回 `1`（`swAddMateError_NoError`）。
  4. **中文模板基准面动态发现**：勿硬编码 `"Top Plane"`，应遍历 `FirstFeature` 筛 `RefPlane` 获取 `[前视基准面, 上视基准面, 右视基准面]`；装配模板显式使用 `gb_assembly.asmdot` 避开 `MBD\assembly 0250mm and smaller.asmdot`。
  5. **`AddComponent5` 放置中心与 `Flip` 校核**：零件按包围盒中心放置；创建距离配合后必须读取 `comp.GetBox(False, False)` 校验运动正负方向。
  6. **`GetMotionStudyManager` 强制 `DISPATCH_METHOD`**：晚绑定属性访问报 `找不到成员`，须通过 `ext._oleobj_.Invoke(dispid, 0, DISPATCH_METHOD, True)` 调用。
  7. **`Save3` vs `SaveAs3`**：`Save3` 需 ByRef 错误/警告参数，无痛静默保存优先使用 `SaveAs3(path, 0, 1)`。
