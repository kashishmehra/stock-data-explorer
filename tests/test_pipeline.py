"""
Offline tests for the stock_explorer pipeline.

These tests exercise `clean_frame`, `summarize`, `plot_candles`, and
`save_csvs` on synthetic OHLCV data so they run without hitting the
network. Works both as a standalone script and under pytest.

    python tests/test_pipeline.py
    pytest
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

# Make the project root importable when run as `python tests/test_pipeline.py`.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import stock_explorer as se


def make_fake_ohlcv(n_days: int = 500, seed: int = 0) -> pd.DataFrame:
    """Build a DataFrame that mimics yfinance's raw single-ticker output."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n_days)
    n = len(dates)
    close = 100 + np.cumsum(rng.normal(0, 1.5, size=n))
    open_ = close + rng.normal(0, 0.5, size=n)
    high = np.maximum(open_, close) + rng.uniform(0.1, 1.5, size=n)
    low = np.minimum(open_, close) - rng.uniform(0.1, 1.5, size=n)
    vol = rng.integers(1_000_000, 50_000_000, size=n)
    df = pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close,
         "Adj Close": close, "Volume": vol},
        index=dates,
    )
    df.index.name = "Date"
    return df


def test_clean_frame_schema_and_sorting() -> None:
    raw = make_fake_ohlcv(seed=1)
    df = se.clean_frame(raw, "FAKE")
    assert list(df.columns) == [
        "open", "high", "low", "close", "adj_close", "volume", "ticker",
    ]
    assert df.index.is_monotonic_increasing
    assert df.index.name == "date"
    assert df.isna().sum().sum() == 0
    assert (df["ticker"] == "FAKE").all()


def test_clean_frame_drops_rows_missing_core_ohlc() -> None:
    raw = make_fake_ohlcv(seed=2)
    raw.iloc[5, :4] = np.nan  # wipe Open/High/Low/Close on one row
    df = se.clean_frame(raw, "FAKE")
    assert len(df) == len(raw) - 1


def test_summarize_columns_and_values() -> None:
    frames = {t: se.clean_frame(make_fake_ohlcv(seed=i), t)
              for i, t in enumerate(["A", "B", "C"])}
    summary = se.summarize(frames)
    assert set(summary.columns) == {
        "current_price", "52w_high", "52w_low",
        "avg_daily_volume", "period_return_%", "last_date",
    }
    assert set(summary.index) == {"A", "B", "C"}
    for ticker in summary.index:
        row = summary.loc[ticker]
        assert row["52w_low"] <= row["current_price"] <= row["52w_high"]
        assert row["avg_daily_volume"] > 0


def test_plot_and_save_roundtrip(tmp_path: Path | None = None) -> None:
    if tmp_path is None:
        tmp_path = Path(tempfile.mkdtemp())

    tickers = ["FAKE1", "FAKE2"]
    frames = {t: se.clean_frame(make_fake_ohlcv(seed=i), t)
              for i, t in enumerate(tickers)}

    charts_dir = tmp_path / "charts"
    charts_dir.mkdir()
    for ticker, df in frames.items():
        se.plot_candles(df, ticker, charts_dir / f"{ticker}.html")

    combined_path = se.save_csvs(frames, tmp_path / "data")

    for ticker in tickers:
        csv_path = tmp_path / "data" / f"{ticker}.csv"
        html_path = charts_dir / f"{ticker}.html"
        assert csv_path.exists() and csv_path.stat().st_size > 0
        assert html_path.exists() and html_path.stat().st_size > 0

    assert combined_path.exists() and combined_path.stat().st_size > 0
    reloaded = pd.read_csv(combined_path, parse_dates=["date"])
    assert set(reloaded["ticker"].unique()) == set(tickers)


def _run_standalone() -> int:
    """Run all tests when invoked as `python tests/test_pipeline.py`."""
    failures = 0
    tests = [
        test_clean_frame_schema_and_sorting,
        test_clean_frame_drops_rows_missing_core_ohlc,
        test_summarize_columns_and_values,
    ]
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {fn.__name__}: {exc}")

    try:
        with tempfile.TemporaryDirectory() as td:
            test_plot_and_save_roundtrip(Path(td))
        print("  ok  test_plot_and_save_roundtrip")
    except AssertionError as exc:
        failures += 1
        print(f"  FAIL test_plot_and_save_roundtrip: {exc}")

    if failures:
        print(f"\n{failures} test(s) failed.")
        return 1
    print("\nAll tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(_run_standalone())
