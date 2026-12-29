"""Export responses as CSV, JSON, Markdown or HTML.

CSV cells are protected against spreadsheet formula injection: any cell
whose text starts with ``=``, ``+``, ``-``, ``@``, a tab or a carriage
return is prefixed with a single quote. All values placed into Markdown
and HTML reports are HTML-escaped.
"""
from __future__ import annotations

import csv
import html
import io
import json

from .stats import compute_stats

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def protect_cell(text):
    if text and text[0] in DANGEROUS_PREFIXES:
        return "'" + text
    return text


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "; ".join(str(v) for v in value)
    return str(value)


def export_csv(form, responses):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "submitted_at"] + [f.id for f in form.fields])
    for record in responses:
        data = record.get("data", {}) if isinstance(record, dict) else {}
        row = [record.get("id", ""), record.get("submitted_at", "")]
        row += [_cell(data.get(f.id)) for f in form.fields]
        writer.writerow([protect_cell(str(cell)) for cell in row])
    return out.getvalue()


def export_json(form, responses):
    payload = {"form_id": form.id, "title": form.title, "responses": list(responses)}
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _stats_lines(form, responses):
    stats = compute_stats(form, responses)
    lines = [
        f"Responses: {stats['response_count']}",
        f"Completion rate: {stats['completion_rate']:.2%}",
    ]
    for f in form.fields:
        s = stats["fields"][f.id]
        if "mean" in s:
            lines.append(
                f"{f.id} ({f.type}): count={s['count']} mean={s['mean']} "
                f"min={s['min']} max={s['max']} median={s['median']}")
        elif "counts" in s:
            counts = ", ".join(f"{k}={v}" for k, v in s["counts"].items())
            lines.append(f"{f.id} ({f.type}): {counts}")
        elif "true_count" in s:
            lines.append(
                f"{f.id} (boolean): true={s['true_count']} ({s['true_percentage']}%) "
                f"false={s['false_count']} ({s['false_percentage']}%)")
        else:
            lines.append(
                f"{f.id} ({f.type}): answered={s['answered']} unique={s['unique_count']}")
    return stats, lines


def export_markdown(form, responses):
    stats, lines = _stats_lines(form, responses)
    out = [
        f"# {html.escape(form.title)}",
        "",
        html.escape(form.description),
        "",
        "## Summary",
        "",
    ]
    out += [f"- {html.escape(line)}" for line in lines]
    out += ["", "## Responses", ""]
    header = "| id | submitted_at | " + " | ".join(html.escape(f.id) for f in form.fields) + " |"
    out.append(header)
    out.append("|" + " --- |" * (2 + len(form.fields)))
    for record in responses:
        data = record.get("data", {})
        cells = [str(record.get("id", "")), str(record.get("submitted_at", ""))]
        cells += [_cell(data.get(f.id)) for f in form.fields]
        out.append("| " + " | ".join(html.escape(c).replace("|", "\\|") for c in cells) + " |")
    return "\n".join(out) + "\n"


def export_html(form, responses):
    stats, lines = _stats_lines(form, responses)
    esc = html.escape
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{esc(form.title)} — FormForge report</title>",
        "<style>body{font-family:system-ui,sans-serif;margin:2rem}"
        "table{border-collapse:collapse}td,th{border:1px solid #999;padding:.3rem .6rem}</style>",
        "</head>",
        "<body>",
        f"<h1>{esc(form.title)}</h1>",
        f"<p>{esc(form.description)}</p>",
        "<h2>Summary</h2>",
        "<ul>",
    ]
    parts += [f"<li>{esc(line)}</li>" for line in lines]
    parts += ["</ul>", "<h2>Responses</h2>", "<table>",
              "<tr><th>id</th><th>submitted_at</th>"
              + "".join(f"<th>{esc(f.id)}</th>" for f in form.fields) + "</tr>"]
    for record in responses:
        data = record.get("data", {})
        cells = [str(record.get("id", "")), str(record.get("submitted_at", ""))]
        cells += [_cell(data.get(f.id)) for f in form.fields]
        parts.append("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in cells) + "</tr>")
    parts += ["</table>", "</body>", "</html>"]
    return "\n".join(parts) + "\n"
