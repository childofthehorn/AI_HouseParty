---
name: elevate-on-evidence-not-worry
description: Start at the cheapest tier the class and room allow; elevate only on a named trigger with evidence
metadata:
  type: feedback
  updated: 2026-12-20
---
Start work at the tier `memctl.py tier` returns. Elevate (`ticket elevate`) only when a trigger in `agents/tiers.toml` is true and name it in the reason: verify-failed-twice, design-choice, cross-boundary, safety, conflict. After a higher tier decides, lower the ticket and let a cheaper tier execute the written plan.

**Why:** the top tier costs about 25x the cheapest; most work does not need it, and "this feels hard" is not evidence.

**How to apply:** try, verify, and only then escalate with the failing command output in the reason. Two elevations per ticket is the cap; the third is a human's call.
