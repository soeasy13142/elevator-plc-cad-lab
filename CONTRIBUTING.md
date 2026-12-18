# 贡献与协作指南（Contributing）

感谢关注 `elevator-plc-cad-lab`！本项目是一个以**真实工程实测与可复现过程**为核心的开源实验仓库（PLC × SolidWorks × MCP），欢迎提交 Issue 讨论技术方案、反馈复现问题或贡献 PR。

## 协作前必读

1. **多 Agent 与工程规范**：先阅读 [`AGENTS.md`](./AGENTS.md)，了解契约优先（`specs/`）、Phase 0→3 阶段门控与外部 MCP 工具链边界。
2. **细粒度提交与二进制规则**：提交代码或模型前，请遵守 [`GIT.md`](./GIT.md) 的原子提交格式与二进制资产入库规则。
3. **架构决策上下文**：重大设计取舍见 [`docs/adr/`](./docs/adr/README.md)。

## 改动流程建议

### 1. 跨领域参数变更（契约优先）

涉及楼层标高、井道尺寸、门行程、状态编码或 I/O 点位的改动：
- 先更新 `specs/` 下的唯一真源契约并单独提交（`feat(spec): ...` 或 `fix(spec): ...`）；
- 再分别同步下游 `plc/`、`cad/`、`bridge/` 的实现并附上实测校验依据。

### 2. 二进制工程文件提交（`.SLDPRT` / `.SLDASM` / `.gxw`）

- 禁止提交可重建导出物（`.STL` / `.3MF` / `.OBJ`）、IDE 临时锁文件或编译缓存（见 [`.gitignore`](./.gitignore)）；
- 任何涉及二进制 CAD / PLC 文件的提交，必须在 **commit body** 与 **PR 描述**中写明修改了哪些特征/配合/程序块、修改原因及校验结果（如 `0 Error / 0 Warning`、实体数与干涉检查结果）。

### 3. 本地敏感配置隔离

- 请勿提交 `.mcp.json`、`.env` 或包含本机绝对路径/凭据的配置文件；新增外部 MCP 接入说明请更新 [`.mcp.json.example`](./.mcp.json.example) 与 [`docs/environment.md`](./docs/environment.md)。

## 反馈与讨论

- 发现文档错误、复现问题或实测差异，请使用对应 Issue 模板提交；
- 欢迎在 Issue 中分享不同版本 SolidWorks、GX Works2 或 TIA Portal / PLCSIM 的实测兼容性数据。
