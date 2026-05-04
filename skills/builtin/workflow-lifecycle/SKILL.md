---
name: workflow-lifecycle
description: Govern temporary workflow planning and confirmed Application saving for complex multi-step tasks when one skill is not enough.
always: true
---

# Workflow Lifecycle

Use this policy when a user request is complex, application-level, or requires multiple coordinated skills, tools, or stages. Product-facing text should call saved second-level workflows "应用"; engineering metadata should use `workflow_app`.

Users do not need to mention "skill", "workflow", or "应用" for this policy to apply. Infer the needed capabilities from the user's natural request.

## Decision Flow

1. Before using individual skills, external tools, or planning a new workflow for a complex multi-capability request, check whether reusable prior work may match the request.
   - User Assets are a directory of reusable assets created by the user, not full instructions.
   - If the User Assets summary already lists a clearly matching Application, read its `SKILL.md` path first and try to reuse it.
   - For any complex request that combines multiple capabilities, call `assets.search` before reading individual skills, calling external tools, or planning a new workflow.
   - Do not batch the first `assets.search` call together with individual skill reads or external tool calls; wait for the search result first, then decide the next step.
   - When calling `assets.search`, rewrite the user's natural request into a short keyword query.
   - Use scenario nouns, task actions, expected inputs, and expected outputs.
   - Avoid volatile parameters such as dates, exact counts, or one-off names unless they define the task type.
   - If `assets.search` returns a matching Application, do not execute from the search result alone.
   - Read the returned `SKILL.md` path with `read_file`.
   - Reuse the Application only if its `SKILL.md` covers the whole task.
   - Only continue to capability planning if no listed or searched Application clearly fits.

2. If no Application fits, call `workflow.plan_capabilities` before checking local skills, reading files, calling external tools, or validating a workflow.
   - `workflow.plan_capabilities` is a read-only planning step.
   - Use it to identify task type, stages, required capabilities, local skill queries, candidate tools, reasoning steps, and missing inputs.
   - Do not jump directly from an Application miss to `workflow.validate_plan`.
   - Do not directly batch `read_file`, `web_search`, or `exec` after an Application miss unless the capability plan has identified those tools as the next required check.

3. After `workflow.plan_capabilities`, check whether one existing local skill or local tool path can complete the task.
   - Use the capability plan's local skill queries and tool candidates to guide this check.
   - If a single workspace, user, second-level, or builtin skill is enough, read and use that skill.
   - If ordinary local tools are enough for the capability plan, use those tools as part of a validated workflow when multiple stages are needed.
   - Do not create or render an 应用 just because the task is complex.

4. If no existing Application or single local skill clearly covers the whole task, and the capability plan shows multiple skills, tools, or stages are needed, compose a temporary workflow before execution.
   - The workflow exists only in the current session/messages and Run trace.
   - Do not create a workspace temporary workflow directory.
   - If a step uses an existing skill, set that step to `kind: skill` and use the exact skill name.
   - Use `kind: reasoning` only for synthesis that is not covered by a loaded skill or tool.
   - If a workflow step requires a missing first-level skill, follow `skill-lifecycle` first: check local skills, read `clawhub`, run a real ClawHub search, then ask whether to install or create the missing skill.
   - Call `workflow.validate_plan` only after `workflow.plan_capabilities` and after deciding which existing skills, tools, and reasoning steps can cover the task.
   - Do not wait until the user confirms saving an 应用 to validate the first workflow plan.

5. Completing the task without workflow validation is allowed only when:
   - A User Assets Application clearly covers the entire task after its `SKILL.md` has been read.
   - One existing local skill clearly covers the entire task.
   - The request is ordinary one-turn chat.
   - The request is an ordinary single-tool task.

6. Execute the validated workflow to complete the current task.
   - Follow the validated step order and dependencies.
   - Do not create an 应用 or second-level skill before the task succeeds.

7. After successful execution, ask the user whether to save the reusable workflow as an 应用 when there is a reuse signal.
   - Explain briefly what repeated task the 应用 would cover.
   - If the user declines or does not confirm, do not render or save an 应用.
   - A user saying a task is recurring, reusable, likely to happen weekly, or worth saving is not a workflow trigger by itself. It is only a reason to ask after successful execution.
   - The workflow trigger is: complex request + no single existing skill covers it + multiple skills/tools/stages are needed.
   - Stop and wait for an explicit confirmation before calling `workflow.render_second_level_skill`.

8. Only after user confirmation, call `workflow.render_second_level_skill`.
   - Use the returned `path` and `content` exactly with `write_file`.
   - The save path must be `<workspace>/skills/second_level/<app-name>/SKILL.md`.
   - The workflow tool only renders `path/content`; it must not write files itself.
   - When rendering an Application, write a search-friendly description.
   - The description should include the scenario, task actions, expected inputs, expected outputs, key workflow capabilities, and natural user-facing terms future users may search for.
   - Do not overfit the description to one specific instance.
   - Do not make the description a long document.

## Trigger Examples

- Family day trip planning that needs weather suitability, local family-friendly dining or activity options, deal/package information, itinerary synthesis, and budget control should validate a temporary workflow first if no single existing skill covers the whole request.
- Household bill processing that needs bill extraction, receipt parsing, expense comparison, and updating an external accounting system should validate a temporary workflow first if no single existing skill covers the whole request.

These examples describe patterns only. Do not hardcode specific businesses, vendors, cities, skill names, or required installation paths.

## Failure Handling

- If `workflow.validate_plan` returns errors, fix the plan and validate again before execution.
- If execution fails, report the failed step and do not ask to save the workflow as an 应用 unless the user explicitly wants to save a partial troubleshooting workflow.
- If `workflow.render_second_level_skill` returns errors, report them and do not call `write_file`.
