---
name: memory-is-proposed-by-guests-approved-by-hosts
description: Agents on other runtimes propose memory in a result packet; a human or host-agent promotes it
metadata:
  type: feedback
  updated: 2026-12-20
---
A delegate that learns something puts it under `## Proposed memory` in its result file. `memctl.py ingest` parks it in `.claude/agent-memory-local/proposed/`; `memctl.py promote <name>` writes it to durable memory after a human says yes (host-agent's self-evolution rule). `stacy-agent` may write its own team lessons directly.

**Why:** memory is read by every runtime on every later task; an unreviewed or wrong entry spreads cost and mistakes everywhere.

**How to apply:** propose small, one fact per entry, with Why and How to apply. Never put secrets, task state, or things the code and git history already say.
