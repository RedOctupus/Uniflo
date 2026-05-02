---
name: chinese-output
description: Chinese-safe local documents — UTF-8/BOM, sanitization, optional punctuation normalization; use write_chinese_document instead of write_file for reports.
---

# Chinese output（中文安全落盘）

When the user wants **Chinese `.txt` / `.md` / `.docx` files** without garbled text (especially on Windows Notepad), prefer the **`write_chinese_document`** tool instead of **`write_file`**.

## When to use which tool

| Goal | Tool |
|------|------|
| Chinese reports, meeting notes, Markdown tables, `.docx` handouts | **`write_chinese_document`** |
| Generic code/config/binary-as-text where punctuation must stay ASCII | **`write_file`** / **`edit_file`** |

## Defaults (security)

- Files are written **under the agent workspace**, default folder: **`outputs/chinese-docs/`** (relative to workspace). This respects `restrict_to_workspace`.
- Putting files on the **system Desktop** requires changing workspace / relaxing restriction — do not bypass settings from the Skill.

## Encoding behavior

- **`encoding=auto`** (default for the tool parameter): **UTF-8 with BOM** on Windows (`utf-8-sig`) for `.txt`/`.md`; **UTF-8 without BOM** on macOS/Linux — good default for local editors and scripts.
- Override with **`utf-8`** or **`utf-8-bom`** when the user asks.

## Content pipeline

1. **Sanitize**: strip Unicode control/surrogate/format chars (keeps `\n\r\t`).
2. **Optional punctuation**: map ASCII punctuation to fullwidth **in Chinese context**, skipping fenced `` ``` ``, inline `` `code` ``, and `http(s)` URLs.
3. **Strict UTF-8**: if any character cannot be encoded, it is replaced with `�` and the tool response mentions this.

## Example

User: “生成一份中文整理报告，Markdown，表格清晰。”

1. Build the Markdown body (tables use valid GFM pipe syntax).
2. Call:

   `write_chinese_document(filename="整理报告.md", content=<markdown>, format="md", encoding="auto")`

3. Tell the user the **workspace-relative path** (e.g. `outputs/chinese-docs/整理报告.md`) and encoding used.

## Docx

Use `format="docx"` for Word-compatible output; body is plain/Markdown-like lines split into paragraphs (one line per paragraph). Complex layout is out of scope for v1.
