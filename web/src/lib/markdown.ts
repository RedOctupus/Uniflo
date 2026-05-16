/**
 * Minimal markdown → HTML renderer for workflow step outputs.
 * Handles: headings, bold/italic, inline code, code blocks, tables, hr, blockquote, lists, paragraphs.
 * No external dependency required.
 */

function escHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function inlineMarkdown(s: string): string {
  return (
    escHtml(s)
      // inline code
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      // bold+italic
      .replace(/\*\*\*(.+?)\*\*\*/g, "<strong><em>$1</em></strong>")
      // bold
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      // italic
      .replace(/\*(.+?)\*/g, "<em>$1</em>")
      // links [text](url) — just show text
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
  );
}

function parseTable(lines: string[]): string {
  const rows = lines
    .filter((l) => !/^[\s|:-]+$/.test(l))
    .map((l) =>
      l
        .trim()
        .replace(/^\||\|$/g, "")
        .split("|")
        .map((c) => c.trim()),
    );
  if (rows.length === 0) return "";
  const [head, ...body] = rows;
  const th = head.map((c) => `<th>${inlineMarkdown(c)}</th>`).join("");
  const tbodyRows = body
    .map((r) => `<tr>${r.map((c) => `<td>${inlineMarkdown(c)}</td>`).join("")}</tr>`)
    .join("");
  return `<table><thead><tr>${th}</tr></thead><tbody>${tbodyRows}</tbody></table>`;
}

export function markdownToHtml(md: string): string {
  // normalise line endings; handle escaped \n in JSON strings
  const text = md.replace(/\\n/g, "\n").replace(/\r\n/g, "\n");
  const lines = text.split("\n");
  const out: string[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // fenced code block
    if (/^```/.test(line)) {
      const lang = line.slice(3).trim();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) {
        codeLines.push(escHtml(lines[i]));
        i++;
      }
      const cls = lang ? ` class="language-${escHtml(lang)}"` : "";
      out.push(`<pre><code${cls}>${codeLines.join("\n")}</code></pre>`);
      i++; // skip closing ```
      continue;
    }

    // headings
    const headMatch = line.match(/^(#{1,6})\s+(.+)/);
    if (headMatch) {
      const level = headMatch[1].length;
      out.push(`<h${level}>${inlineMarkdown(headMatch[2])}</h${level}>`);
      i++;
      continue;
    }

    // hr
    if (/^[-*_]{3,}\s*$/.test(line)) {
      out.push("<hr />");
      i++;
      continue;
    }

    // blockquote
    if (/^>\s?/.test(line)) {
      const bqLines: string[] = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) {
        bqLines.push(lines[i].replace(/^>\s?/, ""));
        i++;
      }
      out.push(`<blockquote>${markdownToHtml(bqLines.join("\n"))}</blockquote>`);
      continue;
    }

    // table (detect by pipe)
    if (/^\|/.test(line)) {
      const tableLines: string[] = [];
      while (i < lines.length && /^\|/.test(lines[i])) {
        tableLines.push(lines[i]);
        i++;
      }
      out.push(parseTable(tableLines));
      continue;
    }

    // unordered list
    if (/^[-*+]\s/.test(line)) {
      const listLines: string[] = [];
      while (i < lines.length && /^[-*+]\s/.test(lines[i])) {
        listLines.push(`<li>${inlineMarkdown(lines[i].replace(/^[-*+]\s/, ""))}</li>`);
        i++;
      }
      out.push(`<ul>${listLines.join("")}</ul>`);
      continue;
    }

    // ordered list
    if (/^\d+\.\s/.test(line)) {
      const listLines: string[] = [];
      while (i < lines.length && /^\d+\.\s/.test(lines[i])) {
        listLines.push(`<li>${inlineMarkdown(lines[i].replace(/^\d+\.\s/, ""))}</li>`);
        i++;
      }
      out.push(`<ol>${listLines.join("")}</ol>`);
      continue;
    }

    // blank line → paragraph separator
    if (line.trim() === "") {
      i++;
      continue;
    }

    // paragraph — collect non-blank, non-special lines
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,6}\s|```|[-*+]\s|\d+\.\s|>|\|)/.test(lines[i]) &&
      !/^[-*_]{3,}\s*$/.test(lines[i])
    ) {
      paraLines.push(lines[i]);
      i++;
    }
    if (paraLines.length > 0) {
      out.push(`<p>${paraLines.map(inlineMarkdown).join("<br />")}</p>`);
    }
  }

  return out.join("\n");
}
