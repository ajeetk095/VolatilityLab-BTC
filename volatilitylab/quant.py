"""Quantitative core: returns, risk metrics and the GJR-GARCH(1,1) Student-t scenario model.

The GJR-GARCH model is fitted by maximum likelihood with SciPy (no compiled dependencies):

    r_t   = e_t,   e_t = sqrt(h_t) * z_t,   z_t ~ standardised Student-t(nu)
    h_t   = omega + (alpha + gamma * 1[e_{t-1} < 0]) * e_{t-1}^2 + beta * h_{t-1}

Returns are in percent. Simulated ranges are model-dependent scenarios, not forecasts.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import optimize, special
from scipy.signal import lfilter

from . import config

MODEL_GJR = "GJR-GARCH(1,1) · Student-t"
MODEL_GARCH = "GARCH(1,1) · Student-t"
MODEL_BOOT = "Historical bootstrap"
MODELS = (MODEL_GJR, MODEL_GARCH, MODEL_BOOT)


# ----------------------------------------------------------------------------------------------
# Basic series statistics
# ----------------------------------------------------------------------------------------------
def clean_close(close: pd.Series) -> pd.Series:
    s = pd.to_numeric(close, errors="coerce").dropna().sort_index()
    s = s[s > 0]
    if s.empty:
        raise ValueError("No valid closing prices are available.")
    return s


def annualization_factor(index: pd.DatetimeIndex) -> int:
    """365 for 7-day markets (crypto); 252 when weekends are absent (e.g. an uploaded equity file)."""
    idx = pd.DatetimeIndex(index)
    if len(idx) > 60 and not np.isin(idx.dayofweek, [5, 6]).any():
        return 252
    return 365


def drawdown(close: pd.Series) -> pd.Series:
    return close / close.cummax() - 1.0


def historical_var_es(returns: pd.Series | np.ndarray, level: float = 0.95) -> tuple[float, float]:
    """One-period historical VaR and expected shortfall as positive loss fractions."""
    losses = -np.asarray(returns, dtype=float)
    losses = losses[np.isfinite(losses)]
    if losses.size == 0:
        raise ValueError("No returns available for VaR.")
    var = float(np.quantile(losses, level))
    tail = losses[losses >= var]
    return var, float(tail.mean()) if tail.size else var


@dataclass
class Insights:
    price: float
    change_1d: float
    annual_vol: float
    vol_rank: float
    regime: str
    trend: str
    ma50: float
    ma200: float
    max_drawdown: float
    current_drawdown: float
    ann_factor: int
    var95: float
    var99: float
    es99: float
    returns: pd.Series = field(repr=False, default_factory=lambda: pd.Series(dtype=float))
    rolling_vol: pd.Series = field(repr=False, default_factory=lambda: pd.Series(dtype=float))


def get_insights(close: pd.Series, window: int = 30) -> Insights:
    close = clean_close(close)
    returns = close.pct_change().dropna()
    if len(returns) < window:
        raise ValueError(f"At least {window + 1} observations are needed.")
    ann = annualization_factor(close.index)
    rv = (returns.rolling(window).std() * np.sqrt(ann)).dropna()
    vol = float(rv.iloc[-1])
    price = float(close.iloc[-1])
    prior = float(close.iloc[-2]) if len(close) > 1 else price
    ma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else float(close.mean())
    ma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else float(close.mean())
    trend = "Uptrend" if price > ma50 > ma200 else ("Downtrend" if price < ma50 < ma200 else "Mixed")
    rank = float((rv <= rv.iloc[-1]).mean())
    regime = "Elevated" if rank >= 0.8 else ("Calm" if rank <= 0.2 else "Typical")
    dd = drawdown(close)
    var95, _ = historical_var_es(returns, 0.95)
    var99, es99 = historical_var_es(returns, 0.99)
    return Insights(price, price / prior - 1 if prior else 0.0, vol, rank, regime, trend, ma50, ma200, float(dd.min()), float(dd.iloc[-1]), ann, var95, var99, es99, returns, rv)


# ----------------------------------------------------------------------------------------------
# GJR-GARCH(1,1) with standardised Student-t innovations
# ----------------------------------------------------------------------------------------------
@dataclass
class GarchFit:
    omega: float
    alpha: float
    gamma: float
    beta: float
    nu: float
    last_h: float
    last_eps: float
    loglik: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.gamma / 2.0 + self.beta

    @property
    def long_run_daily_vol_pct(self) -> float:
        p = self.persistence
        return float(np.sqrt(self.omega / (1 - p))) if p < 1 else float("nan")


def _variance_path(eps: np.ndarray, omega: float, alpha: float, gamma: float, beta: float) -> np.ndarray:
    """h_t via a linear recursion solved with lfilter (vectorised, fast)."""
    h0 = float(np.var(eps)) or 1e-8
    shock = eps[:-1] ** 2 * (alpha + gamma * (eps[:-1] < 0))
    u = omega + shock
    h_tail = lfilter([1.0, 0.0], [1.0, -beta], u, zi=[beta * h0])[0]
    return np.concatenate(([h0], h_tail))


def _neg_loglik(theta: np.ndarray, eps: np.ndarray, asymmetric: bool) -> float:
    if asymmetric:
        omega, alpha, gamma, beta, nu = theta
    else:
        omega, alpha, beta, nu = theta
        gamma = 0.0
    if omega <= 0 or nu <= 2.05 or beta < 0 or alpha < 0:
        return 1e12
    h = _variance_path(eps, omega, alpha, gamma, beta)
    if not np.all(np.isfinite(h)) or np.any(h <= 0):
        return 1e12
    const = special.gammaln((nu + 1) / 2) - special.gammaln(nu / 2) - 0.5 * np.log(np.pi * (nu - 2))
    ll = const - 0.5 * np.log(h) - (nu + 1) / 2 * np.log1p(eps**2 / (h * (nu - 2)))
    total = -float(np.sum(ll))
    return total if np.isfinite(total) else 1e12


def fit_garch(returns_pct: np.ndarray, asymmetric: bool = True) -> GarchFit:
    """Maximum-likelihood fit. Raises ValueError if no admissible optimum is found."""
    eps = np.asarray(returns_pct, dtype=float)
    eps = eps[np.isfinite(eps)]
    if eps.size < 100:
        raise ValueError("Too few observations to fit the volatility model.")
    var = float(np.var(eps))
    if var <= 0:
        raise ValueError("Returns have no variance.")
    persist0 = 0.95
    if asymmetric:
        x0 = np.array([var * (1 - persist0), 0.04, 0.06, 0.88, 6.0])
        bounds = [(1e-6 * var, 5 * var), (0.0, 0.5), (0.0, 0.8), (0.0, 0.999), (2.2, 60.0)]
        cons = [{"type": "ineq", "fun": lambda t: 0.9995 - (t[1] + t[2] / 2 + t[3])}]
    else:
        x0 = np.array([var * (1 - persist0), 0.08, 0.87, 6.0])
        bounds = [(1e-6 * var, 5 * var), (0.0, 0.5), (0.0, 0.999), (2.2, 60.0)]
        cons = [{"type": "ineq", "fun": lambda t: 0.9995 - (t[1] + t[2])}]
    res = optimize.minimize(_neg_loglik, x0, args=(eps, asymmetric), method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 300, "ftol": 1e-9})
    if not np.all(np.isfinite(res.x)) or not np.isfinite(res.fun) or res.fun >= 1e11:
        raise ValueError("Volatility model did not converge.")
    t = res.x
    omega, alpha, gamma, beta, nu = (t[0], t[1], t[2], t[3], t[4]) if asymmetric else (t[0], t[1], 0.0, t[2], t[3])
    if alpha + gamma / 2 + beta >= 1.0:
        raise ValueError("Fitted volatility process is not stationary.")
    h = _variance_path(eps, omega, alpha, gamma, beta)
    h_next = omega + (alpha + gamma * (eps[-1] < 0)) * eps[-1] ** 2 + beta * h[-1]
    return GarchFit(float(omega), float(alpha), float(gamma), float(beta), float(nu), float(h_next), float(eps[-1]), -float(res.fun))


def _simulate_garch(fit: GarchFit, horizon: int, paths: int, rng: np.random.Generator) -> np.ndarray:
    """Simulate `paths` x `horizon` percent returns from the fitted process."""
    scale = np.sqrt((fit.nu - 2) / fit.nu)
    h = np.full(paths, fit.last_h)
    out = np.empty((paths, horizon))
    for t in range(horizon):
        z = rng.standard_t(fit.nu, size=paths) * scale
        eps = np.sqrt(h) * z
        out[:, t] = eps
        h = fit.omega + (fit.alpha + fit.gamma * (eps < 0)) * eps**2 + fit.beta * h
    return out


# ----------------------------------------------------------------------------------------------
# Scenario simulation
# ----------------------------------------------------------------------------------------------
PERCENTILES = (5, 25, 50, 75, 95)


@dataclass
class SimulationResult:
    model: str
    requested_model: str
    quantiles: np.ndarray  # shape (5, horizon): prices at 5/25/50/75/95th percentile
    terminal_prices: np.ndarray
    start_price: float
    horizon: int
    paths: int
    var95_h: float  # horizon-length loss quantile (positive fraction)
    es95_h: float
    prob_loss: float
    prob_drop_20: float
    prob_gain_20: float
    fit: GarchFit | None = None
    fallback_reason: str = ""
    sample_paths: np.ndarray | None = None  # a few raw price paths for display


def simulate(close: pd.Series, horizon: int = 30, paths: int = 2000, model: str = MODEL_GJR, seed: int = 7) -> SimulationResult:
    horizon = int(min(max(horizon, 1), config.MAX_HORIZON_DAYS))
    paths = int(min(max(paths, 100), config.MAX_PATHS))
    close = clean_close(close)
    returns_pct = close.pct_change().dropna().to_numpy() * 100.0
    if returns_pct.size < config.MIN_OBSERVATIONS:
        raise ValueError(f"At least {config.MIN_OBSERVATIONS} daily observations are needed for simulation.")
    recent = returns_pct[-config.MAX_FIT_OBSERVATIONS :]
    rng = np.random.default_rng(seed)

    fit: GarchFit | None = None
    used = MODEL_BOOT
    reason = ""
    sim: np.ndarray | None = None
    if model in (MODEL_GJR, MODEL_GARCH):
        try:
            fit = fit_garch(recent, asymmetric=(model == MODEL_GJR))
            sim = _simulate_garch(fit, horizon, paths, rng)
            if not np.isfinite(sim).all():
                raise ValueError("Model produced invalid paths.")
            used = model
        except Exception as exc:
            fit = None
            reason = f"{model} could not be fitted ({exc}); using historical bootstrap instead."
    if sim is None:
        sim = rng.choice(recent, size=(paths, horizon), replace=True)

    growth = np.clip(1.0 + sim / 100.0, 1e-6, None)
    cumulative = np.cumprod(growth, axis=1)
    start = float(close.iloc[-1])
    price_paths = cumulative * start
    q = np.percentile(price_paths, PERCENTILES, axis=0)
    terminal = price_paths[:, -1]
    horizon_returns = terminal / start - 1.0
    var_h, es_h = historical_var_es(horizon_returns, 0.95)
    sample = price_paths[rng.choice(paths, size=min(40, paths), replace=False)]
    return SimulationResult(
        model=used, requested_model=model, quantiles=q, terminal_prices=terminal, start_price=start, horizon=horizon, paths=paths,
        var95_h=var_h, es95_h=es_h, prob_loss=float((terminal < start).mean()),
        prob_drop_20=float((horizon_returns <= -0.20).mean()), prob_gain_20=float((horizon_returns >= 0.20).mean()),
        fit=fit, fallback_reason=reason, sample_paths=sample,
    )
