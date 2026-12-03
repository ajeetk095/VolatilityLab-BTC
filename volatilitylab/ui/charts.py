"""Plotly figure builders. One consistent, clean light style; no Streamlit calls in here."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

INK, MUTED, GRID = "#0f172a", "#5b6678", "#eceff4"
BLUE, TEAL, RED, AMBER, SLATE = "#2457e6", "#0e9f8e", "#cf3a3a", "#d98a0b", "#94a3b8"
PRICE_AXIS = dict(tickprefix="$", tickformat=",.5~g", gridcolor=GRID, zeroline=False)
PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"], "responsive": True}


def _base(fig: go.Figure, height: int = 380, legend: bool = True, **layout) -> go.Figure:
    params = dict(
        template="plotly_white", height=height, margin=dict(l=8, r=8, t=28, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", size=13, color=INK),
        hovermode="x unified", showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, bgcolor="rgba(0,0,0,0)"),
    )
    params.update(layout)  # callers may override any default, e.g. hovermode
    fig.update_layout(**params)
    fig.update_xaxes(showgrid=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def price_chart(close: pd.Series) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=close.index, y=close.values, name="Price", line=dict(color=BLUE, width=2), fill="tozeroy", fillcolor="rgba(36,87,230,0.07)", hovertemplate="%{y:$,.6~g}"))
    for window, color in ((50, AMBER), (200, SLATE)):
        if len(close) >= window + 5:
            fig.add_trace(go.Scatter(x=close.index, y=close.rolling(window).mean(), name=f"{window}-day average", line=dict(color=color, width=1.4), hovertemplate="%{y:$,.6~g}"))
    _base(fig, 400, yaxis=PRICE_AXIS)
    lo = float(close.min())
    fig.update_yaxes(range=[lo * 0.9, float(close.max()) * 1.05])  # fill to zero would flatten the line otherwise
    return fig


def vol_chart(rolling_vol: pd.Series) -> go.Figure:
    med = float(rolling_vol.median())
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=rolling_vol.index, y=rolling_vol.values, name="30-day volatility", line=dict(color=TEAL, width=2), hovertemplate="%{y:.1%}"))
    fig.add_hline(y=med, line_dash="dot", line_color=MUTED, annotation_text="Median", annotation_position="top left")
    return _base(fig, 340, yaxis=dict(tickformat=".0%", gridcolor=GRID, rangemode="tozero"))


def drawdown_chart(dd: pd.Series) -> go.Figure:
    fig = go.Figure(go.Scatter(x=dd.index, y=dd.values, name="Drawdown", line=dict(color=RED, width=1.6), fill="tozeroy", fillcolor="rgba(207,58,58,0.12)", hovertemplate="%{y:.1%}"))
    return _base(fig, 300, legend=False, yaxis=dict(tickformat=".0%", gridcolor=GRID))


def returns_hist(returns: pd.Series, var95: float | None = None, normal: bool = True) -> go.Figure:
    r = returns.dropna().to_numpy()
    fig = go.Figure(go.Histogram(x=r, nbinsx=70, histnorm="probability density", name="Daily returns", marker_color=BLUE, opacity=0.75, hovertemplate="%{x:.1%}"))
    if normal and r.size > 5:
        xs = np.linspace(r.min(), r.max(), 240)
        fig.add_trace(go.Scatter(x=xs, y=sps.norm.pdf(xs, r.mean(), r.std()), name="Normal curve (same mean and spread)", line=dict(color=AMBER, width=2), hoverinfo="skip"))
    if var95 is not None:
        fig.add_vline(x=-var95, line_dash="dash", line_color=RED, annotation_text="95% VaR", annotation_position="top")
    return _base(fig, 340, hovermode="closest", xaxis=dict(tickformat=".0%"), yaxis=dict(showticklabels=False, gridcolor=GRID))


def qq_chart(returns: pd.Series) -> go.Figure:
    r = np.sort(returns.dropna().to_numpy())
    (theo, ordered), (slope, intercept, _) = sps.probplot(r, dist="norm")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=theo, y=ordered, mode="markers", name="Observed", marker=dict(color=BLUE, size=4, opacity=0.6), hovertemplate="%{y:.1%}"))
    line_x = np.array([theo.min(), theo.max()])
    fig.add_trace(go.Scatter(x=line_x, y=intercept + slope * line_x, name="If returns were normal", line=dict(color=AMBER, width=2), hoverinfo="skip"))
    return _base(fig, 340, hovermode="closest", xaxis=dict(title="Normal quantiles", gridcolor=GRID), yaxis=dict(title="Observed return", tickformat=".0%", gridcolor=GRID))


def acf_chart(x: pd.Series, lags: int = 30, title: str = "Autocorrelation of squared returns") -> go.Figure:
    v = x.dropna().to_numpy()
    v = v - v.mean()
    denom = float(np.sum(v**2))
    acf = [float(np.sum(v[k:] * v[:-k]) / denom) for k in range(1, lags + 1)]
    band = 1.96 / np.sqrt(len(v))
    fig = go.Figure(go.Bar(x=list(range(1, lags + 1)), y=acf, marker_color=TEAL, name="Autocorrelation", hovertemplate="lag %{x}: %{y:.2f}"))
    fig.add_hline(y=band, line_dash="dot", line_color=RED)
    fig.add_hline(y=-band, line_dash="dot", line_color=RED)
    return _base(fig, 300, legend=False, hovermode="closest", title=dict(text=title, font=dict(size=13)), xaxis=dict(title="Lag (days)"))


def outlier_chart(frame: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frame.index, y=frame["vol_std"], name="Standard-deviation volatility", line=dict(color=BLUE, width=1.8), hovertemplate="%{y:.1%}"))
    fig.add_trace(go.Scatter(x=frame.index, y=frame["vol_mad"], name="Robust (MAD) volatility", line=dict(color=AMBER, width=1.8), hovertemplate="%{y:.1%}"))
    return _base(fig, 340, yaxis=dict(tickformat=".0%", gridcolor=GRID, rangemode="tozero"))


def outlier_scatter(frame: pd.DataFrame) -> go.Figure:
    norm = frame[~frame["outlier"]]
    out = frame[frame["outlier"]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=norm.index, y=norm["r"], mode="markers", name="Normal days", marker=dict(color=SLATE, size=4, opacity=0.55), hovertemplate="%{y:.1%}"))
    fig.add_trace(go.Scatter(x=out.index, y=out["r"], mode="markers", name="Flagged outliers", marker=dict(color=RED, size=6), hovertemplate="%{y:.1%}"))
    return _base(fig, 320, hovermode="closest", yaxis=dict(tickformat=".0%", gridcolor=GRID))


def fan_chart(quantiles: np.ndarray, start_price: float, sample_paths: np.ndarray | None = None) -> go.Figure:
    """quantiles: rows are the 5/25/50/75/95th percentile prices for days 1..H."""
    days = np.arange(1, quantiles.shape[1] + 1)
    x = np.concatenate(([0], days))
    q = np.hstack([np.full((quantiles.shape[0], 1), start_price), quantiles])
    fig = go.Figure()
    if sample_paths is not None:
        for p in sample_paths[:25]:
            fig.add_trace(go.Scatter(x=x, y=np.concatenate(([start_price], p)), mode="lines", line=dict(color="rgba(36,87,230,0.10)", width=1), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=q[4], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=q[0], fill="tonexty", fillcolor="rgba(36,87,230,0.13)", line=dict(width=0), name="Middle 90% of outcomes", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=q[3], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=q[1], fill="tonexty", fillcolor="rgba(36,87,230,0.25)", line=dict(width=0), name="Middle 50% of outcomes", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=q[2], name="Median scenario", line=dict(color=BLUE, width=2.6), hovertemplate="%{y:$,.6~g}"))
    fig.add_hline(y=start_price, line_dash="dash", line_color=MUTED, annotation_text="Start", annotation_position="top left")
    return _base(fig, 430, xaxis=dict(title="Days ahead"), yaxis=PRICE_AXIS)


def terminal_hist(terminal: np.ndarray, start_price: float, q: np.ndarray) -> go.Figure:
    fig = go.Figure(go.Histogram(x=terminal, nbinsx=60, marker_color=BLUE, opacity=0.78, name="Simulated end prices", hovertemplate="%{x:$,.6~g}"))
    for value, label, color in ((q[0], "5th", RED), (q[2], "Median", INK), (q[4], "95th", TEAL)):
        fig.add_vline(x=float(value), line_dash="dash", line_color=color, annotation_text=label, annotation_position="top")
    fig.add_vline(x=start_price, line_color=MUTED, line_width=1)
    return _base(fig, 340, legend=False, hovermode="closest", xaxis=dict(tickprefix="$", tickformat=",.5~g"), yaxis=dict(title="Paths", gridcolor=GRID))
