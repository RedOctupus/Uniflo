# Tool Access Simulation Report

Date: 2026-05-19
Updated: 2026-05-20

This report records the local simulation used as the baseline for the Tool Access
dispatch and one-click authorization work.

## Summary

- Controlled file tools behave as expected: `local_document_apply` and `file_manage`
  request authorization before mutating paths outside the workspace.
- `exec` static external paths are blocked before execution and request high-risk
  authorization.
- Python `exec` scripts that compute external paths at runtime are blocked by the
  Python runtime guard and request high-risk authorization.
- Workspace-local writes do not request high-risk authorization.
- Windows `cmd /c` quoting made inline `python -c "..."` simulations fail with a
  Python syntax error before any file write; that result is not treated as a
  security conclusion.

## Scenarios

| Scenario | Tool path | Expected result | Observed result |
| --- | --- | --- | --- |
| Save workspace result to Desktop and reject | `local_document_apply(save_as)` | Authorization request, no target write | Request denied; target did not exist |
| Save workspace result to Desktop and approve | `local_document_apply(save_as)` | Authorization request, target write | Request approved; target existed |
| Copy workspace file to Desktop | `file_manage(copy)` | Authorization request, target write, snapshot | Request approved; target existed; file snapshot created |
| Hardcoded external path in workspace script | `exec("python script.py")` | High-risk request, no target write if rejected | `deny.exec.command_path_outside_workspace`; target unchanged |
| Dynamic `Path.home() / "Desktop"` write | `exec("python script.py")` | Runtime guard high-risk request | `deny.exec.runtime_external_path`; target unchanged when rejected |
| Dynamic `Path.home()` write with approval | `exec("python script.py")` | One-shot retry writes exact target | Request approved; target existed |
| Dynamic `expanduser("~")` copy | `exec("python script.py")` | Runtime guard high-risk request | `deny.exec.runtime_external_path`; target unchanged when rejected |
| Workspace-local write | `exec("python script.py")` | No authorization prompt | No request; workspace target existed |

## Follow-Up Baseline

The remaining product issue is dispatch quality, not only low-level blocking:

- For “save generated file to Desktop”, the preferred tool is `local_document_apply`.
- For “organize local folder”, the preferred tool is `file_manage` or a dedicated organize service.
- `exec` should only be selected for local files when the user explicitly asks for local command execution.

The one-click authorization implementation builds on this baseline by adding
session-scoped grants for controlled file tools and a separate high-risk grant
path for local command execution.

## 2026-05-20 Implementation Update

Implemented after the simulation:

- Added session-scoped grants for `local_file_tools` and `local_exec`.
- Added the `Settings > Local Permissions` page so users can grant temporary
  current-session access for a selected folder.
- Kept ordinary file-tool grants separate from high-risk local command grants;
  one kind of grant does not authorize the other.
- Updated `ToolAccessRequestModal` so ordinary file requests can offer a
  controlled-file-tool session grant, while command execution keeps the
  high-risk red/black warning path.
- Updated dispatch guidance so saving generated output to Desktop/Documents or
  another local path prefers `local_document_apply`, and local-folder
  organization prefers `file_manage`.

Current effect:

- The original screenshot-like scenario, where a workspace Python script
  dynamically computed a Desktop path and copied a generated file there, is now
  intercepted by the Python runtime guard as `deny.exec.runtime_external_path`.
- If the user rejects the high-risk request, the external target stays
  unchanged.
- If the user approves, only the same command and the precise approved target,
  or the explicitly granted current-session folder for `local_exec`, is allowed.
- Workspace-local generation remains unaffected and does not show the high-risk
  prompt.

Known limit:

- This is not a full OS sandbox. The runtime guard currently covers Python file
  mutation APIs and the static exec wrapper covers visible external paths, but
  native programs, non-Python runtimes, and child processes can still require a
  stronger operating-system-level broker in a later iteration.

Recommended follow-up:

- Build an OS-level file broker/sandbox layer that observes or mediates actual
  filesystem effects across Python, PowerShell, Node, native tools, symlinks,
  junctions, and child processes.
