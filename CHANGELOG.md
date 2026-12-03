# Changelog

## 2.0.0
- Redesigned interface with clean light theme and grouped navigation; clean page URLs.
- Asset universe expanded from Bitcoin to the top 100 crypto assets (searchable dropdown; Bitcoin by default) on Dashboard, Simulations and Analysis.
- Live prices (CoinGecko) with auto-refreshing quote card; Yahoo Finance history with look-alike-ticker protection and CoinGecko fallback.
- Own GJR-GARCH(1,1) Student-t implementation (SciPy), plus GARCH-t and bootstrap models; scenario fan, distribution, table and model details.
- Analysis page: distribution, normal comparison, ARCH-LM / Ljung-Box, outlier study, ADF/KPSS, VaR/ES comparison.
- AI assistant on every page: in-flow, non-blocking, streaming, with offline built-in explainer.
- Contact form delivered via Gmail SMTP with abuse protection; About page with developer profile and availability ticker.
- Security hardening (see SECURITY.md), tests, CI, Docker, documentation.
- Repository reorganised: package `volatilitylab/`, pages in `views/`, research files in `docs/research/`.

## 1.0.0
- Initial Bitcoin-only Streamlit app, notebook, report and presentation.
