# pipedrive-deal-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/pipedrive-deal-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/pipedrive-deal-doctor/issues)

A zero-dependency Python CLI that audits a Pipedrive deals
CSV export offline. Pipedrive will happily keep an open
deal with no expected close date, a rotting deal nobody
has touched in a month with no next activity booked, a
won deal with no won time, a lost deal with no lost
reason, a deal at 100 percent probability still sitting
in the first stage, the same renewal entered twice for
one organization, and two currencies mixed into one
pipeline total, and nobody notices until the forecast
review. Pipedrive's own reports chart the data as
recorded. This tool audits the export itself for the
contradictions: status, dates, probability, stage, value,
and ownership disagreeing with each other.

It runs on your own machine, in CI, or inside a cleanup
script, with no account, no API token and no network. No
deal data leaves the machine, which matters when the file
carries customer names and deal values.

## Try it in your browser

No install needed:
[aamirtechs.github.io/pipedrive-deal-doctor](https://aamirtechs.github.io/pipedrive-deal-doctor/)
runs the same audit 100% in your browser, with the
bundled sample loaded. Nothing is uploaded.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install pipedrive-deal-doctor
```

Or run it straight from the source checkout:

```bash
python3 pipedrive_deal_doctor.py samples/sample.csv --as-of 2026-12-20
```

## Input

One deal per row, as Pipedrive exports it. The only
required column is `Deal ID` or `Title`; a file with
neither is rejected with exit 2. Optional columns the
checks use when present: `Value`, `Currency`, `Status`,
`Pipeline`, `Stage`, `Owner`, `Organization`, `Person`,
`Expected Close Date`, `Add Time`, `Won Time`, `Lost
Time`, `Lost Reason`, `Probability`, `Last Activity
Date`, `Next Activity Date`, `Stage Change Time`, and
`Close Time`. Extra columns are ignored, so a full export
works as-is. An optional column that is absent entirely
switches its checks off instead of flagging every row.

Header matching is case-insensitive, and underscores,
hyphens, and parentheses fold to spaces, so `Deal ID`,
`deal_id`, and `DEAL-ID` all match, and common aliases
work too: `Amount` for value, `Company` for organization,
`Close Date` for expected close date, `Created` for add
time, and so on.

Statuses read as open, won, or lost: Closed Won reads as
won and Closed Lost as lost. Stage names are read for
meaning, not just spelling: stages with words like
proposal, negotiation, contract, or closing count as late
stages, and lead, qualified, contact, or discovery count
as early stages, which is how probability and zero-value
checks know what a stage should look like.

Values accept plain numbers, thousands separators,
currency symbols and codes, and a trailing k or m
shorthand. Probability accepts 80, 80%, and a decimal
fraction like 0.8 read as 80. Dates accept ISO 8601 with
or without a timezone and a few common export forms.

Rotting, overdue close dates, and future dates are judged
as of now by default. `--as-of YYYY-MM-DD` pins the audit
date, which is how the bundled samples are run below so
their numbers never drift.

## Usage

```bash
# Audit a deals export (exit 1 if any error is found)
python3 pipedrive_deal_doctor.py deals-export.csv

# CI gate: fail on warnings too
python3 pipedrive_deal_doctor.py export.csv --strict

# A 7 day rotting window instead of the default 14
python3 pipedrive_deal_doctor.py export.csv --stale-days 7

# Machine-readable findings for a fixing spreadsheet
python3 pipedrive_deal_doctor.py export.csv --format csv --out findings.csv
python3 pipedrive_deal_doctor.py export.csv --json

# Read from stdin
cat deals.csv | python3 pipedrive_deal_doctor.py -
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Pipedrive deals CSV path, or `-` for stdin |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--diff OLD.csv` | off | Compare the current export with an older one by Deal ID |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--stale-days DAYS` | `14` | Days with no activity before an open deal with no next activity is rotting; 0 switches rotting off |
| `--overdue-days DAYS` | `30` | Days past the expected close date before it is an error instead of a warning |
| `--high-value AMOUNT` | `10000` | Value at or above which a deal won the day it was created is flagged |
| `--dup-days DAYS` | `90` | Window for duplicate open deals; 0 means no window |
| `--as-of YYYY-MM-DD` | now | Judge rotting, overdue close dates, and future dates as of this date |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `5` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at or
above the fail level, 2 file or usage error (missing
file, or no Deal ID or Title column, so the file is not a
Pipedrive deals export).

## Compare two exports

```sh
python3 pipedrive_deal_doctor.py samples/sample.csv --diff samples/clean.csv --json --as-of 2026-12-20
```

The positional file is the **new** export. Its audit and exit code
are unchanged. The extra `diff` object lists `added` and `removed`
IDs. For shared IDs, `changed` maps each ID to the fields that
changed, with their `old` and `new` cells. Only status, stage, value,
probability and expected close date are compared, and only when
present in both files. Equivalent parsed values (such as `5,000`
and `5000`) do not count as changes.

Both files need a Deal ID column. Malformed rows and rows without
an ID are excluded and counted in `skipped_rows`. Repeated IDs
count once for additions or removals; `duplicate_ids` lists these
IDs because their fields cannot be paired reliably. Text reports
append the changes. With `--format csv`, the changes go to stderr
so the findings CSV keeps its original columns.

## Example

Real output from the bundled messy sample
(`samples/sample.csv`, 32 data rows, one of them
malformed, so 31 deals), first 45 lines:

```text
pipedrive-deal-doctor 1.0.0
Deals: 31  Open: 25  Won: 4  Lost: 1
Audit date: 2026-12-20 00:00  Stale limit: 14 days  Close date long past after: 30 days  High value at: 10,000
Health score: 28/100
Errors: 20  Warnings: 13
Open pipeline value: (no currency) 5,000, EUR 5,000, USD 108,500
Weighted pipeline (value x probability): (no currency) 1,000, EUR 1,000, USD 37,300
Won value: USD 90,000
Win rate: 80.0% of 5 closed deals
Forecast hygiene: 23 of 25 open deals have an expected close date (92.0%), 23 have a next activity booked (92.0%)
Rotting deals: 1  Overdue close dates: 3
Median open deal age: 9 days

Status summary:
  open       25
  won        4
  lost       1
  unknown    1
Pipeline summary:
  Sales                    31

Open pipeline value by stage:
  Qualified                 19 deals  USD 69,500, EUR 5,000, (no currency) 5,000
  Proposal Made              3 deals  USD 29,000
  Lead In                    2 deals  USD 10,000
  Negotiations Started       1 deals  none

Open deals per owner:
owner                 open  errors  warnings
Sara Kim                 9       4         5
Ana Ruiz                 8       5         4
Tom Reed                 7       5         2
(unassigned)             1       1         0

Per-deal health table (riskiest first):
deal     title                    status  stage              owner           errors  warnings  score risk
222      Future created deal      open    Qualified          Ana Ruiz             2         0     20 HIGH
216      Created after close date open    Qualified          Ana Ruiz             1         1     13 MEDIUM
202      Acme Ltd annual renewal  open    Proposal Made      Tom Reed             1         0     10 MEDIUM
203      No owner deal            open    Qualified          (unassigned)         1         0     10 MEDIUM
205      Close date long past     open    Qualified          Tom Reed             1         0     10 MEDIUM
208      Zero value late stage    open    Negotiations Start Tom Reed             1         0     10 MEDIUM
210      Won without won time     won     Qualified          Ana Ruiz             1         0     10 MEDIUM
212      Open at hundred percent  open    Lead In            Sara Kim             1         0     10 MEDIUM
213      Won at zero percent      won     Qualified          Ana Ruiz             1         0     10 MEDIUM
```

Every finding then prints grouped by code, with the deal
id and what is wrong. The sample exits 1. Its 20 errors
and 13 warnings cover nearly every check in the tool: a
duplicate renewal for one organization, an open deal with
no owner, a close date 80 days past, a zero-value deal in
negotiations, a won deal with no won time, an open deal
at 100 percent, a won deal at 0 percent, a deal with
neither person nor organization, a deal created after its
close date, a deal closed before it was created, an open
deal carrying a won time, invalid status, probability,
value, and date, a negative value, a future add time, a
duplicate deal id, and a malformed row, plus warnings for
a missing close date, overdue close dates, a rotting
deal, a missing value, a lost deal with no reason, a euro
deal in a dollar pipeline, a high-value deal won the day
it was created, probability that disagrees with the
stage, no next activity, a missing currency, and a
missing title.

The other bundled samples:

* `samples/clean.csv`: 8 deals, 0 errors, 0 warnings,
  health 100/100, exit 0. It covers two pipelines in two
  currencies (each pipeline internally consistent), open
  deals across early and late stages with aligned
  probabilities, a won deal, and a lost deal with a lost
  reason.
* `samples/warnings-only.csv`: 11 deals, 0 errors, 11
  warnings (a rotting deal, no expected close date, an
  overdue close date, a lost deal with no reason, early
  stage high probability, a high-value same-day win, a
  mixed currency pipeline, no next activity, a zero-value
  early deal, a won deal not at 100 percent, and a missing
  stage), health 80/100, exit 0 by default and exit 1 with
  `--strict`.

## What it checks

Errors:

* `missing-owner`: open with no owner. Nobody is working
  it.
* `close-date-long-past`: open with an expected close date
  more than `--overdue-days` (default 30) ago, so the deal
  is forecast in a period that has already closed.
* `zero-value-late-stage`: open in a late stage (proposal,
  negotiation, contract, and similar) with zero or missing
  value, so the forecast counts it as nothing.
* `won-no-won-time`: won with no won time, so the win
  lands in no reporting period.
* `probability-status-contradiction` (error form): open at
  100 percent, won at 0 percent, or lost at 100 percent.
* `duplicate-deal`: same organization (or same person when
  there is no organization), same or near-same title, both
  still open, created within `--dup-days` (default 90).
* `no-person-no-organization`: neither a person nor an
  organization, so there is nobody to sell to.
* `open-with-close-time`: open but carrying a won, lost,
  or close time, so open and closed reports both claim it.
* `date-contradiction`: won, lost, or close time before
  the add time, expected close date before the deal was
  created, last activity before the add time, or a won
  deal carrying a lost time (and the reverse).
* `missing-status`, `invalid-status`: no status, or a
  status that is not open, won, or lost.
* `invalid-probability`: probability that does not parse
  or sits outside 0 to 100.
* `invalid-value`: value that does not parse, or a
  negative value.
* `invalid-timestamp`, `future-timestamp`: a date that
  does not parse, or an add, won, lost, close, stage
  change, or last activity date after the audit date. A
  future expected close or next activity date is a plan,
  never flagged.
* `empty-deal-id`, `duplicate-deal-id`: a row with no id,
  reported by row number, or the same id exported twice.
* `malformed-row`: more or fewer cells than the header,
  the sign of an unquoted comma shifting the columns. The
  row is skipped and reported.

Warnings:

* `missing-expected-close-date`: open with no expected
  close date, so it sits outside every forecast period.
* `overdue-close-date`: expected close date in the past
  but within `--overdue-days`.
* `rotting-deal`: open with no activity (last activity
  date, else stage change time, else add time) for more
  than `--stale-days` (default 14) and no next activity
  booked.
* `no-next-activity`, `overdue-next-activity`: open with
  nothing booked next, or a next activity date that has
  passed with nothing after it. A rotting deal already
  says it has no next activity, so it is not flagged
  twice.
* `missing-value`, `zero-value`: open in an early or
  unknown stage with no value or zero value.
* `won-zero-value`: won with zero or missing value.
* `lost-no-lost-reason`: lost with no lost reason, so the
  loss teaches nothing.
* `lost-no-lost-time`: lost with no lost time.
* `probability-stage-mismatch`: 80 percent or more in an
  early stage, 20 percent or less in a late stage, or an
  open deal at 0 percent. The stage or the probability is
  stale.
* `probability-status-contradiction` (warning form): won
  below 100 percent, or lost above 0 percent.
* `mixed-currency-pipeline`: one pipeline holding open
  deals in several currencies, so the pipeline total adds
  unlike money. Only the minority currency deals are
  flagged.
* `high-value-same-day-won`: value at or above
  `--high-value` (default 10000) and won the same day it
  was created, the shape of a duplicate or a data entry
  shortcut.
* `missing-currency`: open with a value but no currency.
* `missing-title`, `missing-pipeline`, `missing-stage`,
  `missing-add-time`: an open deal that cannot be read,
  grouped, staged, or aged.
* `closed-no-owner`: won or lost with no owner, so the
  outcome is credited to nobody.
* `deleted-deal`: a deleted deal still in the export.

The summary also prints open, won, and lost counts, open
pipeline value and weighted pipeline (value times
probability) per currency so unlike money is never added
together, won value, win rate over closed deals, forecast
hygiene (the share of open deals with an expected close
date and with a next activity booked), rotting and
overdue close counts, median open deal age, status and
pipeline breakdowns, open pipeline value by stage, an
open deals per owner table, a per-deal health table
ranked riskiest first (risk score 10 per error and 3 per
warning; HIGH at 20 or more, MEDIUM at 6 or more), and
findings by code.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // deals)
```

One error per deal scores 0. A clean file scores 100.
The score is a triage number for comparing exports over
time, not a grade.

## Judgment calls

* Stage meaning comes from the stage name. Pipedrive lets
  every team rename stages, and the export carries no
  stage order, so proposal, negotiation, contract, and
  similar words read as late and lead, qualified, contact,
  and discovery read as early. A stage name with neither
  kind of word gets no stage-based findings.
* Rotting needs both silence and no plan: no activity
  past the stale limit and no future next activity. A deal
  with a call booked next week is quiet, not rotting.
* Duplicate detection covers open deals only and reads
  near-same titles as the same deal: a word overlap of 0.8
  or more counts. A won original plus a fresh open deal is
  a renewal, not a duplicate.
* Mixed currencies flag only the minority spelling of
  money. Flagging every deal in the pipeline would bury
  the rows that need converting. On a tie the first
  currency seen is the usual one.
* Probability contradictions split by strength: open at
  100 or won at 0 is an error because the forecast is
  simply wrong, while won at 80 is a warning because the
  win is real and only the percentage is stale.
* A bare probability of 1 reads as 1 percent, not 100,
  because Pipedrive stores whole percents; only a decimal
  fraction like 0.8 reads as 80.
* Money is never added across currencies. Pipeline value,
  weighted pipeline, won value, and value by stage are all
  reported per currency.
* Thresholds are strict: exactly 14 days idle is not
  rotting, exactly at the overdue limit is still a
  warning. All thresholds are flags.
* Optional columns that are absent entirely switch their
  checks off: no probability column means no probability
  findings, and likewise for owner, currency, lost reason,
  activity dates, and the rest.
* The audit date defaults to now, and `--as-of` pins it,
  so a scheduled export can be re-audited later with the
  same answer.

## Development

```bash
python3 -m unittest discover -s tests
```

163 tests, zero dependencies. Samples live in `samples/`
and are covered by the test suite, so the numbers in this
README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.
