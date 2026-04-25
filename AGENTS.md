# Repository Guidelines

## Project Structure & Module Organization

OpenUniflo uses a layered Python backend with React/Vite frontends. Runtime entrypoints live in `apps/`, including `apps/api/main.py`, `apps/agent_cli/main.py`, and `apps/workflow_cli/main.py`. Core implementation belongs in `modules/`: orchestration, business logic, data ingest, skill lifecycle, audit trace, and frontend client modules. Shared Pydantic contracts and schemas live in `shared/`. Tests mirror feature areas under `tests/`, such as `tests/service/`, `tests/business_logic/`, `tests/data_ingest/`, and `tests/skill_library/`. Configuration examples are in `config/`; runtime output belongs in `workspace/` and `logs/`. Treat `legacy/` as frozen compatibility code and `integrations/` as protocol or external wrapper code.

## Build, Test, and Development Commands

- `python3 -m venv .venv && source .venv/bin/activate`: create and enter the canonical virtualenv.
- `pip install -r requirements.txt`: install backend dependencies.
- `.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001`: run the local API.
- `.venv/bin/pytest tests -q`: run the Python test suite.
- `npm install && npm run dev` from `modules/frontend_client/web/`: run the main frontend.
- `npm run build` from a frontend package: produce a Vite production build.

## Coding Style & Naming Conventions

Use Python 3.12+ with 4-space indentation, type hints for public interfaces, and Pydantic models for shared contracts. Name modules and functions in `snake_case`, classes in `PascalCase`, and constants in `UPPER_SNAKE_CASE`. Keep new business code in `modules/` and shared schema changes in `shared/schemas/`. In TypeScript/React, use `PascalCase` for components and colocate component CSS with the component when following existing frontend patterns.

## Testing Guidelines

Pytest is the backend test framework. Add tests near the relevant domain directory and name files `test_*.py`. Prefer focused unit tests for models, routers, and services, and add service or API tests when behavior crosses module boundaries. Run targeted tests during development, for example `.venv/bin/pytest tests/service/test_api_routes.py -q`, then run the full suite before opening a PR.

## Commit & Pull Request Guidelines

Git history uses a mix of concise imperative commits and Conventional Commit prefixes, such as `feat:`, `fix(scope):`, and `docs:`. Keep commits focused and describe the behavior changed. Pull requests should include a short summary, tests run, linked issues or docs, and screenshots or recordings for frontend changes.

## Security & Configuration Tips

Do not commit `.env`, API keys, generated logs, or workspace artifacts. Start from `config/config.example.toml` and `.env.example`, then keep local secrets in ignored files. New platform connectors should put real data-access logic in `modules/data_ingest`; orchestration-facing code should remain a thin adapter.

<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan:
`specs/024-remote-skill-install-dependency-closeout/plan.md`
<!-- SPECKIT END -->
