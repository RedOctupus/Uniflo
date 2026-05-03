---
name: file-manager
description: Workspace file organization — list, search, copy, move, rename, delete with safety checks.
---

# File manager

Help users organize files **inside the configured workspace** using structured tools. Prefer **metadata operations** (copy/move/rename/delete/mkdir) over editing file contents.

## Permission tiers

| Tier | Tools | Notes |
|------|-------|--------|
| Read-only reconnaissance | `glob`, `grep`, `list_dir`, `read_file`, `file_manage` action=`stat` | No disk mutations beyond reads |
| Workspace-safe mutations | `file_manage` mkdir / copy / move / delete (after confirmations when required) | Uses workspace boundaries and audit logging |
| Content authoring | `write_file`, `edit_file`, `notebook_edit` | For manifests, generated summaries, or edits the user explicitly wants — **not** for silent “tidying” of user prose |

High-risk flows (`delete`, recursive delete, overwriting copy/move, deletes under `.uniflo/`) return a fenced **`:::file_manage_confirmation_required`** block with JSON (`confirmation_id`, `risk`, …). Pause, use **`ask_user`**, then call **`file_manage` again** with `confirmed=true`, the same paths, and **`confirmation_id`** from that JSON. Deletes under **workspace `.uniflo/**`** also require **`allow_audit_delete=true`** after explicit acknowledgement.

## Principles

1. **Preview before mutate**: Use **`glob`**, `list_dir`, or `grep` to show what will be affected.
2. **No silent destructive work**: For **delete**, **recursive delete**, **overwrite** (copy/move onto an existing path), or **`.uniflo/` deletes**, use **`ask_user`** first. Summarize count/paths, then continue only after explicit user confirmation.
3. **Ambiguous intent**: Offer choices via **`ask_user`** instead of guessing (e.g. “archive by document type” vs “delete build artifacts only”).
4. **Content vs organization**: **Do not** rewrite user documents to “tidy” them. Use `write_file` / `edit_file` only when the user wants a new file, a manifest, a README, or a generated list — not to quietly change originals. **`file_manage`** is for paths and tree structure, not for editing file contents.
5. **Prefer `file_manage` over shell for file trees**: For copy/move/delete/mkdir, use **`file_manage`** instead of `exec` with `rm` / `mv` / `del` / `Remove-Item` so actions stay auditable. If the user’s config sets `tools.exec.allow_exec_for_file_ops` to `false`, the shell tool will block many file-mutating commands — use **`file_manage`**.

## Tool mapping

| User intent | Suggested flow |
|-------------|----------------|
| Find files | `glob` / `grep` / `list_dir` |
| Create folder | `file_manage` action=`mkdir` |
| Copy | `file_manage` action=`copy` (`path` = source, `dest` = target / destination). If the target would overwrite, follow the confirmation JSON flow → `confirmed=true` + `confirmation_id`. |
| Move / rename | `file_manage` action=`move` (`path` = source, `dest` = target). Same overwrite rule. |
| Delete file | `ask_user` → `file_manage` action=`delete` with `confirmed=true` and `confirmation_id` from the tool’s first response |
| Delete folder | `ask_user` → `file_manage` action=`delete`, `recursive=true`, `confirmed=true`, and `confirmation_id` |
| Inspect path | `file_manage` action=`stat` |
| Review recent file ops (metadata) | `file_manage` action=`audit_tail` (small `limit`, e.g. 20) |
| **Subagent / background workers** | **No `file_manage` by default** — use read-only tools to inspect; hand off mutations to the main session. |

In user language, “source/destination” matches tool parameters **`path`** / **`dest`**.

## High-risk confirmation wording (templates)

**Before** delete or overwrite, briefly list:

- Approximate number of items and up to **five** example paths (workspace-relative when possible).
- That the change is **not** easily reversible without backups.

**When intent is vague**, offer 2–3 options in **`ask_user`**, e.g.:

- “A) Delete only `*.tmp` under `build/`  B) Delete entire `build/`  C) Cancel”
- “A) Move to `archive/`  B) Delete  C) Show listing only”

**After the user clearly confirms** (e.g. “确认删除”), call `file_manage` with **`confirmed=true`**, the same parameters as the pending step, and **`confirmation_id`**.

**Success feedback** (example): “Deleted 3 files: `a.txt`, `b/c.txt`, …” or “Copied `src/x` → `dist/x`.”

**Failure** (example): “Blocked: path outside workspace” / “Need `recursive=true` for non-empty directory” / “Use the `confirmation_id` from the previous `file_manage` result.”

## `exec` vs `file_manage`

- Default: **structured `file_manage`** for copy/move/delete/mkdir.
- **If** a task truly needs a shell pipeline, say why, get user agreement, then use `exec`. If file operations are disallowed in `exec` by config, the error will point you back to **`file_manage`**.

## Dry run

`dry_run=true` on `file_manage` validates paths and describes the operation **without** writing; use it to preview risky plans before asking the user.
