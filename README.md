# FormForge

**Local form & survey engine — define forms in JSON, collect validated responses, compute statistics and export reports. Pure Python standard library, zero dependencies.**

![Demo](assets/demo.svg)

## What it is

FormForge lets you run forms and surveys entirely on your own machine — no
server, no account, no third-party service, and no data leaving your disk.
You describe a form once in a JSON file, FormForge validates the definition,
collects responses (one at a time or in bulk), stores everything in a single
JSON store file with atomic writes and automatic backups, computes per-field
statistics, and exports clean CSV / JSON / Markdown / HTML reports.

## Who it is for

- Small businesses running customer-satisfaction or feedback surveys offline.
- Researchers and students collecting structured data without a SaaS tool.
- Developers who need a strict, testable form-validation layer in scripts.
- Anyone who wants survey data in a plain, inspectable JSON file they own.

## Features

- **10 field types:** `text`, `longtext`, `integer`, `decimal`, `boolean`,
  `choice`, `multichoice`, `rating` (scale 2–10), `date` (real calendar
  dates), `email`.
- **Strict form validation:** slug ids, unique field ids, 1–50 fields,
  unknown keys rejected, length/value bounds, unique non-empty choices.
- **Strict response validation:** all errors collected at once; booleans are
  never accepted as numbers; numeric strings must be plain (`1e3` and
  `1_000` are rejected); unknown fields rejected.
- **Safe storage:** atomic writes (temp file + replace), a `.bak` backup of
  the previous store on every write, and a corruption guard that refuses to
  silently wipe a damaged store.
- **Safe form evolution:** after a form has responses, only its title and
  description can change — field changes are blocked; deleting a form with
  responses requires `--force`.
- **Atomic bulk import:** a list of responses is validated first and imported
  all-or-nothing, with per-index error reporting.
- **Statistics:** counts, mean / min / max / median (Decimal, 2 dp) for
  numeric and rating fields, counts + percentages for choice and boolean
  fields, selection counts for multichoice, answered/unique counts for text
  fields, and a precisely defined completion rate (see `formforge/stats.py`).
- **Safe exports:** CSV with spreadsheet formula-injection protection,
  JSON, Markdown and standalone HTML reports with all values HTML-escaped.
- **CLI with clean exit codes:** 0 success, 1 domain error (message on
  stderr, no traceback), 2 usage error.

## Install

Requires Python 3.10 or newer. There are no dependencies.

```bash
git clone https://github.com/Sampaio12/formforge.git
cd formforge
pip install -e .
```

Or run it without installing, from the project directory:

```bash
PYTHONPATH=. python3 -m formforge --help
```

## Quickstart

```bash
# 1. See it work end to end (uses a temporary store, touches nothing)
python3 -m formforge demo

# 2. Create a store and load the sample survey
python3 -m formforge --store data.json init
python3 -m formforge --store data.json form-create examples/sample-form.json
# Created form: customer_satisfaction — Customer Satisfaction Survey

# 3. Submit one response, then import the sample set atomically
python3 -m formforge --store data.json respond customer_satisfaction --data '{"name":"Ana Silva","email":"ana@example.com","overall":5,"channel":"friend","recommend":true}'
python3 -m formforge --store data.json respond customer_satisfaction --import-file examples/sample-responses.json
# Imported 6 response(s) into customer_satisfaction

# 4. Look at the statistics
python3 -m formforge --store data.json stats customer_satisfaction

# 5. Export reports
python3 -m formforge --store data.json export customer_satisfaction csv -o report.csv
python3 -m formforge --store data.json export customer_satisfaction html -o report.html
```

Real captured output of the demo and a stats/export session is in
[`docs/demo-output.txt`](docs/demo-output.txt).

## Commands

| Command | Description |
|---|---|
| `init` | Create an empty store file |
| `form-create <file.json>` | Create a form from a JSON definition |
| `form-list` | List forms |
| `form-show <form_id>` | Print a form definition as JSON |
| `form-delete <form_id> [--force]` | Delete a form (force also deletes its responses) |
| `respond <form_id> [file.json \| --data '<json>' \| --import-file <file.json>]` | Submit one response, or atomically import a list |
| `response-list <form_id> [--limit N] [--offset N]` | List responses |
| `response-show <response_id>` | Print one response |
| `response-delete <response_id>` | Delete one response |
| `stats <form_id>` | Print per-field statistics |
| `export <form_id> csv\|json\|md\|html [-o file]` | Export responses / report |
| `demo` | Create the sample form + 6 responses in a temp store and print stats + CSV |

## Architecture

```
formforge/
  errors.py      Exception hierarchy (FormForgeError and subclasses)
  schema.py      Form/Field model + strict definition validation
  validation.py  Response validation (collects all errors) + normalization
  storage.py     Single-file JSON store: atomic writes, .bak backup, corruption guard
  service.py     FormService: forms, responses, atomic import, safe updates
  stats.py       Per-field statistics and completion rate
  exporters.py   CSV / JSON / Markdown / HTML exporters (injection-safe)
  cli.py         argparse CLI, exit codes 0/1/2, built-in demo
examples/        Sample form (10 fields, most types) + 6 sample responses
tests/           unittest suite (see TESTES.md for the full matrix)
```

Data flows in one direction: `cli → service → (schema | validation) →
storage`. Statistics and exporters are pure functions over a form plus its
stored responses, so they are trivial to test and reuse from Python:

```python
from formforge import FormService

service = FormService("data.json")
form = service.create_form({"id": "rsvp", "title": "RSVP", "fields": [
    {"id": "name", "label": "Name", "type": "text", "required": True},
    {"id": "guests", "label": "Guests", "type": "integer", "min_value": 0},
]})
record = service.submit_response("rsvp", {"name": "Ana", "guests": 2})
print(record["id"])  # resp-000001
```

## Data format

The store is a single JSON object:

```json
{
  "forms": [ { "id": "...", "title": "...", "description": "...",
               "version": 1, "fields": [ ... ] } ],
  "responses": [ { "id": "resp-000001", "form_id": "...",
                   "submitted_at": "2026-12-28T12:00:00Z",
                   "data": { "field_id": "value" } } ],
  "next_response_seq": 2
}
```

Response ids are sequential across the store (`resp-000001`, `resp-000002`,
…) and timestamps are ISO-8601 UTC.

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

See [`TESTES.md`](TESTES.md) for the per-test matrix with results.

## Contributing

Issues and pull requests are welcome. Please keep the zero-dependency rule
(standard library only), add tests for every behaviour change, and make sure
the full suite passes before opening a PR.

## License

MIT — Copyright (c) 2026 Marcelo Sampaio. See [LICENSE](LICENSE).
