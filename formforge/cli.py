"""Command-line interface for FormForge.

Usage: ``python -m formforge [--store PATH] <command> ...``
Exit codes: 0 = success, 1 = domain error, 2 = usage error (argparse).
Domain errors are printed to stderr without tracebacks.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import __version__
from .errors import FormForgeError
from .exporters import export_csv, export_html, export_json, export_markdown
from .service import FormService
from .stats import compute_stats
from .storage import Store

DEFAULT_STORE = "formforge-data.json"

SAMPLE_FORM = {
    "id": "customer_satisfaction",
    "title": "Customer Satisfaction Survey",
    "description": "Tell us how we did so we can serve you better.",
    "version": 1,
    "fields": [
        {"id": "name", "label": "Your name", "type": "text", "required": True,
         "min_length": 2, "max_length": 80},
        {"id": "email", "label": "Email address", "type": "email", "required": True},
        {"id": "age", "label": "Age", "type": "integer", "required": False,
         "min_value": 0, "max_value": 120},
        {"id": "spend", "label": "Amount spent on your last visit", "type": "decimal",
         "required": False, "min_value": 0},
        {"id": "overall", "label": "Overall satisfaction", "type": "rating",
         "required": True, "scale": 5},
        {"id": "channel", "label": "How did you hear about us?", "type": "choice",
         "required": True, "choices": ["search", "friend", "social", "store", "other"]},
        {"id": "features", "label": "Which features do you use?", "type": "multichoice",
         "required": False, "choices": ["delivery", "pickup", "loyalty", "support", "app"]},
        {"id": "recommend", "label": "Would you recommend us?", "type": "boolean",
         "required": True},
        {"id": "visit_date", "label": "Date of your last visit", "type": "date",
         "required": False},
        {"id": "comments", "label": "Anything else?", "type": "longtext",
         "required": False, "max_length": 500},
    ],
}

SAMPLE_RESPONSES = [
    {"name": "Ana Silva", "email": "ana@example.com", "age": 34, "spend": 129.9,
     "overall": 5, "channel": "friend", "features": ["delivery", "loyalty"],
     "recommend": True, "visit_date": "2026-12-20",
     "comments": "Fast delivery and friendly staff."},
    {"name": "Bruno Costa", "email": "bruno@example.com", "age": 41, "spend": 59.5,
     "overall": 4, "channel": "search", "features": ["pickup"],
     "recommend": True, "visit_date": "2026-12-21", "comments": "Good value for money."},
    {"name": "Carla Mendes", "email": "carla@example.com", "age": 28, "spend": 210.0,
     "overall": 5, "channel": "social", "features": ["delivery", "app", "support"],
     "recommend": True, "visit_date": "2026-12-22", "comments": "The app is excellent."},
    {"name": "Diego Ramos", "email": "diego@example.com", "age": 52, "spend": 89.9,
     "overall": 3, "channel": "store", "features": ["loyalty"],
     "recommend": False, "visit_date": "2026-12-23",
     "comments": "Queues were long at peak time."},
    {"name": "Elisa Prado", "email": "elisa@example.com", "age": 37, "spend": 145.75,
     "overall": 4, "channel": "friend", "features": ["pickup", "app"],
     "recommend": True, "visit_date": "2026-12-24", "comments": "Would come back again."},
    {"name": "Fabio Nunes", "email": "fabio@example.com", "age": 45, "spend": 74.2,
     "overall": 2, "channel": "other", "features": [],
     "recommend": False, "visit_date": "2026-12-26",
     "comments": "Support took too long to answer."},
]


def _read_json_file(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise FormForgeError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise FormForgeError(f"invalid JSON in {path}: {exc}") from exc


def _print_json(value, file=None):
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str), file=file or sys.stdout)


def _stats_text(form, responses):
    stats = compute_stats(form, responses)
    lines = [
        f"Form: {form.id} — {form.title}",
        f"Responses: {stats['response_count']}",
        f"Completion rate: {stats['completion_rate']:.2%}",
    ]
    for f in form.fields:
        s = stats["fields"][f.id]
        if "mean" in s:
            lines.append(f"  {f.id} ({f.type}): count={s['count']} mean={s['mean']} "
                         f"min={s['min']} max={s['max']} median={s['median']}")
        elif "counts" in s and "percentages" in s:
            detail = ", ".join(f"{k}={v} ({s['percentages'][k]}%)" for k, v in s["counts"].items())
            lines.append(f"  {f.id} ({f.type}): {detail}")
        elif "counts" in s:
            detail = ", ".join(f"{k}={v}" for k, v in s["counts"].items())
            lines.append(f"  {f.id} ({f.type}): {detail}")
        elif "true_count" in s:
            lines.append(f"  {f.id} (boolean): true={s['true_count']} ({s['true_percentage']}%) "
                         f"false={s['false_count']} ({s['false_percentage']}%)")
        else:
            lines.append(f"  {f.id} ({f.type}): answered={s['answered']} unique={s['unique_count']}")
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(prog="formforge",
                                     description="Local form & survey engine")
    parser.add_argument("--version", action="version", version=f"formforge {__version__}")
    parser.add_argument("--store", default=DEFAULT_STORE,
                        help=f"store file path (default: {DEFAULT_STORE})")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create an empty store file")
    p = sub.add_parser("form-create", help="create a form from a JSON file")
    p.add_argument("file")
    sub.add_parser("form-list", help="list forms")
    p = sub.add_parser("form-show", help="show one form")
    p.add_argument("form_id")
    p = sub.add_parser("form-delete", help="delete a form")
    p.add_argument("form_id")
    p.add_argument("--force", action="store_true", help="delete even with responses")

    p = sub.add_parser("respond", help="submit a response")
    p.add_argument("form_id")
    p.add_argument("file", nargs="?", help="JSON file with the response object")
    p.add_argument("--data", help="response as a JSON string")
    p.add_argument("--import-file", dest="import_file",
                   help="JSON file with a list of responses (atomic import)")

    p = sub.add_parser("response-list", help="list responses of a form")
    p.add_argument("form_id")
    p.add_argument("--limit", type=int)
    p.add_argument("--offset", type=int, default=0)
    p = sub.add_parser("response-show", help="show one response")
    p.add_argument("response_id")
    p = sub.add_parser("response-delete", help="delete one response")
    p.add_argument("response_id")

    p = sub.add_parser("stats", help="show statistics for a form")
    p.add_argument("form_id")

    p = sub.add_parser("export", help="export responses")
    p.add_argument("form_id")
    p.add_argument("format", choices=["csv", "json", "md", "html"])
    p.add_argument("-o", "--output", help="output file (default: stdout)")

    sub.add_parser("demo", help="run a self-contained demo")
    return parser


def _run_demo(out):
    with tempfile.TemporaryDirectory() as tmp:
        service = FormService(Path(tmp) / "demo-store.json")
        form = service.create_form(SAMPLE_FORM)
        print(f"Created form: {form.id} — {form.title} ({len(form.fields)} fields)", file=out)
        for item in SAMPLE_RESPONSES:
            record = service.submit_response(form.id, item)
            print(f"Submitted {record['id']} at {record['submitted_at']}", file=out)
        responses = service.list_responses(form.id)
        print("", file=out)
        print(_stats_text(form, responses), file=out)
        print("", file=out)
        print("CSV export:", file=out)
        print(export_csv(form, responses), file=out, end="")
    return 0


def main(argv=None, out=None):
    out = out if out is not None else sys.stdout
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            return _run_demo(out)
        store = Store(args.store)
        service = FormService(store)
        if args.command == "init":
            if store.exists():
                print(f"Store already exists: {args.store}", file=out)
            else:
                store.save({"forms": [], "responses": [], "next_response_seq": 1})
                print(f"Created store: {args.store}", file=out)
        elif args.command == "form-create":
            form = service.create_form(_read_json_file(args.file))
            print(f"Created form: {form.id} — {form.title}", file=out)
        elif args.command == "form-list":
            forms = service.list_forms()
            if not forms:
                print("No forms.", file=out)
            for form in forms:
                print(f"{form.id} — {form.title} ({len(form.fields)} fields, v{form.version})",
                      file=out)
        elif args.command == "form-show":
            _print_json(service.get_form(args.form_id).to_dict(), file=out)
        elif args.command == "form-delete":
            service.delete_form(args.form_id, force=args.force)
            print(f"Deleted form: {args.form_id}", file=out)
        elif args.command == "respond":
            if args.import_file:
                items = _read_json_file(args.import_file)
                created = service.import_responses(args.form_id, items)
                print(f"Imported {len(created)} response(s) into {args.form_id}", file=out)
            else:
                if args.data is not None:
                    try:
                        payload = json.loads(args.data)
                    except json.JSONDecodeError as exc:
                        raise FormForgeError(f"invalid JSON in --data: {exc}") from exc
                elif args.file:
                    payload = _read_json_file(args.file)
                else:
                    parser.error("respond needs a file, --data or --import-file")
                if isinstance(payload, list):
                    created = service.import_responses(args.form_id, payload)
                    print(f"Imported {len(created)} response(s) into {args.form_id}", file=out)
                else:
                    record = service.submit_response(args.form_id, payload)
                    print(f"Submitted {record['id']} at {record['submitted_at']}", file=out)
        elif args.command == "response-list":
            rows = service.list_responses(args.form_id, limit=args.limit, offset=args.offset)
            if not rows:
                print("No responses.", file=out)
            for record in rows:
                print(f"{record['id']} {record['submitted_at']} "
                      f"{json.dumps(record['data'], ensure_ascii=False)}", file=out)
        elif args.command == "response-show":
            _print_json(service.get_response(args.response_id), file=out)
        elif args.command == "response-delete":
            service.delete_response(args.response_id)
            print(f"Deleted response: {args.response_id}", file=out)
        elif args.command == "stats":
            form = service.get_form(args.form_id)
            print(_stats_text(form, service.list_responses(args.form_id)), file=out)
        elif args.command == "export":
            form = service.get_form(args.form_id)
            responses = service.list_responses(args.form_id)
            content = {"csv": export_csv, "json": export_json,
                       "md": export_markdown, "html": export_html}[args.format](form, responses)
            if args.output:
                Path(args.output).write_text(content, encoding="utf-8")
                print(f"Wrote {args.output}", file=out)
            else:
                print(content, file=out, end="")
        return 0
    except FormForgeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
