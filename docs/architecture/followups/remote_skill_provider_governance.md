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
