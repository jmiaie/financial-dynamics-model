# Streamlit demo

Ominnow is the private checkout used to iterate on the Financial Dynamics dashboard. The public library and the hosted client app live in [jmiaie/financial-dynamics-model](https://github.com/jmiaie/financial-dynamics-model).

This page is how to run the demo from **this** tree. It does not claim accuracy, returns, or a live production feed.

## Run locally

From the repository root:

```bash
pip install -e ".[dashboard]"
streamlit run app.py
```

- UI: `http://localhost:8501` (`.streamlit/config.toml` sets port 8501, headless, dark slate/teal theme).
- `app.py` puts `src/` on `sys.path`, so an editable install is enough. You do not need a second copy of the package.
- Config comes from `config/default.yaml` via `PipelineConfig.from_yaml`.
- Sidebar choices call `fetch_ohlcv` (yfinance). Results are cached for one hour (`st.cache_data(ttl=3600)`).

`requirements.txt` lists the same runtime stack (numpy, pandas, scipy, matplotlib, PyYAML, scikit-learn, yfinance, streamlit, plotly) if you prefer `pip install -r requirements.txt` over the extra.

### When Yahoo Finance fails

`load_data` catches fetch errors and the page shows a warning, then `_generate_synthetic_fallback()` (240 hourly bars, NumPy seed 42). The banner says the series is synthetic. Treat that path as a client-demo fallback, not as market data. Do not quote prices or regime calls from it as real.

There is no API key and no `.env` in this repo. The only network dependency for a live ticker is outbound HTTPS to Yahoo.

### Offline check without the UI

The pipeline tests do not start Streamlit. To confirm the app module at least parses after dashboard deps are installed:

```bash
python -m py_compile app.py
```

Importing `app.py` executes Streamlit page setup, so prefer `py_compile` over `python app.py` in CI.

## Deploy constraints (honest)

| Surface | Status |
|---|---|
| Local `streamlit run app.py` | Supported from this private checkout |
| Hosted URL | https://financial-dynamics-model.streamlit.app is wired to the **public** repo (`main`, file `app.py`), not to `Ominnow_private` |
| Private repo on Streamlit Cloud | Not available unless the Streamlit GitHub account is granted access to this private repo. Do not assume a push here updates the public app |
| Force-mirror | `.github/workflows/mirror-to-public.yml` runs on push to private `main` and **force-pushes** that branch onto `financial-dynamics-model` `main`. `scripts/deploy_to_public.sh` also force-pushes an old feature branch. Neither is a safe export: public `main` has diverged (library 1.1.0 plus a historical-regime research pack this tree does not contain). This tree is package **1.2.0** |
| Yahoo on Streamlit Cloud | Shared cloud IPs are often rate-limited. The app then shows synthetic data and says so. A client demo can go blank of live prices without that being an app crash |
| Docker | `Dockerfile` is Python 3.11-slim, installs `requirements.txt`, serves `app.py` on 8501. The `HEALTHCHECK` calls `curl`, which is **not** in the slim base image, so the check can fail even when Streamlit is up. The image still copies the whole repo, including private-only docs if you build from this tree |
| Custom domain | `DEPLOYMENT_GUIDE.md` describes a Porkbun URL forward of `fdm.micapai.com` to the public Streamlit app. That DNS step is outside this repo and was not re-checked here |

For a client demo today: run locally from this checkout, or open the existing public Streamlit app and say when the page has fallen back to synthetic data. Do not merge or mirror this branch to publish dashboard changes.

Feature tour of the panels: [STREAMLIT_QUICK_START.md](../STREAMLIT_QUICK_START.md).
