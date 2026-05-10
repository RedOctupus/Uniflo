# Uniflo

Uniflo is being restructured on `dev0.0.3` around a lightweight agent runtime.

This first stage imports the validated agent runtime into the
`uniflo/` package, renames the CLI and default runtime paths, and keeps the old
repository layout in the ignored `.archive_dev0_0_3/` directory for temporary
reference.

## Quick Start

Install the package in editable mode and run a basic agent prompt:

```bash
python -m pip install -e .
uniflo onboard
uniflo agent -m "Hello"
```

Default local runtime data is stored under `~/.uniflo/`.

## End-to-End Web Startup

For local end-to-end use, start the API and Web UI from the current branch with
one command:

```bash
cd /Users/fanyuhang/Documents/OpenUniflo/Uniflo
uv run python -m uniflo serve --host 127.0.0.1 --port 8900 --build-web
```

Then open:

```text
http://127.0.0.1:8900/
```

`--build-web` builds `web/dist` first, then serves the Web UI and API from the
same `127.0.0.1:8900` origin. You do not need to run `npm run dev` for this
flow.

Quick health checks:

```bash
curl -s http://127.0.0.1:8900/health
curl -s http://127.0.0.1:8900/api/runtime/status
curl -s http://127.0.0.1:8900/api/workspace/roots
```

The Storage page's selected "browser location" is synchronized with AI chat
file access. For example, choose "我的用户文件夹" on `/storage` before asking AI
about `~/Documents`; AI file read/search tools will use that selected root for
the request.
