# Research: Checkpoint Minimum And Recovery Boundary

## Decision 1: Extend `RunCheckpoint` additively instead of introducing a new persistence object

**Decision**: Reuse the existing `RunCheckpoint` concept in `shared/schemas/run.py` and `RunStore`, but expand it into a real minimal checkpoint record with plan/version, checkpoint kind, status, summary, recovery metadata, and bounded reference ids.

**Rationale**:

- The repository already has a checkpoint table and schema placeholder.
- Reusing that object keeps the public model run-centric and avoids a second audit concept.
- Additive columns let older rows remain readable while newer rows gain operational meaning.

**Alternatives considered**:

- Introduce a separate `RecoveryBoundary` table/model: rejected because it duplicates ownership and widens contract surface.
- Keep the current stage-only checkpoint shape and encode meaning only in events: rejected because recovery eligibility would stay implicit and hard to query.

## Decision 2: Make the approve/execute bridge the authoritative checkpoint lifecycle

**Decision**: Record checkpoints only in the real `apply_plan_action(... approve ...)` and execution-bridge result path. Legacy `advance_run()` and checkpoint resume helpers may remain only if aligned or explicitly compatibility-only.

**Rationale**:

- `003`-`005` already define the real user-visible run mainline.
- The old generic checkpoint helpers are not on the actual approve path and would otherwise create contradictory semantics.
- The user explicitly asked not to create a second execution mainline.

**Alternatives considered**:

- Continue creating checkpoints mainly in `advance_run()`: rejected because it leaves real execution under-modeled.
- Remove legacy helpers entirely in this slice: rejected because it risks unrelated regression scope.

## Decision 3: Use boundary checkpoints, not partial execution replay state

**Decision**: A checkpoint stores only bounded business metadata and a `shared_context_snapshot`. It does not store tool progress, executor internals, or provider/runtime blobs.

**Rationale**:

- The slice goal is minimum checkpoint / restore / recovery boundary, not a full replay engine.
- Privacy constraints explicitly prohibit raw runtime data exposure.
- The current mainline can safely recover only by re-entering the same bridge, not by replaying mid-step state.

**Alternatives considered**:

- Snapshot full executor/request state: rejected as too wide, brittle, and privacy-risky.
- Store only checkpoint ids and infer everything from events: rejected because audit queries need a direct bounded checkpoint model.

## Decision 4: Recover from the latest eligible approved boundary

**Decision**: Recovery is allowed only from the latest eligible checkpoint tied to the current approved plan version, and operationally restores to a deterministic pre-execution state before re-entering the same bridge.

**Rationale**:

- This policy prevents ambiguity when multiple checkpoints exist.
- It keeps recovery behavior deterministic and easy to audit.
- It avoids step-level replay semantics that the current executor does not support.

**Alternatives considered**:

- Allow recovery from any eligible checkpoint: rejected because ordering and replay semantics would become unclear.
- Recover from execution-start checkpoints directly: rejected because mid-flight executor state is not safely restorable in this slice.

## Decision 5: Failure checkpoints remain auditable even when recovery points elsewhere

**Decision**: The system records failure-boundary checkpoints for explainability, but the actionable recovery target remains the latest eligible approved/pre-execution checkpoint.

**Rationale**:

- Users and auditors still need to know where failure happened.
- Recovering from failure directly would imply replaying partial execution state or hidden retry semantics.
- Separating “where it failed” from “where recovery may restart” keeps the model minimal and understandable.

**Alternatives considered**:

- Make failure checkpoints directly recoverable: rejected because it implies deeper executor state restoration than this slice permits.

## Decision 6: Add one dedicated run-owned recovery interface

**Decision**: Add one dedicated recovery action outside plan actions:

- API: `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`
- CLI: `run-plan recover --run-id ... --checkpoint-id ...`

**Rationale**:

- Recovery is not a plan action; it acts on a run checkpoint boundary.
- A dedicated route/command keeps ownership explicit and avoids overloading approve/replan semantics.
- The current API/CLI already expose run-owned operations cleanly enough for one additive entrypoint.

**Alternatives considered**:

- Overload plan action `approve` with retry/recover flags: rejected because it mixes confirmation and recovery semantics.
- Add a generic scheduler/job retry endpoint: rejected as out of scope.

## Decision 7: Replan invalidates prior plan-version checkpoints

**Decision**: Any checkpoint tied to a superseded plan version becomes invalidated or superseded during replan flow.

**Rationale**:

- Recovery must never silently cross plan-version boundaries.
- The repo already treats plan version as a strong concurrency and correctness boundary.
- Invalidating old checkpoints keeps audit history while preventing unsafe reuse.

**Alternatives considered**:

- Preserve old checkpoints as still recoverable if shared context looks similar: rejected because the recovery contract would become heuristic and hard to defend.
