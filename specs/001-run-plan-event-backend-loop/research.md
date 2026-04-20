# Research: Run Plan Event Backend Loop

## Decision: Use existing layered Python backend and SQLite-backed run store

**Rationale**: The repository already has `shared/schemas/run.py`, `modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`, FastAPI routes, CLI entrypoints, and pytest coverage around run creation. Extending these keeps the slice small and verifiable.

**Alternatives considered**:

- New standalone run-plan service: rejected because it would create another execution spine before the current run kernel is stabilized.
- Frontend-led implementation: rejected because the spec requires backend/API/CLI validation first.

## Decision: Stabilize shared contracts before route behavior

**Rationale**: Governance requires shared contracts to lead cross-boundary behavior. `run_plan_event.md` already defines `Run`, `Plan`, `RunEvent`, `Checkpoint`, `RunEnvironment`, `ArtifactRef`, and `AuditRelationRef` boundaries. API, CLI, and future frontend responses should align to these shapes instead of route-specific payloads.

**Alternatives considered**:

- Keep ad hoc API dicts only: rejected because future frontend and tests would need to reverse-engineer route-specific shapes.
- Fully replace all existing run schema names immediately: rejected as too broad; explicit adapters or incremental schema alignment can preserve existing tests while new surfaces expose P1 names.

## Decision: Use explicit plan versions and plan action validation

**Rationale**: The spec requires approve/reject/replan and stale-version rejection. A `plan_id` plus `version` is the minimum reliable way to prevent accidental mutation of superseded plans and to preserve traceability.

**Alternatives considered**:

- Single mutable plan row without versions: rejected because replan traceability and stale action validation would be weak.
- Full editable plan diff model: rejected because rich edit/diff is explicitly deferred.

## Decision: Add per-run monotonic event sequence

**Rationale**: Current event ordering by timestamp is not sufficient for deterministic timeline validation. A per-run `seq` satisfies the shared contract and allows service/integration tests to assert strict ordering.

**Alternatives considered**:

- Timestamp-only order: rejected because concurrent or same-second events can be ambiguous.
- Global sequence only: rejected because the contract requires per-run timeline ordering; global sequence can be added later if needed.

## Decision: Keep checkpoint, environment, artifact, and relation support as minimal references

**Rationale**: The spec requires visible placeholder/query boundaries but explicitly defers full checkpoint restore and complex artifact management. Returning explicit empty or unavailable reference structures lets future UI depend on stable fields without expanding implementation scope.

**Alternatives considered**:

- Omit these fields until implemented: rejected because frontend compatibility and acceptance criteria require explicit structures.
- Build full checkpoint restore and artifact browser now: rejected as deferred scope.

## Decision: Provide both API and CLI validation

**Rationale**: The feature must be provable without a frontend. FastAPI TestClient and local CLI commands cover developer verification, automated tests, and quick manual checks.

**Alternatives considered**:

- API-only validation: rejected because the spec asks for CLI validation if suitable, and the repo already has CLI entrypoint patterns.
- UI validation: rejected because frontend is not a gating item.

## Decision: Approved plan can stop at a backend handoff state

**Rationale**: The feature is the minimum plan-control loop, not a full execution or skill creation loop. Approval should update run/plan state and emit events; actual execution can be deferred unless an existing minimal path can be reused without broadening scope.

**Alternatives considered**:

- Trigger full execution on approval: rejected because it risks pulling in skill reuse/creation and multi-agent execution.
- Treat approval as terminal completed: rejected because it may misrepresent execution as finished. A handoff/running or controlled state should be chosen explicitly during implementation.
