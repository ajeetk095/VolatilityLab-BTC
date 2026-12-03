"""Statistical diagnostics used on the Analysis page (mirrors the research notebook's four challenges)."""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats as sps


@dataclass
class Distribution:
    n: int
    mean: float
    std: float
    skew: float
    skew_z: float
    skew_p: float
    excess_kurtosis: float
    jb_stat: float
    jb_p: float
    worst: float
    best: float
    worst_date: pd.Timestamp | None
    best_date: pd.Timestamp | None


def distribution_summary(returns: pd.Series) -> Distribution:
    r = returns.dropna()
    if len(r) < 20:
        raise ValueError("At least 20 returns are needed for distribution statistics.")
    skew_z, skew_p = sps.skewtest(r.to_numpy())
    jb = sps.jarque_bera(r.to_numpy())
    return Distribution(
        len(r), float(r.mean()), float(r.std()), float(sps.skew(r)), float(skew_z), float(skew_p),
        float(sps.kurtosis(r)), float(jb.statistic), float(jb.pvalue),
        float(r.min()), float(r.max()), r.idxmin(), r.idxmax(),
    )


def normal_benchmark(returns: pd.Series, seed: int = 42) -> pd.Series:
    """Simulated normal returns with the same mean, std and length (the notebook's benchmark)."""
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(returns.mean(), returns.std(), len(returns)), index=returns.index, name="Normal benchmark")


def arch_lm(x: pd.Series | np.ndarray, lags: int = 10) -> tuple[float, float]:
    """Engle's ARCH-LM test for volatility clustering: LM = n R^2 from regressing e^2 on its own lags."""
    e = np.asarray(x, dtype=float)
    e = e[np.isfinite(e)]
    e = e - e.mean()
    sq = e**2
    n = len(sq) - lags
    if n <= lags + 5:
        raise ValueError("Too few observations for the ARCH-LM test.")
    y = sq[lags:]
    X = np.column_stack([np.ones(n)] + [sq[lags - k : -k] for k in range(1, lags + 1)])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum(resid**2)) / ss_tot if ss_tot > 0 else 0.0
    lm = n * r2
    return float(lm), float(sps.chi2.sf(lm, lags))


def ljung_box(x: pd.Series | np.ndarray, lags: int = 10) -> tuple[float, float]:
    v = np.asarray(x, dtype=float)
    v = v[np.isfinite(v)]
    v = v - v.mean()
    n = len(v)
    if n <= lags + 5:
        raise ValueError("Too few observations for the Ljung-Box test.")
    denom = float(np.sum(v**2))
    acf = np.array([np.sum(v[k:] * v[:-k]) / denom for k in range(1, lags + 1)])
    q = n * (n + 2) * float(np.sum(acf**2 / (n - np.arange(1, lags + 1))))
    return q, float(sps.chi2.sf(q, lags))


@dataclass
class Stationarity:
    adf_p: float | None
    kpss_p: float | None

    @property
    def verdict(self) -> str:
        if self.adf_p is None or self.kpss_p is None:
            return "Unavailable"
        adf_ok, kpss_ok = self.adf_p < 0.05, self.kpss_p >= 0.05
        if adf_ok and kpss_ok:
            return "Stationary"
        if not adf_ok and not kpss_ok:
            return "Non-stationary"
        return "Inconclusive"


def stationarity(series: pd.Series) -> Stationarity:
    """ADF (H0: unit root) and KPSS (H0: stationary). Needs statsmodels; returns None p-values if unavailable."""
    x = pd.to_numeric(series, errors="coerce").dropna().to_numpy()
    adf_p = kpss_p = None
    if len(x) < 30:
        return Stationarity(None, None)
       try:
        from statsmodels.tsa.stattools import adfuller

        with warnings.catch_warnings():
            # Silence the statsmodels FutureWarning about the upcoming ADFullerResult change.
            warnings.simplefilter("ignore")
            adf_p = float(adfuller(x, autolag="AIC")[1])
    except Exception:
        pass

    try:
        from statsmodels.tsa.stattools import kpss

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            kpss_p = float(kpss(x, regression="c", nlags="auto")[1])
    except Exception:
        pass
    return Stationarity(adf_p, kpss_p)


@dataclass
class OutlierStudy:
    flagged: int
    total: int
    std_all: float
    std_clean: float
    frame: pd.DataFrame  # columns: r, outlier, vol_std, vol_mad


def outlier_sensitivity(returns: pd.Series, ann_factor: int, window: int = 20) -> OutlierStudy:
    """Rolling-MAD outlier flags and MAD vs standard-deviation volatility (notebook challenge 3)."""
    d = pd.DataFrame({"r": returns})
    d["median"] = d["r"].rolling(window).median()
    d["scaled_mad"] = 1.4826 * (d["r"] - d["median"]).abs().rolling(window).median()
    d = d.dropna()
    d["outlier"] = (d["r"] > d["median"] + 3 * d["scaled_mad"]) | (d["r"] < d["median"] - 3 * d["scaled_mad"])
    d["vol_std"] = d["r"].rolling(window).std() * np.sqrt(ann_factor)
    d["vol_mad"] = d["scaled_mad"] * np.sqrt(ann_factor)
    d = d.dropna()
    if d.empty:
        raise ValueError("Not enough data for the outlier study.")
    clean = d.loc[~d["outlier"], "r"]
    return OutlierStudy(int(d["outlier"].sum()), len(d), float(d["r"].std()), float(clean.std()) if len(clean) > 1 else float("nan"), d[["r", "outlier", "vol_std", "vol_mad"]])


def var_table(returns: pd.Series) -> pd.DataFrame:
    """One-day VaR / expected shortfall at 95 % and 99 % under three assumptions (positive loss fractions)."""
    r = returns.dropna().to_numpy()
    rows = []
    mu, sd = float(r.mean()), float(r.std(ddof=1))
    try:
        df, loc, scale = sps.t.fit(r)
        df = float(max(df, 2.1))
    except Exception:
        df, loc, scale = None, 0.0, 1.0
    for level in (0.95, 0.99):
        a = 1 - level
        losses = -r
        hv = float(np.quantile(losses, level))
        tail = losses[losses >= hv]
        rows.append(("Historical", level, hv, float(tail.mean()) if tail.size else hv))
        z = sps.norm.ppf(a)
        rows.append(("Normal", level, float(-(mu + sd * z)), float(-mu + sd * sps.norm.pdf(z) / a)))
        if df is not None:
            ta = sps.t.ppf(a, df)
            es = -loc + scale * (sps.t.pdf(ta, df) / a) * ((df + ta**2) / (df - 1))
            rows.append(("Student-t", level, float(-(loc + scale * ta)), float(es)))
    return pd.DataFrame(rows, columns=["Method", "Confidence", "VaR", "Expected shortfall"])
