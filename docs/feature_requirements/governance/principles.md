# Governance Principles

## Purpose

This document defines the minimum governance principles that P1 module documents must reference while the feature requirements structure is being split into frontend, backend, shared contracts, and testing workstreams.

## Principles

- Keep P1 focused on platform foundation: Run, Plan, Event/Audit, Checkpoint/Restore, and the P1 subset of Skill/Asset.
- P1 is accepted; new roadmap scope should follow the current P2/P3/P4 boundary instead of reopening P1.
- Keep Market out of P2 until login, identity, permissions, and publish governance exist.
- Keep memory, recommendation, learning, and broader recovery out of P2 unless a slice explicitly reaches P3.
- Shared contracts should lead cross-boundary behavior before frontend or backend modules depend on ad hoc shapes.
- User-visible state must be traceable to backend state and testable through service or integration checks.
- Historical phase documents are reference material only, not the current organizing structure.

## Related Documents

- [Core function requirements index](../roadmap/core_function_requirements.md)
- [Reference boundary](./reference_boundary.md)
- [Implementation framework matrix](../roadmap/capability_matrices/implementation_framework_core_function_matrix.md)
- [User interaction matrix](../roadmap/capability_matrices/user_interaction_core_function_matrix.md)
