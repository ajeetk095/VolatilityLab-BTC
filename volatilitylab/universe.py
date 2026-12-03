"""The crypto asset universe: top 100 by market capitalisation (static snapshot, refreshed live)."""
from __future__ import annotations

import json
from dataclasses import dataclass

from .config import DATA_DIR, DEFAULT_SYMBOL


@dataclass(frozen=True)
class Asset:
    rank: int
    id: str  # CoinGecko id
    symbol: str
    name: str
    kind: str  # crypto | stablecoin | wrapped | commodity
    yahoo: str  # Yahoo Finance ticker

    @property
    def label(self) -> str:
        return f"{self.name} ({self.symbol})"

    @property
    def note(self) -> str:
        return {
            "stablecoin": "Stablecoins are designed to hold a fixed price, so volatility and scenario ranges are naturally tiny.",
            "wrapped": "Wrapped and staked tokens mostly track their underlying asset, so their risk is largely the underlying asset's risk.",
            "commodity": "This token is backed by a physical commodity, so its risk follows that commodity.",
        }.get(self.kind, "")


def _from_dict(d: dict) -> Asset:
    return Asset(int(d["rank"]), str(d["id"]), str(d["symbol"]).upper(), str(d["name"]), str(d.get("kind", "crypto")), str(d.get("yahoo") or f"{str(d['symbol']).upper()}-USD"))


def load_static_universe() -> list[Asset]:
    with open(DATA_DIR / "universe.json", encoding="utf-8") as fh:
        payload = json.load(fh)
    return [_from_dict(a) for a in payload["assets"]]


def merge_live_ranking(static: list[Asset], markets: list[dict]) -> list[Asset]:
    """Re-rank using live CoinGecko market data while keeping curated tickers and names.

    Coins that are live but missing from the static file are added with a best-guess Yahoo ticker;
    the data layer falls back to CoinGecko for them automatically.
    """
    if not markets:
        return static
    by_id = {a.id: a for a in static}
    merged: list[Asset] = []
    for position, m in enumerate(markets[:100], 1):
        cid = str(m.get("id", ""))
        symbol = str(m.get("symbol", "")).upper()
        if not cid or not symbol:
            continue
        base = by_id.get(cid)
        if base:
            merged.append(Asset(position, base.id, base.symbol, base.name, base.kind, base.yahoo))
        else:
            merged.append(Asset(position, cid, symbol, str(m.get("name") or symbol), "crypto", f"{symbol}-USD"))
    return merged if len(merged) >= 50 else static


def find(universe: list[Asset], symbol: str) -> Asset:
    symbol = (symbol or DEFAULT_SYMBOL).upper()
    for asset in universe:
        if asset.symbol == symbol:
            return asset
    return universe[0]
