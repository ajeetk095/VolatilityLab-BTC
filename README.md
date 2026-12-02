# VolatilityLab-BTC

**See the risk. Understand the range.** VolatilityLab is a multi-page, interactive Streamlit research app for crypto-market volatility, transparent scenario analysis and financial econometrics. It is an educational decision-support project, not investment advice.

## Run locally

```bash
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
streamlit run app.py
```

Streamlit discovers the five pages in `pages/`: Dashboard, Simulations, Advanced analysis, Research & methodology, and About the developer. Existing project artifacts remain in the repository: `VolatilityLab_BTC.ipynb`, `VolatilityLab-BTC_Report.docx`, and `VolatilityLab-BTC_Presentation.pptx`.

## Market data and simulation

Live daily history is retrieved through Yahoo Finance (`yfinance`), so availability and delay depend on that service. The simulation page lets you select ticker, date range, scenario horizon and path count, or upload a tested CSV with a date/time column and `Close`, `Adj Close` or `Price` column. The country and market fields describe the user's analysis context; they do not alter the Yahoo Finance feed. A GJR-GARCH(1,1) model with Student-t errors is attempted; if it cannot be fit, the app clearly labels and uses a historical bootstrap. Scenario ranges are not point predictions and cannot account for news or future regime shifts.

## Optional AI assistant

The page assistant is disabled unless credentials are configured. It tries OpenRouter first and NVIDIA NIM second; provider failures, including quota/rate-limit responses, trigger fallback. Configure keys as environment variables or Streamlit secrets; do not commit secrets.

```toml
# .streamlit/secrets.toml (keep this file private)
OPENROUTER_API_KEY = "..."
OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
NVIDIA_API_KEY = "..."
NVIDIA_MODEL = "meta/llama-3.3-70b-instruct"
```

## Optional Gmail contact delivery

The contact form sends through Gmail SMTP SSL. Use a Gmail app password, not your normal account password. Set `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and `CONTACT_TO_EMAIL` as environment variables or Streamlit secrets. The message form only reports success and clears after SMTP confirms delivery.

## Project assets

Place a profile image and any additional source documents in `assets/`. Supported profile image names include `profile.jpg`, `profile.jpeg`, `profile.png`, and `developer.jpg`. Source notebook, report, and presentation remain linked in Research & methodology. See `assets/README.md` for the expected structure.

## Existing research

The project investigates skewness, excess kurtosis and heteroscedasticity, outlier sensitivity, and price/return stationarity with ADF and KPSS tests, comparing Bitcoin data with simulated normal returns. It includes a Jupyter notebook, written report, and presentation. The app preserves these original artifacts and explains the project formulas and assumptions.

## Disclaimer

Cryptocurrency markets are volatile and can result in total loss. Results are research illustrations, not investment recommendations. Verify data, assumptions, and outputs independently and consult a qualified financial professional.
