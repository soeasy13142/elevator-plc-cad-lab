# specs/ — 机电共享契约目录

本目录是 `elevator-plc-cad-lab` 的**唯一机电规格真源（Single Source of Truth）**，用于避免 PLC 控制程序、SolidWorks 3D 装配体与 L2 联调桥接层各自维护一套尺寸、坐标或点位而发生漂移。

> 当前状态：**v1.2.0 已冻结**（2026-12-21，完全向下兼容 `v1.1.0` 全部 `dimensions.yaml` / `DB100` `84 B` 偏移与 L2 装配体驱动契约，新增 Phase 3 静力学 FEA 载荷/材料/门控与 `1:25` 缩比 3D 打印 DFM 契约 `structural-and-print.yaml`）。所有 `plc/`、`cad/`、`bridge/` 与 `cad/fea/`、`cad/print3d/` 实现均从本目录派生。

## 已冻结的核心契约文件

| 文件 | 职责 | 消费方 |
| --- | --- | --- |
| [`dimensions.yaml`](./dimensions.yaml) | **1:1 真实工程比例**五层侧置对重客梯关键尺寸与运动学参数（层高 `3000 mm`、行程 `12000 mm`、井道净尺寸 `2200×1800 mm`、轿厢 `1350×1400×2300 mm`、中分门 `900×2100 mm`、导轨与曳引轮几何、SolidWorks 驱动配合名与安全硬件包络） | `cad/`（参数化建模与配合）、`plc/`（虚拟井道毫米坐标）、`bridge/`（位移与门开度映射）、`cad/fea/`、`cad/print3d/` |
| [`io-map.md`](./io-map.md) | 逻辑 I/O 与 **`S7-1500` 统一共享数据块 `ElevatorIO_DB`（`DB100`，非优化访问）** 映射表（`Cmd` / `SimSensor` / `Actuator` / `Telemetry` 四区及程序块组织规范） | `plc/`、`bridge/`、`sim/` |
| [`state-machine.md`](./state-machine.md) | 五层电梯全集选控制状态机（`StateCode 0..70` + Tier 2 激活安全态 `90`/`95`/`99`）、调度/消号规则、硬互锁与 16 项验收用例（`TC-01` ~ `TC-16`） | `plc/`、`sim/` |
| [`structural-and-print.yaml`](./structural-and-print.yaml) | **Phase 3（L3）力学与制造契约**（`800 kg` 额定载重 / `1000 kg` 自重 / `0.5` 平衡系数、满载/`125%` 超载/`2.5g` 安全钳冲击力分解、SolidWorks 材料库与 FOS/挠度/收敛门控、`1:25` 桌面 FDM 打印 DFM 规格） | `cad/fea/`、`cad/print3d/`、`tests/` |

## 变更与同步规则

1. **先改契约，再改实现**：任何影响楼层标高、门行程、速度曲线、状态编码或 I/O 定义的改动，必须先在 `specs/` 提交变更，再同步下游 `plc/`、`cad/`、`bridge/`。
2. **坐标单位统一为毫米（mm）与秒（s）**：SolidWorks 装配体与 PLC 位置变量保持 **1:1 毫米对齐**，减少桥接层换算误差。
3. **契约变更留痕**：重大契约调整需配套更新或新增 `docs/adr/` 决策记录。
