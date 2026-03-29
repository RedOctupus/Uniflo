# Daytona Sandbox Runtime

This directory contains the Daytona-backed sandbox runtime used by the
orchestration layer.

## Purpose

- Create or resume Daytona sandboxes for agent-driven browser and desktop tasks
- Start the sandbox supervisor/session process
- Provide a shared base for Daytona-backed tools

## Scope in the refactored repository

- Runtime implementation lives here under `modules/orchestration/runtime/daytona`
- Callers should use orchestration tools or agents instead of importing Daytona
  internals directly
- This is the current-structure landing place for the old
  `skills-agent-proto/UniFlo/app/daytona/*` code

## Prerequisites

- Install the `daytona` Python package in the active environment
- Configure the Daytona section in [`config/config.toml`](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/config/config.toml)
- Provide a valid Daytona API key

## Main files

- [`sandbox.py`](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/runtime/daytona/sandbox.py)
  - Creates, starts, resumes, and deletes Daytona sandboxes
- [`tool_base.py`](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/runtime/daytona/tool_base.py)
  - Shared base class for Daytona-backed tools

## Notes

- This runtime is optional. The main workflow API can still start without using
  Daytona-backed tools.
- When Daytona-specific work is added, keep it under the current `modules/`
  structure and do not restore the old `app/daytona/*` layout.
