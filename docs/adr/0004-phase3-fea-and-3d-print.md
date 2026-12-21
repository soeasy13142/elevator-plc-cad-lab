# ADR-0004：Phase 3（L3）双轨隔离架构——SolidWorks Simulation FEA 闭环与 1:25 缩比 FDM 打印方案

- **状态**：已采纳
- **日期**：2026-12-21
- **关联文档**：`specs/structural-and-print.yaml`、`specs/dimensions.yaml`、`docs/adr/0001-project-scope-and-architecture.md`、`docs/adr/0003-solidworks-assembly-and-l2-drive.md`

## 背景与问题

Phase 1 与 Phase 2 已完成五层电梯的西门子 S7-1500 全集选+五项安全控制程序、1:1 SolidWorks 21 实例参数化装配体以及 `L2-01 ~ L2-06` 真机实时联合仿真闭环（11 处世界坐标最大误差 `0.005 mm`，`4.28–4.58 FPS`）。进入 **Phase 3（L3 扩展）** 前，对本机环境与既有 CAD 资产的实测审计暴露出三个关键约束：

1. **本机 SolidWorks Simulation 许可就绪**：`SOLIDWORKS 2026 SP05.4` 的 `cosworks.dll` 已通过 `sim_status` 实测加载成功（`addin_loaded: true`），材料库包含精确的 `ASTM A36 Steel`（$S_y = 250\text{ MPa}$）与 `Alloy Steel`（$S_y = 620.422\text{ MPa}$）。
2. **既有 L1/L2 多体零件不可直接用于高质量 FEA 或等比缩放打印**：
   - `cad/parts/TractionBase.SLDPRT`（32 实体，合并了电机、PLC 电控柜与 17.7 m 限速器绳）和 `cad/parts/CarFrame.SLDPRT`（43 实体，含装饰按钮与 `0.5–1.0 mm` 色彩分离缝）是为 L2 帧率与分色视觉优化的运动学模型，直接划分体网格会因分离缝和细长非承力件导致接触失真或奇异；
   - 1:1 装配体全高约 `18.25 m`，若直接等比缩放到 `1:25` 桌面 FDM 打印，原本 `10 mm` 钢丝绳、`2 mm` 门缝与 `5 mm` 导轨间隙会缩至 `0.08–0.40 mm` 而无法成型。
3. **跨轨协同风险**：若在同一批交付中混改既有 `cad/parts/` 或并行混合 FEA 与 3D 打印验证，容易破坏已冻结的 L2 零干涉/帧率基线并拉长验收反馈环。

## 备选方案

1. **方案 A（采纳）：双轨串行（Phase 3A FEA → 门控确认 → Phase 3B 缩比 FDM 打印）+ 物理目录隔离（`cad/fea/` 与 `cad/print3d/`），共享 `specs/` v1.2.0 唯一契约真源**
   - **优点**：
     - 严格冻结已验收的 `cad/parts/` 与 `cad/assemblies/`，L2 联合仿真基线零回归风险；
     - 3A 专用单实体结构件可施加真实工程倒圆角与受载/支承垫面，彻底消除人工尖角应力奇异，支持真正的粗/细网格收敛校核（`<= 5%`）与结构加筋优化闭环；
     - 3B 面向 `256×256×256 mm` 桌面 FDM 做 DFM 重构（最小壁厚 `≥ 1.6 mm`、滑动间隙 `0.4 mm`、定位榫槽 + `M3` 螺丝），确保可真实打印与手摇运转；
     - 分阶段验收降低单次变更风险。
   - **缺点与权衡**：需为 3A 与 3B 分别维护独立的参数化 COM 构建脚本，但均由 `specs/dimensions.yaml` + `specs/structural-and-print.yaml` 派生，保证尺寸与载荷一致性。
2. **方案 B（否决）：在现有 `cad/parts/*.SLDPRT` 中新增 `FEA` / `Print` 多配置（Configuration）**
   - **缺点**：会膨胀已冻结的 L2 零件体积、增加重建风险，且 `TractionBase` 中将电控柜/限速器与底座混编的多体特征树不适合与单实体 FEA 结构特征共用。
3. **方案 C（否决）：仅做轻量原型脚本，跳过契约升级与网格收敛/优化闭环**
   - **缺点**：与本项目“契约优先、实测取证、如实记录能力边界”的公开工程实验定位不符，且单档粗网格无法识别应力奇异或虚假收敛。

## 决策结论

1. **目录与资产隔离策略**：
   - 保持 `cad/parts/` 与 `cad/assemblies/` 严格只读冻结；
   - 新增 `specs/structural-and-print.yaml`（契约升版至 `v1.2.0`，向下兼容 `v1.1.0`）；
   - Phase 3A 产物统一置于 `cad/fea/`（参数化单实体结构件 `.SLDPRT`、自动化构建/求解脚本、应力/位移/FOS 云图 `.png`）；
   - Phase 3B 产物统一置于 `cad/print3d/`（`1:25` 模块化可打印零件/装配体 `.SLDPRT`/`.SLDASM`、公差测试片、DFM 校验与 `.STL`/`.3MF` 导出脚本、组装渲染图）；
   - 沿用 `GIT.md` 与 `.gitignore` 规则：`.SLDPRT`/`.SLDASM`/`.png` 入库，`.STL`/`.3MF` 与 Simulation 求解缓存（`.CWR`/`.CWB`/`.FLD`/`.RES` 等）在本地生成校验但不入库。
2. **Phase 3A（FEA 静力学闭环）工程基准与门控**：
   - 依据既有轿厢净面积 `1.6764 m²` 对标 GB 7588 / EN 81-20 锁定 **`800 kg` 额定载重（10 人）**、**`1000 kg` 轿厢自重**、**`0.5` 平衡系数（对重 `1400 kg`）** 与 **`450 kg` 主机总成**；
   - 分析核心 3 件套：
     1. `FEA_TractionBedframe.SLDPRT`（`ASTM A36 Steel`，$S_y = 250\text{ MPa}$）：`LC-1A` 满载静载 + `LC-1B` `125%` 超载试验（基于真实曳引轮-导向轮包角几何解析分配受力）；
     2. `FEA_CarSling.SLDPRT`（`ASTM A36 Steel`，$S_y = 250\text{ MPa}$）：`LC-2A` `125%` 超载悬吊 + `LC-2B` `2.5g` 安全钳制停冲击；
     3. `FEA_SafetyGearBody.SLDPRT`（`Alloy Steel`，$S_y = 620.422\text{ MPa}$）：`LC-3A` 单侧 `2.5g` 紧急制停竖向制动力（`22.07 kN`）+ 钳口夹紧撑开载荷（`44.15 kN`）。
   - **量化门控**：静载/`125%` 超载要求 $\text{FOS} \ge 3.0$ 且 $\delta_{\max} \le L/1000$；`2.5g` 冲击要求 $\text{FOS} \ge 1.5$；粗/细两档网格（尺寸减半）最大 Von Mises 应力偏差 $\le 5\%$；初始构型未达标者自动执行参数化加筋/加厚并记录优化前后闭环对比。
3. **Phase 3B（缩比 3D 打印）工程基准（3A 门控通过并经用户确认后实施）**：
   - 面向主流桌面 FDM（`256×256×256 mm`、`0.4 mm` 喷嘴、PLA/PETG、免/少支撑），采用 **`1:25` 开放式五层模块化拼接**（`96 × 80 × 730 mm`，5 段 `120 mm` 模块）；
   - 采用**极简通用五金混搭**（段间定位榫槽 + `M3` 螺丝/螺母、机房手摇曳引轮 + `Ø0.8–1.0 mm` 尼龙线驱动轿厢/对重反行），轿门与全部 5 层厅门可手动推拉（最小壁厚 `≥ 1.6 mm`、滑动间隙 `0.4 mm`），配套独立打印公差校准片与完整 DFM/装床自动化校验。

## 影响与后续动作

- 立即启动 **Phase 3A**：先做 SolidWorks 2026 Simulation COM API 探针校验，随后编写 `cad/fea/scripts/` 实现 3 件套参数化建模、自动化求解、网格收敛校核与优化闭环，并输出 `docs/eval/phase3a-fea-report.md` 经用户确认后推进 **Phase 3B**。
