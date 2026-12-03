"""Unit tests for the pure-Python core (no Streamlit, no network)."""
import json
import sys
import threading
import unittest
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from volatilitylab import assistant, config, contact, data, formatting, previews, quant, security, stats, universe  # noqa: E402


def gjr_series(n=3000, seed=1, params=(0.15, 0.05, 0.08, 0.90, 5.0)):
    om, al, ga, be, nu = params
    rng = np.random.default_rng(seed)
    h = om / (1 - al - ga / 2 - be)
    sc = np.sqrt((nu - 2) / nu)
    eps = np.empty(n)
    for t in range(n):
        e = np.sqrt(h) * rng.standard_t(nu) * sc
        eps[t] = e
        h = om + (al + ga * (e < 0)) * e * e + be * h
    return eps


def price_series(n=1500, seed=2):
    eps = gjr_series(n, seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="D")
    return pd.Series(100 * np.cumprod(1 + eps / 100), index=idx, name="Close")


class QuantTests(unittest.TestCase):
    def test_garch_parameter_recovery(self):
        fit = quant.fit_garch(gjr_series(), asymmetric=True)
        self.assertAlmostEqual(fit.persistence, 0.99, delta=0.02)
        self.assertGreater(fit.gamma, 0.02)  # asymmetry detected
        self.assertTrue(3.0 < fit.nu < 9.0)

    def test_symmetric_fit_has_zero_gamma(self):
        self.assertEqual(quant.fit_garch(gjr_series(), asymmetric=False).gamma, 0.0)

    def test_simulation_shapes_and_ordering(self):
        r = quant.simulate(price_series(), 30, 500, quant.MODEL_GJR)
        self.assertEqual(r.quantiles.shape, (5, 30))
        self.assertTrue(np.all(np.diff(r.quantiles[:, -1]) >= 0))  # percentiles are ordered
        self.assertEqual(r.model, quant.MODEL_GJR)
        self.assertTrue(0 <= r.prob_loss <= 1)

    def test_all_models_run_and_are_reproducible(self):
        s = price_series()
        for m in quant.MODELS:
            a = quant.simulate(s, 20, 300, m, seed=5)
            b = quant.simulate(s, 20, 300, m, seed=5)
            np.testing.assert_allclose(a.quantiles, b.quantiles)

    def test_limits_are_enforced(self):
        r = quant.simulate(price_series(), 10_000, 10_000_000, quant.MODEL_BOOT)
        self.assertEqual(r.horizon, config.MAX_HORIZON_DAYS)
        self.assertEqual(r.paths, config.MAX_PATHS)

    def test_too_little_data_raises(self):
        with self.assertRaises(ValueError):
            quant.simulate(price_series(60), 10, 200)

    def test_fit_failure_falls_back_to_bootstrap(self):
        original = quant.fit_garch
        quant.fit_garch = lambda *a, **k: (_ for _ in ()).throw(ValueError("boom"))
        try:
            r = quant.simulate(price_series(), 10, 200, quant.MODEL_GJR)
        finally:
            quant.fit_garch = original
        self.assertEqual(r.model, quant.MODEL_BOOT)
        self.assertIn("bootstrap", r.fallback_reason)

    def test_insights_and_var(self):
        ins = quant.get_insights(price_series())
        self.assertIn(ins.regime, {"Calm", "Typical", "Elevated"})
        self.assertLessEqual(ins.max_drawdown, 0)
        self.assertGreater(ins.es99, ins.var99 - 1e-12)
        self.assertEqual(ins.ann_factor, 365)

    def test_weekday_only_series_uses_252(self):
        idx = pd.bdate_range("2020-01-01", periods=300)
        self.assertEqual(quant.annualization_factor(idx), 252)


class StatsTests(unittest.TestCase):
    def setUp(self):
        eps = gjr_series(2000, 3) / 100
        self.r = pd.Series(eps, index=pd.date_range("2020-01-01", periods=len(eps)))

    def test_distribution_detects_fat_tails(self):
        d = stats.distribution_summary(self.r)
        self.assertGreater(d.excess_kurtosis, 1)
        self.assertLess(d.jb_p, 0.01)

    def test_normal_benchmark_is_normal(self):
        d = stats.distribution_summary(stats.normal_benchmark(self.r))
        self.assertLess(abs(d.excess_kurtosis), 0.5)

    def test_arch_lm_detects_clustering_but_not_iid(self):
        self.assertLess(stats.arch_lm(self.r)[1], 0.001)
        iid = np.random.default_rng(0).normal(size=2000)
        self.assertGreater(stats.arch_lm(iid)[1], 0.01)

    def test_ljung_box_on_squared_returns(self):
        self.assertLess(stats.ljung_box(self.r**2)[1], 0.001)

    def test_var_table_ordering(self):
        t = stats.var_table(self.r)
        self.assertEqual(len(t), 6)
        self.assertTrue((t["Expected shortfall"] >= t["VaR"] - 1e-12).all())

    def test_outlier_study(self):
        o = stats.outlier_sensitivity(self.r, 365)
        self.assertGreater(o.flagged, 0)
        self.assertLess(o.std_clean, o.std_all)


class DataTests(unittest.TestCase):
    def test_normalize_close_handles_multiindex_and_tz(self):
        idx = pd.date_range("2024-01-01", periods=5, freq="D", tz="UTC")
        frame = pd.DataFrame({("Close", "BTC-USD"): [1.0, 2.0, np.nan, 4.0, 5.0], ("Open", "BTC-USD"): [1] * 5}, index=idx)
        frame.columns = pd.MultiIndex.from_tuples(frame.columns)
        s = data.normalize_close(frame)
        self.assertEqual(len(s), 4)
        self.assertIsNone(s.index.tz)

    def test_price_consistency_guard(self):
        self.assertTrue(data.price_consistent(100, 105))
        self.assertFalse(data.price_consistent(100, 1000))  # wrong asset behind a look-alike ticker
        self.assertFalse(data.price_consistent(float("nan"), 5))

    def test_apply_live_price(self):
        idx = pd.date_range(end=pd.Timestamp("2024-06-10"), periods=3, freq="D")
        s = pd.Series([1.0, 2.0, 3.0], index=idx)
        same_day = data.apply_live_price(s, 9.0, datetime(2024, 6, 10, 12, tzinfo=timezone.utc))
        self.assertEqual(len(same_day), 3)
        self.assertEqual(same_day.iloc[-1], 9.0)
        next_day = data.apply_live_price(s, 9.0, datetime(2024, 6, 11, 1, tzinfo=timezone.utc))
        self.assertEqual(len(next_day), 4)
        self.assertEqual(data.apply_live_price(s, -1, None).iloc[-1], 3.0)

    def test_yahoo_result_rejected_when_it_disagrees_with_spot(self):
        close = price_series(400)
        close.index = pd.date_range(end=pd.Timestamp.now().normalize(), periods=400)
        orig = (data.fetch_yahoo_history, data.fetch_coingecko_history)
        data.fetch_yahoo_history = lambda *a, **k: close
        data.fetch_coingecko_history = lambda *a, **k: close * 0 + 50.0
        try:
            asset = universe.Asset(1, "x", "X", "X", "crypto", "X-USD")
            h = data.load_history(asset, date.today() - pd.Timedelta(days=300), date.today(), spot=float(close.iloc[-1]) * 10)
        finally:
            data.fetch_yahoo_history, data.fetch_coingecko_history = orig
        self.assertTrue(h.source.startswith("CoinGecko"))
        self.assertIn("ignored", h.note)

    def test_csv_upload_validation(self):
        rows = "\n".join(f"2023-01-{(i % 28) + 1:02d},{100 + i}" for i in range(10))
        with self.assertRaises(data.DataError):
            data.parse_uploaded_csv(("Date,Close\n" + rows).encode())  # too few valid unique rows
        good = "Date,Close\n" + "\n".join(f"{d.date()},{100 + i}" for i, d in enumerate(pd.date_range("2022-01-01", periods=200)))
        self.assertEqual(len(data.parse_uploaded_csv(good.encode())), 200)
        with self.assertRaises(data.DataError):
            data.parse_uploaded_csv(b"Date,Volume\n2023-01-01,5\n")
        with self.assertRaises(data.DataError):
            data.parse_uploaded_csv(b"x" * (config.MAX_UPLOAD_BYTES + 1))

    def test_http_allowlist_blocks_other_hosts(self):
        with self.assertRaises(data.DataError):
            data._get_json("https://evil.example.com/x")
        with self.assertRaises(data.DataError):
            data._get_json("http://api.coingecko.com/x")  # not https


class UniverseTests(unittest.TestCase):
    def test_static_universe_is_clean_top100(self):
        u = universe.load_static_universe()
        self.assertEqual(len(u), 100)
        self.assertEqual(u[0].symbol, "BTC")
        self.assertEqual(len({a.symbol for a in u}), 100)
        self.assertEqual(len({a.id for a in u}), 100)
        self.assertEqual(universe.find(u, "nonexistent").symbol, "BTC")

    def test_live_ranking_merge(self):
        u = universe.load_static_universe()
        live = [{"id": "ethereum", "symbol": "eth"}, {"id": "bitcoin", "symbol": "btc"}] + [{"id": f"new{i}", "symbol": f"n{i}", "name": f"New {i}"} for i in range(60)]
        m = universe.merge_live_ranking(u, live)
        self.assertEqual(m[0].symbol, "ETH")
        self.assertEqual(m[0].yahoo, "ETH-USD")
        self.assertEqual(m[2].id, "new0")
        self.assertEqual(universe.merge_live_ranking(u, []), u)  # no live data: keep snapshot


class SecurityTests(unittest.TestCase):
    def test_email_validation(self):
        self.assertTrue(security.is_valid_email("a.b+c@example.co.in"))
        for bad in ("a@b", "a@b.com\nBcc: x@y.z", "a..b@c.com", "", "no-at.com", "a@b.c" + "m" * 300):
            self.assertFalse(security.is_valid_email(bad), bad)

    def test_header_injection_is_neutralised(self):
        self.assertNotIn("\n", security.clean_header("Hi\r\nBcc: evil@x.com", 100))

    def test_escape_and_redact(self):
        self.assertEqual(security.escape("<script>"), "&lt;script&gt;")
        self.assertEqual(security.redact_emails("write to a.b@c.com now"), "write to [email hidden] now")

    def test_rate_limiter(self):
        r = security.RateLimiter(2, 10)
        self.assertEqual([r.allow(0), r.allow(1), r.allow(2), r.allow(11)], [True, True, False, True])


class ContactTests(unittest.TestCase):
    def test_validate(self):
        self.assertIsNotNone(contact.validate("", "a@b.com", "s", "long enough message"))
        self.assertIsNotNone(contact.validate("n", "bad", "s", "long enough message"))
        self.assertIsNotNone(contact.validate("n", "a@b.com", "s", "short"))
        self.assertIsNone(contact.validate("n", "a@b.com", "s", "long enough message"))

    def test_message_has_no_injected_headers(self):
        m = contact.build_message("me@gmail.com", "me@gmail.com", "Eve\r\nBcc: z@z.z", "e@x.com", "Sub\nject", "hello there world")
        self.assertIsNone(m["Bcc"])
        self.assertEqual(m["Reply-To"], "e@x.com")
        self.assertTrue(m["Subject"].startswith("[VolatilityLab]"))

    def test_unconfigured_send_fails_politely(self):
        import os

        saved = {k: os.environ.pop(k, None) for k in ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD")}
        try:
            self.assertFalse(contact.send("n", "a@b.com", "s", "long enough message").ok)
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


class AssistantTests(unittest.TestCase):
    ctx = assistant.PageContext("Dashboard", "Bitcoin (BTC)", {"Latest price": "$90,000"})

    def test_builtin_explainer_answers_and_refuses_advice(self):
        self.assertIn("Value at Risk", assistant.local_answer("what is VaR?", self.ctx))
        self.assertIn("can't give investment advice", assistant.local_answer("should I buy?", self.ctx))

    def test_streams_from_provider_and_fails_over(self):
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for w in ("Hello", " world"):
                    self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": w}}]}) + "\n\n").encode())
                self.wfile.write(b"data: [DONE]\n\n")

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        saved = (config.ALLOWED_HTTP_HOSTS, assistant.configured_providers)
        config.ALLOWED_HTTP_HOSTS = frozenset({"127.0.0.1"})
        good = assistant.Provider("good", "k", "m", f"http://127.0.0.1:{srv.server_port}/v1")
        bad = assistant.Provider("bad", "k", "m", "http://127.0.0.1:1/v1")
        assistant.configured_providers = lambda: [bad, good]
        try:
            self.assertEqual("".join(assistant.stream_answer("hi", [], self.ctx)), "Hello world")
            assistant.configured_providers = lambda: [bad]
            self.assertIn("Model outputs", "".join(assistant.stream_answer("what is volatility", [], self.ctx)))  # offline fallback
        finally:
            config.ALLOWED_HTTP_HOSTS, assistant.configured_providers = saved
            srv.shutdown()

    def test_disallowed_provider_host_is_refused(self):
        p = assistant.Provider("x", "k", "m", "https://evil.example.com/v1")
        with self.assertRaises(RuntimeError):
            list(assistant._stream_provider(p, []))


class PreviewTests(unittest.TestCase):
    def test_only_allowlisted_files_listed(self):
        names = {f.name for f in previews.list_research_files()}
        self.assertTrue({"VolatilityLab_BTC.ipynb", "VolatilityLab-BTC_Report.docx"} <= names)
        self.assertFalse({n for n in names if n.startswith(".") or n.endswith((".py", ".env", ".toml"))})

    def test_report_preview_hides_email_addresses(self):
        report = next(f for f in previews.list_research_files() if f.kind == "report")
        text = " ".join(t for _, t in previews.office_text(report.path))
        self.assertNotRegex(text, r"[\w.+-]+@[\w-]+\.[\w.-]+")
        self.assertGreater(len(text), 1000)


class FormattingTests(unittest.TestCase):
    def test_usd_handles_all_magnitudes(self):
        self.assertEqual(formatting.usd(90234.5), "$90,234")
        self.assertEqual(formatting.usd(3.14159), "$3.14")
        self.assertEqual(formatting.usd(0.0000123), "$0.0000123")
        self.assertEqual(formatting.usd(float("nan")), "n/a")
        self.assertEqual(formatting.pct(0.1234, 1, True), "+12.3%")


if __name__ == "__main__":
    unittest.main()
