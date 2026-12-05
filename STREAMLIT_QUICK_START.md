# Streamlit App — Quick Start

Local runbook and honest deploy constraints: [docs/DEMO.md](docs/DEMO.md).

## Run Locally (60 seconds)

From the root of this checkout (there is no fixed `/home/user/Ominnow_private` path):

```bash
pip install -e ".[dashboard]"
streamlit run app.py
```

Opens at `http://localhost:8501`. Live tickers need outbound HTTPS to Yahoo Finance. If that fetch fails, `app.py` warns and substitutes a seeded synthetic OHLCV series so the dashboard still renders. Label that view as synthetic when you show it.

---

## What You Get

✅ **Interactive Dashboard**
- Real-time price chart with regime backgrounds
- Regime probability stacked area chart
- Transition matrix heatmap
- 5D feature time series
- Forecast panel (k-step ahead)
- Signal feed (regime changes, Risk-Off warnings, etc.)

✅ **Live Data**
- Load any ticker (SPY, QQQ, AAPL, BTC, etc.)
- Configure period (3mo, 6mo, 1y, 2y, 5y)
- Select interval (daily, hourly, 5-min)
- Auto-caches for 1 hour

✅ **Responsive Design**
- Slate + teal color scheme
- Dark theme (easy on the eyes)
- Mobile-friendly
- Instant chart updates

---

## Deploy to Streamlit Cloud

The hosted client demo is the **public** repo, not this private one:

- Repository: `jmiaie/financial-dynamics-model`
- Branch: `main`
- Main file: `app.py`
- Existing app URL (if still connected): https://financial-dynamics-model.streamlit.app

Streamlit Cloud does not deploy `jmiaie/Ominnow_private` unless that private repo is explicitly shared with the Streamlit account. Do **not** `git push` this private `main` and expect a safe public update: private `main` is wired to force-mirror onto the public repo, and the two trees have diverged. See [docs/DEMO.md](docs/DEMO.md) and [docs/PUBLIC-EXPORT.md](docs/PUBLIC-EXPORT.md).

Cloud shared IPs are often rate-limited by Yahoo Finance. The app falls back to synthetic data and says so. That is a demo, not a live market feed.

---

## Deploy to Custom Domain (e.g., micapai.com)

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for Vercel setup.

---

## Features Breakdown

| Feature | Example |
|---------|---------|
| **Current Regime** | "Calm Trend — 87% confidence" |
| **Price Chart** | Green band (Calm), amber (Volatile), purple (Chop), red (Risk-Off) |
| **Probability Chart** | Stacked area showing real-time probabilities for all 4 regimes |
| **Transition Matrix** | 4×4 heatmap showing learned probabilities (From → To) |
| **Features Over Time** | 5 lines: volatility, trend, drawdown, stress, shock |
| **Forecast** | Bar chart showing most likely regime for next 10 bars |
| **Signals** | Real-time alerts (regime changes, confidence drops, Risk-Off warnings) |
| **Data Inspector** | View raw pipeline output for debugging |

---

## Configuration

All parameters in `config/default.yaml`:

```yaml
features:
  volatility_span: 20
  trend_window: 14
  drawdown_window: 60
  correlation_window: 20
  normalization_method: zscore

regimes:
  temperature: 1.0
  centroids: {...}

transitions:
  prior_strength: 10.0
  learning_rate: 0.05

stabilization:
  hysteresis_threshold: 0.15
  min_persistence_bars: 5
  majority_vote_window: 10

risk:
  drawdown_threshold: 0.5
  correlation_stress_threshold: 0.6
  shock_threshold: 0.7
  riskoff_confirmation_count: 3
```

Edit any parameter, reload the app, and re-run to see impact.

---

## Troubleshooting

**"yfinance: No data for ticker"**
- Try a different ticker (SPY, QQQ, AAPL are reliable)
- yfinance occasionally has timeouts; refresh the page

**"Slow first load"**
- First load fetches ~1 year of data. This takes 10-30 seconds.
- Subsequent loads use cache (1 hour TTL)
- Once deployed, Streamlit Cloud keeps the app warm

**"Charts not showing"**
- Make sure Plotly installed: `pip install plotly`
- Ensure at least 50 bars of data (warmup period ~20 bars)

**"Missing columns in pipeline output"**
- This is normal for first ~20 bars (warmup/NaN for features)
- App skips them automatically
- Data Inspector shows when output becomes valid

---

## Next Steps

1. **Test locally:** `streamlit run app.py` from this repo root
2. **Hosted demo:** public repo only — [docs/DEMO.md](docs/DEMO.md)

---

## Customization

Want to modify colors, add more indicators, or change the layout?

- **Colors:** Update `COLOR_SCHEME` dict in `app.py` (line ~28)
- **Regimes:** Add/remove to `phase1_regimes/regime_definitions.py` (requires retraining)
- **Layout:** Modify Streamlit columns/rows using `st.columns()`, `st.rows()`, etc.
- **Deployment:** See DEPLOYMENT_GUIDE.md for Vercel/Docker

---

**Questions?** Check README.md or DEPLOYMENT_GUIDE.md

🚀 **Ready to launch!**
