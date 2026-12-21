---
name: gemini-needs-gemini-md-and-cannot-nest-subagents
description: Gemini CLI reads GEMINI.md (AGENTS.md only via context.fileName); subagents cannot call subagents
metadata:
  type: reference
  updated: 2026-12-20
  source: geminicli.com/docs/cli/gemini-md, core/subagents, 2026-12-20
---
Gemini CLI does not read `AGENTS.md` unless `context.fileName` lists it; the generated root `GEMINI.md` imports it with `@AGENTS.md` instead. Subagents cannot call other subagents, and `/model` / `--model` do not change the model a subagent uses (its own `model:` does).

**Why:** a delegator running as a Gemini subagent cannot fan out; its work comes back as dispatch briefs or single-reviewer results.

**How to apply:** run orchestrators (`host-agent`, `eng-manager-agent`) as the main session. Gemini's own `save_memory`/memory tool edits GEMINI.md files; house memory goes through `memctl.py add` instead so it stays in `.claude/agent-memory/`. Google's docs say Gemini CLI was replaced by Antigravity CLI for unpaid and Google One users on 2026-06-18; Antigravity's file conventions are UNCONFIRMED here.
