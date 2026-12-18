# Eval-01：PLC 平台可行性对比矩阵（GX Works2 vs TIA Portal）

> 状态：**待实测（模板）**。请在 Phase 0 实机验证后填入真实版本、耗时与结果，不要凭推测填写。

## 1. 实测环境记录

| 项目 | 三菱 GX Works2 链路 | 西门子 TIA Portal 链路 |
| --- | --- | --- |
| IDE 与仿真器版本 | `TBD`（已知前期参考：GX Works2 1.635M + GX Simulator2） | `TBD`（本机 TIA Portal / PLCSIM / PLCSIM Advanced 版本） |
| MCP Server | `gxworks-agent` | `tia-portal` |
| 参考目标 CPU | 如 `Q06UDEH` | 如 `S7-1200` / `S7-1500`（`TBD`） |
| 实测日期 | `YYYY-MM-DD` | `YYYY-MM-DD` |

## 2. 核心能力实测矩阵

评分建议：`✅ 可用` / `⚠️ 受限（附绕过成本）` / `❌ 不可用`

| 评估维度 | 权重 | GX Works2 (`gxworks-agent`) | TIA Portal (`tia-portal`) | 实测证据 / 备注 |
| --- | --- | --- | --- | --- |
| **1. 工程新建/打开与结构读取** | 高 | `TBD` | `TBD` | |
| **2. 代码写入（ST/SCL/LD）与修改迭代** | 高 | `TBD` | `TBD` | 关注局部/全局标签、FB/DB 生成完整度 |
| **3. 自动化编译与诊断回读（0 Error 闭环）** | 高 | `TBD` | `TBD` | 记录是否存在激活阻断或需人工点击 |
| **4. 官方仿真器启动与基本运行验证（L1）** | 高 | `TBD` | `TBD` | 是否支持脚本化启动或需人工操作 |
| **5. 外部程序读写运行态变量（L2 核心）** | **关键** | `TBD`（评估 MX Component / SLMP / 只读限制） | `TBD`（评估 PLCSIM Advanced API / OPC UA / NetToPLCsim） | 记录读写延迟（ms）与是否需要额外付费/驱动组件 |
| **6. Git 文本化友好度与可复现性** | 中 | `TBD`（`.gxw` / CSV） | `TBD`（SCL/XML 导出 / `.zap*`） | 公开 GitHub 展示可读性 |
| **7. 复用既有五层电梯规格的迁移成本** | 中 | `TBD`（可直接参考 Q06UDEH 工程） | `TBD`（需按 `specs/` 移植为 SCL/FB） | |

## 3. L2 运行态通信实测记录（最小探针）

最小探针验证内容：外部 Python 脚本向 PLC 仿真器写入 1 个触发位（如模拟 3F 呼梯）并回读 1 个整型位置寄存器（模拟井道坐标 `mm`），连续 20 次采样记录往返耗时与丢包情况。

- **GX Works2 探针结果**：`TBD`
- **TIA Portal 探针结果**：`TBD`
- **备选过渡方案评估**（仅当官方仿真接口缺失本机组件时记录）：`TBD`

## 4. 综合结论与推荐（输入 ADR-0002）

- **推荐主平台**：`TBD`
- **核心理由**：`TBD`
- **已接受的已知局限**：`TBD`
