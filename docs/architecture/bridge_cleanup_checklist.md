# Bridge Cleanup Checklist

## Deleted In Final Shell Migration

- `backend/app/**`
- `backend/main.py`
- `backend/run_flow.py`
- `backend/run_mcp.py`
- `backend/run_mcp_server.py`
- `backend/run_service.py`
- `backend/sandbox_main.py`

## Legacy Directories Kept For One More Cycle

- `legacy/src/app/**`
- `modules/orchestration/legacy/**`

## Historical Reference Only

- `backend/app/agent/base.py`
- `backend/app/agent/browser.py`
- `backend/app/agent/data_analysis.py`
- `backend/app/agent/manus.py`
- `backend/app/agent/mcp.py`
- `backend/app/agent/react.py`
- `backend/app/agent/sandbox_agent.py`
- `backend/app/agent/skill_factory.py`
- `backend/app/agent/toolcall.py`
- `backend/app/data_ingest/connectors.py`
- `backend/app/data_ingest/models.py`
- `backend/app/data_ingest/service.py`
- `backend/app/daytona/sandbox.py`
- `backend/app/daytona/tool_base.py`
- `backend/app/mcp/server.py`
- `backend/app/tool/ask_human.py`
- `backend/app/tool/bash.py`
- `backend/app/tool/browser_use_tool.py`
- `backend/app/tool/computer_use_tool.py`
- `backend/app/tool/crawl4ai.py`
- `backend/app/tool/file_operators.py`
- `backend/app/tool/mcp.py`
- `backend/app/tool/planning.py`
- `backend/app/tool/sandbox/sb_browser_tool.py`
- `backend/app/tool/sandbox/sb_files_tool.py`
- `backend/app/tool/sandbox/sb_shell_tool.py`
- `backend/app/tool/sandbox/sb_vision_tool.py`
- `backend/app/tool/search/__init__.py`
- `backend/app/tool/search/baidu_search.py`
- `backend/app/tool/search/base.py`
- `backend/app/tool/search/bing_search.py`
- `backend/app/tool/search/duckduckgo_search.py`
- `backend/app/tool/search/google_search.py`
- `backend/app/tool/skillsmp_tool.py`
- `backend/app/tool/str_replace_editor.py`
- `backend/app/tool/web_search.py`

## Keep For Now

- `backend/app/config.py`
  Compatibility import surface for legacy callers.
- `backend/app/exceptions.py`
  Compatibility import surface for legacy callers.
- `backend/app/logger.py`
  Compatibility import surface for legacy callers.
- `backend/app/schema.py`
  Compatibility import surface for legacy callers.
- `backend/app/tool/__init__.py`
  Still useful as compatibility export surface for tests and legacy callers.
- `backend/app/agent/__init__.py`
  Still useful as compatibility export surface for tests and legacy callers.
- `backend/app/prompt/__init__.py`
  Keep until all legacy callers stop importing `app.prompt`.
- `backend/app/data_ingest/__init__.py`
  Legacy package entry used by tests.
- `backend/app/service/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/skill/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/skill_library/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/workflow/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/mcp/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/flow/__init__.py`
  Legacy package entry used by old imports.
- `backend/app/daytona/README.md`
  Documentation only.
- `backend/app/sandbox/**`
  Not yet migrated off the old package layout.
- `backend/app/bedrock.py`
  Still imported dynamically by `modules/orchestration/runtime/llm_impl.py`.
- `modules/orchestration/legacy/**`
  Explicitly kept as legacy compatibility.
- `legacy/src/**`
  Frozen compatibility source tree kept for one extra cycle.

## Before Deleting Bridges

1. Keep `backend/app/bedrock.py` or migrate Bedrock client into `modules/` before deleting that bridge.
2. Decide whether `backend/app/sandbox/**` bridges should be removed now or preserved for one extra compatibility cycle.
3. Run one full regression sweep:
   - `.venv/bin/python apps/agent_cli/main.py --help`
   - `.venv/bin/pytest tests/data_ingest/test_service.py tests/skill_library/test_factory.py tests/service/test_workflow_runner.py tests/audit_trace/test_workflow_store.py`
   - `.venv/bin/python apps/api/main.py`
   - `curl -s http://127.0.0.1:8000/health`
   - submit one workflow task and verify `completed`
