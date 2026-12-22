# Phase 3A（L3）SolidWorks Simulation 关键受力件静力学 FEA 实测验收报告

- **验收日期**：2026-12-22
- **软件环境**：`SOLIDWORKS Design Premium 2026 SP5.4`（`34.5.4`）+ `SOLIDWORKS Simulation`（`cosworks.dll`）+ `Python 3.11.15` (`pywin32`)
- **契约真源**：[`specs/dimensions.yaml`](../../specs/dimensions.yaml)（`v1.1.0`）+ [`specs/structural-and-print.yaml`](../../specs/structural-and-print.yaml)（`v1.2.0`）
- **关联决策**：[`ADR-0004`](../adr/0004-phase3-fea-and-3d-print.md)
- **自动化脚本**：[`cad/fea/scripts/build_fea_parts.py`](../../cad/fea/scripts/build_fea_parts.py)、[`cad/fea/scripts/run_fea_studies.py`](../../cad/fea/scripts/run_fea_studies.py)
- **验收结论**：**✅ ALL PASS（3 件核心受力结构 × 5 大工况全部通过强度、刚度、反力平衡与粗/细网格收敛门控）**

---

## 1. 工程载荷与力学模型推导（对标 GB 7588 / EN 81-20）

根据已冻结的 `specs/dimensions.yaml`，轿厢外尺寸 `1350 × 1400 mm`、壁厚 `40 mm`，净地坪面积 $A = 1.27 \times 1.32 = 1.6764\text{ m}^2$。对标 GB 7588 / EN 81-20 表 6（$1.66 < A \le 2.00\text{ m}^2$），锁定标准客梯质量与受力基准：

- 额定载重 $Q = 800\text{ kg}$（10 人），轿厢自重 $P = 1000\text{ kg}$，平衡系数 $k = 0.50 \Rightarrow$ 对重 $W = P + kQ = 1400\text{ kg}$；
- 主机+抱闸+Ø600 曳引轮质量 $400\text{ kg}$，Ø400 导向轮总成 $50\text{ kg}$，重力加速度 $g = 9.81\text{ m/s}^2$；
- **曳引机底座真实包角解析力分解**：
  - 曳引轮轴心 $O_1 = (125, 17050)\text{ mm}$（绳节圆半径 $R_1 = 291\text{ mm}$），导向轮轴心 $O_2 = (650, 16650)\text{ mm}$（$R_2 = 191\text{ mm}$），中心距 $d = 660.0\text{ mm}$，外公切绳段倾角 $\theta = -46.01^\circ$（$\sin|\theta| = 0.7195$，$\cos|\theta| = 0.6945$）。
  - 静态抱闸平衡下，两轮间绳张力等于对重侧张力 $T_{\text{cwt}} = 13,734.0\text{ N}$，在底座内部形成自平衡水平拉力 $\pm 9,538.2\text{ N}$；
  - **LC-1A 满载静载**（$T_{\text{car}} = 17,658.0\text{ N}$）：曳引主机支座竖向载荷 $31,463.6\text{ N}$，导向轮支座 $4,342.9\text{ N}$（合计 $35,806.5\text{ N}$）；
  - **LC-1B 125% 超载静载**（$T_{\text{car},125} = 19,620.0\text{ N}$）：曳引主机支座竖向载荷 $33,425.6\text{ N}$，导向轮支座 $4,342.9\text{ N}$（合计 $37,768.5\text{ N}$）。
- **轿厢龙门架**：`LC-2A` 125% 超载悬吊静载 $19,620.0\text{ N}$；`LC-2B` 安全钳 `2.5g` 紧急制停冲击 $2.5(P+Q)g = 44,145.0\text{ N}$。
- **渐进式安全钳钳体**（双侧对称分担）：单侧竖向制动摩擦力 $F_y = 22,072.5\text{ N}$，按钢-钢等效摩擦系数 $\mu = 0.25$ 得导轨两侧法向撑开夹紧力 $F_n = F_y / (2\mu) = 44,145.0\text{ N}$。

### SolidWorks 2026 材料库精确参数（`solidworks materials.sldmat`）

| 零件 | SolidWorks 材料名 | 屈服强度 $S_y$ (MPa) | 抗拉强度 $S_{ut}$ (MPa) | 弹性模量 $E$ (GPa) | 泊松比 $\nu$ | 密度 $\rho$ ($\text{kg/m}^3$) |
| --- | --- | --- | --- | --- | --- | --- |
| `FEA_TractionBedframe` / `FEA_CarSling` | `ASTM A36 Steel` | `250.0` | `400.0` | `200.0` | `0.26` | `7850` |
| `FEA_SafetyGearBody` | `Alloy Steel` | `620.422` | `723.826` | `210.0` | `0.28` | `7700` |

---

## 2. 悬臂梁解析对照探针（求解器精度标定）

在进入正式电梯零件前，先用 $200 \times 40 \times 40\text{ mm}$ `ASTM A36` 悬臂梁（端部 $-Y$ 剪力 $-10,000\text{ N}$）标定 Python COM 方向载荷与反力平衡链路：

- Timoshenko 梁解析挠度：$\delta = \frac{FL^3}{3EI} + \frac{FL}{\kappa GA} = 0.6250 + 0.0189 = \mathbf{0.6439\text{ mm}}$；
- SolidWorks Simulation COM 实测：`URES = 0.64395 mm`（**与理论误差仅 `0.008%`**），节点反力合计 `Fx = 0.00 N, Fy = +10000.00 N, Fz = 0.00 N`（**反力误差 `0.00 N`**）。

---

## 3. 全量静力学求解、网格收敛与门控验收汇总表（5/5 PASS）

> 门控标准（`specs/structural-and-print.yaml` v1.2.0）：
> - 静载 / 125% 超载：`FOS >= 3.0` 且 `max_disp <= L/1000`（底座 `1.10 mm`、轿架 `1.35 mm`）；
> - 2.5g 安全钳紧急制停冲击：`FOS >= 1.5`；
> - 网格收敛（细网格尺寸 $h/2$ vs 粗网格 $h$）：最大 Von Mises 应力偏差 `<= 5.0%`；
> - 静力反力平衡误差：`<= 0.5%`。

| 零件与构型 | 工况 | 粗/细网格 (mm) | 细网格单元 / 节点数 | 粗网格应力 (MPa) | 细网格应力 (MPa) | 应力收敛偏差 | 最大位移 (mm) / 限值 | 最小 FOS / 门控 | 反力平衡误差 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **曳引底座** (`baseline`, `204.18 kg`) | `LC-1A` 满载 | `24 / 12` | `128,108 / 207,137` | `104.23` | `109.16` | `4.51%` | `1.8312 / 1.10` ❌ | `2.29 / >=3.0` ❌ | `0.0034%` | ❌ **触发优化** |
| **曳引底座** (`baseline`, `204.18 kg`) | `LC-1B` 125%超载 | `24 / 12` | `128,108 / 207,137` | `110.26` | `115.49` | `4.53%` | `1.9273 / 1.10` ❌ | `2.17 / >=3.0` ❌ | `0.0034%` | ❌ **触发优化** |
| **曳引底座** (`reinforced`, `432.36 kg`) | **`LC-1A` 满载** | `24 / 12` | `271,321 / 411,175` | `33.62` | **`33.80`** | **`0.54%`** | **`0.1028 / 1.10`** | **`7.40 / >=3.0`** | **`0.0015%`** | **✅ PASS** |
| **曳引底座** (`reinforced`, `432.36 kg`) | **`LC-1B` 125%超载** | `24 / 12` | `271,321 / 411,175` | `35.48` | **`35.67`** | **`0.54%`** | **`0.1086 / 1.10`** | **`7.01 / >=3.0`** | **`0.0015%`** | **✅ PASS** |
| **轿厢龙门架** (`baseline`, `419.78 kg`) | **`LC-2A` 125%悬吊** | `24 / 12` | `263,555 / 410,630` | `33.48` | **`34.03`** | **`1.62%`** | **`0.8985 / 1.35`** | **`7.35 / >=3.0`** | **`0.0005%`** | **✅ PASS** |
| **轿厢龙门架** (`baseline`, `419.78 kg`) | **`LC-2B` 2.5g冲击** | `24 / 12` | `263,555 / 410,630` | `33.18` | **`34.49`** | **`3.80%`** | **`0.2277 / —`** | **`7.25 / >=1.5`** | **`0.0017%`** | **✅ PASS** |
| **安全钳钳体** (`baseline`, `8.47 kg`) | **`LC-3A` 2.5g夹轨** | `8 / 4` | `134,215 / 194,084` | `149.24` | **`152.61`** | **`2.21%`** | **`0.1112 / —`** | **`4.07 / >=1.5`** | **`0.0102%`** | **✅ PASS** |

---

## 4. 关键工程发现与优化闭环分析

### 4.1 曳引承重底座：平板失稳超挠 → 纵横加筋箱梁优化闭环
- **问题定位**：初始 `20 mm` 平板开双过绳孔构型（`204.18 kg`）在 `1130 mm` 净跨距与 `37.77 kN`（125% 超载）作用下，截面抗弯惯性矩不足，且两处过绳槽削弱了跨中有效宽度，导致 `LC-1B` 跨中挠度高达 **`1.9273 mm`**（超出 `L/1000 = 1.10 mm` 达 `75.2%`），过绳孔与支脚过渡处峰值应力 `115.49 MPa`（`FOS = 2.17 < 3.0`）。
- **结构优化措施**（`reinforced`，`432.36 kg`）：不侵占主机/曳引轮/导向轮与过绳孔包络，将基板微增至 `28 mm`，并在前后边缘增设全跨 `130 mm` 高主纵梁（`Z ∈ [-590,-530]`、`[+160,+192]`）、跨中横向隔板（`X ∈ [+360,+440]`）及板下纵龙骨（`Y ∈ [-65,0]`）。
- **量化收益（`LC-1B`）**：
  - 最大 Von Mises 应力：`115.49 → 35.67 MPa`（**降低 `69.1%`**）；
  - 最大合位移：`1.9273 → 0.1086 mm`（**降低 `94.4%`，刚度提升 `17.7×`**）；
  - 最小安全系数：`2.17 → 7.01`（**提升 `3.23×`**）；
  - 网格收敛偏差：`4.53% → 0.54%`（极度稳定）。
- **优化前后实测云图对比**：
  - 优化前：[`traction_bedframe_lc1b_baseline_stress.png`](../../cad/fea/renders/traction_bedframe_lc1b_baseline_stress.png) / [`traction_bedframe_lc1b_baseline_disp.png`](../../cad/fea/renders/traction_bedframe_lc1b_baseline_disp.png)
  - 优化后：[`traction_bedframe_lc1b_reinforced_stress.png`](../../cad/fea/renders/traction_bedframe_lc1b_reinforced_stress.png) / [`traction_bedframe_lc1b_reinforced_disp.png`](../../cad/fea/renders/traction_bedframe_lc1b_reinforced_disp.png)

### 4.2 轿厢龙门承重架：圣维南原理消除边界奇异点的三阶段实测
本件的网格收敛迭代暴露并实测验证了线性弹性有限元中最经典的**固定边界奇异点**演化规律（`LC-2A` 125% 超载悬吊）：

| 几何过渡迭代 | 粗网格应力 (MPa) | 细网格应力 (MPa) | 收敛偏差 | 物理成因诊断 |
| --- | --- | --- | --- | --- |
| 迭代 1：直接 `90°` 凸台绳头板（高 `20 mm`） | `49.66` | `61.57` | `19.35%` ❌ | 刚性固定端直接压在 `90°` 折角受弯翼缘上，触发 Williams 尖角奇异 |
| 迭代 2：浅层 `26.6°` 缓坡绳头板（高 `24 mm`） | `35.90` | `40.75` | `11.91%` ❌ | 固定边界 $u=0$ 仍紧贴受弯翼缘，存在 Bogy 固定-自由边界奇异（$\sigma \propto r^{-0.22}$） |
| **迭代 3：圣维南 `75 mm` 高悬吊颈部 + `R30` 相切圆角** | **`33.48`** | **`34.03`** | **`1.62%` ✅** | 固定端隔离至纯轴向受拉区（`< 2 MPa`），真实弯曲峰值对称落在双侧 `R30` 光滑圆角根部 |

同理，底部双侧安全钳支腿引入 `75 mm` 高 + `R30` 相切圆角后，`LC-2B`（`2.5g` 冲击 `44.15 kN`）收敛偏差由 `17.14%` 骤降至 **`3.80%`**（`34.49 MPa`、`FOS = 7.25`、反力误差 `0.0017%`）。
- 实测云图：[`car_sling_lc2a_baseline_stress.png`](../../cad/fea/renders/car_sling_lc2a_baseline_stress.png)、[`car_sling_lc2a_baseline_disp.png`](../../cad/fea/renders/car_sling_lc2a_baseline_disp.png)、[`car_sling_lc2b_baseline_stress.png`](../../cad/fea/renders/car_sling_lc2b_baseline_stress.png)、[`car_sling_lc2b_baseline_disp.png`](../../cad/fea/renders/car_sling_lc2b_baseline_disp.png)。

### 4.3 渐进式安全钳钳体：`R15` 半圆钳口抗 `2.5g` 夹轨冲击
- 在紧凑 `103 × 180 × 96 mm`（`8.47 kg`，完全落入 Phase 1/2 `CarFrame.SLDPRT` 安全钳包络）内，以 `R15 mm` 整半圆平滑喉根连接双钳臂并采用 `Alloy Steel`（$S_y = 620.422\text{ MPa}$）；
- 承受对称 `44.15 kN` 钳口撑开法向力与 `22.07 kN` 向上制动切向力后，钳口弹性张开 `0.1112 mm`，喉根峰值 Von Mises 应力 `152.61 MPa`（`FOS = 4.07 >= 1.5`），粗/细网格（`8 → 4 mm`，`134,215` 单元）收敛偏差仅 **`2.21%`**。
- 实测云图：[`safety_gear_body_lc3a_baseline_stress.png`](../../cad/fea/renders/safety_gear_body_lc3a_baseline_stress.png)、[`safety_gear_body_lc3a_baseline_disp.png`](../../cad/fea/renders/safety_gear_body_lc3a_baseline_disp.png)。

---

## 5. SolidWorks 2026 Simulation COM 实战踩坑沉淀

以下 6 条实机踩坑已同步固化至 [`.agents/skills/solidworks-elevator-com/SKILL.md`](../../.agents/skills/solidworks-elevator-com/SKILL.md)：

1. **禁止重复调用 `LoadAddIn(cosworks.dll)`**：插件已加载时再次调用 `LoadAddIn` 会返回 `-1` 并破坏/卸载对象句柄，导致后续 `GetAddInObject("SldWorks.Simulation")` 返回 `None`；务必先 `GetAddInObject` 判空后再按需 `LoadAddIn`。
2. **`cosworks` 无运行期 `ITypeInfo` 导致晚绑定属性报错**：`CosmosWorks`、`ActiveDoc`、`StudyManager`、`Mesh`、`Results`、`NodeCount` 等属性直接走 `win32com.client.dynamic` 会按 `DISPATCH_METHOD` 分派报 `找不到成员`，必须封装显式 `DISPATCH_PROPERTYGET` / `DISPATCH_PROPERTYPUT` / `DISPATCH_METHOD`。
3. **`AddRestraint` / `AddForce` 严格的 SAFEARRAY 与空指针类型**：面数组 `DispArray` 必须为 `VARIANT(VT_ARRAY | VT_VARIANT, faces)`（传 `VT_ARRAY | VT_DISPATCH` 会触发 `RPC_E_SERVERFAULT`）；空 `RefGeom`/`DispPlane` 必须为 `VARIANT(VT_DISPATCH, None)`（传 Python `None` 报类型不匹配）。
4. **`GetReactionForcesAndMomentsWithSelections` 多面崩溃陷阱**：单次传入 `>= 2` 个面会导致 `cosworks.dll` 进程崩溃（`RPC_S_CALL_FAILED`），而**逐面单选调用 `[face_i]` 并累加**既可规避崩溃，又比遍历 50 万节点 `GetReactionForcesAndMoments` 快 100 倍以上（`~0.01 s` vs `~3 min`）。
5. **同文件多算例串读防护**：创建新算例后需显式设置 `StudyManager.ActiveStudy`，并在创建细网格算例前删除临时粗网格算例，杜绝 `Results`/`ActivatePlot` 误读旧算例。
6. **禁止在圆角特征与相邻实体的切点处做零重叠拼接**：加强筋若带圆角且与宿主面 `0.0 mm` 齐平相切，会形成零厚度刀刃细长面导致曲率网格划分死循环；加强筋应与宿主实体重叠 `>= 5 mm` 并避免相切细长面。
