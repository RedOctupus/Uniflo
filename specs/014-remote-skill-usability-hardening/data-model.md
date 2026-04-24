# Data Model: P2-2 Remote Skill Usability Verification Hardening

## Remote Candidate

- `source_type`: remote provider such as `skillsmp`
- `source_ref`: provider source reference or package URL
- `name`: candidate display name
- `description`: candidate description
- `metadata`: provider metadata used only as matching evidence
- Validation: candidate identity can inform install selection but cannot by itself prove installed usability

## Installed Remote Skill

- `manifest.skill_id`
- `manifest.name`
- `manifest.platform`
- `manifest.category`
- `manifest.description`
- `manifest.source_type`
- `manifest.source_ref`
- parsed `SKILL.md` name and description
- Validation: actual installed identity must match request platform/category and be explainably related to candidate/source_ref/need

## Skill Acquisition Need

- `original_query`
- `normalized_query`
- `platform`
- `category`
- `search_terms`
- `constraints`
- Validation: these terms form the minimum matching vocabulary for install selection and semantic output validation

## Usability Verification

- `dependency_ready`
- `missing_dependencies`
- `dependency_install_attempted`
- `execution_verified`
- `execution_status`
- `selected_command`
- `report_path`
- `summary`
- `blocked_reason`
- State transitions:
  - dependency blocked -> `execution_verified=false`
  - installed identity mismatch -> `execution_verified=false`, `blocked_reason=installed_skill_mismatch`
  - command or output mismatch -> `execution_verified=false`, stable semantic blocked reason
  - all gates pass -> `execution_verified=true`
