# Security policy

## Reporting a vulnerability
Please do not open a public issue. Use the contact form on the app's **About** page (subject: "Security") or GitHub's private vulnerability reporting. You will get an acknowledgement within a few days.

## What is protected, and how
| Area | Control |
|---|---|
| Secrets | Read only from environment or Streamlit secrets; `.gitignore` blocks `.env` and `secrets.toml`; never logged or shown. |
| Contact form | Strict e-mail validation, header-injection stripping, length limits, per-session cooldown and a global daily cap; delivery errors never expose server details. |
| AI assistant | Keys stay server-side; provider hosts are allow-listed; input is length-limited and rate-limited; model output is rendered as plain Markdown (no raw HTML); the system prompt treats page data as data, not instructions. |
| Network calls | HTTPS only, host allow-list, timeouts, no redirects followed, bounded retries. |
| File previews | Only an allow-listed folder (`docs/research`) is readable; size caps; XML parsed with `defusedxml`; e-mail addresses in documents are masked. |
| File uploads | 5 MB and row limits, parsed as data only. |
| HTML rendering | Every dynamic value placed in `unsafe_allow_html` markup is HTML-escaped. |
| Streamlit | XSRF protection on, error details hidden, usage telemetry off, minimal toolbar. |
| Supply chain | Bounded dependency ranges, Dependabot, `pip-audit` and `bandit` in CI, non-root Docker image. |

## Operating guidance
- Use a Gmail **app password** and rotate it if it is ever exposed.
- Keep `requirements.txt` current (`make audit`), and generate a hash-pinned lock file with `make lock` for production.
- Do not commit documents that contain personal data to `docs/research`.
