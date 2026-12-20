---
name: kimi-code-cli-agents-md-no-model-field
description: Kimi Code CLI reads AGENTS.md; agent files have no model field; it has no memory feature; kimi-cli is archived
metadata:
  type: reference
  updated: 2026-12-20
  source: moonshotai.github.io/kimi-code, github.com/MoonshotAI/kimi-cli, 2026-12-20
---
Kimi Code CLI replaces the archived `MoonshotAI/kimi-cli`. It reads `AGENTS.md` (project, `~/.agents/`, `~/.kimi-code/`), loads agents from `.kimi-code/agents/` and `.agents/agents/` (fields: name, description, whenToUse, tools, disallowedTools, subagents), ignores a Claude-style `model:` (set models in `~/.kimi-code/config.toml`), and has no memory feature beyond saved sessions.

**Why:** memory and tier routing cannot ride on the agent file for Kimi.

**How to apply:** give Kimi its context through a packet or the memory indexes imported by `AGENTS.md`; set the model per session. To run Kimi inside Claude Code (`ANTHROPIC_BASE_URL=https://api.moonshot.ai/anthropic`) set every tier variable and `CLAUDE_CODE_SUBAGENT_MODEL`, or subagents fail silently.
