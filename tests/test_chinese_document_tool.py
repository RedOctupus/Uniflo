"""Tests for Chinese document writing helpers and WriteChineseDocumentTool."""

from __future__ import annotations

from pathlib import Path

import pytest

from uniflo.agent.tools import chinese_output as co
from uniflo.agent.tools.chinese_document import WriteChineseDocumentTool


def test_sanitize_strips_zwsp_and_control() -> None:
    s = "a\u200b\x00b\x01c\n"
    assert co.sanitize_text(s) == "abc\n"


def test_punctuation_skips_fenced_code() -> None:
    raw = "你好,世界\n```\na,b\n```\n再见,朋友"
    out = co.normalize_punctuation_for_chinese(raw)
    assert "a,b" in out
    assert "\uff0c" in out or "，" in out


def test_prepare_strips_lone_surrogate() -> None:
    t, rep = co.prepare_content_for_write("ok\u200b", apply_punctuation=False)
    assert rep is False
    assert t == "ok"
    t2, rep2 = co.prepare_content_for_write("x\ud800y", apply_punctuation=False)
    assert rep2 is False
    assert t2 == "xy"


@pytest.mark.asyncio
async def test_write_md_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.platform", "darwin")
    t = WriteChineseDocumentTool(workspace=tmp_path, allowed_dir=tmp_path)
    r = await t.execute(
        filename="note.md",
        content="你好,世界",
        format="md",
        encoding="utf-8",
        apply_punctuation_normalize=True,
    )
    assert "OK:" in r
    fp = tmp_path / "outputs" / "chinese-docs" / "note.md"
    assert fp.is_file()
    body = fp.read_text(encoding="utf-8")
    assert "世界" in body


@pytest.mark.asyncio
async def test_write_txt_utf8_sig_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    t = WriteChineseDocumentTool(workspace=tmp_path, allowed_dir=tmp_path)
    r = await t.execute(
        filename="a.txt",
        content="测试",
        format="txt",
        encoding="auto",
        apply_punctuation_normalize=False,
    )
    assert "OK:" in r
    fp = tmp_path / "outputs" / "chinese-docs" / "a.txt"
    raw = fp.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") or "utf-8" in r.lower()


@pytest.mark.asyncio
async def test_write_docx_readable(tmp_path: Path) -> None:
    t = WriteChineseDocumentTool(workspace=tmp_path, allowed_dir=tmp_path)
    r = await t.execute(
        filename="x.docx",
        content="第一行\n第二行",
        format="docx",
        encoding="auto",
        apply_punctuation_normalize=False,
    )
    assert "OK:" in r and "DOCX" in r
    fp = tmp_path / "outputs" / "chinese-docs" / "x.docx"
    assert fp.is_file()
    from docx import Document

    doc = Document(str(fp))
    texts = [p.text for p in doc.paragraphs if p.text.strip()]
    assert any("第一行" in x for x in texts)
