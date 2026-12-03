"""Cached service layer between Streamlit pages and the data/model code.

All network access is cached with short TTLs. A failed upstream call is remembered for a minute so a
provider outage never makes every click wait on a timeout.
"""
from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from . import config, quant
from .data import DataError, History, Quote, apply_live_price, fetch_markets, fetch_spot, load_history
from .universe import Asset, find, load_static_universe, merge_live_ranking

log = logging.getLogger(__name__)
_FAIL_BACKOFF = 60.0
_failures: dict[str, float] = {}


def _recently_failed(key: str) -> bool:
    return time.monotonic() - _failures.get(key, -1e9) < _FAIL_BACKOFF


def _mark_failed(key: str) -> None:
    _failures[key] = time.monotonic()


@st.cache_data(ttl=config.TTL_MARKETS, show_spinner=False)
def _markets_raw() -> list[dict]:
    return fetch_markets(100)  # raises DataError on failure, which st.cache_data does not cache


def markets() -> list[dict]:
    """Live top-100 market data, or [] if the provider is unavailable."""
    if _recently_failed("markets"):
        return []
    try:
        return _markets_raw()
    except DataError as exc:
        log.warning("markets unavailable: %s", exc)
        _mark_failed("markets")
        return []


def universe() -> list[Asset]:
    return merge_live_ranking(load_static_universe_cached(), markets())


@st.cache_resource(show_spinner=False)
def load_static_universe_cached() -> list[Asset]:
    return load_static_universe()


def markets_frame() -> pd.DataFrame:
    rows = markets()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    keep = {
        "market_cap_rank": "Rank", "name": "Name", "symbol": "Symbol", "current_price": "Price",
        "price_change_percentage_24h_in_currency": "24h %", "price_change_percentage_7d_in_currency": "7d %",
        "market_cap": "Market cap", "total_volume": "24h volume",
    }
    df = df[[c for c in keep if c in df.columns]].rename(columns=keep)
    if "Symbol" in df:
        df["Symbol"] = df["Symbol"].str.upper()
    return df


@st.cache_data(ttl=config.TTL_QUOTE, show_spinner=False)
def _quote_raw(coin_id: str) -> Quote:
    return fetch_spot(coin_id)


def quote(asset: Asset) -> Quote | None:
    """Live spot quote (cached ~20 s) or None when unavailable."""
    key = f"quote:{asset.id}"
    if _recently_failed(key):
        return None
    try:
        return _quote_raw(asset.id)
    except DataError as exc:
        log.warning("quote unavailable for %s: %s", asset.id, exc)
        _mark_failed(key)
        return None


@st.cache_data(ttl=config.TTL_HISTORY, show_spinner=False)
def _history_raw(symbol: str, coin_id: str, yahoo: str, start_iso: str, end_iso: str, _spot: float | None = None) -> History:
    # `_spot` is underscore-prefixed so it is excluded from the cache key (it changes every few seconds)
    asset = Asset(0, coin_id, symbol, symbol, "crypto", yahoo)
    return load_history(asset, date.fromisoformat(start_iso), date.fromisoformat(end_iso), _spot)


def history(asset: Asset, years: float) -> History:
    """Daily closes for the last `years` years. Raises DataError with a user-presentable message."""
    end = date.today()
    start = end - timedelta(days=int(round(365 * years)))
    q = quote(asset)
    return _history_raw(asset.symbol, asset.id, asset.yahoo, start.isoformat(), end.isoformat(), q.price if q else None)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=64)
def run_simulation(close: pd.Series, horizon: int, paths: int, model: str, seed: int = 7) -> quant.SimulationResult:
    return quant.simulate(close, horizon, paths, model, seed)


def anchored(close: pd.Series, q: Quote | None) -> tuple[pd.Series, bool]:
    """Anchor on the live price when available. Returns (series, was_anchored)."""
    if q is None:
        return close, False
    return apply_live_price(close, q.price, q.updated_at), True


def clear_market_caches() -> None:
    _failures.clear()
    st.cache_data.clear()


__all__ = ["universe", "markets", "markets_frame", "quote", "history", "run_simulation", "anchored", "clear_market_caches", "find", "DataError"]
