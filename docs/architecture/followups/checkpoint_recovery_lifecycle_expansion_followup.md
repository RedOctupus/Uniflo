# Checkpoint Recovery Lifecycle Expansion Follow-up

## Background

`006-checkpoint-minimum-and-recovery-boundary` adds the first real run-owned checkpoint model to the `Run -> Plan -> auto bind -> approve -> execute` mainline and introduces one controlled recovery action that re-enters the existing execution bridge.

The shipped policy is intentionally narrow:

- approval, execution, failure, and completion checkpoints are recorded
- only the latest eligible approved boundary is recoverable
- recovery restores bounded shared context and reuses the same bridge

## Why This Is Still Follow-up Work

The minimal model is enough for P1 auditability and controlled recovery, but several richer lifecycle questions are intentionally deferred:

1. Approval checkpoints remain available even after a later recovered run completes, because the current policy optimizes for explainability and deterministic retry rather than terminal supersession cleanup.
2. Failure checkpoints explain where a run failed, but they are not directly recoverable; recovery always jumps back to the latest eligible approved boundary.
3. Execution checkpoints are audit-only and do not yet support finer-grained restore semantics.
4. Legacy non-mainline checkpoint helpers still exist for compatibility and may deserve stricter demotion or removal once scheduler/recovery work advances.

## Recommended Follow-up Scope

1. Define a clearer terminal supersession policy for approval checkpoints after successful recovery or terminal completion.
2. Decide whether failure checkpoints should remain purely explanatory or gain more explicit linkage to the approved recovery boundary.
3. Evaluate whether future scheduler/background recovery work should reuse the current checkpoint object directly or layer a separate job-run recovery policy above it.
4. Revisit legacy `advance_run` / `resume_run_from_checkpoint` helpers and either fully align them with the new checkpoint lifecycle or retire them from public-facing paths.

## Non-goals

- This follow-up does not require introducing scheduler orchestration now.
- This follow-up does not require mid-step replay or heavy runtime snapshots.
- This follow-up does not require changing `003` / `004` / `005` run binding or execution semantics.
