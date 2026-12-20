# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a second-file diff mode

Title: Add a diff mode comparing two deals exports

Description: Add a `--diff OLD.csv` flag that compares two
exports by deal id and reports deals added, deals removed,
and deals whose status, stage, value, probability, or
expected close date changed since the old export. A weekly
pipeline cleanup then answers "what moved, what rotted,
and what did the cleanup actually fix" without a
spreadsheet VLOOKUP session. The normal audit of the new
file still runs.

Difficulty: Medium

Acceptance criteria: diffing the sample against the clean
file lists the added and removed deal ids; a stage or
value change on a shared id is reported with old and new
values; JSON gains a `diff` block; running without
`--diff` is byte-identical to today; tests cover added,
removed, changed and unchanged.

## 2. Break forecast hygiene down by owner and by pipeline

Title: Report rotting, overdue and missing close date counts per owner and pipeline

Description: The summary counts rotting deals, overdue
close dates, and forecast hygiene overall, but not where
they live, so one neglected owner or one neglected
pipeline hides inside the total. Report per owner and per
pipeline: open deals, rotting, overdue close dates, and
the share with an expected close date and a next activity
booked, in the text and JSON reports. That is the table
that decides whose pipeline review comes first.

Difficulty: Easy

Acceptance criteria: a fixture with two owners reports the
exact per-owner counts; files without the columns report
exactly as before; JSON gains `by_owner_hygiene` and
`by_pipeline_hygiene` blocks only when the columns exist;
tests cover the two-owner fixture and the absent columns.

## 3. Accept a stage order file for stage-aware checks

Title: Read stage order from a --stages file instead of stage name words

Description: Late and early stages are guessed from stage
name words (proposal, negotiation, lead, qualified),
because the export carries no stage order. Teams with
stage names like "Stage 3" or names in another language
get no stage-based findings. Add a `--stages FILE` flag
that reads one stage name per line in pipeline order and
treats the last third as late and the first third as
early, falling back to name words for stages the file does
not list.

Difficulty: Medium

Acceptance criteria: a fixture with numbered stages and a
stages file flags a zero-value deal in the last stage and
a high probability deal in the first; the same fixture
without the flag reports exactly as today; a stages file
that cannot be read is reported with exit 2; README and
CHANGELOG note the flag; tests cover the numbered stages,
the fallback, and the unreadable file.

## 4. Warn on owners carrying several rotting deals

Title: Flag owners with several rotting or long-past deals

Description: The audit flags rotting and long-past deals
one deal at a time, but not the owner behind them: a rep
with five rotting deals is a coaching conversation no
single-deal finding shows. Add an owner-level warning when
one owner has at least three rotting deals or at least
three close dates long past in the export, naming the
owner and the deal ids.

Difficulty: Easy

Acceptance criteria: a fixture with three rotting deals
for one owner warns once at owner level with the exact
deal ids; two stays quiet; the three bundled samples
report exactly as before unless a sample crosses the
threshold, in which case README numbers are updated in
the same change; tests cover the threshold boundary and
the absent owner column.
