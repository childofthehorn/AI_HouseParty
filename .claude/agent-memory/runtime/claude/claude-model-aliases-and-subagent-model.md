---
name: claude-model-aliases-and-subagent-model
description: "Claude subagent model: takes haiku/sonnet/opus aliases; resolution order and the env override"
metadata:
  type: reference
  updated: 2026-12-20
  source: code.claude.com/docs/en/sub-agents, model-config, 2026-12-20
---
A subagent resolves its model in this order: the Agent tool call's `model` parameter, the definition's `model:`, `CLAUDE_CODE_SUBAGENT_MODEL`, then the parent's model. Aliases (`haiku`, `sonnet`, `opus`) drift when new models ship and differ on Bedrock/Foundry.

**Why:** tier routing in `agents/tiers.toml` depends on it; a set `CLAUDE_CODE_SUBAGENT_MODEL` is overridden only by the per-call parameter.

**How to apply:** orchestrators pass `model` per call from `memctl.py tier`; pin full IDs when you need reproducible tiers.
