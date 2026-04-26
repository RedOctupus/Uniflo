# Research: P2-2 Remote Skill Usability Verification Hardening

## Decision 1: Treat remote package contents as untrusted until child skill identity matches

**Decision**: SkillsMP install selection must score every importable child skill against the source reference, candidate metadata, and acquisition need before accepting it.

**Rationale**: Real validation showed a weather forecast candidate installing `find-skills`, which proves package importability is not enough.

**Alternatives considered**: Keep first-importable behavior and rely on execution verification. Rejected because `find-skills` executed successfully and still failed the user need.

## Decision 2: Semantic output validation is part of execution verification

**Decision**: `execution_verified=true` requires both tool success and output that is not empty, not help/banner/no-result text, not an unresolved placeholder, and minimally related to the need.

**Rationale**: Command exit status proves only process execution, not usable skill behavior.

**Alternatives considered**: Add provider-specific allowlists. Rejected for this slice because the hardening should apply to all remote command-style skills without a protocol rewrite.

## Decision 3: Stable blocked reasons remain string-based

**Decision**: Reuse `SkillUsabilityVerification.blocked_reason` with stable string values rather than adding a new enum in this slice.

**Rationale**: Current acquisition results already carry blocked reasons through explanations and verification objects. A small string convention avoids schema churn while satisfying structured failure needs.

**Alternatives considered**: Add a new Pydantic enum. Deferred because the existing API can express the needed values and downstream callers already inspect strings.

## Decision 4: Real provider failures are documented, not hidden

**Decision**: Real SkillsMP validation may end with structured rejection rather than real `remote_install`; this is acceptable if the previous false positive is fixed and the provider blocker is explicit.

**Rationale**: Upstream candidate quality and package installability are outside this slice.

**Alternatives considered**: Fall back to controlled local creation and report success. Rejected because it would mask remote provider defects.
