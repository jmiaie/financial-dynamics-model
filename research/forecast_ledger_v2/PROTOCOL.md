# Prospective risk ledger, series `fdm-risk-v2` — protocol

**Status: DRAFT.** It becomes binding when this file is merged to `main`; the first entry is made
by the first scheduled run after that. Changes after that are dated amendments at the end of this
file.

## Why

The retrospective validation (`research/validation_v2/PROTOCOL.md`) tests the 2.0 Risk-Off label on
assets that were not used to build it, but over dates that have already happened. This ledger tests
it on dates that have not: each entry is written down before its outcome exists and is timestamped
by a service outside our control. It is the second half of the same pre-registration and uses the
same assets, label and statistic.

## Question

Out of sample, in real time: is a drawdown of more than 5% within the next 21 sessions more
frequent after days labelled Risk-Off than after other days?

## What is recorded, and when

A scheduled job runs every Saturday at 07:47 UTC. It fetches daily prices from 2004-01-01 to the
latest close for the 20 assets in `configs/experiments/fdm_validation_v2.yaml` (the repository's
own acquisition script) and writes one entry dated by that latest close (`as_of_date`). For each
asset the entry holds the two-state risk label (`risk_state`), the four-way regime label, the
trailing-volatility bucket on `as_of_date` (`causal_volatility_bucket`, 20-day window), and the
close on that day. The label uses the 2.0 defaults as frozen in that YAML file.

`as_of_date` is the latest date on which all 20 assets have a complete price row. Trailing rows
with empty prices are dropped and counted (`dropped_incomplete_trailing_rows`). An incomplete row
on or before `as_of_date` stops the run: nothing is filled in. An asset with fewer than 504 bars
stops the run.

Every label uses only data dated on or before `as_of_date`. The entry also records the commit of
the code that produced it, the sha256 of the config and of each input file, and the sha256 of the
previous entry, so the entries form a chain.

## Timestamping

Each entry file is stamped with OpenTimestamps (`ots stamp`), which commits its sha256 to the
Bitcoin blockchain through public calendar servers. Only the hash leaves the repository. The `.ots`
proof is committed beside the entry and upgraded by later runs. Anyone can check an entry with
`ots verify`. The commit time on GitHub is a second, weaker witness.

## Rules

- **No overwriting.** The job refuses to write an entry whose date already exists.
- **No backfilling.** A missed week stays missing. A manual run is allowed and is labelled
  `"trigger": "manual"`; it still uses the latest close only.
- **Frozen method.** Any change to the code, the config or this protocol is an amendment and starts
  a new series id. Entries of different series are never pooled.
- **Raw prices are not committed.** Entries hold labels, buckets, closes and hashes only.
- The existing `fdm-vol-v1` ledger is separate and unchanged.

## Scoring (fixed now)

- **Outcome.** For an entry dated t and an asset, the event of section 4 of the retrospective
  protocol (a close below 0.95 times the close at t within the next 21 sessions), from prices
  fetched at scoring time. Entries without 21 later sessions are not scored.
- **Statistic.** The mean over assets of P(event | Risk-Off) − P(event | not Risk-Off), asset-level
  rates needing at least 20 scored entries in each group, exactly as
  `research/validation_v2/validation_v2.py`.
- **Interval and rule.** Moving-block bootstrap over entry dates, blocks of 8 entries, 5,000
  resamples, seed 0; the decision rule of section 7 of the retrospective protocol.
- **Scoring date.** **2027-12-31**, once, using every entry with a complete outcome, by
  `research/forecast_ledger_v2/score_ledger_v2.py`.
- **Minimum sample.** At least 40 Risk-Off asset-entries and at least 5 distinct weeks with any
  Risk-Off. With less, the result is reported as "insufficient sample" and the test moves, once, to
  **2028-12-31**. The date moves because of the sample, never because of the result.
- **Secondary, descriptive only.** The same statistic for the top-quartile volatility flag, and each
  asset separately.
- **Interim reports.** On 2027-06-30 the counts of entries and Risk-Off asset-entries are reported,
  with no estimate and no decision.

## What this can and cannot show

Risk-Off covers roughly 10% of days and arrives in clusters, so a year of weekly entries may hold
only a handful of independent episodes. The test has little power, and the report will state the
minimum detectable effect. A non-rejection will not show that the label carries no information. The
ledger's main value is that its record cannot be altered after the fact, and that it grows.

## Verifying

```bash
python research/forecast_ledger/verify_ledger.py \
  --entries research/forecast_ledger_v2/entries --ledger research/forecast_ledger_v2/ledger.jsonl
ots verify research/forecast_ledger_v2/entries/<date>.json.ots
```

## Amendments

**2026-12-12, before the protocol became binding and before any entry existed.** A rehearsal on
2026-12-08 during US trading hours showed that the data source returns the current day's bar while
the session is still open, so a manual run could record an intraday price as a close. Change:
`make_entry_v2.py` now ignores any bar dated after the last finished US session (the New York date,
or the previous day before 16:30 New York time) and records that date as `last_finished_session`.
Such bars are counted in `dropped_incomplete_trailing_rows`. The scheduled Saturday run is
unaffected. The series id stays `fdm-risk-v2` because no entry had been written. The retrospective
study (`research/validation_v2/`) is not changed.
