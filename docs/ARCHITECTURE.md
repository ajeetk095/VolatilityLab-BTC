# Architecture

```
Browser ──► Streamlit (app.py: navigation, theme, ticker)
              │
              ├─ views/*.py            page logic: read inputs, call services, draw
              │     └─ ui/components   asset picker, live card, assistant pane
              │     └─ ui/charts       Plotly figures
              ├─ services.py           st.cache_data wrappers, failure back-off
              │     ├─ data.py         Yahoo / CoinGecko (HTTPS, allow-list, timeouts)
              │     └─ universe.py     top-100 list
              ├─ quant.py / stats.py   pure NumPy/SciPy maths (unit-tested)
              └─ assistant.py          SSE streaming providers, offline explainer
```

## Design decisions
- **Pure core, thin pages.** `quant`, `stats`, `data`, `security`, `contact`, `assistant` import no Streamlit UI and are covered by unit tests.
- **Speed.** Market data cached (history 10 min, quotes 20 s, market table 5 min); simulations cached per input set; a provider outage is remembered for 60 s so clicks never wait on timeouts; GARCH fitting uses a vectorised variance recursion (`scipy.signal.lfilter`) and takes tens of milliseconds; heavy imports are lazy.
- **Never freezing.** The assistant runs in an `st.fragment` (only that block re-runs), streams its answer, has 4 s connect / 20 s read timeouts and falls back to a built-in explainer. The live price card is its own self-refreshing fragment. The assistant sits in normal page flow (no pinned input).
- **Shared asset selection.** One dropdown component writes the choice to `st.session_state["asset_symbol"]`, so the chosen asset follows you between Dashboard, Simulations and Analysis. Default is Bitcoin.
- **Data trust.** Yahoo tickers for look-alike symbols can point to a different coin; a Yahoo series is accepted only if its last close is within 25% of the live CoinGecko price.
- **Why a custom GARCH.** The same specification as the project (GJR-GARCH(1,1), Student-t) implemented in SciPy removes a compiled dependency and is tested by parameter recovery on simulated data.

## Adding things
- New page: add a script in `views/`, register it in `app.py`.
- New chart: add a builder to `ui/charts.py`, call `ui.plot(fig, key)`.
- New asset source: implement it in `data.py`, add its host to `config.ALLOWED_HTTP_HOSTS`.
