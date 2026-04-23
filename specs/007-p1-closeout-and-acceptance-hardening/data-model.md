# Data Model: P1 Closeout And Acceptance Hardening

## P1 Closeout Record

**Purpose**: The canonical repository document that explains what `001`-`006` delivered, what the current P1 run chain guarantees, and why P1 can be declared complete.

**Required Content**:

- summary of `001` through `006`
- current P1 capability statement
- exact completed-chain guarantees
- explicit `P1 complete now` section
- explicit `accepted residual follow-ups` section
- explicit `explicitly not part of P1` section
- validation evidence summary

**Validation Rules**:

- Must live in the main docs tree, not only inside `specs/007...`.
- Must not claim capabilities that are not covered by the shipped `001`-`006` mainline and acceptance evidence.
- Must distinguish completed scope from deferred follow-up clearly enough that a reviewer can classify remaining work without inference.

## Acceptance Runbook

**Purpose**: The operational document that defines the exact automated regression gate and the exact real-scene validation flow used for P1 closeout.

**Required Content**:

- fixed automated regression command set
- fixed real-scene validation procedure
- expected planner/binding/approval/execution/checkpoint/recovery observations
- recorded pass/fail evidence
- blocker/fix/retest notes if validation reveals a regression

**Validation Rules**:

- Must live in `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md`.
- Must be executable from the current repository without inventing new runtime surfaces.
- Must remain privacy-safe and avoid storing secrets, raw prompts, or raw provider responses.

## Residual Follow-up Item

**Purpose**: A known issue that is real but intentionally deferred beyond P1 closeout.

**Required Content**:

- concise problem summary
- current status
- why it is not part of `007`
- suggested future direction

**Validation Rules**:

- Must be indexed from `docs/architecture/followups/README.md`.
- Must not be used to hide a missing mandatory P1 acceptance behavior.
- Should only be created when the issue is broader than minimal hardening or cannot be safely fixed in `007`.

## Acceptance Blocker Fix

**Purpose**: A minimal code/test correction applied only when the final regression gate or real-scene validation exposes a blocker in the shipped mainline.

**Required Attributes**:

- existing owner module
- smallest viable behavior correction
- regression test coverage
- rerun evidence

**Validation Rules**:

- Must remain inside the existing run-chain owners.
- Must not introduce a second execution path or broader roadmap scope.
- Must be tied directly to a failing automated or real-scene acceptance signal.

## Roadmap Status Entry

**Purpose**: The wording in roadmap and capability documents that expresses whether the P1 run chain is complete, partially complete, or deferred.

**Relevant Surfaces**:

- `docs/feature_requirements/roadmap/core_function_requirements.md`
- `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`
- `docs/feature_requirements/roadmap/README.md`

**Validation Rules**:

- Current wording must not materially contradict the accepted closeout record.
- P1-complete items should be marked accordingly.
- P2/P3 items should remain deferred rather than being reclassified as shipped.
