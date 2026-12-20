---
name: claude-reads-agents-md-only-without-claude-md
description: Claude Code reads AGENTS.md only when no CLAUDE.md exists; a lone CLAUDE.md hides it
metadata:
  type: reference
  updated: 2026-12-20
  source: code.claude.com/docs/en/memory, 2026-12-20
---
Claude Code falls back to `AGENTS.md` only when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in or above the working directory. If both exist, CLAUDE.md wins.

**Why:** the house rules live in `AGENTS.md`; a CLAUDE.md that does not import it silently drops them.

**How to apply:** keep the generated root `CLAUDE.md` (it imports `@AGENTS.md` and the memory indexes). Never hand-edit it; run `scripts/export-agents.py`.
