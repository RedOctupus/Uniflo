# Remote Skill Provider Governance Follow-up

**Created**: 2026-04-24  
**Context**: P2-2 Remote Skill Usability Verification Hardening

Real SkillsMP validation showed that remote search can return weather-looking candidates whose package contents or runtime dependencies do not reliably satisfy the acquisition need.

Observed cases:

- A weather forecast candidate previously installed `find-skills` and was incorrectly accepted before P2-2 hardening.
- Some weather candidates install a matching weather child skill but fail minimum execution because the selected command is unavailable in the local environment.
- Some weather candidates fail at package installation with `skills_add_failed`.
- At least one real candidate, `weather-fetch` from `e3python/wiggum-sandbox`, passed the hardened gate and returned `remote_install`.

Follow-up governance work:

- Track provider candidate quality separately from OpenUniflo acquisition correctness.
- Consider capturing provider-side package metadata that identifies the intended child skill when a source package contains multiple skills.
- Consider adding provider health telemetry for common blocked reasons such as `skills_add_failed`, `command_not_found`, `installed_skill_mismatch`, and `semantic_output_mismatch`.
- Keep P2-2 behavior conservative: remote failures must remain structured failures and must not be converted into local mock success.

`P2-6D` adds a local real-provider guardrail for weather fallback: `weather/forecast`
creation now defaults to Open-Meteo rather than mock, and mock/demo candidates are
visible and deprioritized. This does not solve remote provider package quality;
remote failures must still remain structured failures.

## P2-6D Closeout Deferral

Open-Meteo in `P2-6D` is a local-factory-created first-level skill that uses a
real provider. It satisfies P2 main-loop real validation and must not be treated
as mock data.

It is not yet a Market-governed capability:

- no Market publication workflow
- no remote installation governance for this local factory artifact
- no identity or permission model
- no version governance or distribution policy

This remains deferred to P4 identity / Market / governance work. It does not
block `P2-7`, because trigger execution only requires local or personal-space
saved second-level skills and can use the existing local real-provider skill.

## P2-8 Update

`P2-8` strengthens the local usability gate but does not move provider
governance into P2:

- remote command skills are no longer attributed as `adapter_name=mock` by
  default
- mock/demo candidates remain visible and degraded
- semantic mismatches such as Shanghai validation input with London-only output
  fail verification
- auto-compose remote confirmation can pause and resume without pretending
  remote success

Provider quality telemetry, package trust, publication policy, identity,
permissions, version governance, and Market distribution remain P4 work.

## P2-10 Update

`P2-10` closes the OpenUniflo-side remote acquisition correctness gap without
turning provider governance into a P2 requirement:

- confirmed remote candidates now carry candidate/source evidence through
  install, dependency, verification, and continuation
- installed child Skills are accepted only after identity matching against the
  candidate, source/package hints, parsed `SKILL.md`, command identity,
  manifest/capability evidence, and acquisition need
- dependency installation remains explicit-confirmation gated and allowlisted
- `remote_install` requires `execution_verified=true`
- install, dependency, command, semantic, mock/demo, and mismatch failures stay
  structured and do not become local mock success

Provider ranking, package trust, publication review, identity, permissions,
version governance, and Market distribution remain P4 follow-up work.
