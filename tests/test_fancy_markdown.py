"""Tests for server-side fancy Markdown → HTML pipeline."""

import pytest

from uniflo.utils.fancy_markdown import markdown_to_fancy_html
from uniflo.utils.url_safe import is_safe_http_url


def test_renders_bold_not_raw_asterisks_in_output():
    html = markdown_to_fancy_html("Hello **world** end")
    assert "<strong>world</strong>" in html
    assert "Hello" in html and "end" in html


def test_renders_gfm_table_and_csv_affordance():
    md = "# H\n\n|a|b|\n|-|-|\n|1|2|\n"
    html = markdown_to_fancy_html(md)
    assert "<table" in html
    assert "下载表格" in html or "CSV" in html
    assert "/api/fancy/download" in html


def test_rejects_localhost_url():
    assert is_safe_http_url("http://127.0.0.1/") is False
    assert is_safe_http_url("https://example.com/doc.pdf") is True


def test_bleach_strips_script():
    html = markdown_to_fancy_html("Hi <script>x</script>")
    assert "<script>" not in html.lower()


def test_csv_store_roundtrip():
    from uniflo.utils.fancy_store import get_entry, register_csv

    tok = register_csv(b"x,y\n", "x.csv")
    ent = get_entry(tok)
    assert ent is not None
    assert ent["kind"] == "csv"
    assert ent["blob"] == b"x,y\n"

