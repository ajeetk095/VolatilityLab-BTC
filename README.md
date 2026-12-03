# VolatilityLab

**Crypto volatility, risk and scenario analysis for the 100 largest crypto assets.**
Live prices, a GJR-GARCH Student-t simulator, statistical diagnostics and an AI assistant on every page. Bitcoin is the default; any asset is one dropdown away.

> Educational research tool, not investment advice. Scenario ranges are model outputs, not forecasts.

| Page | What it does |
|---|---|
| **Dashboard** | Live price card (refreshes every 30 s), volatility regime, trend, drawdown, VaR, market overview |
| **Simulations** | Fit a GJR-GARCH(1,1)-t (or GARCH-t / bootstrap) model to live data and simulate up to 5,000 paths over 7 to 365 days; or upload your own CSV |
| **Analysis** | Skewness, kurtosis, normal comparison, ARCH-LM, Ljung-Box, outlier study, ADF/KPSS, VaR/ES under three assumptions |
| **Research** | Key findings, methodology, formulas and previews of the original notebook, report and slides |
| **About** | Developer profile, availability ticker for recruiters, Gmail-backed contact form |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Everything works without any keys. Optional configuration (see `.env.example` and `.streamlit/secrets.toml.example`):

| Feature | Settings |
|---|---|
| Contact form | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` ([create an app password](https://myaccount.google.com/apppasswords)), `CONTACT_TO_EMAIL` |
| AI assistant | `OPENROUTER_API_KEY` and/or `NVIDIA_API_KEY` (without a key, a built-in explainer answers from the page's figures) |
| Higher market-data limits | `COINGECKO_API_KEY` (free demo key) |
| About-page links | `LINKEDIN_URL`, `GITHUB_URL` |

## Project layout

```
app.py                  entry point: page config, navigation, shared chrome
views/                  one thin script per page (dashboard, simulations, analysis, research, about)
volatilitylab/
  config.py             settings, limits, secret access
  universe.py           top-100 asset list (static snapshot + live re-ranking)
  data.py               Yahoo Finance / CoinGecko access, validation, CSV parsing
  services.py           cached service layer used by pages
  quant.py              returns, risk metrics, GJR-GARCH-t fit and simulation
  stats.py              diagnostics: ARCH-LM, Ljung-Box, ADF/KPSS, outliers, VaR/ES
  assistant.py          streaming AI providers + offline explainer
  contact.py            Gmail SMTP delivery
  security.py           validation, escaping, redaction, rate limiting
  previews.py           safe previews of research files
  ui/                   theme, shared components, Plotly charts
assets/                 stylesheet, logo, favicon, developer photo
data/universe.json      static top-100 snapshot
docs/                   architecture, deployment, security review, research deliverables
tests/                  unit tests and UI smoke test
```

## Data and model

- **Universe:** top 100 by market cap. Ranking refreshes live from CoinGecko; a bundled snapshot is the fallback. Stablecoins, wrapped and commodity-backed tokens are labelled.
- **History:** Yahoo Finance daily closes (deep history). If Yahoo has no usable series, or its ticker disagrees with the live price (look-alike symbols), CoinGecko (about one year) is used. The source is always shown.
- **Live price:** CoinGecko spot, cached about 20 s. The Simulations page can start from it.
- **Model:** `h_t = ω + (α + γ·1[ε_{t-1}<0])·ε²_{t-1} + β·h_{t-1}`, Student-t innovations, maximum likelihood with SciPy on the latest 1,500 returns. If fitting fails the page says so and uses a historical bootstrap. Zero drift; no news or regime shifts.

## Development

```bash
make install   # dev dependencies
make lint      # ruff
make test      # unit tests (pytest)
make smoke     # executes every page against a stubbed Streamlit with mocked data
make audit     # bandit + pip-audit
make lock      # hash-pinned requirements.lock
```

Docker: `docker build -t volatilitylab . && docker run -p 8501:8501 --env-file .env volatilitylab`.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) and [SECURITY.md](SECURITY.md).

## Origin

Started as the MScFE 610 Financial Econometrics group project (Group 8665) on Bitcoin return behaviour; the original notebook, report and presentation are in `docs/research/`.

## License

MIT. See [LICENSE](LICENSE).
