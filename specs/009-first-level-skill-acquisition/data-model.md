# Data Model: First-level Skill Retrieval And Acquisition

## SkillAcquisitionRequest

Structured input for P2-2 acquisition.

Fields:

- `query`: user skill need/search text.
- `platform`: optional first-level platform constraint.
- `category`: optional first-level category constraint.
- `limit`: maximum candidates per source.
- `remote_sources`: ordered remote source types; defaults to `skillsmp`, `skillhub`.
- `remote_source_ref`: optional explicit remote reference, primarily for GitHub URL installs.
- `allow_create_fallback`: whether P2-1 controlled creation may run after local/remote miss or blocked install.
- `creation_request`: optional controlled P2-1 creation request payload.

Validation:

- `query` must be non-empty.
- `limit` is bounded to a small positive value.
- `github` in `remote_sources` requires `remote_source_ref`.

## SkillAcquisitionExplanationStep

Bounded explanation item for one branch decision.

Fields:

- `stage`: one of `local_hit`, `local_miss`, `remote_hit`, `remote_install`, `remote_miss`, `local_create_fallback`, `failure`.
- `reason`: short safe reason.
- `source_type`: optional source type.
- `source_ref`: optional source reference.
- `candidate_count`: optional summarized count.
- `candidates`: optional bounded candidate summaries.
- `blocked_reason`: optional safe blocked/failure text.
- `metadata`: optional bounded metadata such as installed skill id.

Validation:

- Candidate summaries must be capped.
- Blocked reasons must not include stack traces, secrets, or raw provider payloads.

## SkillAcquisitionResult

Final acquisition outcome.

Fields:

- `status`: `local_hit`, `remote_install`, `local_create_fallback`, or `failed`.
- `skill_id`: selected or created skill id when available.
- `manifest`: local manifest when available.
- `installed_path`: local installed skill directory when available.
- `source_type`: final source type.
- `source_ref`: final source reference.
- `explanation`: ordered explanation steps.
- `failure`: optional bounded final failure summary.

State transitions:

- `local_hit`: local runnable candidate selected.
- `remote_install`: remote candidate installed and verified locally.
- `local_create_fallback`: P2-1 creation fallback succeeded.
- `failed`: no permitted branch produced a runnable skill.
