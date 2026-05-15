"""Load 仓库根目录 ``.env`` 到 ``os.environ``（不覆盖已有环境变量）。

解决：从 ``web/`` 子目录启动 ``python -m uniflo serve`` 时 ``Path.cwd()/.env`` 找不到、
而 ``uniflo`` 包内 ``parents[2]`` 在 editable 安装下也可能不是仓库根等问题。
"""

from __future__ import annotations

import os
from pathlib import Path


def _parse_env_lines(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip().lstrip("\ufeff")
        if not key:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        out[key] = val
    return out


def _discover_repo_root_dotenv() -> list[Path]:
    """从 cwd 向上查找含 ``web/package.json`` 的目录，作为 monorepo 根。"""
    found: list[Path] = []
    cwd = Path.cwd()
    for p in [cwd, *cwd.parents][:12]:
        try:
            if (p / "web" / "package.json").is_file():
                env_p = p / ".env"
                if env_p.is_file():
                    found.append(env_p)
                break
        except OSError:
            continue
    return found


def load_uniflo_dotenv() -> None:
    """将多个候选 ``.env`` 中的键写入 ``os.environ``（已有键不覆盖）。"""
    candidates: list[Path] = [Path.cwd() / ".env"]
    candidates.extend(_discover_repo_root_dotenv())
    try:
        here = Path(__file__).resolve()
        # uniflo/config/env_bootstrap.py -> parents[2] == 含 ``uniflo`` 包的目录（开发时多为仓库根）
        pkg_root = here.parents[2]
        candidates.append(pkg_root / ".env")
    except (IndexError, OSError):
        pass

    seen: set[Path] = set()
    for path in candidates:
        try:
            p = path.resolve()
        except OSError:
            continue
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        for key, val in _parse_env_lines(text).items():
            if key not in os.environ:
                os.environ[key] = val
