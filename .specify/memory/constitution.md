<!--
Sync Impact Report
Version change: template -> 1.0.0
Modified principles:
- Template principle 1 -> I. Product Positioning
- Template principle 2 -> II. Reference Boundary
- Template principle 3 -> III. Spec-First Development
- Template principle 4 -> IV. Implementation Readiness
- Template principle 5 -> V. Incremental Delivery
Added sections:
- Quality and Validation
- Development Workflow Governance
Removed sections:
- Placeholder-only template sections
Templates requiring updates:
- UPDATED .specify/templates/plan-template.md
- UPDATED .specify/templates/spec-template.md
- UPDATED .specify/templates/tasks-template.md
- CHECKED .specify/templates/commands/*.md (directory absent; no command files to update)
- CHECKED README.md (already aligned with product positioning; no edit required)
Follow-up TODOs: None
-->

# Uniflo Constitution

## Core Principles

### I. Product Positioning

Uniflo MUST be governed as an out-of-the-box intelligent application platform
for real user tasks, not as a clone of DeerFlow, Hermes Agent, or any other
external project. Its core goal is to turn user intent into usable results or
plans by orchestrating public data access, reusable Skills, Agents, execution
chains, traceability, and governance.

Core capabilities are: user-intent intake, multi-platform public data access,
Skill and Agent orchestration, second-level Skill / Run execution chains,
result generation, execution traceability, sharing boundaries, privacy
protection, and sensitive-data handling. External project features are reference
capabilities only until they are translated into Uniflo-specific requirements,
flows, contracts, and acceptance criteria.

Rationale: product decisions must preserve Uniflo's own target users, workflows,
and engineering boundaries instead of importing another project's architecture
or feature set by default.

### II. Reference Boundary

DeerFlow and Hermes Agent MAY be used as sources of ideas, but they MUST NOT be
treated as implementation blueprints. Every referenced external concept MUST be
classified before planning:

- **Borrow**: the concept directly supports Uniflo's product positioning and can
  be expressed as a Uniflo requirement.
- **Adapt**: the concept is useful only after changing scope, user flow, data
  model, security boundary, or execution model for Uniflo.
- **Do not copy**: the concept conflicts with Uniflo's positioning, current
  architecture, privacy model, delivery phase, or validation capacity.

Borrowed or adapted concepts MUST be rewritten as Uniflo-specific requirements,
design decisions, dependencies, constraints, and acceptance criteria. A feature
MUST NOT be justified only by saying that an external project has it.

Rationale: reference projects can improve thinking, but only Uniflo-specific
artifacts can guide implementation and review.

### III. Spec-First Development

Features that cross modules, cross workflows, introduce long-running execution,
or affect Skill orchestration, sharing, provenance, privacy, desensitization,
permissions, or auditability MUST start with a clear feature specification before
implementation begins.

Implementation MUST NOT begin while user goals, scope boundaries, acceptance
criteria, data exposure, or failure behavior remain unclear. Unclear items MUST
be marked and resolved through specification or clarification before plan,
tasks, or code changes proceed.

Rationale: Uniflo's value depends on coordinated behavior across data access,
business logic, orchestration, audit trace, and frontend modules; implicit
requirements create hidden coupling and unverifiable results.

### IV. Implementation Readiness

A feature is ready for development only when its specification and plan define
all of the following:

- target user and product goal
- in-scope and out-of-scope behavior
- prioritized user scenarios
- core workflow and state transitions
- affected modules, contracts, and dependencies
- data sources, data retention, privacy, and desensitization constraints
- permission, audit, traceability, and sharing requirements when applicable
- expected error, timeout, retry, and partial-result behavior
- measurable acceptance criteria and independent validation method

If any required item is missing, the plan MUST record it as a blocking
clarification or explicitly justify why it is not applicable.

Rationale: readiness criteria keep development focused on executable work rather
than broad intent.

### V. Incremental Delivery

Uniflo features MUST be delivered in small, reviewable, independently verifiable
increments. Each increment MUST map to a prioritized user scenario or a blocking
foundation task. Scope MUST NOT expand implicitly during planning, task
generation, or implementation.

Specifications, plans, tasks, and code MUST remain synchronized. When a design
decision changes scope, workflow, data exposure, or acceptance behavior, the
specification and plan MUST be updated before tasks or code continue.

Rationale: incremental delivery makes cross-module behavior reviewable and keeps
the product roadmap from being replaced by opportunistic implementation.

## Quality and Validation

Requirement quality is a first-class deliverable. Before plan, tasks, or
implementation work proceeds, the current specification MUST be checked for:

- consistency with Uniflo product positioning
- explicit reference-boundary classification for external inspirations
- clear scope and non-goals
- independently testable user scenarios
- specific functional requirements
- privacy, desensitization, provenance, sharing, and audit implications
- executable constraints and dependency assumptions
- measurable success criteria
- acceptance scenarios that can be verified without relying on implementation
  details

The `speckit-analyze` workflow SHOULD be used before planning or task generation
when a feature affects multiple modules, long-running execution, Skills, sharing,
traceability, privacy, or desensitization. Any quality gap found by analysis
MUST be resolved, explicitly deferred with rationale, or scoped out before
implementation.

## Development Workflow Governance

Speckit Specify, Analyze, Plan, Tasks, and Implement outputs MUST follow this
constitution as the highest project-level product and requirements governance
rule. `AGENTS.md` remains the source for repository structure, commands, coding
style, testing, and security hygiene; this constitution governs product
positioning, requirement quality, scope boundaries, and implementation readiness.

The expected workflow is:

1. Specify the feature in Uniflo terms, including product fit and scope boundary.
2. Analyze spec quality before plan/tasks when the feature is cross-module or
   governance-sensitive.
3. Plan only after the spec can support implementation decisions.
4. Generate tasks only from synchronized spec and plan artifacts.
5. Implement only tasks that trace back to accepted requirements and scenarios.

Plans and tasks MUST preserve traceability from product goal to user scenario,
requirement, design decision, task, test or validation step, and code change.

## Governance

This constitution supersedes informal product or requirements practices for
Uniflo. Repository engineering rules in `AGENTS.md` continue to apply unless they
conflict with this constitution's product governance rules; when they conflict,
the constitution controls product and requirements decisions while `AGENTS.md`
controls local implementation conventions.

Amendments require a documented change to this file, an updated Sync Impact
Report, and review of affected Spec Kit templates. Any amendment that removes or
redefines a principle requires a MAJOR version bump. Any amendment that adds a
principle or materially expands governance requires a MINOR version bump.
Clarifications that do not change governance semantics require a PATCH version
bump.

Every feature review MUST check constitution compliance before implementation
is accepted. Non-compliance MUST be corrected or recorded as an explicit,
time-bound exception with rationale, owner, and follow-up validation.

**Version**: 1.0.0 | **Ratified**: 2026-04-20 | **Last Amended**: 2026-04-20
