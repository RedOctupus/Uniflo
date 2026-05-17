"""Write Chinese-safe .txt / .md / .docx under the agent workspace (UTF-8 / UTF-8 BOM, sanitization)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Literal

from uniflo.agent.tools import file_state
from uniflo.agent.tools.base import tool_parameters
from uniflo.agent.tools.chinese_output import (
    encoding_label,
    prepare_content_for_write,
    resolve_text_encoding,
    sha256_hex,
    verify_bytes_match_disk,
)
from uniflo.agent.tools.filesystem import _FsTool
from uniflo.agent.tools.schema import BooleanSchema, StringSchema, tool_parameters_schema

DEFAULT_TARGET_DIR = "outputs/chinese-docs"
FormatType = Literal["txt", "md", "docx"]
EncodingParam = Literal["auto", "utf-8", "utf-8-bom"]


def _ensure_filename(name: str, fmt: FormatType) -> str:
    p = Path(name)
    stem = p.stem if p.stem else "document"
    ext = {".txt": "txt", ".md": "md", ".docx": "docx"}
    want = {"txt": ".txt", "md": ".md", "docx": ".docx"}[fmt]
    if p.suffix.lower() in ext and ext[p.suffix.lower()] == fmt:
        return p.name
    return f"{stem}{want}"


def _rel_workspace(workspace: Path | None, path: Path) -> str:
    if workspace is None:
        return path.as_posix()
    try:
        return path.resolve().relative_to(workspace.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _write_docx(path: Path, text: str) -> None:
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document()
    body = text.replace("\r\n", "\n")
    if not body.strip():
        doc.add_paragraph()
    else:
        for line in body.split("\n"):
            para = doc.add_paragraph()
            if line.strip():
                run = para.add_run(line)
                run.font.name = "Microsoft YaHei"
                run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    doc.save(str(path))


@tool_parameters(
    tool_parameters_schema(
        filename=StringSchema(
            "File name (may include path segments); extension adjusted to match format if needed",
        ),
        content=StringSchema("Full document body (plain text or Markdown)"),
        format=StringSchema(
            "Output format",
            enum=("txt", "md", "docx"),
        ),
        encoding=StringSchema(
            "Text encoding for txt/md: auto (BOM on Windows, UTF-8 elsewhere), utf-8, or utf-8-bom. Ignored for docx.",
            enum=("auto", "utf-8", "utf-8-bom"),
        ),
        target_dir=StringSchema(
            "Directory under workspace (relative); default outputs/chinese-docs",
            nullable=True,
        ),
        apply_punctuation_normalize=BooleanSchema(
            description="Normalize ASCII punctuation to fullwidth in Chinese context (skips code fences, inline code, URLs)",
            default=True,
        ),
        required=["filename", "content", "format"],
    )
)
class WriteChineseDocumentTool(_FsTool):
    """Write sanitized Chinese-friendly documents with verified UTF-8 bytes."""

    @property
    def name(self) -> str:
        return "write_chinese_document"

    @property
    def description(self) -> str:
        return (
            "Write a .txt, .md, or .docx file under the workspace with Unicode sanitization, "
            "optional Chinese punctuation normalization, and UTF-8 (with BOM on Windows for txt/md when encoding=auto). "
            "Default folder: outputs/chinese-docs. Prefer this over write_file for Chinese reports to avoid mojibake."
        )

    async def execute(
        self,
        filename: str | None = None,
        content: str | None = None,
        format: str | None = None,
        encoding: str = "auto",
        target_dir: str | None = None,
        apply_punctuation_normalize: bool = True,
        **kwargs: Any,
    ) -> str:
        if not filename or not str(filename).strip():
            return "Error: filename is required"
        if content is None:
            return "Error: content is required"
        if not format or format not in ("txt", "md", "docx"):
            return "Error: format must be txt, md, or docx"

        fmt: FormatType = format  # type: ignore[assignment]
        enc_param: EncodingParam = encoding if encoding in ("auto", "utf-8", "utf-8-bom") else "auto"  # type: ignore[assignment]

        base_dir = (target_dir or DEFAULT_TARGET_DIR).strip().strip("/\\")
        safe_name = _ensure_filename(filename, fmt)
        rel_path = f"{base_dir}/{safe_name}".replace("\\", "/")

        try:
            fp = self._resolve(
                rel_path,
                "write",
                grant=kwargs.get("_access_grant"),
                session_key=kwargs.get("_runtime_session_key"),
            )
        except PermissionError as e:
            return f"Error: {e}"

        try:
            text, replaced_flag = prepare_content_for_write(
                content,
                apply_punctuation=apply_punctuation_normalize,
            )

            fp.parent.mkdir(parents=True, exist_ok=True)

            if fmt == "docx":
                _write_docx(fp, text)
                file_state.record_write(fp)
                actual = fp.read_bytes()
                digest = sha256_hex(actual)
                display = _rel_workspace(self._workspace, fp)
                extra = "（部分不可编码字符已替换为 �）" if replaced_flag else ""
                return (
                    f"OK: wrote DOCX ({len(actual)} bytes, sha256={digest[:16]}…){extra}\n"
                    f"Path: {display}"
                )

            codec = resolve_text_encoding(enc_param)
            expected = text.encode(codec)
            fp.write_text(text, encoding=codec, newline="\n")
            file_state.record_write(fp)

            if not verify_bytes_match_disk(str(fp), expected):
                return f"Error: post-write verification failed (bytes mismatch): {fp}"

            display = _rel_workspace(self._workspace, fp)
            enc_human = encoding_label(codec)
            plat = "Windows" if sys.platform == "win32" else "macOS/Linux"
            auto_note = (
                f"encoding={enc_human} (auto: {plat} default)"
                if enc_param == "auto"
                else f"encoding={enc_human}"
            )
            extra = "（部分不可编码字符已替换为 �）" if replaced_flag else ""
            digest = sha256_hex(expected)
            return (
                f"OK: wrote {len(expected)} bytes ({auto_note}, sha256={digest[:16]}…){extra}\n"
                f"Path: {display}"
            )
        except OSError as e:
            return f"Error writing file: {e}"
        except Exception as e:
            return f"Error: {e}"
