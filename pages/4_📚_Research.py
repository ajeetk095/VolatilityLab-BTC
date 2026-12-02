"""Research archive with inline previews of project and raw source files."""
from pathlib import Path
import json
import zipfile
import xml.etree.ElementTree as ET
import streamlit as st
from ui import apply_theme, render_sidebar, page_header, set_context, render_chatbot

st.set_page_config(page_title="Research | VolatilityLab", page_icon="📚", layout="wide")
apply_theme()
render_sidebar("Research & methodology")
page_header("04 / THE RESEARCH", "Research & methodology", "Project goals, econometric methods, formulas, reproducible code and original research deliverables. Browse source artifacts and previews here without leaving the app.")
set_context("Research and methodology page. MScFE 610 Financial Econometrics Group Work Project 1, Group 8665. Explore methodology, formulas, project artifacts, notebook cells, and source files in the in-app viewer.")

with st.expander("Project goal & instructions", expanded=True):
    st.markdown("**Goal:** investigate empirical properties and risk behavior of Bitcoin returns, contrasting observed data with a simulated normal series. The study considers return skewness, excess kurtosis, heteroscedasticity, outlier sensitivity, and stationarity.")
with st.expander("Algorithms and test interpretations", expanded=True):
    st.markdown("- **Skewness:** third standardized central moment; measures return asymmetry.\n- **Excess kurtosis:** fourth standardized central moment minus 3; a normal reference is 0.\n- **ADF / KPSS:** complementary stationarity tests with different null hypotheses.\n- **GARCH:** models time-varying conditional variance; results depend on specification and data quality.")
st.markdown("### Formula reference")
st.latex(r"r_t = \\frac{P_t}{P_{t-1}} - 1")
st.caption("Simple return from adjusted closes P.")
st.latex(r"\\sigma_{annual} = \\sqrt{N}\\,\\sigma_{daily},\\qquad MAD_{scaled}=1.4826\\cdot median(|r_t-median(r)|)")
st.latex(r"h_t = \\omega + \\alpha\\epsilon_{t-1}^2 + \\gamma\\,I(\\epsilon_{t-1}<0)\\epsilon_{t-1}^2 + \\beta h_{t-1}")
st.caption("GJR-GARCH conditional variance; N is the annualization factor.")
st.latex(r"VaR_q = Q_q(-r),\\qquad ES_q = E[-r\\mid -r\\geq VaR_q]")
with st.expander("Notebook code · reproducible core"):
    st.code("""# Returns and normal comparison\nreturns = close.pct_change().dropna()\nsimulated = np.random.normal(returns.mean(), returns.std(), len(returns))\n\n# Distribution and heteroscedasticity diagnostics\nprint(returns.skew(), returns.kurt())""", language="python")

root = Path(__file__).resolve().parents[1]
st.markdown("### Research deliverables and raw files")
st.caption("Choose a file below to inspect its contents inline. Binary Office files are unpacked for readable text previews; downloads are also available.")


def preview_file(path):
    suffix = path.suffix.lower()
    raw = path.read_bytes()
    if suffix in {".py", ".md", ".txt", ".csv", ".json", ".toml", ".yml", ".yaml"}:
        text = raw.decode("utf-8", errors="replace")
        st.code(text[:150000], language={".py": "python", ".md": "markdown", ".json": "json", ".csv": "csv", ".toml": "toml", ".yml": "yaml", ".yaml": "yaml"}.get(suffix, "text"))
    elif suffix == ".ipynb":
        notebook = json.loads(raw.decode("utf-8"))
        for index, cell in enumerate(notebook.get("cells", []), 1):
            source = "".join(cell.get("source", []))
            with st.expander(f"Cell {index} · {cell.get('cell_type', 'code').title()}"):
                if cell.get("cell_type") == "markdown":
                    st.markdown(source)
                else:
                    st.code(source, language="python")
                outputs = cell.get("outputs", [])
                for output in outputs:
                    text_output = "".join(output.get("text", []))
                    if text_output:
                        st.text(text_output[:10000])
    elif suffix in {".docx", ".pptx"}:
        try:
            with zipfile.ZipFile(path) as archive:
                xml_names = [name for name in archive.namelist() if (name.startswith("word/" if suffix == ".docx" else "ppt/slides/slide") and name.endswith(".xml"))]
                xml_names.sort()
                for name in xml_names:
                    root_xml = ET.fromstring(archive.read(name))
                    text = " ".join(node.text for node in root_xml.iter() if node.text and node.text.strip())
                    if text.strip():
                        st.markdown(f"**{name}**")
                        st.write(text)
        except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
            st.warning(f"Could not create an inline preview: {exc}")
    else:
        st.info(f"Inline text preview is not available for {suffix or 'this file'}; download it to view locally.")


files = sorted(path for path in [*root.iterdir(), *(root / "assets").rglob("*") if (root / "assets").exists() else []] if path.is_file() and not path.name.startswith("."))
if not files:
    st.info("No project files were found in the repository root or assets folder.")
for path in files:
    relative = path.relative_to(root).as_posix()
    with st.expander(f"📄 {relative}"):
        st.caption(f"{path.stat().st_size:,} bytes")
        preview_file(path)
        st.download_button("Download this file", data=path.read_bytes(), file_name=path.name, key=f"raw_download_{relative}")

st.markdown("### Thesis & future scope")
st.markdown("The project motivates modeling returns rather than price levels, treating volatility clustering and fat tails explicitly, and auditing sensitivity to outliers instead of hiding crash observations.")
render_chatbot()
