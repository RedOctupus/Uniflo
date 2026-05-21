"""Market API aggregation and mock install store."""

from __future__ import annotations

from pathlib import Path

import pytest

from uniflo.assets.store import AssetStore
from uniflo.market.service import get_market_meta, list_market_items, market_install, market_uninstall


def test_market_meta_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("uniflo.config.env_bootstrap.load_uniflo_dotenv", lambda: None)
    monkeypatch.delenv("UNIFLO_SKILLMP_API_KEY", raising=False)
    monkeypatch.delenv("SKILLMP_API_KEY", raising=False)
    m = get_market_meta()
    assert m["sources"]["uniflo"]["data_mode"] == "live"
    assert m["sources"]["clawhub"]["data_mode"] == "mock"
    assert m["sources"]["skillmp"]["data_mode"] == "mock"
    assert m.get("skillmp_env_configured") is False


def test_list_and_mock_install(tmp_path: Path) -> None:
    ws = tmp_path / "w"
    (ws / "assets").mkdir(parents=True)
    store = AssetStore(ws / "assets" / "assets.json")
    rows_all = list_market_items(ws, store, None, q=None, source=None)
    assert any(r["source"] == "clawhub" for r in rows_all)
    claw = [r for r in rows_all if r["source"] == "clawhub"]
    assert claw[0]["installed"] is False
    ok, _ = market_install(ws, "clawhub", "clawhub-weather")
    assert ok
    rows_after = list_market_items(ws, store, None, q=None, source="clawhub")
    w = next(r for r in rows_after if r.get("item_id") == "clawhub-weather")
    assert w["installed"] is True
    ok2, _ = market_uninstall(ws, "clawhub", "clawhub-weather")
    assert ok2
    rows_clean = list_market_items(ws, store, None, q=None, source="clawhub")
    w2 = next(r for r in rows_clean if r.get("item_id") == "clawhub-weather")
    assert w2["installed"] is False


def test_source_filter_uniflo_only(tmp_path: Path) -> None:
    ws = tmp_path / "w2"
    (ws / "assets").mkdir(parents=True)
    store = AssetStore(ws / "assets" / "assets.json")
    rows = list_market_items(ws, store, None, q=None, source="uniflo")
    assert all(r["source"] == "uniflo" for r in rows)


def test_list_skillmp_live_override(tmp_path: Path) -> None:
    ws = tmp_path / "w3"
    (ws / "assets").mkdir(parents=True)
    store = AssetStore(ws / "assets" / "assets.json")
    fake = [
        {
            "id": "skillmp:live-one",
            "source": "skillmp",
            "name": "Live",
            "description": "d",
            "installed": False,
            "data_mode": "live",
            "item_id": "live-one",
        }
    ]
    rows = list_market_items(
        ws,
        store,
        None,
        q=None,
        source="skillmp",
        skillmp_live_rows=fake,
        skillmp_use_live=True,
    )
    assert len(rows) == 1
    assert rows[0]["item_id"] == "live-one"


def test_clawhub_slug_install_allowed() -> None:
    from uniflo.market.clawhub_client import clawhub_slug_install_allowed

    assert clawhub_slug_install_allowed("weather")
    assert clawhub_slug_install_allowed("clawhub-weather")
    assert not clawhub_slug_install_allowed("bad/slug")
    assert not clawhub_slug_install_allowed("")


def test_market_meta_clawhub_live_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("uniflo.config.env_bootstrap.load_uniflo_dotenv", lambda: None)
    monkeypatch.setenv("UNIFLO_CLAWHUB_LIVE", "1")
    monkeypatch.delenv("UNIFLO_SKILLMP_API_KEY", raising=False)
    m = get_market_meta()
    assert m["sources"]["clawhub"]["data_mode"] == "live"
    assert m.get("clawhub_live_enabled") is True


def test_skillmp_meta_root_total_doc_shape() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    payload = {"success": True, "data": [{"id": "x", "name": "N", "description": ""}] * 40, "total": 150}
    m = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=1, lim=40, skills_count=40)
    assert m["total"] == 150
    assert m["total_pages"] == 4
    assert m["has_more"] is True
    m_last = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=4, lim=40, skills_count=30)
    assert m_last["has_more"] is False


def test_skillmp_meta_hasnext_false_full_page_still_try_next() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    payload = {"data": {"pagination": {"hasNext": False, "page": 1}}}
    m = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=1, lim=40, skills_count=40)
    assert m["has_more"] is True
    m2 = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=1, lim=40, skills_count=10)
    assert m2["has_more"] is False


def test_skillmp_meta_from_payload_pagination() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    payload = {
        "data": {
            "pagination": {
                "page": 2,
                "limit": 40,
                "total": 1_419_000,
                "totalPages": 35475,
                "hasNext": True,
                "totalIsExact": False,
            }
        }
    }
    m = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=2, lim=40, skills_count=40)
    assert m["has_more"] is True
    assert m["page"] == 2
    assert m["total"] == 1_419_000
    assert m["total_pages"] == 35475
    assert m["total_is_exact"] is False


def test_skillmp_meta_from_payload_has_next_from_total_pages() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    payload = {"data": {"pagination": {"page": 2, "totalPages": 10, "limit": 40}}}
    m = _skillmp_meta_from_payload(payload, mode_eff="keyword", page_n=2, lim=40, skills_count=5)
    assert m["has_more"] is True


def test_skillmp_meta_from_payload_fallback_full_page() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    m = _skillmp_meta_from_payload(None, mode_eff="keyword", page_n=1, lim=40, skills_count=40)
    assert m["has_more"] is True
    m0 = _skillmp_meta_from_payload(None, mode_eff="keyword", page_n=3, lim=40, skills_count=0)
    assert m0["has_more"] is False


def test_skillmp_meta_from_payload_ai_ignores_pagination() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    m = _skillmp_meta_from_payload(
        {"data": {"pagination": {"hasNext": True}}},
        mode_eff="ai",
        page_n=1,
        lim=40,
        skills_count=99,
    )
    assert m["has_more"] is False


def test_skillmp_meta_from_payload_page_cap() -> None:
    from uniflo.market.skillmp_client import _skillmp_meta_from_payload

    m = _skillmp_meta_from_payload(
        {"data": {"pagination": {"hasNext": True}}},
        mode_eff="keyword",
        page_n=100_000,
        lim=40,
        skills_count=40,
    )
    assert m["has_more"] is False


def test_normalize_skillmp_keyword_sort() -> None:
    from uniflo.market.skillmp_client import normalize_skillmp_keyword_sort

    assert normalize_skillmp_keyword_sort(None) == "stars"
    assert normalize_skillmp_keyword_sort("") == "stars"
    assert normalize_skillmp_keyword_sort("STARS") == "stars"
    assert normalize_skillmp_keyword_sort("recent") == "recent"
    assert normalize_skillmp_keyword_sort("bogus") == "stars"


def test_skillsmp_response_to_market_rows(tmp_path: Path) -> None:
    from uniflo.market.installed_store import InstalledStore
    from uniflo.market.skillmp_client import skillsmp_response_to_market_rows

    st = InstalledStore(tmp_path / "market" / "installed.json")
    skills = [{"id": "abc-skill-md", "name": "MySkill", "description": "Hello", "author": "dev"}]
    rows = skillsmp_response_to_market_rows(skills, st)
    assert rows[0]["name"] == "MySkill"
    assert rows[0]["item_id"] == "abc-skill-md"
    assert "作者" in rows[0]["description"]


def test_market_meta_skillmp_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIFLO_SKILLMP_API_KEY", "sk_test_dummy")
    m = get_market_meta()
    assert m["sources"]["skillmp"]["data_mode"] == "live"
    assert m.get("skillmp_env_configured") is True


def test_mock_rows_relaxed_when_no_substring_match(tmp_path: Path) -> None:
    ws = tmp_path / "w5"
    (ws / "assets").mkdir(parents=True)
    store = AssetStore(ws / "assets" / "assets.json")
    rows = list_market_items(ws, store, None, q="zzzznotfound", source="skillmp")
    assert len(rows) >= 2


def test_market_install_skillmp_live_id(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("UNIFLO_SKILLMP_API_KEY", "sk_test_dummy")
    ws = tmp_path / "w4"
    (ws / "assets").mkdir(parents=True)
    ok, err = market_install(ws, "skillmp", "javimosch-supercli-plugins-cursor-skills-quickstart-skill-md")
    assert ok and not err
    ok_bad, _ = market_install(ws, "skillmp", "bad/id")
    assert ok_bad is False


def test_extract_skills_keyword_data_skills() -> None:
    from uniflo.market.skillmp_client import _extract_skills

    payload = {
        "success": True,
        "data": {"skills": [{"id": "a", "name": "N", "description": "x"}], "pagination": {}},
    }
    skills = _extract_skills(payload)
    assert len(skills) == 1 and skills[0]["id"] == "a"


def test_extract_skills_ai_nested_data_skill() -> None:
    """SkillsMP AI 搜索常见：`data.data[].skill`（与关键词 `data.skills` 不同）。"""
    from uniflo.market.skillmp_client import _extract_skills

    payload = {
        "success": True,
        "data": {
            "data": [
                {"relevance": 0.9, "skill": {"id": "s1", "name": "One", "description": "d1"}},
                {"skill": {"id": "s2", "name": "Two", "description": "d2"}},
            ]
        },
    }
    skills = _extract_skills(payload)
    assert [s["id"] for s in skills] == ["s1", "s2"]


def test_extract_skills_data_as_flat_list() -> None:
    from uniflo.market.skillmp_client import _extract_skills

    payload = {"success": True, "data": [{"id": "x", "name": "Flat", "description": ""}]}
    skills = _extract_skills(payload)
    assert len(skills) == 1 and skills[0]["name"] == "Flat"


def test_rank_market_rows_by_query_intent_orders() -> None:
    from uniflo.market.skillmp_client import rank_market_rows_by_query_intent

    rows = [
        {"name": "Zeta", "description": "unrelated"},
        {"name": "Alpha", "description": "python web scraper tutorial"},
        {"name": "Beta", "description": "cooking recipes"},
    ]
    out = rank_market_rows_by_query_intent(rows, "web scraper python")
    assert out[0]["name"] == "Alpha"
