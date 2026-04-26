# Contract: Remote Skill Install And Dependency Execution

## SkillAcquisitionResult Additive Evidence

Existing status values remain compatible. Remote and dependency paths may include:

```json
{
  "status": "remote_install | remote_confirmation_required | dependency_confirmation_required | failed",
  "skill_id": "weather_forecast_weather-fetch",
  "source_type": "skillsmp",
  "source_ref": "https://example/source",
  "remote_install_evidence": {
    "candidate_source_ref": "https://example/source",
    "candidate_name": "Weather Fetch",
    "candidate_description": "Fetch weather forecasts.",
    "installed_skill_id": "weather_forecast_weather-fetch",
    "installed_path": "skills/user/weather_forecast_weather-fetch",
    "manifest_name": "weather-fetch",
    "manifest_platform": "weather",
    "manifest_category": "forecast",
    "parsed_name": "weather-fetch",
    "parsed_description": "Fetch weather forecasts.",
    "selected_command": "curl -s wttr.in/Shanghai?format=4",
    "identity_match": true,
    "mismatch_reason": ""
  },
  "usability_verification": {
    "dependency_ready": true,
    "dependency_install_attempted": false,
    "execution_verified": true,
    "execution_status": "completed",
    "selected_command": "curl -s wttr.in/Shanghai?format=4",
    "output_summary": "Shanghai: cloudy, 12C",
    "semantic_verification_status": "completed",
    "error_code": "",
    "blocked_reason": "",
    "provider": "skillsmp",
    "source_type": "skillsmp",
    "is_mock_or_demo": false
  }
}
```

## Stable Error Codes

- `remote_install_failed`: provider install did not produce a runnable local Skill.
- `skills_add_failed`: `skills add` command failed.
- `installed_skill_mismatch`: installed Skill identity does not match confirmed candidate or need.
- `dependency_confirmation_required`: dependency installation is pending explicit confirmation.
- `dependency_install_failed`: confirmed dependency installation failed or dependencies remain missing.
- `command_not_found`: verification command or dependency command is unavailable.
- `execution_verification_failed`: verification execution failed generically.
- `semantic_mismatch`: output is not relevant to the user need or constraints.
- `mock_or_demo_output`: output or manifest indicates mock/demo/example-only behavior.
- `provider_unavailable`: remote source, LLM, network, or credential path is unavailable.

## Chat Pending Contract

Remote/dependency pending metadata must include:

```json
{
  "pending_state": "remote_confirmation",
  "confirmation_required": true,
  "no_execution_until_confirmed": true,
  "acquisition": {
    "status": "remote_confirmation_required",
    "pending_remote_candidate": {
      "source_type": "skillsmp",
      "source_ref": "source-ref",
      "name": "Remote Weather"
    }
  }
}
```

Ambiguous replies preserve the pending state. Explicit confirmation resumes installation or dependency installation. Explicit rejection returns structured cancellation/failure.

## Auto-Compose Continuation Contract

Auto-compose pending state must retain:

```json
{
  "continuation": {
    "request": {},
    "plan": {},
    "acquisition_results": [],
    "current_need_index": 0,
    "pending_acquisition_request": {},
    "pending_acquisition_status": "remote_confirmation_required",
    "pending_acquisition_result": {}
  }
}
```

After confirmation, the same continuation resumes the pending acquisition and then continues remaining first-level needs, assembly, execution validation, and candidate confirmation.
