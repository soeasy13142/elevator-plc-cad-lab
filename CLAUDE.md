# CLAUDE.md

@AGENTS.md

## Claude Code 补充说明

- 澄清需求或呈现多方案取舍时，优先使用 `AskUserQuestion` 工具，并将推荐方案置顶。
- 如需在本仓库根目录以项目级方式注册 MCP，可复制 `.mcp.json.example` 为 `.mcp.json`（已被 `.gitignore` 忽略）并填入本机绝对路径；若已在用户级 `~/.claude.json` 注册对应 MCP，则直接复用。
- Phase 0 定案并引入 `.agents/skills/` 后，Claude Code 不会自动发现该目录，进入对应领域任务前请按 `AGENTS.md` 指针主动读取相关 `SKILL.md`。
