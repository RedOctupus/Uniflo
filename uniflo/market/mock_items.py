"""ClawHub / SkillMp 市场条目：静态 mock，与真实 HTTP 市场解耦。"""

from __future__ import annotations

from typing import Any, TypedDict


class MockMarketRow(TypedDict):
    item_id: str
    name: str
    description: str


CLAWHUB_MOCK: list[MockMarketRow] = [
    {
        "item_id": "clawhub-weather",
        "name": "天气助手（示例）",
        "description": "ClawHub 风格插件：查询与提醒（mock，未接真实 ClawHub API）。",
    },
    {
        "item_id": "clawhub-notes",
        "name": "便签同步（示例）",
        "description": "演示用条目，安装状态写入工作区 market/installed.json。",
    },
]

SKILLMP_MOCK: list[MockMarketRow] = [
    {
        "item_id": "skillmp-research-pack",
        "name": "研究技能包（示例）",
        "description": "SkillMp 市场 mock：未来可替换为 SkillMp HTTP 列表。",
    },
    {
        "item_id": "skillmp-code-review",
        "name": "代码审查提示词集（示例）",
        "description": "仅 UI / 安装状态演示，不下载真实资源。",
    },
]

MOCK_BY_SOURCE: dict[str, list[MockMarketRow]] = {
    "clawhub": CLAWHUB_MOCK,
    "skillmp": SKILLMP_MOCK,
}


def mock_rows_for_source(source: str) -> list[dict[str, Any]]:
    rows = MOCK_BY_SOURCE.get(source, [])
    return [dict(r) for r in rows]
