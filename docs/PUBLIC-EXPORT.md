# Public export gap

Compared on 2026-09-30.

- Private: `jmiaie/Ominnow_private` `main` @ `8571eea` (package **1.2.0**), plus this docs branch.
- Public: `jmiaie/financial-dynamics-model` `main` @ `025d907` (package **1.1.0**).

120 tracked paths are in both trees. **36 of those differ.** This is not a fast-forward and not a file-for-file mirror. No code was copied to the public repo in this pass. A selective export is a later PR on `financial-dynamics-model`, not a force-push.

## Must stay private

| Item | Why |
|---|---|
| `.github/workflows/mirror-to-public.yml` | Uses `secrets.PUBLIC_REPO_PAT` and force-pushes private `main` onto the public repo. Do not publish the workflow, and do not let it run as the export mechanism |
| `scripts/deploy_to_public.sh` | Local force-push helper aimed at an old branch name (`claude/financial-dynamics-model-fnA1n`). Unsafe given divergence |
| `.github/workflows/publish.yml` | Publishes to PyPI on GitHub release. A private release must not become the public package cut by accident |
| `CLAUDE.md` | Internal agent notes, including the auto-mirror behavior |
| `PROJECT_STATUS.md` | Stale internal status (dated 2026-04-30, test counts and an accuracy line that this pass does not re-validate). Not a public claim sheet |
| This file and `docs/DEMO.md` if they name private operations | Fine inside this private repo. Do not paste mirror/PAT details into the public README |

No `.env`, token, or credential files are tracked. `config/` only has `default.yaml` (no `calibrated.yaml` in git). That does not make a whole-tree push safe.

## Already only on the public repo (do not "export" by deleting)

Public `main` contains a historical-regime research pack this private tree does not have, including:

- `src/financial_dynamics/research/`
- `src/financial_dynamics/calibration/temporal.py`
- `scripts/acquire_yf_fd_etfs_daily.py`, `scripts/run_historical_regime_study.py`
- `configs/experiments/`, `data/manifests/`, `research/`, `results/historical_regimes/`, `publication/historical-regime-study/`
- `tests/test_historical_study.py`, `tests/test_historical_acquisition.py`
- `.github/workflows/regime-study-verify.yml`

A mirror from private `main` would remove those paths from public `main`. Leave them where they are.

## Candidates to move later (not done here)

These paths are tracked only in the private repo and are the concrete Streamlit delta:

| Path | Notes |
|---|---|
| `src/financial_dynamics/visualization/regime_duration.py` | Matplotlib + Plotly regime-run charts. Pure functions over pipeline output. No network, no secrets |
| `src/financial_dynamics/visualization/signal_timeline.py` | Matplotlib + Plotly signal overlay. Same |

They are not a drop-in copy. Public files that would need a reviewed hunk, not a wholesale replace:

| Path | Why a blind copy is wrong |
|---|---|
| `src/financial_dynamics/visualization/__init__.py` | Only difference vs public `main` is importing and listing the four new builder names. Safe to port as a small hunk |
| `app.py` | Private dashboard calls `build_regime_duration_chart_plotly` and `build_signal_timeline_plotly`. Public `app.py` already has `_generate_synthetic_fallback` and the Yahoo-failure warning. Port the two chart panels only; do not overwrite the public file |
| `tests/test_visualization.py` | Private adds coverage for the two modules. The file also differs elsewhere. Port the new tests only |
| `src/financial_dynamics/__init__.py` | Private version is 1.2.0 and its import surface differs from public 1.1.0. Do not bump or replace the public package as a side effect of a chart export |

Other drifted paths (backtesting, benchmarks, calibration, data loader, changelog, translated READMEs, CI, packaging tests) need a separate diff review before any of them move. They were not classified as safe in this pass.

## Not an export

- README marketing table (accuracy and test-count badges). Left unchanged. Do not promote those numbers onto the public repo from this document.
- `DEPLOYMENT_GUIDE.md` force-push snippet and DNS steps.
- Translated READMEs under `docs/README_*.md` (they differ and were not reconciled).

## Suggested later PR (public repo only)

1. Add the two visualization modules.
2. Mount the two charts in public `app.py`. Keep the existing public `_generate_synthetic_fallback` and its on-screen warning.
3. Port the matching tests from `tests/test_visualization.py`.
4. Changelog note under Unreleased. No version bump unless Jeff asks.
5. Run the public test suite. Do not touch `mirror-to-public.yml` from the private side to ship it.
