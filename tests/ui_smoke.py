"""Executes every page script against a stub Streamlit/Plotly with mocked market data.

This catches runtime errors in page logic (bad names, shape errors, formatting bugs) without a browser or network.
It does NOT validate real Streamlit/Plotly API behaviour; use `streamlit run app.py` or AppTest for that.
Run:  python tests/ui_smoke.py
"""
from __future__ import annotations

import runpy
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Stop(Exception):
    pass


class CM:
    """Permissive stand-in: any attribute/call returns another CM; usable as a context manager that never
    swallows exceptions (a plain MagicMock would, hiding real errors)."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return CM()

    def __call__(self, *a, **k):
        return CM()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return iter(())

    def __bool__(self):
        return True


WIDGETS = {"slider", "select_slider", "selectbox", "radio", "toggle", "text_input", "text_area", "button", "form_submit_button", "file_uploader"}


class Col(CM):
    """Column/tab/container: widget methods behave like the top-level widgets (return real values)."""

    def __init__(self, st):
        self._st = st

    def __getattr__(self, name):
        if name in WIDGETS:
            return getattr(self._st, name)
        return CM() if not name.startswith("__") else (_ for _ in ()).throw(AttributeError(name))


class State(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


def passthrough_decorator(*a, **k):
    if len(a) == 1 and callable(a[0]) and not k:
        f = a[0]
        f.clear = lambda: None
        return f

    def wrap(f):
        f.clear = lambda: None
        return f

    return wrap


def build_streamlit(calls: list, clicks: set | None = None, uploads=None):
    st = CM()
    st.session_state = State()
    st.secrets = {}
    st.cache_data = passthrough_decorator
    st.cache_resource = passthrough_decorator
    st.fragment = passthrough_decorator
    st.columns = lambda spec, **k: [Col(st) for _ in range(spec if isinstance(spec, int) else len(spec))]
    st.tabs = lambda labels: [Col(st) for _ in labels]
    st.selectbox = lambda label, options, index=0, **k: list(options)[index or 0]
    st.radio = lambda label, options, index=0, **k: list(options)[index or 0]
    st.select_slider = lambda label, options=(), value=None, **k: value if value is not None else list(options)[0]
    st.slider = lambda label, mn=0, mx=1, value=None, **k: value if value is not None else mn
    st.toggle = lambda label, value=False, **k: value
    st.text_input = lambda *a, **k: ""
    st.text_area = lambda *a, **k: ""
    st.form_submit_button = lambda *a, **k: False
    st.button = lambda *a, key=None, **k: bool(clicks and key in clicks)
    st.file_uploader = lambda *a, **k: uploads
    st.write_stream = lambda gen: "".join(gen)

    def stop():
        raise Stop()

    st.stop = stop
    for name in ("markdown", "metric", "plotly_chart", "dataframe", "caption", "write", "error", "warning", "info", "success", "download_button", "latex", "code", "text", "image", "link_button"):
        setattr(st, name, (lambda n: lambda *a, **k: calls.append((n, a, k)))(name))
    return st


def install(calls, **kw):
    st = build_streamlit(calls, **kw)
    sys.modules["streamlit"] = st
    plotly = types.ModuleType("plotly")
    go = CM()
    plotly.graph_objects = go
    sys.modules["plotly"] = plotly
    sys.modules["plotly.graph_objects"] = go
    for m in [m for m in sys.modules if m.startswith("volatilitylab")]:
        del sys.modules[m]
    return st


def synthetic_close(days=1500, seed=3, start=60_000.0):
    rng = np.random.default_rng(seed)
    h, r = 1e-3, []
    for _ in range(days):
        e = np.sqrt(h) * rng.standard_t(5) * 0.77
        r.append(e)
        h = 2e-5 + 0.08 * e * e + 0.9 * h
    idx = pd.date_range(end=pd.Timestamp.now().normalize(), periods=days, freq="D")
    return pd.Series(start * np.cumprod(1 + np.array(r)), index=idx, name="Close")


def patch_data(fail=False):
    import volatilitylab.data as d

    if fail:
        def boom(*a, **k):
            raise d.DataError("Market data service unreachable (test).")
        d.fetch_markets = d.fetch_spot = d.fetch_coingecko_history = boom
        d.fetch_yahoo_history = lambda *a, **k: pd.Series(dtype=float)
        return
    close = synthetic_close()
    d.fetch_yahoo_history = lambda ticker, start, end: close[close.index >= pd.Timestamp(start)]
    d.fetch_spot = lambda cid: d.Quote(float(close.iloc[-1]) * 1.01, 0.0123, None, "Mock")
    d.fetch_markets = lambda limit=100: [{"id": "bitcoin", "symbol": "btc", "name": "Bitcoin", "market_cap_rank": 1, "current_price": 90000.0, "price_change_percentage_24h_in_currency": 1.2, "price_change_percentage_7d_in_currency": -3.1, "market_cap": 1.8e12, "total_volume": 4e10}] + [
        {"id": f"c{i}", "symbol": f"c{i}", "name": f"Coin {i}", "market_cap_rank": i, "current_price": 1.0 / i, "price_change_percentage_24h_in_currency": 0.1, "price_change_percentage_7d_in_currency": 0.2, "market_cap": 1e9, "total_volume": 1e7} for i in range(2, 101)
    ]


def run_page(name, fail=False, **kw):
    calls: list = []
    install(calls, **kw)
    patch_data(fail)
    try:
        runpy.run_path(str(ROOT / "views" / f"{name}.py"), run_name="__page__")
    except Stop:
        pass
    return calls


def main() -> int:
    ok = True
    for name in ("dashboard", "simulations", "analysis", "research", "about"):
        for fail in ((False, True) if name in ("dashboard", "simulations", "analysis") else (False,)):
            try:
                calls = run_page(name, fail)
                kinds = [c[0] for c in calls]
                tag = "offline" if fail else "online "
                print(f"PASS {name:12s} {tag} elements={len(calls):3d} charts={kinds.count('plotly_chart')} errors={kinds.count('error')}")
                if not fail and name in ("dashboard", "simulations", "analysis"):
                    assert kinds.count("plotly_chart") >= 2 and kinds.count("error") == 0, "expected charts and no errors"
                if fail:
                    assert kinds.count("error") == 1, "expected one friendly error"
            except Exception as exc:  # noqa: BLE001
                ok = False
                import traceback

                print(f"FAIL {name} fail={fail}: {type(exc).__name__}: {exc}")
                traceback.print_exc()
    # Assistant fragment body with a clicked suggestion
    calls: list = []
    install(calls, clicks={"vl_chip_Dashboard_0"})
    from volatilitylab.assistant import PageContext
    from volatilitylab.ui import components

    components._assistant_body(PageContext("Dashboard", "Bitcoin (BTC)", {"Latest price": "$1"}, suggestions=["What does volatility regime mean?"]))
    st = sys.modules["streamlit"]
    hist = st.session_state.get("vl_chat")
    assert hist and hist[-1]["role"] == "assistant" and "regime" in hist[-1]["content"].lower(), hist
    print("PASS assistant pane (answered from built-in explainer)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
