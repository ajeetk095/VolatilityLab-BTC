"""Research: methodology, formulas and the original project deliverables."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from volatilitylab import previews
from volatilitylab.assistant import PageContext
from volatilitylab.ui import components as ui

ui.page_header("Research", "The study behind the app: how Bitcoin's return behaviour differs from a normal distribution, and what that means for risk models.")
assistant_slot = st.container()

ctx = PageContext(
    "Research", "",
    facts={
        "Project": "MScFE 610 Financial Econometrics, Group Work Project 1 (Group 8665)",
        "Sample": "Daily BTC-USD, January 2020 to March 2025 (about 1,900 days)",
        "Bitcoin skewness": "-0.51", "Bitcoin excess kurtosis": "10.97", "Bitcoin ARCH-LM p-value": "< 0.001",
        "Price ADF / KPSS p": "0.7253 / 0.01 (non-stationary)", "Return ADF / KPSS p": "< 0.001 / 0.10 (stationary)",
    },
    notes="The page presents methodology, formulas and previews of the notebook, report and slide deck.",
    suggestions=["Summarise the key findings", "Why does kurtosis matter?", "What do ADF and KPSS test?"],
)

tab_find, tab_method, tab_formula, tab_files = st.tabs(["Key findings", "Methodology", "Formulas", "Project files"])

with tab_find:
    st.markdown("The project compares about 1,900 days of Bitcoin returns (January 2020 to March 2025) with a simulated normal series of the same mean and spread.")
    st.dataframe(pd.DataFrame({
        "Measure": ["Skewness", "Excess kurtosis", "ARCH-LM p-value (volatility clustering)", "Price: ADF p / KPSS p", "Returns: ADF p / KPSS p"],
        "Bitcoin": ["-0.51", "10.97", "< 0.001", "0.7253 / 0.01", "< 0.001 / 0.10"],
        "Simulated normal": ["0.00", "0.01", "0.32", "0.9952 / 0.01", "< 0.001 / 0.10"],
        "What it means": [
            "Large falls are more likely than equally large rises.",
            "Extreme days are far more common than a bell curve implies.",
            "Only Bitcoin shows calm and turbulent spells.",
            "Prices wander: model returns, not price levels.",
            "Returns are stable enough to model.",
        ],
    }), hide_index=True)
    st.caption("Figures are taken from the project report. The live pages recompute the same diagnostics for any asset and window you choose, so numbers there will differ.")
    st.markdown("**Takeaways.** Use skew-aware, fat-tailed models; expect volatility to cluster; treat outlier days as real risk, not noise; and always work with returns.")

with tab_method:
    st.markdown("""
**Question.** How do Bitcoin's returns behave compared with a normal benchmark, and which modelling choices follow?

**Four challenges studied**
1. **Skewness.** Are large losses more likely than large gains?
2. **Kurtosis and heteroscedasticity.** Are tails fat, and does volatility cluster? Tested with excess kurtosis, Jarque-Bera, Engle's ARCH-LM and GARCH(1,1) with normal and Student-t errors.
3. **Sensitivity to outliers.** Rolling-median MAD flags extreme days; robust and standard volatility are compared.
4. **Non-stationarity.** ADF (null: unit root) and KPSS (null: stationary) are applied to prices and returns.

**How the app uses it.** The Simulations page fits a GJR-GARCH(1,1) model with Student-t errors, the specification the study points to, and simulates price scenarios. If the model cannot be fitted it says so and falls back to a historical bootstrap.

**Limits.** Results depend on sample, window and specification. Scenarios cannot anticipate news, regulation or regime change, and data feeds can lag or fail.
""")

with tab_formula:
    st.latex(r"r_t = \frac{P_t}{P_{t-1}} - 1")
    st.caption("Simple daily return from closing prices P.")
    st.latex(r"\sigma_{\text{annual}} = \sqrt{N}\,\sigma_{\text{daily}}, \qquad \text{MAD}_{\text{scaled}} = 1.4826 \cdot \operatorname{median}\left(|r_t - \operatorname{median}(r)|\right)")
    st.caption("N = 365 for crypto (trades every day).")
    st.latex(r"h_t = \omega + \left(\alpha + \gamma\,\mathbf{1}[\varepsilon_{t-1}<0]\right)\varepsilon_{t-1}^2 + \beta\, h_{t-1}, \qquad \varepsilon_t = \sqrt{h_t}\, z_t,\; z_t \sim t_\nu")
    st.caption("GJR-GARCH(1,1): volatility reacts more to falls when gamma > 0. Persistence is alpha + gamma/2 + beta.")
    st.latex(r"\mathrm{VaR}_q = Q_q(-r), \qquad \mathrm{ES}_q = \mathbb{E}\left[-r \mid -r \ge \mathrm{VaR}_q\right]")
    st.caption("Value at Risk is a loss quantile; expected shortfall is the average loss beyond it.")
    st.latex(r"LM = T\,R^2 \sim \chi^2_q")
    st.caption("ARCH-LM: regress squared residuals on q of their own lags; T observations.")

with tab_files:
    st.caption("Previews open inside the app. Contact details found in documents are hidden.")
    files = previews.list_research_files()
    if not files:
        st.info("No research files were found in docs/research.")
    labels = {"notebook": "Jupyter notebook", "report": "Written report", "slides": "Presentation", "pdf": "PDF", "text": "Notes"}
    for f in files:
        with st.expander(f"{labels.get(f.kind, 'File')} · {f.name} ({f.size / 1024:,.0f} KB)"):
            try:
                if f.kind == "notebook":
                    for ctype, src, out in previews.notebook_cells(f.path):
                        if ctype == "markdown":
                            st.markdown(src)
                        else:
                            st.code(src, language="python")
                            if out:
                                st.text(out)
                elif f.kind in ("report", "slides"):
                    for title, text in previews.office_text(f.path):
                        st.markdown(f"**{title}**")
                        st.write(text)
                else:
                    st.info("Download this file to view it.")
            except Exception:
                st.warning("A preview could not be generated for this file. You can still download it.")
            st.download_button("Download", f.path.read_bytes(), file_name=f.name, key=f"dl_{f.name}")

ui.disclaimer()
ui.assistant_pane(assistant_slot, ctx)
