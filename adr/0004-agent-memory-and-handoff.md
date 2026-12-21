# ADR-0004: Agent memory, work handoff and model tiers are plain files plus one tool

- **Status:** proposed
- **Date:** 2026-12-20
- **Deciders:** @childofthehorn (named human reviewer needed: Kitchen paths)

## Context

The agent set runs on several runtimes (Claude Code, Gemini CLI, Qwen Code, Kimi Code
CLI, Codex, Cursor, Copilot). Each has its own memory feature and none can read
another's, so a lesson learned on one is lost on the rest. Work cannot move between
them except by pasting. And every delegate runs on whatever model the session happens
to use, so cost is set by accident.

## Decision

1. Durable memory is markdown in `.claude/agent-memory/`, split into `shared/`,
   `runtime/<name>/` and per-agent folders, each with a `MEMORY.md` index. It reuses
   the existing Claude Code agent-memory format and location, which is already
   Living Room.
2. Work in flight is a ticket file on a machine-local board, with an owner, a lease, a
   tier and a log. Crossing a runtime or machine boundary uses a self-contained
   markdown packet out and a result file back; memory learned on the way is a
   *proposal* a human approves.
3. `agents/tiers.toml` defines tiers, work classes, room floors, elevation triggers and
   the model per runtime. Work starts at the cheapest allowed tier and elevates only on
   a named trigger with evidence, capped per ticket.
4. One stdlib Python tool, `scripts/memctl.py`, implements all of it; runtimes need only
   a shell. The exporter generates thin `CLAUDE.md`, `GEMINI.md`, `QWEN.md` roots that
   import the indexes, and agent files for Qwen and Kimi.
5. Policy (`agents/tiers.toml`) and tooling (`scripts/`) are Kitchen. Memory content stays
   Living Room.

## Consequences

- Every runtime with a shell gets the same memory, board and tiers. Runtime-specific facts
  have a home that only that runtime loads.
- Unreviewed learning cannot reach durable memory from a delegate.
- Model names go stale; `tiers.toml` carries a `verified` date and flags unconfirmed ones.
- The board is not a cross-machine lock service. Two machines need a branch or an agreed owner.
- One more tool to keep working: `scripts/test_memctl.py` covers it; CI does not run it yet
  (workflows are Kitchen and were not changed here).

## Alternatives considered

- **An MCP memory server as the store.** Works on every runtime, but it is a service to run
  and a graph store is hard to review in a PR. Left as an optional bridge.
- **Each runtime's native memory.** No sharing, and Gemini's and Qwen's land outside the repo.
- **A new top-level `memory/` directory.** A new pattern for the same data; `.claude/agent-memory/`
  already exists, is documented as portable, and is Living Room.
- **Hard-coded models in each agent.** Stale quickly, and forces a vendor choice on every user.
