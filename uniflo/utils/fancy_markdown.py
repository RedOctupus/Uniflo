"""Markdown → sanitized HTML with chat-friendly CSS and download affordances."""

from __future__ import annotations

import csv
import io

import bleach
from bs4 import BeautifulSoup
from loguru import logger
from markdown_it import MarkdownIt

from uniflo.utils import fancy_store
from uniflo.utils.url_safe import is_safe_http_url

_MAX_CSV_BYTES = 512 * 1024

_DOC_SUFFIXES = (
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".zip",
    ".csv",
    ".rtf",
    ".odt",
    ".ods",
    ".odp",
)

_FANCY_STYLE = """
.uniflo-md { font-size: 0.9375rem; line-height: 1.65; color: inherit; word-break: break-word; }
.uniflo-md-inner > *:first-child { margin-top: 0; }
.uniflo-md-inner > *:last-child { margin-bottom: 0; }
.uniflo-md-inner p { margin: 0.5em 0; }
.uniflo-md-inner h1, .uniflo-md-inner h2, .uniflo-md-inner h3, .uniflo-md-inner h4
  { margin: 0.75em 0 0.4em; font-weight: 600; line-height: 1.35; }
.uniflo-md-inner h1 { font-size: 1.25rem; }
.uniflo-md-inner h2 { font-size: 1.15rem; }
.uniflo-md-inner h3 { font-size: 1.05rem; }
.uniflo-md-inner ul, .uniflo-md-inner ol { margin: 0.5em 0; padding-left: 1.35em; }
.uniflo-md-inner li { margin: 0.25em 0; }
.uniflo-md-inner blockquote {
  margin: 0.6em 0; padding: 0.35em 0.85em; border-left: 3px solid rgba(100, 120, 200, 0.45);
  background: rgba(0, 0, 0, 0.03); color: inherit;
}
.uniflo-md-wrap-table { overflow-x: auto; max-width: 100%; margin: 0.6em 0; }
.uniflo-md-inner table {
  border-collapse: collapse; width: 100%; max-width: 100%;
  font-size: 0.9em;
}
.uniflo-md-inner th, .uniflo-md-inner td {
  border: 1px solid rgba(0, 0, 0, 0.12); padding: 0.45em 0.65em; text-align: left; vertical-align: top;
}
.uniflo-md-inner thead th { background: rgba(0, 0, 0, 0.05); font-weight: 600; }
.uniflo-md-inner tbody tr:nth-child(even) { background: rgba(0, 0, 0, 0.03); }
.uniflo-md-inner img {
  display: block; max-width: 100%; height: auto; border-radius: 8px; margin: 0.5em auto;
}
.uniflo-md-inner pre {
  overflow-x: auto; max-width: 100%; padding: 0.75em 1em; border-radius: 8px;
  background: rgba(0, 0, 0, 0.06); font-size: 0.85em; line-height: 1.45;
}
.uniflo-md-inner code { font-size: 0.9em; padding: 0.1em 0.35em; border-radius: 4px; background: rgba(0, 0, 0, 0.06); }
.uniflo-md-inner pre code { padding: 0; background: transparent; font-size: inherit; }
.uniflo-dl-row { margin: 0.35em 0 0.65em; }
.uniflo-dl-btn {
  display: inline-block; font-size: 0.75rem; padding: 0.25em 0.65em; border-radius: 6px;
  text-decoration: none !important; color: #444 !important; background: #e8e8ea;
  border: 1px solid rgba(0, 0, 0, 0.08); transition: background 0.15s;
}
.uniflo-dl-btn:hover { background: #dcdcdf; color: #222 !important; }
@media (prefers-color-scheme: dark) {
  .uniflo-dl-btn { background: #3a3d44; color: #e6e6e6 !important; border-color: rgba(255,255,255,0.1); }
  .uniflo-dl-btn:hover { background: #4a4e58; color: #fff !important; }
  .uniflo-md-inner th, .uniflo-md-inner td { border-color: rgba(255, 255, 255, 0.15); }
  .uniflo-md-inner thead th { background: rgba(255, 255, 255, 0.06); }
  .uniflo-md-inner tbody tr:nth-child(even) { background: rgba(255, 255, 255, 0.04); }
}
"""

_ALLOWED_TAGS = frozenset(
    {
        "div",
        "p",
        "br",
        "strong",
        "em",
        "b",
        "i",
        "u",
        "s",
        "ul",
        "ol",
        "li",
        "blockquote",
        "pre",
        "code",
        "span",
        "a",
        "img",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "hr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
    }
)

_ALLOWED_ATTRS: dict[str, list[str]] = {
    "*": ["class"],
    "a": ["href", "class", "rel", "target", "download"],
    "img": ["src", "alt", "class", "loading"],
    "code": ["class"],
    "pre": ["class"],
}


def _build_md() -> MarkdownIt:
    """GFM-like preset includes tables + strikethrough; ``html=False`` disables raw HTML in source."""
    return MarkdownIt(
        "gfm-like",
        {"breaks": True, "html": False, "linkify": False},
    )


def _table_to_csv_bytes(table) -> bytes:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        rows.append([c.get_text(strip=True).replace("\n", " ") for c in cells])
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow(row)
    data = buf.getvalue().encode("utf-8-sig")
    if len(data) > _MAX_CSV_BYTES:
        data = data[: _MAX_CSV_BYTES]
    return data


def _doc_link_suffix(href: str) -> bool:
    path = href.split("?", 1)[0].lower()
    return any(path.endswith(s) for s in _DOC_SUFFIXES)


def _append_download_row(soup: BeautifulSoup, after: object, href: str, label: str) -> None:
    row = soup.new_tag("div")
    row["class"] = "uniflo-dl-row"
    a = soup.new_tag("a")
    a["href"] = href
    a["class"] = "uniflo-dl-btn"
    a.string = label
    row.append(a)
    after.insert_after(row)


def _wrap_table(soup: BeautifulSoup, table) -> object:
    wrap = soup.new_tag("div")
    wrap["class"] = "uniflo-md-wrap-table"
    table.replace_with(wrap)
    wrap.append(table)
    return wrap


def markdown_to_fancy_html(raw_text: str, *, download_path_prefix: str = "/api/fancy/download") -> str:
    """Render Markdown to a self-contained HTML fragment safe for ``dangerouslySetInnerHTML``.

    Injects scoped CSS, download links for images/tables/doc URLs (same-origin proxy).
    """
    if not isinstance(raw_text, str):
        raw_text = str(raw_text or "")
    md = _build_md()
    rendered = md.render(raw_text)
    doc = BeautifulSoup(f'<div class="uniflo-md-inner">{rendered}</div>', "html.parser")
    root = doc.find("div", class_="uniflo-md-inner")
    if not root:
        raise RuntimeError("unexpected parse tree")

    table_idx = 0
    for table in list(root.find_all("table")):
        table_idx += 1
        wrap = _wrap_table(doc, table)
        try:
            csv_bytes = _table_to_csv_bytes(table)
        except Exception as exc:
            logger.warning("table to csv failed: {}", exc)
            csv_bytes = b""
        if csv_bytes:
            fn = f"table-{table_idx}.csv"
            tok = fancy_store.register_csv(csv_bytes, fn)
            href = f"{download_path_prefix}?id={tok}"
            _append_download_row(doc, wrap, href, "下载表格（CSV）")

    for img in list(root.find_all("img")):
        src = (img.get("src") or "").strip()
        if not src or src.startswith("data:"):
            continue
        if not src.startswith(("http://", "https://")):
            continue
        if not is_safe_http_url(src):
            continue
        tok = fancy_store.register_proxy(src, "image")
        if not tok:
            continue
        href = f"{download_path_prefix}?id={tok}"
        _append_download_row(doc, img, href, "下载图片")

    for a in list(root.find_all("a")):
        href = (a.get("href") or "").strip()
        if not href.startswith(("http://", "https://")):
            continue
        if not _doc_link_suffix(href):
            continue
        if not is_safe_http_url(href):
            continue
        tok = fancy_store.register_proxy(href, "file")
        if not tok:
            continue
        dl_href = f"{download_path_prefix}?id={tok}"
        _append_download_row(doc, a, dl_href, "下载文档")

    inner_html = bleach.clean(
        root.decode_contents(),
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRS,
        strip=True,
    )

    style_tag = f"<style>{_FANCY_STYLE}</style>"
    return (
        f'<div class="uniflo-md">{style_tag}'
        f'<div class="uniflo-md-inner">{inner_html}</div></div>'
    )
