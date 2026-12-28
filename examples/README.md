# Examples

- `sample-form.json` — a customer satisfaction survey with 10 fields
  covering text, email, integer, decimal, rating, choice, multichoice,
  boolean, date and longtext.
- `sample-responses.json` — 6 valid responses to that form, ready for the
  atomic import:

```bash
python3 -m formforge --store data.json init
python3 -m formforge --store data.json form-create examples/sample-form.json
python3 -m formforge --store data.json respond customer_satisfaction --import-file examples/sample-responses.json
python3 -m formforge --store data.json stats customer_satisfaction
```

There is no separate config file: the only configuration FormForge needs
is the store path, passed with the global `--store` option (default
`formforge-data.json` in the current directory).
