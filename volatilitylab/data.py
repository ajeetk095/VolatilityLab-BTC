"""Market-data access: Yahoo Finance (history) with CoinGecko as live-price source and fallback.

Pure functions with no Streamlit dependency, so they are easy to test. Caching is applied in services.py.
Design notes:
  * every request has a timeout, goes over HTTPS and only to allow-listed hosts;
  * Yahoo tickers for look-alike symbols can map to the wrong asset, so a Yahoo history is checked
    against the live CoinGecko price and rejected if the two disagree badly;
  * failures never raise raw network errors into the UI; they become DataError with a plain message.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config
from .universe import Asset

log = logging.getLogger(__name__)

COINGECKO_BASE = "https://api.coingecko.com/api/v3"


class DataError(Exception):
    """A user-presentable data problem (message is safe to show)."""


@dataclass
class History:
    close: pd.Series
    source: str
    note: str = ""


@dataclass
class Quote:
    price: float
    change_24h: float | None  # fraction, e.g. 0.012 = +1.2 %
    updated_at: datetime | None
    source: str


# ----------------------------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------------------------
_session: requests.Session | None = None


def _http() -> requests.Session:
    global _session
    if _session is None:
        s = requests.Session()
        retry = Retry(total=1, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET",), respect_retry_after_header=True)
        s.mount("https://", HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=8))
        s.headers.update({"User-Agent": config.USER_AGENT, "Accept": "application/json"})
        _session = s
    return _session


def _get_json(url: str, params: dict | None = None):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in config.ALLOWED_HTTP_HOSTS:
        raise DataError("Blocked request to a host that is not on the allow-list.")
    headers = {}
    key = config.get_secret("COINGECKO_API_KEY")
    if key and parsed.hostname == "api.coingecko.com":
        headers["x-cg-demo-api-key"] = key
    try:
        resp = _http().get(url, params=params, headers=headers, timeout=(config.HTTP_CONNECT_TIMEOUT, config.HTTP_READ_TIMEOUT), allow_redirects=False)
    except requests.RequestException as exc:
        raise DataError(f"Market data service unreachable ({type(exc).__name__}).") from None
    if resp.status_code == 429:
        raise DataError("The market data service is rate-limiting requests. Try again in a minute.")
    if not resp.ok:
        raise DataError(f"Market data service returned HTTP {resp.status_code}.")
    try:
        return resp.json()
    except ValueError:
        raise DataError("Market data service returned an unreadable response.") from None


# ----------------------------------------------------------------------------------------------
# CoinGecko
# ----------------------------------------------------------------------------------------------
def fetch_markets(limit: int = 100) -> list[dict]:
    """Top coins by market cap with price, 24 h and 7 d change, volume. Raises DataError."""
    data = _get_json(
        f"{COINGECKO_BASE}/coins/markets",
        {"vs_currency": "usd", "order": "market_cap_desc", "per_page": min(limit, 250), "page": 1, "sparkline": "false", "price_change_percentage": "24h,7d"},
    )
    if not isinstance(data, list) or not data:
        raise DataError("Market overview is unavailable right now.")
    return data


def fetch_spot(coin_id: str) -> Quote:
    data = _get_json(
        f"{COINGECKO_BASE}/simple/price",
        {"ids": coin_id, "vs_currencies": "usd", "include_24hr_change": "true", "include_last_updated_at": "true"},
    )
    row = data.get(coin_id) if isinstance(data, dict) else None
    if not row or row.get("usd") is None:
        raise DataError("Live price unavailable for this asset.")
    ts = row.get("last_updated_at")
    change = row.get("usd_24h_change")
    return Quote(
        price=float(row["usd"]),
        change_24h=(float(change) / 100.0) if change is not None else None,
        updated_at=datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None,
        source="CoinGecko",
    )


def fetch_coingecko_history(coin_id: str, days: int) -> pd.Series:
    days = int(max(30, min(days, 365)))  # public API depth limit
    data = _get_json(f"{COINGECKO_BASE}/coins/{coin_id}/market_chart", {"vs_currency": "usd", "days": days, "interval": "daily"})
    prices = data.get("prices") if isinstance(data, dict) else None
    if not prices:
        raise DataError("No price history returned for this asset.")
    idx = pd.to_datetime([p[0] for p in prices], unit="ms", utc=True).tz_localize(None).normalize()
    s = pd.Series([p[1] for p in prices], index=idx, name="Close", dtype=float)
    return s[~s.index.duplicated(keep="last")].sort_index().dropna()


# ----------------------------------------------------------------------------------------------
# Yahoo Finance
# ----------------------------------------------------------------------------------------------
def normalize_close(frame: pd.DataFrame | None) -> pd.Series:
    """Extract a clean, tz-naive, sorted, de-duplicated Close series from a yfinance frame (any column layout)."""
    if frame is None or len(frame) == 0:
        return pd.Series(dtype=float, name="Close")
    close = frame["Close"] if "Close" in frame else frame.iloc[:, 0]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = pd.to_numeric(close, errors="coerce").dropna()
    close.index = pd.to_datetime(close.index)
    if close.index.tz is not None:
        close.index = close.index.tz_localize(None)
    close.index = close.index.normalize()
    close = close[close > 0]
    close.name = "Close"
    return close[~close.index.duplicated(keep="last")].sort_index()


def fetch_yahoo_history(ticker: str, start: date, end: date) -> pd.Series:
    try:
        import yfinance as yf

        frame = yf.download(ticker, start=str(start), end=str(end + timedelta(days=1)), progress=False, auto_adjust=True, threads=False)
    except Exception as exc:  # yfinance raises many types; never leak details to the UI
        log.warning("yahoo download failed for %s: %s", ticker, type(exc).__name__)
        return pd.Series(dtype=float, name="Close")
    return normalize_close(frame)


def fetch_yahoo_last(ticker: str) -> float | None:
    """Most recent 1-minute close, used only if CoinGecko spot is unavailable."""
    try:
        import yfinance as yf

        frame = yf.download(ticker, period="1d", interval="1m", progress=False, auto_adjust=True, threads=False)
        s = normalize_close(frame)
        return float(s.iloc[-1]) if len(s) else None
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------
# Orchestration
# ----------------------------------------------------------------------------------------------
def price_consistent(yahoo_last: float, spot: float, tolerance: float = 0.25) -> bool:
    if not (np.isfinite(yahoo_last) and np.isfinite(spot)) or yahoo_last <= 0 or spot <= 0:
        return False
    ratio = yahoo_last / spot
    return (1 - tolerance) <= ratio <= (1 + tolerance) or (1 - tolerance) <= 1 / ratio <= (1 + tolerance)


def load_history(asset: Asset, start: date, end: date, spot: float | None = None) -> History:
    """Daily USD closes for the asset. Tries Yahoo first (deep history), then CoinGecko (up to 1 year)."""
    if start >= end:
        raise DataError("The start date must be earlier than the end date.")
    notes: list[str] = []

    yahoo = fetch_yahoo_history(asset.yahoo, start, end)
    if len(yahoo) >= 30:
        if spot is not None and not price_consistent(float(yahoo.iloc[-1]), spot):
            notes.append(f"Yahoo ticker {asset.yahoo} did not match {asset.name}'s live price and was ignored.")
        else:
            return History(yahoo, f"Yahoo Finance · {asset.yahoo}")
    else:
        notes.append("Yahoo Finance had no usable history for this asset.")

    try:
        days = (end - start).days + 1
        cg = fetch_coingecko_history(asset.id, days)
        cg = cg[(cg.index >= pd.Timestamp(start)) & (cg.index <= pd.Timestamp(end) + pd.Timedelta(days=1))]
        if len(cg) >= 30:
            if days > 365:
                notes.append("CoinGecko's free tier limits history to about one year.")
            return History(cg, f"CoinGecko · {asset.id}", " ".join(notes))
    except DataError as exc:
        notes.append(str(exc))
    raise DataError("Could not load price history for " + asset.label + ". " + " ".join(notes) + " Try another asset or retry shortly.")


def apply_live_price(close: pd.Series, price: float, when: datetime | None = None) -> pd.Series:
    """Anchor the series on the live price: replace today's partial candle or append a new point."""
    if not (np.isfinite(price) and price > 0):
        return close
    day = pd.Timestamp((when or datetime.now(timezone.utc)).date())
    out = close.copy()
    if len(out) and out.index[-1].normalize() == day:
        out.iloc[-1] = price
    elif len(out) and out.index[-1] < day:
        out.loc[day] = price
    return out.sort_index()


# ----------------------------------------------------------------------------------------------
# User CSV upload
# ----------------------------------------------------------------------------------------------
def parse_uploaded_csv(raw: bytes) -> pd.Series:
    """Parse and validate an uploaded CSV (date column + Close/Adj Close/Price)."""
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise DataError(f"File is larger than {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    try:
        data = pd.read_csv(io.BytesIO(raw), nrows=config.MAX_UPLOAD_ROWS + 1, encoding_errors="replace")
    except Exception:
        raise DataError("Could not read this file as CSV.") from None
    if data.empty:
        raise DataError("The uploaded CSV is empty.")
    if len(data) > config.MAX_UPLOAD_ROWS:
        raise DataError(f"CSV has more than {config.MAX_UPLOAD_ROWS:,} rows.")
    cols = {str(c).strip().lower(): c for c in data.columns}
    date_col = next((cols[k] for k in ("date", "datetime", "timestamp", "time") if k in cols), data.columns[0])
    close_col = next((cols[k] for k in ("close", "adj close", "adj_close", "price") if k in cols), None)
    if close_col is None:
        raise DataError("CSV needs a Close, Adj Close or Price column.")
    idx = pd.to_datetime(data[date_col], errors="coerce", utc=True).dt.tz_localize(None)
    values = pd.to_numeric(data[close_col], errors="coerce")
    s = pd.Series(values.to_numpy(), index=idx, name="Close")
    s = s[~s.index.isna()].dropna()
    s = s[s > 0]
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if len(s) < config.MIN_OBSERVATIONS:
        raise DataError(f"Only {len(s)} valid rows found; at least {config.MIN_OBSERVATIONS} are needed.")
    return s
