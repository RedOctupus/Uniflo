# dev0.0.3 Uniflo Restructure Plan

## Goal

Uniflo is being restructured around a clean, product-oriented runtime instead of
the previous layered `modules/` layout.

The first stage has moved the old repository structure into
`.archive_dev0_0_3/`, imported the validated agent runtime into the `uniflo/`
package, and made it runnable through the `uniflo` CLI. The next stages should
turn that runtime into Uniflo's own product kernel: runs, skill creation,
second-level skill composition, assets, triggers, memory, and audit trace.

The target structure should keep these boundaries clear:

- `uniflo/` contains product runtime code.
- `apps/` contains thin executable entrypoints only.
- `skills/`, `workspace/`, and `logs/` are project/runtime data boundaries, not
  core implementation modules.
- `.archive_dev0_0_3/` is temporary reference material and must not be imported.
- No new code should depend on the archived `modules/*` layout.

## Current First-Stage State

The current branch has completed the minimum runtime migration:

- Old tracked structure moved to `.archive_dev0_0_3/`.
- Local `nanobot/` source kept as an ignored migration baseline.
- Runtime code copied into `uniflo/`.
- CLI command renamed to `uniflo`.
- Default user config/workspace moved to `~/.uniflo`.
- Root packaging rebuilt with `pyproject.toml`.
- `apps/api/main.py` and `apps/agent_cli/main.py` are thin wrappers.

This stage intentionally does not restore old workflow APIs, old frontend code,
old `modules/*` imports, or old OpenManus-style orchestration.

## Target Root Structure

```text
.
├── apps/
├── config/
├── docs/
├── logs/
├── scripts/
├── skills/
├── tests/
├── uniflo/
├── workspace/
├── .archive_dev0_0_3/
├── .gitignore
├── LICENSE
├── README.md
└── pyproject.toml
```

## Root Files

### `.gitignore`

Defines local-only and generated paths. It must ignore archive directories,
runtime outputs, virtual environments, caches, generated skills, and local
migration baselines.

### `README.md`

Project entry document. It should explain the current Uniflo runtime, basic
installation, startup commands, and the current development stage. It should not
describe archived old modules as active architecture.

### `pyproject.toml`

Python packaging source of truth. It defines:

- project metadata
- Python version
- dependencies and optional extras
- console script `uniflo`
- package inclusion rules
- build backend
- test and lint defaults

Runtime dependencies should stay aligned with the active `uniflo/` package, not
with archived code.

### `LICENSE`

Uniflo commercial license and required attribution for any third-party derived
code that remains in the active codebase.

## Root Directories

### `apps/`

Application entrypoint layer. Code here should be intentionally thin.

Expected files:

```text
apps/
├── api/
│   └── main.py
└── agent_cli/
    └── main.py
```

Responsibilities:

- expose process entrypoints for deployment and local development
- delegate immediately into `uniflo.cli` or `uniflo.api`
- avoid business logic, state management, and provider logic

Planned additions:

- `apps/workflow_cli/` only after `uniflo/runs/` and `uniflo/triggers/` exist
- service wrappers only when they map to stable product runtimes

### `config/`

Repository-level configuration examples and documentation.

Responsibilities:

- document config fields
- provide sample config files when needed
- avoid storing local secrets

Runtime config belongs under `~/.uniflo/`, not in this directory.

### `docs/`

Architecture and product design documentation.

Responsibilities:

- record target architecture
- record migration decisions
- document module boundaries
- describe Run, Skill, Asset, Trigger, Memory, and API contracts

Archived documentation should stay in `.archive_dev0_0_3/` unless it is reviewed
and rewritten for the new architecture.

### `scripts/`

Development and maintenance scripts.

Responsibilities:

- migration helpers
- validation helpers
- release/check scripts

Scripts must call public package APIs where possible. They should not become a
hidden business logic layer.

### `skills/`

Project-level skill asset boundary.

Responsibilities:

- store curated or project-provided skill assets
- provide examples or default installable skills when they are meant to be
  source-controlled
- separate product code from user/runtime-installed skills

This directory is not the same as `uniflo/skills/`. Product code that manages
skills belongs in `uniflo/skills/`; installable skill assets can live here when
they are part of the project.

### `tests/`

New test suite for the restructured runtime.

Target areas:

- CLI startup and config
- provider configuration errors
- run lifecycle
- skill installation and creation
- second-level skill composition
- trigger scheduling
- asset persistence
- API routes
- audit trace

Old tests that depend on `modules/*` should not be restored directly. They can
be rewritten against the new package boundaries.

### `workspace/`

Local project runtime output boundary.

Responsibilities:

- hold temporary project-level runtime data when explicitly configured
- stay ignored by git

Default user runtime data should remain under `~/.uniflo/workspace`.

### `logs/`

Local logs boundary.

Responsibilities:

- hold local process logs
- stay ignored by git

### `.archive_dev0_0_3/`

Temporary archive of the previous repository layout.

Responsibilities:

- preserve old code and documents for reference during migration
- remain ignored by git
- never be imported by active code

This directory should be deleted after the new Uniflo runtime no longer needs it
for reference.

## Target `uniflo/` Structure

```text
uniflo/
├── __init__.py
├── __main__.py
├── uniflo.py
├── agent/
├── api/
├── assets/
├── audit/
├── bus/
├── channels/
├── cli/
├── command/
├── config/
├── cron/
├── heartbeat/
├── memory/
├── providers/
├── runs/
├── security/
├── session/
├── skills/
├── templates/
├── tools/
├── triggers/
├── utils/
├── web/
└── workspace/
```

Some directories already exist because they came from the imported runtime.
Others are target directories that should be added in later stages.

## `uniflo/` Modules

### `uniflo/__init__.py`

Package public surface.

Responsibilities:

- expose package version
- expose stable public classes such as `Uniflo`
- avoid importing heavy runtime dependencies at module import time

### `uniflo/__main__.py`

Python module entrypoint for:

```bash
python -m uniflo
```

It should delegate to the CLI app.

### `uniflo/uniflo.py`

Main facade for programmatic use.

Responsibilities:

- expose `Uniflo`
- provide a small high-level API over the runtime
- keep backward-compatible aliases only when explicitly needed

Over time this should become a stable facade over runs, agents, skills, memory,
and triggers.

### `uniflo/cli/`

Command-line interface implementation.

Responsibilities:

- define `uniflo onboard`
- define `uniflo agent`
- define `uniflo serve`
- define future commands for runs, skills, triggers, and assets
- format user-facing errors

CLI code should orchestrate services, not contain domain logic.

### `uniflo/config/`

Configuration models and loading.

Responsibilities:

- define config schema
- load config from `~/.uniflo/config.json`
- validate provider/channel/runtime configuration
- support environment overrides

Provider-specific and feature-specific config models should live here or in the
owning module with a clear import boundary.

### `uniflo/providers/`

LLM provider adapters.

Responsibilities:

- OpenAI-compatible provider support
- Anthropic, Azure, GitHub Copilot, or other provider adapters
- streaming and non-streaming request handling
- provider error normalization

Business orchestration should not depend on provider implementation details.

### `uniflo/agent/`

Agent runtime.

Responsibilities:

- conversation loop
- tool calling loop
- subagent execution
- short-term interaction context
- model interaction policy

Target adjustment:

- keep agent-specific behavior here
- move platform tools out to `uniflo/tools/`
- move durable memory out to `uniflo/memory/`
- invoke runs through `uniflo/runs/` once available

### `uniflo/tools/`

Platform-level tool registry and tool implementations.

Responsibilities:

- define tool base classes and schemas
- provide filesystem, shell, web, skill, and user-interaction tools
- expose tools to agents and second-level skill execution

This target module should replace the current deep coupling between tools and
`uniflo/agent/tools/`.

### `uniflo/skills/`

Skill lifecycle and built-in skill assets.

Responsibilities:

- discover skills
- install remote skills
- install dependencies
- validate skill structure
- create new skills
- package skills
- expose skill metadata to agents

Target additions:

- skill creation service
- second-level skill builder
- skill install records
- skill execution metadata
- clear separation between built-in skills and user-installed/project skills

### `uniflo/runs/`

Run lifecycle kernel.

Responsibilities:

- create a run from a user request
- track run status
- store inputs, plan, tool calls, outputs, errors, and final result
- expose run timeline
- support recovery and replay where possible

This is one of Uniflo's core product modules and should be added before
restoring workflow APIs.

### `uniflo/assets/`

Personal-space assetization layer.

Responsibilities:

- persist results as assets
- persist plans as assets
- persist second-level skills as assets
- persist triggers as assets
- manage asset metadata and references

The code lives here; actual asset data should be stored through workspace/user
storage, not inside the source directory.

### `uniflo/triggers/`

Unified trigger system.

Responsibilities:

- model manual, cron, interval, calendar, and event triggers
- support flexible date cycles and time windows
- bind triggers to runs or second-level skills
- evaluate due triggers
- record trigger execution history

This should eventually absorb or wrap the current `uniflo/cron/` behavior.

### `uniflo/cron/`

Current imported cron implementation.

Responsibilities:

- keep existing scheduled task behavior running during the transition

Target adjustment:

- keep as compatibility/internal scheduler only if useful
- move product-facing trigger semantics into `uniflo/triggers/`

### `uniflo/memory/`

Durable memory subsystem.

Responsibilities:

- user memory
- session memory
- project/workspace memory
- memory compaction policy
- memory search and retrieval

This should replace direct reliance on agent-local memory files.

### `uniflo/session/`

Conversation/session management.

Responsibilities:

- session identifiers
- message history
- session state boundaries
- channel/session mapping

Session is not the same as durable memory. Session records conversation state;
memory stores longer-lived knowledge.

### `uniflo/audit/`

Trace and evidence layer.

Responsibilities:

- record tool execution events
- record provider calls at a safe metadata level
- record run state transitions
- store execution evidence
- support debugging and user-facing run timelines

This replaces scattered logs with structured trace records.

### `uniflo/api/`

HTTP API layer.

Responsibilities:

- expose server app
- expose OpenAI-compatible chat endpoint where needed
- expose future Uniflo-native APIs for runs, skills, assets, triggers, and
  sessions

API handlers should call services in domain modules rather than implement
business logic directly.

### `uniflo/channels/`

External chat/channel integrations.

Responsibilities:

- Telegram, WeChat, WeCom, Matrix, Discord, Slack, WebSocket, and similar
  channel adapters
- normalize inbound/outbound messages
- connect channel messages to sessions and runs

Channels should remain in the structure so Uniflo can add chat-app integrations
later without reshaping the package again.

### `uniflo/bus/`

Internal event bus.

Responsibilities:

- internal publish/subscribe primitives
- communication between runtime components
- event flow for channels, runs, triggers, and audit where appropriate

This should stay small and infrastructure-focused.

### `uniflo/command/`

Command abstraction used by the imported runtime.

Responsibilities:

- slash-command or built-in command handling
- small command handlers for agent-facing commands

Target adjustment:

- keep only if it remains distinct from CLI and tools
- avoid turning it into a second orchestration layer

### `uniflo/heartbeat/`

Heartbeat/status subsystem.

Responsibilities:

- runtime heartbeat files or status updates
- lightweight health signals for long-running processes

### `uniflo/security/`

Security and guardrail utilities.

Responsibilities:

- network access policy
- execution safety helpers
- path and file access checks
- future permission boundaries for tools and skills

### `uniflo/templates/`

Prompt and runtime templates.

Responsibilities:

- agent identity templates
- memory templates
- reusable prompt snippets

Templates should be versioned carefully because they affect runtime behavior.

### `uniflo/utils/`

Shared low-level helpers.

Responsibilities:

- media/document helpers
- prompt utility functions
- small generic helpers

Business logic should not accumulate here.

### `uniflo/workspace/`

Workspace abstraction.

Responsibilities:

- resolve user workspace paths
- manage runtime directories
- provide storage boundaries for assets, runs, logs, and installed skills

Actual runtime data should be outside the source tree, normally under
`~/.uniflo/workspace`.

### `uniflo/web/`

Web UI package boundary.

Current status:

- exists only as an imported package boundary
- no active bundled web UI dist is used in the current first stage

Target options:

- remove if Uniflo does not ship an embedded web UI
- or reintroduce a Uniflo-native web UI with its own license and assets

## Migration Order

Recommended next implementation order:

1. Add `uniflo/runs/` with a minimal run model, store, and lifecycle service.
2. Add `uniflo/audit/` so runs have traceable execution evidence.
3. Add `uniflo/assets/` to persist results, plans, skills, and triggers.
4. Add `uniflo/triggers/` and wrap the current cron behavior behind it.
5. Split platform tools from `uniflo/agent/tools/` into `uniflo/tools/`.
6. Add `uniflo/memory/` as durable memory separate from sessions.
7. Expand `uniflo/skills/` for skill creation and second-level composition.
8. Rebuild Uniflo-native API routes on top of runs/assets/triggers/skills.
9. Rebuild or replace frontend/API compatibility only after backend contracts
   stabilize.

## Validation Expectations

Every stage should keep these checks passing:

```bash
python -m compileall uniflo apps
python -m pip install -e .
uniflo --help
python -m uniflo --help
uniflo onboard --config ~/.uniflo/config.json
```

When no provider API key is configured, commands may return a clear provider
configuration error. They must not fail with import errors, missing package
errors, or references to archived modules.
