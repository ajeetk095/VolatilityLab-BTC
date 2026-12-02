"""Reusable market data and volatility calculations. Outputs are scenarios, not forecasts."""
from datetime import timedelta
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf


def normalize_close(frame):
    if frame is None or frame.empty:
        return pd.Series(dtype=float, name="Close")
    close = frame["Close"] if "Close" in frame else frame.iloc[:, 0]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = pd.to_numeric(close, errors="coerce").dropna()
    close.index = pd.to_datetime(close.index)
    if close.index.tz is not None:
        close.index = close.index.tz_localize(None)
    close.name = "Close"
    return close[~close.index.duplicated(keep="last")].sort_index()


@st.cache_data(ttl=300, show_spinner="Loading market history…")
def load_close(ticker, start, end):
    data = yf.download(ticker, start=str(start), end=str(end + timedelta(days=1)), progress=False, auto_adjust=True, threads=False)
    return normalize_close(data)


def uploaded_close(upload):
    data = pd.read_csv(upload)
    if data.empty:
        raise ValueError("The uploaded CSV is empty.")
    date_col = next((c for c in data.columns if c.lower() in {"date", "datetime", "timestamp", "time"}), data.columns[0])
    close_col = next((c for c in data.columns if c.lower() in {"close", "adj close", "adj_close", "price"}), None)
    if close_col is None:
        raise ValueError("CSV needs a Close, Adj Close, or Price column.")
    idx = pd.to_datetime(data[date_col], errors="coerce")
    close = pd.Series(pd.to_numeric(data[close_col], errors="coerce").values, index=idx, name="Close").dropna()
    close = close[~close.index.isna()]
    if close.index.tz is not None:
        close.index = close.index.tz_localize(None)
    return close.sort_index()[~close.index.duplicated(keep="last")]


def get_insights(close):
    close = pd.to_numeric(close, errors="coerce").dropna().sort_index()
    if close.empty:
        raise ValueError("No valid closing prices are available.")
    returns = close.pct_change().dropna()
    elapsed = (close.index[-1] - close.index[0]).days if len(close) > 1 else 0
    ann_factor = 365 if len(returns) and elapsed / max(len(returns), 1) < 1.5 else 252
    rv = returns.rolling(30).std() * np.sqrt(ann_factor)
    vol = float(rv.dropna().iloc[-1]) if rv.notna().any() else float(returns.std() * np.sqrt(ann_factor))
    ma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else float(close.mean())
    ma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else float(close.mean())
    price = float(close.iloc[-1])
    prior = float(close.iloc[-2]) if len(close) > 1 else price
    trend = "Uptrend" if price > ma50 > ma200 else ("Downtrend" if price < ma50 < ma200 else "Mixed")
    rv_valid = rv.dropna()
    vol_rank = float((rv_valid <= rv_valid.iloc[-1]).mean()) if not rv_valid.empty else 0.5
    regime = "Elevated" if vol_rank >= .8 else ("Quiet" if vol_rank <= .2 else "Typical")
    return {"returns": returns, "annual_vol": vol, "price": price, "change": price / prior - 1 if prior else 0,
            "trend": trend, "vol_rank": vol_rank, "regime": regime, "ma50": ma50, "ma200": ma200,
            "ann_factor": ann_factor}


def simulate(close, horizon=30, paths=1000, seed=7):
    """Try GJR-GARCH Student-t; transparently use historical bootstrap on failure."""
    returns_pct = close.pct_change().dropna() * 100
    if len(returns_pct) < 100:
        raise ValueError("At least 100 daily observations are needed for scenario simulation.")
    model_name = "Historical bootstrap"
    try:
        from arch import arch_model
        fitted = arch_model(returns_pct, mean="Zero", vol="GARCH", p=1, o=1, q=1, dist="t").fit(disp="off", show_warning=False)
        forecast = fitted.forecast(horizon=horizon, method="simulation", simulations=paths, reindex=False)
        simulated = np.asarray(forecast.simulations.values[-1], dtype=float)
        if simulated.shape != (paths, horizon) or not np.isfinite(simulated).all():
            raise ValueError("Model returned invalid scenario paths")
        model_name = "GJR-GARCH(1,1), Student-t"
    except Exception:
        rng = np.random.default_rng(seed)
        simulated = rng.choice(returns_pct.to_numpy(), size=(paths, horizon), replace=True)
    cumulative = np.cumprod(1 + simulated / 100, axis=1)
    price = float(close.iloc[-1])
    quantiles = np.percentile(cumulative, [5, 25, 50, 75, 95], axis=0) * price
    losses = -returns_pct.to_numpy()
    var95 = float(np.quantile(losses, .95))
    var99 = float(np.quantile(losses, .99))
    tail = losses[losses >= np.quantile(losses, .99)]
    return {"paths": simulated, "cumulative": cumulative, "quantiles": quantiles, "model": model_name,
            "var95": var95, "var99": var99, "es99": float(tail.mean()) if len(tail) else var99,
            "prob_below": float((cumulative[:, -1] < 1).mean())}
