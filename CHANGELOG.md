# Changelog

## 1.0.0 - 2026-12-20

Initial release.

* Offline audit of one Pipedrive deals CSV export, one
  deal per row. Only the Deal ID or Title column is
  required; a file with neither is rejected with exit 2.
  Header matching is case-insensitive and folds
  underscores, hyphens, and parentheses to spaces, with
  aliases for common export spellings (Amount, Company,
  Close Date, Created, and similar). Absent optional
  columns switch their checks off.
* Statuses read as open, won, or lost (Closed Won and
  Closed Lost included). Stage names are read for meaning:
  proposal, negotiation, contract, and similar words are
  late stages; lead, qualified, contact, and discovery are
  early stages. Values accept separators, currency symbols
  and codes, and k or m shorthand. Probability accepts 80,
  80%, and a decimal fraction like 0.8.
* Errors: open deals with no owner, expected close dates
  long past, zero or missing value in late stages, won
  deals with no won time, probability contradicting status
  (open at 100, won at 0, lost at 100), duplicate open
  deals for the same organization with the same or
  near-same title, deals with neither person nor
  organization, open deals carrying a won, lost, or close
  time, date contradictions (closed before created,
  created after the expected close date, won and lost
  times on the same deal), missing or invalid status,
  invalid probability, invalid or negative value, invalid
  or future dates (future expected close and next activity
  dates are plans, never flagged), empty or duplicate deal
  ids, malformed rows.
* Warnings: open deals with no expected close date,
  overdue close dates, rotting deals (no activity past the
  stale limit and no next activity booked), no or overdue
  next activity, missing or zero value outside late
  stages, won deals with zero value, lost deals with no
  lost reason or lost time, probability disagreeing with
  the stage, won below 100 percent or lost above 0,
  mixed currencies in one pipeline (minority currency
  only), high-value deals won the day they were created,
  missing currency, title, pipeline, stage, or add time,
  closed deals with no owner, deleted deals in the export.
* Dates accept ISO 8601 and common export forms. Date
  contradictions compare calendar days, so a close date
  on the creation day is not flagged for the time of day.
* Report: open, won, and lost counts, health score (100
  minus (100 times errors plus 20 times warnings) divided
  by deals, floored at 0), audit date and thresholds, open
  pipeline value and weighted pipeline per currency, won
  value, win rate, forecast hygiene shares (expected close
  date and next activity coverage over open deals),
  rotting and overdue close counts, median open deal age,
  status and pipeline breakdowns, open pipeline value by
  stage, open deals per owner, per-deal health table
  ranked riskiest first, findings by code, findings grouped
  by code.
* Flags: `--format text|json|csv`, `--json`, `--check`,
  `--strict`, `--fail-on error|warning|never`,
  `--stale-days`, `--overdue-days`, `--high-value`,
  `--dup-days`, `--as-of`, `--verbose`, `--max-examples`,
  `--out`. Exit codes 0 clean at the fail level, 1 findings
  at or above it, 2 file or usage error.
* Samples: `samples/clean.csv` (8 deals, health 100, exit
  0), `samples/warnings-only.csv` (11 deals, 0 errors, 11
  warnings, health 80, exit 0 by default and 1 with
  `--strict`), `samples/sample.csv` (32 data rows, one
  malformed, 31 deals, 20 errors, 13 warnings, health 28,
  exit 1), all run with `--as-of 2026-12-20`.
* Judgment calls: stage meaning comes from the stage name
  because the export carries no stage order; rotting needs
  silence and no booked next activity; duplicates cover
  open deals and near-same titles; mixed currencies flag
  only the minority currency; strong probability
  contradictions are errors and weak ones warnings; a bare
  probability of 1 is 1 percent; money is never added
  across currencies; thresholds are strict, exactly at the
  limit is not flagged.
* Zero dependencies, Python 3.9 or newer. 156 tests.
