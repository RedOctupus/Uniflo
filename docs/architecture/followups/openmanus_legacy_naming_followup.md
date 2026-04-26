# OpenManus Legacy Naming Follow-up

## Status

Documented follow-up after the P2 main interaction and skill lifecycle work.

## Background

OpenUniflo inherited and adapted parts of the original OpenManus codebase. Some
runtime, prompt, class, module, variable, or documentation names may still carry
OpenManus terminology even when the current product boundary is Uniflo.

This is a naming and architecture hygiene issue. It does not imply the inherited
code is functionally invalid, but it can confuse future ownership, module
boundaries, user-facing terminology, and documentation.

## Remaining Risk

Known risks:

- OpenManus names can obscure whether a component is legacy compatibility code
  or active Uniflo implementation.
- User-facing prompts or API metadata may accidentally expose old product
  terminology.
- Future contributors may place new logic under old names, making module
  ownership harder to reason about.
- Renaming without a controlled compatibility plan can break imports, tests,
  persisted metadata, or external integrations.

## Deferral Decision

Do not opportunistically rename inherited OpenManus symbols inside unrelated P2
feature slices.

Handle this as a focused cleanup slice after the current P2 mainline stabilizes,
or earlier only if a specific OpenManus name leaks into user-facing output or
blocks module ownership clarity.

The cleanup should inventory occurrences first, classify each as user-facing,
public API, internal implementation, compatibility shim, or historical
documentation, then rename only with tests and compatibility forwarders where
needed.

## P2 Impact

This follow-up does not block P2-7 scheduled or condition-triggered execution.

If P2-7 touches files with OpenManus naming, it may avoid adding new OpenManus
terms, but it should not broaden scope into repository-wide renaming unless the
name directly affects the new feature boundary.

## Non-goals

This follow-up is not:

- a functional rewrite of inherited runtime behavior
- a reason to remove compatibility imports without migration
- a P2-7 trigger execution requirement
- Market, identity, memory, recommendation, or learning work
