import re
from typing import List, Tuple, Optional


_COMMAND_PREFIXES = (
    "curl",
    "python",
    "python3",
    "py",
    "node",
    "npm",
    "npx",
    "pnpm",
    "yarn",
    "uv",
    "pip",
    "pip3",
    "echo",
    "cat",
    "grep",
    "jq",
    "ls",
    "pwd",
    "cd",
)


def _looks_like_shell_command(command: str) -> bool:
    text = (command or "").strip()
    if not text:
        return False
    if text.startswith(("&", "|", ">", "<", "-", "#")):
        return False
    first = re.split(r"\s+", text, maxsplit=1)[0]
    first = first.split("=", 1)[0] if "=" in first and not first.startswith("./") else first
    if first.startswith(("./", "../", "/")):
        return True
    return first in _COMMAND_PREFIXES


def join_bash_lines_from_fence(block: str) -> List[str]:
    """
    Convert a bash code block into one-line commands.

    - Ignore empty lines
    - Ignore comment lines starting with '#'
    - Support line continuation with trailing '\\'
    """

    cmds: List[str] = []
    pending: str = ""
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            pending += line[:-1].strip() + " "
            continue
        pending += line
        if pending.strip():
            cmds.append(pending.strip())
        pending = ""
    if pending.strip():
        cmds.append(pending.strip())
    return cmds


def extract_fenced_code_blocks(markdown: str) -> List[Tuple[str, str]]:
    """
    Return [(language, code), ...] from fenced code blocks.
    """

    # Match fenced code blocks like:
    # ```bash
    # ...
    # ```
    # We need to use \s (whitespace) not \\s (literal backslash-s).
    pattern = re.compile(
        r"```\s*([a-zA-Z0-9_-]+)?\s*\n(.*?)```",
        re.DOTALL,
    )
    out: List[Tuple[str, str]] = []
    for m in pattern.finditer(markdown):
        lang = (m.group(1) or "").strip()
        code = m.group(2) or ""
        out.append((lang, code))
    return out


def extract_cli_commands_from_skill_md(
    skill_md: str, max_commands: int = 5
) -> List[str]:
    blocks = extract_fenced_code_blocks(skill_md)
    commands: List[str] = []

    for lang, code in blocks:
        lang_norm = lang.lower()
        if lang_norm in ("bash", "sh", "shell", "command"):
            commands.extend(join_bash_lines_from_fence(code))
        if len(commands) >= max_commands:
            break

    # De-dup while preserving order
    seen = set()
    uniq: List[str] = []
    for c in commands:
        if not _looks_like_shell_command(c):
            continue
        if c in seen:
            continue
        seen.add(c)
        uniq.append(c)
        if len(uniq) >= max_commands:
            break
    return uniq


def extract_front_matter_value(skill_md: str, key: str) -> Optional[str]:
    # Very small front-matter parser: finds "key: value" inside the first YAML block.
    m = re.search(r"^---\s*$\n(.*?)\n---\s*$", skill_md, flags=re.DOTALL | re.MULTILINE)
    if not m:
        return None
    block = m.group(1)
    km = re.search(
        rf"^{re.escape(key)}\s*:\s*(.*)$",
        block,
        flags=re.MULTILINE,
    )
    if not km:
        return None
    v = km.group(1).strip()
    # Strip surrounding quotes
    if len(v) >= 2 and ((v[0] == v[-1] == "'") or (v[0] == v[-1] == '"')):
        v = v[1:-1]
    return v or None
