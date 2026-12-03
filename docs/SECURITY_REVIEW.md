# Security and quality review of the original repository

Review of `VolatilityLab-BTC-main` (v1) and what changed in v2.

## Findings and fixes

| # | Finding in v1 | Risk | Fix in v2 |
|---|---|---|---|
| 1 | Research page listed **every file in the repository root** with a download button | A stray `.env`, key file or private document would be served to visitors | Only `docs/research/` is readable, extension allow-list, no dotfiles, no symlinks, size cap |
| 2 | Report preview printed the full document text, including **teammates' personal e-mail addresses** | Privacy exposure of third parties | E-mail addresses masked in every preview (report, slides, notebook) |
| 3 | DOCX/PPTX parsed with the standard XML library from archives of unbounded size | XML-bomb / decompression-bomb denial of service | `defusedxml` plus per-part size limits |
| 4 | User text interpolated into `unsafe_allow_html` markup (ticker field) | HTML/script injection | Free-text ticker removed (dropdown over a fixed list); all dynamic values pass through `escape()` |
| 5 | Contact form: weak e-mail check (`"@" in email`), SMTP exception text shown to visitors, no abuse limits | Header injection, information leak, spam relay | Strict validation, CR/LF stripping, length caps, 90 s cooldown, global daily cap, generic error messages |
| 6 | Page files had corrupted names (`1_#L01f4ca_Dashboard.py`) while `app.py` linked to emoji names | Navigation broken after download/zip | Pages renamed and registered with `st.navigation` |
| 7 | AI calls: non-streaming, 30 s blocking, error detail shown to users, unbounded history, no rate limit | UI freezes, quota abuse, prompt-injection surface | Streaming, short timeouts, per-session rate limit, bounded history, hardened system prompt, offline fallback, host allow-list |
| 8 | CSV upload: no size or row limit | Memory exhaustion | 5 MB / 50,000 row caps, strict parsing |
| 9 | Unpinned dependencies, unused `matplotlib`/`seaborn`/`arch` | Larger attack surface, install failures | Bounded ranges, unused packages removed, Dependabot, `pip-audit`, `bandit` |
| 10 | No `.gitignore` for secrets, no license, no tests, no CI | Secrets could be committed; no regression safety | `.gitignore`, `.env.example`, secrets template, tests, CI |
| 11 | No security headers/settings | Defaults only | XSRF protection on, error details hidden, telemetry off, minimal toolbar, non-root Docker |
| 12 | Yahoo tickers trusted blindly | Look-alike symbols can return a different asset | Validated against live price; falls back to CoinGecko |
| 13 | 1.9 MB uncompressed profile image in repo | Slow first load | Cropped and compressed to about 37 KB |

## Residual risks and recommendations
- **Documents in `docs/research` are public.** The Word report still contains group members' personal e-mail addresses in the downloadable file (only the in-app preview masks them). Remove or redact them before publishing, or delete the download button for that file.
- Streamlit Community Cloud shares outbound IPs; free CoinGecko limits can be hit under load. Set `COINGECKO_API_KEY`.
- `requirements.txt` uses bounded ranges; use `make lock` for a hash-pinned production lock file.
- Third-party data (Yahoo, CoinGecko) can be delayed, wrong or unavailable; the app labels the source and never presents model output as a forecast.
- Gmail app passwords are sensitive: rotate if exposed and keep them only in secrets.
