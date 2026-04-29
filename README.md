# Uniflo

Uniflo is being restructured on `dev0.0.3` around a lightweight agent runtime.

This first stage imports the validated agent runtime into the
`uniflo/` package, renames the CLI and default runtime paths, and keeps the old
repository layout in the ignored `.archive_dev0_0_3/` directory for temporary
reference.

## Quick Start

```bash
python -m pip install -e .
uniflo onboard
uniflo agent -m "Hello"
```

Default local runtime data is stored under `~/.uniflo/`.
