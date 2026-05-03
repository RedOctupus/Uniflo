# Workspace Domain Integration

## Summary

Compared with the `dev0.0.3` enhancement backlog, the current branch has
already turned `workspace` into a real backend domain:

- `uniflo/workspaces/` has a control record model for complex tasks.
- `TaskWorkspaceHook` can attach Runs, plans, todos, context refs, and results.
- `/api/workspaces/*` already exposes domain APIs.

But after the frontend and backend became integrated, `workspace` still does
not form one coherent product concept. The main gap is that the product now has
two different things both called "workspace":

1. runtime storage / folder roots (`/api/workspace/*`)
2. task workspace domain (`/api/workspaces/*`)

The backend domain exists, but the frontend mainly exposes only folder-root
capabilities. The user-facing product therefore still feels like "file browser +
chat", not "task workspace as the control plane for a complex job".

## Current Observations

### 1. Naming and mental model are still split

Current routes already show two meanings:

- `/api/workspace/roots`
- `/api/workspace/list`
- `/api/workspace/search`
- `/api/workspace/stats`
- `/api/workspaces`
- `/api/workspaces/{workspace_id}/context/...`
- `/api/workspaces/{workspace_id}/ledger`

This is technically understandable, but product-wise it is easy to confuse:

- singular `workspace` currently means storage root / local filesystem scope
- plural `workspaces` means task control records

If this is not clarified, frontend copy, API naming, and future features will
keep mixing "folder workspace" and "task workspace".

### 2. Backend domain exists, but frontend does not expose it as a first-class workflow

The web app currently has pages for:

- chat
- storage browsing
- filename search
- drive health

But there is no first-class task workspace UI for:

- creating / resuming a workspace
- viewing recommended vs confirmed context refs
- confirming or rejecting context before execution
- viewing execution plan and todos
- viewing workspace runs and result refs
- resuming a complex task from workspace history

So the API and hooks are ahead of the UI by one full layer.

### 3. Chat entry still does not carry the workspace domain explicitly

`AIHome` calls chat APIs with:

- `session_id`
- `enable_web_search`
- `enable_workspace_search`

But it does not send or manage:

- `workspace_id`

This means task workspace creation can happen implicitly in the backend, while
the frontend has no durable awareness of:

- which workspace was created
- which turns belong to it
- whether the agent is using recommended or confirmed context

That breaks the "front-back integrated" feeling because the user cannot see the
same control object the backend is already using.

### 4. Confirmation flow is still mostly policy-level, not product-level

This aligns directly with existing enhancement items:

- `workflow-plan-confirmation-and-step-feedback`
- `workflow-draft-storage-edit-recovery`

Today the system can:

- discover recommended context
- inject only confirmed refs into prompt context
- capture plans and todos

But the product still lacks a strong visible state machine:

- recommended
- user reviewing
- confirmed
- executing
- blocked
- completed

Without this, the workspace domain is present in code but still weak in user
experience and trust.

### 5. Workspace search is still retrieval-lite

Current workspace bootstrap uses:

- asset keyword matching
- run text overlap
- memory text overlap

This is a good first version, but it still matches the `hybrid-asset-search`
enhancement as an unfinished layer. Workspace recommendation quality will cap
out early unless retrieval becomes:

- more explainable
- more type-aware
- more reusable across runs and assets

### 6. Audit is present, but not yet a complete workspace timeline

Current trace already records useful events such as:

- `workspace_created`
- `workspace_context_resolved`
- `workspace_run_attached`

But a full workspace lifecycle still lacks first-class events for:

- context recommended
- context confirmed / rejected
- plan generated
- plan confirmed
- execution started
- todo blocked / resumed
- result accepted / published

This makes `ledger` useful for debugging, but not yet a complete product
timeline.

## Backend Gaps To Strengthen

### 1. Unify auto-created workspace behavior

When a workspace is created at message-entry time, it is bootstrapped with
recommended context and todos. When it was created later by workflow-triggered
hook flow, that bootstrap path could diverge.

This branch should keep all workspace creation paths behaviorally equivalent:

- create draft workspace
- bootstrap recommended context
- extract initial todos
- attach run
- capture plan

### 2. Formalize workspace lifecycle states

Current status values are:

- `draft`
- `active`
- `completed`
- `archived`

These are still too coarse for the actual product flow. The workspace domain
needs either richer states or explicit sub-states in metadata, for example:

- `draft`
- `awaiting_context_confirmation`
- `awaiting_plan_confirmation`
- `executing`
- `blocked`
- `completed`
- `archived`

### 3. Promote context confirmation to domain behavior, not just storage fields

Today `ContextRef.status` exists, but the domain should also own rules such as:

- execution may start only after required refs are confirmed
- recommended refs can expire or be refreshed
- rejection reasons can be stored for future retrieval quality
- confirmed refs can be versioned against asset changes

### 4. Make execution plan a durable workspace sub-resource

Right now plan data is just stored back onto the workspace record. For a richer
frontend, plan handling should become more explicit:

- current plan draft
- confirmed plan
- plan revisions
- step progress
- step outputs

This directly connects to the existing draft-recovery enhancement.

## Frontend Gaps To Strengthen

### 1. Add a first-class Task Workspace panel/page

Minimum frontend capability should include:

- workspace list
- workspace detail
- recommended context review
- confirm / reject actions
- todo list
- run timeline
- result list

Without this, `/api/workspaces/*` remains mostly a hidden backend feature.

### 2. Bind chat session and task workspace explicitly

The chat UI should surface:

- current workspace id
- workspace title / goal
- whether this turn is in auto or manual workspace mode
- quick jump into workspace detail

After the first complex-task trigger, the frontend should persist the bound
workspace id and send it on subsequent turns.

### 3. Show plan confirmation and step feedback in chat

This does not need a heavy workflow builder at first. A lightweight version is
already enough:

- show generated plan card
- allow confirm / edit / cancel
- stream step status back into the chat/workspace timeline

This is the shortest path to making the domain feel whole.

### 4. Separate "storage root" UI from "task workspace" UI more clearly

The current Storage and Smart Search pages are useful, but they should be
framed as:

- storage / local roots
- file search

not as the main representation of the workspace domain.

## Recommended Product Shape

The cleanest integrated model is:

```text
Workspace Root / Storage
  = where files, assets, runs, memory physically live

Task Workspace
  = control plane for one complex task

Run
  = one execution attempt inside a task workspace
```

Then the main user flow becomes:

```text
Chat starts complex task
-> create or resume Task Workspace
-> recommend context
-> user confirms
-> generate plan
-> user confirms or edits
-> execute runs
-> collect results
-> close / archive workspace
```

That flow matches the existing enhancement backlog much better than the current
"chat plus hidden backend workspace bookkeeping" shape.

## Recommended Next Steps

1. Keep `/api/workspaces/*` as the task domain API, but rename or reframe
   `/api/workspace/*` in product language as storage roots / local storage.
2. Add frontend API client support for task workspaces and expose a workspace
   detail view before adding heavier workflow UI.
3. Surface workspace binding in chat so users can see when a complex task has
   entered workspace mode.
4. Implement plan confirmation and per-step progress as the first major
   front-back workspace workflow.
5. After that, add durable draft plan storage and richer workspace timeline
   events.

## Status

Deferred but high-value. This is not just a UI polish item. It is the main step
needed to turn the current workspace backend capability into a coherent
front-back product domain.
