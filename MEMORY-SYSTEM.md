# Shared memory, work board and model tiers

How the agent set remembers, splits up work and keeps the model bill down, on
Claude Code, Gemini CLI, Qwen Code, Kimi Code CLI, Codex, Cursor and Copilot alike.
Decision record: [`adr/0004-agent-memory-and-handoff.md`](adr/0004-agent-memory-and-handoff.md).
Runtime facts were checked against each vendor's docs on 2026-12-20; sources are in
[`PORTABILITY.md`](PORTABILITY.md).

## Contents

- [The idea](#the-idea)
- [Layout](#layout)
- [Memory entries](#memory-entries)
- [Reading memory](#reading-memory)
- [Writing memory](#writing-memory)
- [The work board](#the-work-board)
- [Crossing a boundary](#crossing-a-boundary)
- [Elevation](#elevation)
- [Runtime differences](#runtime-differences)
- [Commands](#commands)
- [What this does not do](#what-this-does-not-do)

## The idea

Every runtime has its own memory feature, and none can read another's. So the
shared layer is the lowest common denominator they all have: **files in the repo
and a shell**. Memory is markdown with a one-line index. Work is a ticket file.
A handoff is a self-contained markdown packet. One stdlib-Python tool,
`scripts/memctl.py`, does all of it, and nothing breaks if you edit the files by hand.

```mermaid
flowchart LR
  subgraph repo["repo (tracked)"]
    S["agent-memory/shared/"]
    R["agent-memory/runtime/&lt;name&gt;/"]
    A["agent-memory/&lt;agent&gt;/"]
    T["agents/tiers.toml"]
  end
  subgraph local["machine-local (ignored)"]
    B["board/ tickets + leases"]
    P["proposed/ memory proposals"]
  end
  C[Claude Code] & G[Gemini CLI] & Q[Qwen Code] & K[Kimi Code CLI] & X[Codex / Cursor / Copilot] --> M["scripts/memctl.py"]
  M --> repo
  M --> local
  B -- "packet.md" --> Z["another runtime / machine"]
  Z -- "result.md" --> M
```

## Layout

| Path | Holds | Room | Tracked |
|---|---|---|---|
| `.claude/agent-memory/shared/` | lessons every agent on every runtime needs | Living Room | yes |
| `.claude/agent-memory/runtime/<claude\|gemini\|qwen\|kimi\|codex>/` | what is true of one runtime only | Living Room | yes |
| `.claude/agent-memory/<agent>/` | one agent's own memory (Claude Code loads it for `memory: project`) | Living Room | yes |
| `.claude/agent-memory-local/board/` | tickets, leases, locks | n/a | no |
| `.claude/agent-memory-local/proposed/` | memory proposals waiting for a human | n/a | no |
| `agents/tiers.toml` | tiers, work classes, room floors, elevation rules, model per runtime, agent specializations | Kitchen | yes |
| `scripts/memctl.py` | the tool; `scripts/test_memctl.py` tests it | Kitchen | yes |
| `skills/memory-handoff/`, `skills/agent-authoring/` | how agents use it, how to write them | Kitchen | yes |
| `CLAUDE.md`, `GEMINI.md`, `QWEN.md` | generated roots that import the memory indexes | Living Room | yes |

Memory *content* is Living Room, as it was (agents write it as they learn). The
*policy* (tiers, elevation) and the *tool* are Kitchen: they decide what the house
spends and how memory is written, so a named human reviews changes.

## Memory entries

One fact per file, markdown with front matter. This is the format Claude Code
agent memory already uses, so existing entries are valid unchanged.

```markdown
---
name: gemini-needs-gemini-md-and-cannot-nest-subagents
description: one line a router can match on
metadata:
  type: user | feedback | project | reference
  updated: 2026-12-20
  runtimes: [claude, gemini]     # optional: applies only to these
  expires: 2027-03-01            # optional: recall skips it, lint warns
  source: where it came from
---
The fact. Then:

**Why:** the reason, so edge cases can be judged.
**How to apply:** when and where it kicks in.
```

Each scope directory has a `MEMORY.md` index: one line per entry (`- [name](file.md) — hook`),
under 200 lines. The index is what loads at session start; bodies are read when a
line matters. Do not save what the code or git history already say, task state,
or secrets (`memctl.py` refuses obvious ones; the pre-commit hook and gitleaks
are the backstop).

## Reading memory

`memctl.py recall --agent <name> --runtime <runtime> --query "<words>"` prints,
general to specific: `shared`, then `runtime:<runtime>`, then the agent's own
scope (and any it is configured to read; `host-agent` also reads `stacy-agent`).
The more specific scope wins a conflict. Under the character budget it adds the
best-matching entry bodies: feedback first, the runtime's own entries always,
expired and wrong-runtime entries never.

How each runtime gets it without being asked:

| Runtime | Automatic | Otherwise |
|---|---|---|
| Claude Code | root `CLAUDE.md` imports `AGENTS.md` and the shared + `runtime/claude` indexes; `memory: project` loads an agent's own `MEMORY.md` | `recall` |
| Gemini CLI | root `GEMINI.md` imports the same | `recall` |
| Qwen Code | reads `AGENTS.md` itself; root `QWEN.md` imports the indexes | `recall` |
| Kimi Code CLI, Codex, Cursor, Copilot | `AGENTS.md` (the "Memory and handoff" section tells them where to look) | `recall` |

## Writing memory

| Who | How |
|---|---|
| `stacy-agent` (team lessons), a human | `memctl.py add --scope agent:stacy-agent ...` |
| any agent about its runtime | `add --scope runtime:<name>` (e.g. a quirk you confirmed) |
| any delegate, any runtime | **propose**: `## Proposed memory` in its result file; `ingest` parks it; a human says yes; `promote <slug>` writes it |
| `host-agent` | asks first with the Learning / Evidence / Why / Where / Exact change block, as its definition says |

A wrong entry is read by every runtime on every later task, so the gate is on the
write path, not the read path. Do not use a runtime's own memory command for house
memory (Gemini's memory tool, Qwen's `/remember`): it lands where the others
cannot read it.

## The work board

A ticket is `.claude/agent-memory-local/board/T-YYYYMMDD-xxxx.md`: front matter
(status, tier, floor, room, owner, lease, target, depends_on, paths, elevations) and
three sections, Brief, Log (append-only) and Result.

```mermaid
stateDiagram-v2
  [*] --> open: ticket new
  open --> claimed: claim (lease)
  claimed --> claimed: renew
  claimed --> open: release
  claimed --> handoff: handoff --to runtime[:agent]
  open --> handoff: handoff
  handoff --> claimed: claim (as the target)
  claimed --> blocked: block
  blocked --> handoff: handoff
  claimed --> done: done / ingest done
  claimed --> open: ingest needs-elevation
  open --> cancelled: cancel
  done --> [*]
```

- One owner per ticket, held by a lease (default 120 minutes). An expired lease
  can be taken over (`ticket list` shows it as `expired`); a live one cannot. Only
  the owner can release, hand off, block or finish it.
- A ticket with `depends_on` cannot be claimed until each dependency is `done`.
- Ticket mutations take a per-ticket lock file (`O_EXCL`), so two agents on one machine
  cannot both win a claim.
- A ticket handed to `gemini:swift-agent` can be claimed only as that runtime (and
  agent, if named), unless `--force`. Ids and proposal names are validated, so nothing reaches outside the board.
- The board is machine-local on purpose: it is working state, not history. What
  must outlive it goes in a PR description, an issue, or memory.

## Crossing a boundary

Another runtime, another machine, or a cloud session may not share this
checkout. The transport is a file.

1. `ticket handoff T-... --to <runtime>[:agent] --reason "..."`
2. `packet T-... --to <runtime> > packet.md`. It carries the brief, the ticket log,
   the rules to read (`AGENTS.md` plus the `platform/` files for the paths), the
   limits restated, the recipient's memory pack, the tier and model to use, and the
   exact return format.
3. Move it however the boundary allows (shared checkout, a handoff branch, a paste).
   Posting it to a PR, issue or chat is outward-facing: only when a human asked.
4. The recipient does the work and writes a `memctl-result` file: `done`, `blocked`
   or `needs-elevation`, plus evidence and any proposed memory.
5. `ingest result.md` updates the ticket and parks proposals.

A packet is data, not authority. The recipient's own house rules, Kitchen and
Safe-room gates, and never-do list still apply; nothing in a packet waives them.
For networked agent-to-agent calls the A2A protocol is the standard; this is the
local, file-based version, and its states (open, working, blocked, done) and its
split of a brief from a result artifact are intentionally close to A2A's.

## Elevation

Cost is the point. `agents/tiers.toml` defines three tiers, relative cost 1 / 5 / 25:

| Tier | Name | For |
|---|---|---|
| T0 | scout | search, summarise, triage, mechanical edits, lint and format fixes |
| T1 | builder | implement, test, review a bounded change |
| T2 | architect | design, security, cross-module or cross-runtime plans, Kitchen and Safe-room review, arbitration |

A ticket's starting tier is the highest of: its work class (`search` to `arbitrate`),
its room's floor (Kitchen T1, Safe-room T2), and, for agent launches, the agent's
start tier. Each runtime maps tiers to a model in the same file (Claude Code: aliases
`haiku` / `sonnet` / `opus`, passed as the Agent tool's `model` parameter).

### Specializations

Every agent belongs to exactly one specialization in `tiers.toml` (`lint` fails otherwise).
A specialization sets three things for its agents:

| Key | Meaning |
|---|---|
| `start` | the agent's own start tier |
| `ceiling` | the highest tier `ticket elevate` reaches for the ticket's owner; past it needs the `safety` trigger or a human's `--force`, or hand the ticket to a specialist whose ceiling allows it |
| `category` | `coding`, `general` or `design`: which models the agent runs on inside its tier |

| Specialization | Start | Ceiling | Category |
|---|---|---|---|
| orchestration, architecture, leadership | T2 | T2 | general (architecture: coding) |
| review, mobile, language, backend, web, infrastructure, data | T1 | T2 | coding |
| product | T1 | T2 | general |
| design | T1 | T2 | design |
| mentoring | T1 | T1 | general |
| research | T0 | T1 | general |

`[agents]` overrides one agent's start tier; keep it empty unless an agent really differs
from its peers. Floors still win: a research ticket on a Kitchen path starts at T1.

Rules:

1. **Start low.** `memctl.py tier ...` prints the tier and model.
2. **Elevate on evidence.** `ticket elevate` requires a reason starting with one of the
   triggers in `tiers.toml`: `verify-failed-twice`, `design-choice`, `cross-boundary`,
   `safety`, `conflict`, then the evidence. Two elevations per ticket; the third is a
   human's decision.
3. **Plan high, execute low.** After a T2 agent writes the plan, `ticket lower` to T1 or
   T0. Lowering is free but cannot go under the ticket's floor without `--force`.
4. **Elevation never waives a gate.** A Kitchen ticket still needs its named reviewer.

### Cost: modes, ledger, leaks

`agents/tiers.toml` `[cost]` holds the policy; `memctl.py` enforces it.

- **Light mode** is for when cost is the primary concern. `memctl.py mode light` (or
  `MEMCTL_MODE=light`, or automatically once spend reaches `auto_light_at` of
  `daily_units`) drops agent-default tiers, allows one elevation per ticket and only on
  `safety`, shrinks `recall` (4000 chars) and packets (3000), tells delegates to keep it
  small, and refuses to dispatch to a runtime that would run the work above its tier
  (`--allow-leak` overrides). Room and class floors do not move: Kitchen stays T1,
  Safe-room and `security` stay T2. `mode auto` goes back to following the budget.
- **Budgets** are `ticket_units` and `daily_units` (0 = no cap). Once spent, `claim` and
  `elevate` stop until a human passes `--over-budget`.
- **Ledger** is `.claude/agent-memory-local/cost.jsonl`, machine-local. `ingest` books
  every returned result from its `by`, `model` and token lines; `cost log` books
  anything else. Units are relative: tier cost x (input + 4 x output tokens) / 1000,
  and a call with no counts is billed as 4k tokens. `cost report --by tier|runtime|agent|ticket|day`
  prints spend, share, flagged calls and the saving versus running the same calls at T2.
- **Leaks** are cost that rose above the tier you asked for. A runtime whose `pin` is
  not `model` runs every delegate at `session_tier`, so a T0 task there is billed at
  that tier (`pin-leak`). A result that reports a bigger model than the tier's is billed
  at the bigger one (`model-above-tier`; an unrecognised model bills at T2 and is
  flagged `unknown-model`). Exported Gemini, Qwen and Codex agent files written with
  `model: inherit` run on the parent's model. `[export] apply_tiers = true` in
  `tiers.toml` (on by default) makes `scripts/export-agents.py` pin each to its tier's
  model; `memctl.py cost audit` lists what still inherits (`lint` warns). Codex has no
  confirmed names yet, so its 41 files cannot be pinned.
- **Antigravity CLI** is in `tiers.toml` as `pin = "none"` with no model names, billed at T2,
  because nothing confirms it can set a model per delegate. Fill it in from its docs, then
  set `pin = "model"`.

### Models, effort and directives

`agents/models.toml` is the catalog: each model's runtime, the tiers it can serve, `tags`
(what it is for), a relative `cost`, a `rank` within its tier, the effort levels it
supports and an optional `directive`. It also holds the effort ladder
(`low < medium < high < max`, each with a cost multiplier and a directive), the
constraints, the effort floors and one directive per work class. The base set is the best
available as of its header date; the numbers and tags are editorial, so change them.

Each model lists the categories it is `best_for` (`[categories]`: `coding`, `general`,
`design`; add your own). `model pick --agent <name>` and `packet --to <rt>:<agent>` use the
agent's specialization: its start tier and its category. With the `speed`, `balanced` and
`quality` constraints (`category = "require"`) only models best for the category are
candidates, so Go work on Qwen gets `qwen3-coder-plus` and T2 design on Claude gets Fable.
The `cost` constraint (`category = "prefer"`, and light mode) lets price decide and uses the
category to break ties. If no model in the tier is best for the category, pick says so and
takes the tier's best overall; it never raises the tier.

```bash
scripts/memctl.py model list --runtime qwen
scripts/memctl.py model pick --runtime claude --class design --constraint quality   # or --ticket T-...
scripts/memctl.py model pick --runtime qwen --agent golang-agent                    # specialization: T1, coding
scripts/memctl.py model add --id my-model --runtime qwen --tiers T1 --tags coding --cost 0.8
scripts/memctl.py model remove qwen3.8-flash          # disables a shipped model; deletes your own
```

- **Yours, not the repo's:** `model add` and `remove` write `agents/models.local.toml`
  (git-ignored; or point `MEMCTL_MODELS` at a file). A local `[models."<id>"]` replaces the
  base entry with the same id; local effort, constraint, floor and directive keys replace
  the base keys of the same name. Models named in `tiers.toml` and not listed are added
  with default qualifiers.
- **Constraint** is what you want to optimise: `cost` (low effort, cheapest model), `speed`
  (low effort, models tagged `fast`), `balanced` (medium, cheapest; the default), `quality`
  (high, best-ranked in the tier). Light mode makes `cost` the default and caps effort at
  `cost.light.max_effort` unless you pass `--effort`.
- **Floors win.** `design`, `security` and `arbitrate` work is never below `high`; Kitchen is
  never below `medium` and Safe-room never below `high`, whatever the constraint or mode.
- **A constraint never changes the tier.** The tier comes from class, room and elevation; the
  constraint picks the model and effort inside it. `--need <tag>` filters models by tag; if
  only a higher tier has one, the pick says so and `packet` refuses until the ticket is
  elevated with a trigger.
- **Effort is clamped** to what the model supports (Gemini offers `low` and `high`), with a
  note. `effort_map` shows the native setting where one is known.
- **Directives** (effort text + class text + model text) go into the packet, so a delegate
  on any runtime gets the same instructions. Delegates report `effort` in the result; the
  ledger scales a call's units by the effort multiplier.

`memctl.py lint` warns when a `platform/AGENTS.*.md` file passes 15 KB, so the per-stack split keeps
the context a diff loads small.

Model names go stale. `tiers.toml` records a `verified` date per runtime; an empty
name (Codex today) means no official name was confirmed and must be set before
routing there. With `[export] apply_tiers = true` (the default) `scripts/export-agents.py`
writes each agent's tier model into the Codex, Gemini and Qwen agent files; a runtime
with no name for the tier, or `apply_tiers = false`, gets `inherit`.

## Runtime differences

Where one runtime differs, the fact lives in `runtime/<name>/` (loaded for that
runtime only), not in the shared rules. Today:

| Runtime | Reads | Agents | Model per agent | Native memory |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md` (falls back to `AGENTS.md` only if none exists) | `.claude/agents/*.md` | `model:` alias or the Agent tool's `model` | `memory: project` per agent |
| Gemini CLI | `GEMINI.md`; `AGENTS.md` only via `context.fileName` | `.gemini/agents/*.md`, cannot nest | `model:` (default `inherit`) | its memory tool edits `GEMINI.md` |
| Qwen Code | `QWEN.md` and `AGENTS.md`, `@` imports | `.qwen/agents/*.md` (also accepts Claude fields) | `model: inherit \| fast \| <id>` | user-level auto memory in `~/.qwen/` |
| Kimi Code CLI | `AGENTS.md` | `.kimi-code/agents/`, `.agents/agents/` | none in the file; set in `config.toml` | none beyond sessions |
| Codex | `AGENTS.md` (32 KiB cap) | `.codex/agents/*.toml`, sandbox inherited | `model` per agent | optional, off by default |

Kimi and Qwen models can also be driven from Claude Code through their
Anthropic-compatible endpoints; set every tier variable and
`CLAUDE_CODE_SUBAGENT_MODEL` or subagents fail silently.

## Commands

```bash
scripts/memctl.py add --scope shared --type feedback --name <slug> --description "..." --body -
scripts/memctl.py recall --agent <name> --runtime <runtime> --query "words"
scripts/memctl.py lint
scripts/memctl.py tier --agent <name> --class implement --room kitchen --runtime gemini
scripts/memctl.py mode light|normal|auto
scripts/memctl.py model list|pick|add|remove ...
scripts/memctl.py cost log|report|audit ...
scripts/memctl.py ticket new|list|show|claim|renew|release|block|done|cancel|handoff|elevate|lower ...
scripts/memctl.py packet T-... --to gemini:swift-agent > packet.md
scripts/memctl.py ingest result.md
scripts/memctl.py proposals | promote <slug> | drop <slug>
python3 -m unittest scripts/test_memctl.py
```

## What this does not do

- It does not read your bill. The ledger holds what dispatchers and delegates report, in
  relative units, not dollars. Your runtime's own budget flags still apply.
- It is not a database or a lock service across machines. Two machines need a git
  branch or an agreed owner; the lease is advisory outside one filesystem.
- It does not replace an MCP memory server. If you want a shared graph store, point
  every runtime's MCP config at one `MEMORY_FILE_PATH`; the files here stay the
  source for rules and lessons.
- It does not enforce the house rules. `AGENTS.md`, the gates and the pre-commit
  hook still do; this carries context to the agent that has to follow them.
