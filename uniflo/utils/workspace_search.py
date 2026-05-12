"""Workspace filename / path search matching (used by ``GET /api/workspace/search``)."""

from __future__ import annotations

import fnmatch

__all__ = ("workspace_search_matches",)


def workspace_search_matches(
    query: str,
    filename: str,
    rel_posix: str,
    *,
    scope: str = "file",
    style: str = "auto",
) -> bool:
    """Return True if *query* matches the file under a search root.

    * *scope* ``file``: basename only. ``path``: full relative path (dirs + name).
    * *style* ``auto``: glob if ``*?[]`` appear, else substring / multi-token AND.
      ``substring``: never glob. ``glob``: always fnmatch on the chosen haystack.
    """
    q_st = query.strip()
    if not q_st:
        return False
    scope_l = (scope or "file").strip().lower()
    if scope_l not in ("file", "path"):
        scope_l = "file"
    style_l = (style or "auto").strip().lower()
    if style_l not in ("auto", "substring", "glob"):
        style_l = "auto"

    fn_l = filename.lower()
    rel_l = rel_posix.lower()

    has_glob = any(ch in q_st for ch in "*?[]")
    use_glob = style_l == "glob" or (style_l == "auto" and has_glob)
    if use_glob:
        pat = q_st.lower()
        hay = fn_l if scope_l == "file" else rel_l
        try:
            return fnmatch.fnmatch(hay, pat)
        except Exception:
            return False

    target = fn_l if scope_l == "file" else rel_l
    q_low = q_st.lower()
    tokens = [t for t in q_low.split() if t]
    if not tokens:
        return False
    if len(tokens) == 1:
        return tokens[0] in target
    return all(t in target for t in tokens)
