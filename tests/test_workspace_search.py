"""Tests for ``uniflo.utils.workspace_search``."""

from __future__ import annotations

from uniflo.utils.workspace_search import workspace_search_matches


def test_single_substring_filename() -> None:
    assert workspace_search_matches("foo", "FooBar.txt", "x/FooBar.txt", scope="file", style="substring")
    assert not workspace_search_matches("zzz", "FooBar.txt", "x/FooBar.txt", scope="file", style="substring")


def test_multi_token_and_filename() -> None:
    assert workspace_search_matches(
        "report 2024", "annual_report_2024.pdf", "docs/annual_report_2024.pdf", scope="file", style="substring"
    )
    assert not workspace_search_matches(
        "report 2023", "annual_report_2024.pdf", "docs/annual_report_2024.pdf", scope="file", style="substring"
    )


def test_path_scope() -> None:
    assert workspace_search_matches(
        "archive", "readme.txt", "old/archive/readme.txt", scope="path", style="substring"
    )
    assert not workspace_search_matches("archive", "readme.txt", "old/docs/readme.txt", scope="file", style="substring")


def test_glob_auto() -> None:
    assert workspace_search_matches("*.pdf", "X.pdf", "a/X.pdf", scope="file", style="auto")
    assert not workspace_search_matches("*.pdf", "X.txt", "a/X.txt", scope="file", style="auto")


def test_substring_ignores_glob_chars() -> None:
    assert workspace_search_matches("*", "notes*.txt", "x/notes*.txt", scope="file", style="substring")
