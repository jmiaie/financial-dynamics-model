# 2.0 Risk-Off label on unseen assets — report

Protocol: [`PROTOCOL.md`](PROTOCOL.md), frozen at commit `9299172` (2026-12-05 23:57 UTC), before any
price of the 20 assets was opened. Run once, by the frozen code at that commit, on 2026-12-06.
Every number below is in `results/validation_v2/validation_v2.json`.

## Outcome (primary, section 7)

**Not confirmed.**

| | Estimate | 95% interval | Minimum detectable effect |
|---|---|---|---|
| P(drawdown > 5% within 21 sessions \| Risk-Off) − P(… \| not Risk-Off), mean over 20 assets | **+0.066** | −0.024 to +0.145 | 0.119 |

On 20 ETFs that played no part in choosing the 2.0 defaults, scored on 1,844 common days from
2019-08-06 to 2026-12-04, a drawdown of more than 5% followed Risk-Off days 6.6 percentage points more
often than other days. The interval includes zero. By rule I1 this is not "no information": the
design could only have detected an effect of about 12 points, so it could not have confirmed an
effect of the size seen on the development assets (about +10) or the size measured here.

## Preconditions and data

- **P1 (causality):** passed for all 20 assets.
- **Exclusions:** none. All 20 assets were fetched and had 18 or more years of history (the shortest,
  SLV, from 2006-04-28). The primary mean uses all 20.
- **Data:** dataset `yf_validation_v2_unseen_v1`, manifest `data/manifests/yf_validation_v2_unseen_v1.json`
  (`dataset_canonical` sha256 `92fadd7a…8fa972`), prices to 2026-12-04.
- **Deviations from the protocol:** none.

## Secondary results (pre-specified, no claim of significance)

- **S1, the volatility rule.** The top-quartile trailing-volatility flag gave +0.073 (interval +0.011
  to +0.135), a drawdown rate difference whose interval excludes zero. The difference `fdm −
  volatility rule` was −0.007 (−0.075 to +0.047): the two are indistinguishable at this sample size.
- **S2, volatility information.** The volatility bucket explained more of next-month volatility than
  the four-way FDM label on **17 of 20 assets** (sign test p = 0.003); mean eta squared 0.248 against
  0.198. This matches the expectation stated in the protocol.
- **S3, stability.** The Risk-Off flag changed less often than the volatility flag on **20 of 20
  assets**: a median of 1.9 changes a year against 6.6. This matches the expectation.
- **S4, overlay.** Holding each asset except on Risk-Off days had a higher Sharpe ratio than
  buy-and-hold on **7 of 20 assets** (a claim would have needed 15). Mean Sharpe 0.43 against 0.52;
  mean maximum drawdown 29% against 38%. No edge is claimed, as expected.

## Sensitivity (section 8)

| Variant | Estimate | 95% interval | Outcome |
|---|---|---|---|
| Main analysis (threshold 5%, from 2019-08-06) | +0.066 | −0.024 to +0.145 | not confirmed |
| Event threshold 3% | +0.046 | −0.054 to +0.124 | not confirmed |
| Event threshold 8% | +0.072 | +0.008 to +0.142 | **confirmed** |
| Window from 2022-01-01 | −0.004 | −0.080 to +0.093 | not confirmed |

By the protocol's rule the primary outcome is **not robust**: it differs under the 8% threshold. The
estimate since 2022 is about zero.

## What can be said

- The estimate has the same sign as on the development assets and is about two thirds of its size.
  The development estimate (about +0.10) lies inside this interval.
- Exploratory, not pre-specified: the per-asset rate difference was positive on 15 of 20 assets and
  negative on 5 (EWJ, MDY, XLB, XLI, XLU). This is a description of the spread, not a test.
- The result is consistent with a modest real effect, and equally with none. The data do not
  separate them.
- What did replicate unambiguously is the stability advantage (S3) and that the volatility bucket
  carries more information about next-month volatility than the FDM label (S2).
- Part A tests other assets in the same period. The same market-wide episodes (2020, 2022) drive
  both samples, so this result is not independent of the development one.

## Consequences for the project's claims

- "Risk-Off flags drawdowns about 1.7 times as often as chance" is a **development-sample figure**. On
  unseen assets the effect was smaller and not confirmed. Documents that quoted it as validated have
  been changed.
- The prospective ledger (`research/forecast_ledger_v2/`) is the remaining test, on dates that do
  not yet exist, scored on 2027-12-31. With roughly 16% of days labelled Risk-Off in clusters, it will
  have limited power, as its protocol says.
- No change is made to the defaults or the label on the strength of this result. Doing so would
  spend the confirmatory data.

## Limits

One window, one horizon, one outcome definition, and 20 correlated US-listed ETFs. The bootstrap
interval assumes blocks of 63 sessions capture the dependence between neighbouring days. The
interval is wide because Risk-Off days are about 16% of the sample and arrive in episodes.
