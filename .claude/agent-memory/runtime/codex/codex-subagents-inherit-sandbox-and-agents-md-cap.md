---
name: codex-subagents-inherit-sandbox-and-agents-md-cap
description: Codex subagents cannot override sandbox or approvals; AGENTS.md is capped at 32 KiB; memories are off by default
metadata:
  type: reference
  updated: 2026-12-20
  source: learn.chatgpt.com/docs (Codex), 2026-12-20
---
Codex subagents (`.codex/agents/*.toml`) inherit sandbox mode and approval policy and cannot override them, so "do not edit" in a prompt is not a read-only guarantee. `AGENTS.md` is read root-down up to `project_doc_max_bytes` (32 KiB) and silently truncated past it. Its Memories feature is off by default (`features.memories`).

**Why:** `AGENTS.md` and the repo files are the only memory Codex is certain to have.

**How to apply:** keep `AGENTS.md` short; pass long context in a packet; restrict reviewers with the sandbox, not the prompt.
