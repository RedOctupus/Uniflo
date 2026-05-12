---
name: skill-lifecycle
description: Govern skill discovery, remote skill lookup, and first-level user skill creation decisions. Use for reusable, domain-specific, complex, or repeated task patterns before deciding whether to install or create a skill.
always: true
---

# Skill Lifecycle

Use this policy when a user asks for work that appears reusable, domain-specific, complex, or likely to recur. Do not require the user to explicitly ask for a skill before applying this check.

## Decision Flow

1. Check the current skills summary first.
   - If a local workspace, user, second-level, or builtin skill appears suitable, read that skill and use it.
   - Do not ask to create a new skill when an existing local skill already covers the task.

2. If no local skill is suitable, run a bounded/focused ClawHub search before proposing creation.
   - Read the `clawhub` skill for the current registry commands.
   - Use `exec` to run a real ClawHub search, normally:
     `npx --yes clawhub@latest search "<task description>" --limit 5`
   - Keep the search focused on the missing first-level capability, not the entire user request if the request combines many capabilities.
   - Usually run 1-3 searches for one missing capability.
   - For one missing capability decision, run a maximum 5 searches.
   - Refine the query only when the previous result clearly missed the required capability or was too broad to evaluate.
   - Do not claim the registry was searched unless the command actually ran.

3. If ClawHub returns a suitable remote skill, ask the user whether to install or use it.
   - Present the concrete candidate and the tradeoff briefly.
   - Once there is an explainable candidate, stop searching and ask the user whether to install that candidate or choose among the concrete candidates.
   - Do not install a remote skill without user confirmation.

4. If no suitable local or remote skill exists, ask whether to create a first-level user skill.
   - Explain that the skill would make similar future work easier to repeat.
   - Ask whether to create a first-level skill if no candidate works.
   - Do not create the skill before the user confirms.

5. After user confirmation to create a first-level skill, read and follow `skill-creator`.
   - Create the skill only under the active workspace:
     `<workspace>/skills/user/<skill-name>/SKILL.md`
   - Do not write user-created first-level skills into the repository source tree, `skills/builtin`, or a `workspace/` directory under the repo root.
   - Start new skill creation with the `skill-creator` initialization script unless the target skill already exists.

## Failure Handling

- If ClawHub search fails because `npx`, network access, or the registry is unavailable, report the real command output, stderr, and exit code.
- Prefer suggesting `tools.exec.path_append` for missing executables instead of inventing platform-specific paths.
- If the user wants the immediate task completed without installing or creating a skill, continue with the ordinary tools and do not create a skill.
