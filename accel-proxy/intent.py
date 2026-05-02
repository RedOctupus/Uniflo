"""Rule-based intent: whether the user query should trigger web search (no LLM)."""

from __future__ import annotations

import re


def need_web_search(user_query: str) -> bool:
    """Return True if the query likely requires fresh web results."""
    if not user_query or not user_query.strip():
        return False
    q = user_query.strip().lower()

    if re.search(r"\b20[2-9][0-9]\b", q):
        return True

    year_kw = (
        "今年",
        "本月",
        "本周",
        "最近",
        "最新",
        "新版",
        "实时",
        "近期",
        "刚才",
        "刚刚",
        "当下",
    )
    if any(k in q for k in year_kw):
        return True

    weather_kw = (
        "天气",
        "气温",
        "降雨",
        "下雨",
        "台风",
        "forecast",
        "weather",
    )
    if any(k in q for k in weather_kw):
        return True

    news_kw = (
        "新闻",
        "政策",
        "汇率",
        "股市",
        "行情",
        "股价",
        "大盘",
        "指数",
        "收盘",
        "开盘",
        "财经",
        "stock",
        "nasdaq",
        "crypto",
        "bitcoin",
    )
    if any(k in q for k in news_kw):
        return True

    live_kw = (
        "香港",
        "口岸",
        "通关",
        "航班",
        "延误",
        "取消",
        "地铁",
        "路况",
        "拥堵",
        "traffic",
        "flight",
    )
    if any(k in q for k in live_kw):
        return True

    task_kw = (
        "整理",
        "汇总",
        "制成表格",
        "做成表格",
        "excel",
        "xlsx",
        "csv",
        "搜集",
        "检索",
        "搜索",
        "查一下",
        "帮我查",
        "联网",
    )
    if any(k in q for k in task_kw):
        return True

    return False
