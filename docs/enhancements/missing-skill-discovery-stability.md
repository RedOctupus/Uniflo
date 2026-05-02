# Missing Skill Discovery Stability

## Context

P2's workflow/Application loop can now plan, save, and reuse Applications. In the
family day-trip validation, however, the agent handled missing local-deal or
Meituan-specific capability with generic `web_search` / `web_fetch` instead of
entering the first-level Skill lifecycle.

This means missing first-level Skill discovery is not yet stable when a generic
tool can partially satisfy the request.

## Future Enhancement

Improve the agent's ability to distinguish:

```text
generic tool is enough for this one-off task
vs.
a reusable domain-specific first-level Skill is missing
```

## Desired Behavior

- When a workflow step requires repeatable domain-specific capability and no
  local Skill covers it, the agent should consider the Skill lifecycle.
- The agent should check local Skills, then ClawHub, then ask whether to install
  or create a first-level Skill when appropriate.
- The agent should still be allowed to use generic `web_search` / `web_fetch`
  for one-off lookups when that is sufficient.

## Possible Implementation Points

- Strengthen `skill-lifecycle` guidance for workflow steps that repeatedly rely
  on generic tools for the same domain.
- Add examples where a workflow step should become a first-level Skill.
- Add a non-blocking workflow validation warning for `reasoning` steps that look
  like external domain-specific retrieval.
- Consider a separate "skill gap" hint, but avoid hardcoding specific domains.

## P2 Relationship

This is not a P2 first-version blocker. P2's main workflow/Application loop is
closed, but this should be improved before relying on automatic first-level
Skill growth at scale.
