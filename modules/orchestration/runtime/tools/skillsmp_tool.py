"""
Compatibility wrapper for SkillsMP tool exports.

The actual implementation lives in `skillsmp.py`; this wrapper preserves the
old module name used by the prototype branch while keeping the current
repository structure intact.
"""

from modules.orchestration.runtime.tools.skillsmp import (
    SkillsMPDownloadAndExecuteCliTool,
    SkillsMPDownloadSkillCliTool,
    SkillsMPInstallSkillZipTool,
    SkillsMPRunLocalSkillCliTool,
    SkillsMPSearchTool,
    _fetch_github_raw_text,
    _parse_github_tree_url,
)

__all__ = [
    "SkillsMPDownloadAndExecuteCliTool",
    "SkillsMPDownloadSkillCliTool",
    "SkillsMPInstallSkillZipTool",
    "SkillsMPRunLocalSkillCliTool",
    "SkillsMPSearchTool",
    "_fetch_github_raw_text",
    "_parse_github_tree_url",
]
