"""Research archive, project methodology, formulas and source materials."""
from pathlib import Path
import streamlit as st
from ui import apply_theme,render_sidebar,page_header,set_context

st.set_page_config(page_title="Research | VolatilityLab",page_icon="📚",layout="wide")
apply_theme();render_sidebar("Research & methodology")
page_header("04 / THE RESEARCH", "Research & methodology", "Project goals, econometric methods, formulas, reproducible code and original research deliverables.")
set_context("Research and methodology page. MScFE 610 Financial Econometrics Group Work Project 1, Group 8665. Studies Bitcoin return skewness, excess kurtosis and heteroscedasticity, outlier sensitivity using rolling MAD, stationarity using ADF and KPSS, and a comparison with simulated normal returns. GJR-GARCH model is used for scenario simulations in the app.")
with st.expander("Project goal & instructions",expanded=True):
    st.markdown("**Goal:** investigate the empirical properties and risk behavior of Bitcoin returns, contrasting observed data with a simulated normal series. The study considers (1) skewness, (2) kurtosis and conditional heteroscedasticity, (3) outlier sensitivity, and (4) non-stationarity and unit-root tests.\n\n**Notebook workflow:** open `VolatilityLab_BTC.ipynb` in Jupyter or Colab, install its dependencies, then run all cells. Results depend on the selected sample window and live data availability; retain the data dates and settings when reporting results.")
with st.expander("Algorithms and test interpretations",expanded=True):
    st.markdown("- **Skewness:** third standardized central moment; measures return asymmetry.\n- **Excess kurtosis:** fourth standardized central moment minus 3; normal reference is 0. Large positive values suggest heavier tails.\n- **ARCH-LM:** tests whether squared residuals exhibit serial dependence, evidence consistent with conditional heteroscedasticity.\n- **GJR-GARCH(1,1):** variance responds to past squared innovations, previous variance, and an asymmetric negative-shock term; Student-t errors allow heavier tails.\n- **MAD outlier screen:** rolling median and scaled median absolute deviation; flags values outside median ± 3 × scaled MAD. It is a diagnostic, not a reason to delete real crash observations.\n- **ADF:** null hypothesis is a unit root. **KPSS:** null hypothesis is stationarity. Read both tests together; conclusions depend on deterministic terms, lag choices and sample.")
st.markdown("### Formula reference")
st.latex(r"r_t = \frac{P_t}{P_{t-1}} - 1")
st.caption("Simple return from adjusted closes P.")
st.latex(r"\sigma_{annual} = \sqrt{N}\,\sigma_{daily},\qquad MAD_{scaled}=1.4826\cdot median(|r_t-median(r)|)")
st.latex(r"h_t = \omega + \alpha\epsilon_{t-1}^2 + \gamma\,I(\epsilon_{t-1}<0)\epsilon_{t-1}^2 + \beta h_{t-1}")
st.caption("GJR-GARCH conditional variance; N is the annualization factor. Parameter constraints and fit diagnostics matter.")
st.latex(r"VaR_{q} = Q_q(-r),\qquad ES_q = E[-r\mid -r\geq VaR_q]")
st.caption("Empirical one-day loss quantile and tail-average loss; convention and quantile definitions should be stated in formal reports.")
with st.expander("Notebook code · reproducible core"):
    st.code('''# Returns and normal comparison\nreturns = close.pct_change().dropna()\nsimulated = np.random.normal(returns.mean(), returns.std(), len(returns))\n\n# Distribution and heteroscedasticity diagnostics\nexcess_kurtosis = scipy.stats.kurtosis(returns)\narch_lm_p = het_arch(returns)[1]\n\n# GJR-GARCH with Student-t innovations\nfit = arch_model(returns * 100, mean="Zero", vol="GARCH", p=1, o=1, q=1, dist="t").fit(disp="off")\n\n# ADF null: unit root; KPSS null: stationary\nadf_p = adfuller(returns)[1]\nkpss_p = kpss(returns, regression="c", nlags="auto")[1]''',language="python")
st.markdown("### Research deliverables")
files=[("Jupyter notebook","VolatilityLab_BTC.ipynb","Notebook source and analyses"),("Written project report","VolatilityLab-BTC_Report.docx","Original written report"),("Project presentation","VolatilityLab-BTC_Presentation.pptx","Original presentation")]
for label,filename,desc in files:
    path=Path(__file__).resolve().parents[1]/filename
    if path.exists():
        st.markdown(f"**{label}** · {desc}")
        st.download_button(f"Download {label}",data=path.read_bytes(),file_name=filename,key=f"download_{filename}")
    else:
        st.caption(f"{label}: expected at repository root (`{filename}`); upload the source artifact to enable downloads.")
st.markdown("### Thesis & future scope")
st.markdown("The project motivates modeling returns rather than price levels, treating volatility clustering and fat tails explicitly, and auditing sensitivity to outliers instead of hiding crash events. App outputs are research tools and are not a substitute for out-of-sample validation.\n\nPotential extensions: rolling out-of-sample VaR backtests (Kupiec and Christoffersen), compare GARCH/EGARCH/GJR-GARCH, intraday realized volatility, regime-switching models, multi-asset portfolio risk, options-implied volatility, on-chain and sentiment features, and a governed production data/API layer.")
st.caption("Original artifacts are retained in the repository root. Additional source documents can be added under `assets/`; see `assets/README.md`.")
