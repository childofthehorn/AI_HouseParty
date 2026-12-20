---
name: qwen-code-reads-agents-md-and-claude-style-agents
description: Qwen Code reads QWEN.md and AGENTS.md, supports @imports, and accepts Claude-style agent files
metadata:
  type: reference
  updated: 2026-12-20
  source: qwenlm.github.io/qwen-code-docs, 2026-12-20
---
Qwen Code loads `QWEN.md` (user and project) and `AGENTS.md`, supports `@path` imports, and reads subagents from `.qwen/agents/*.md` with `model: inherit | fast | <id> | <authType:id>`. It also parses Claude fields (`permissionMode`, `maxTurns`, `color`, `mcpServers`, `hooks`). Its auto-memory is per-user under `~/.qwen/projects/<workspace>/memory/`, not in the repo.

**Why:** anything it learns in its own memory is invisible to other runtimes.

**How to apply:** write shared lessons with `memctl.py add` (or a result packet's proposed memory), not `/remember`. Qwen models can also be driven from Claude Code through DashScope's Anthropic-compatible endpoint; each endpoint must pair with its own key type or you get a 401.
