"""
Stock Data Explorer
-------------------
Downloads 2 years of daily OHLCV data for a set of tickers, cleans it,
renders candlestick charts, prints a summary table, and saves CSVs
for reuse in later projects.

Usage:
    python stock_explorer.py
    python stock_explorer.py --tickers AAPL MSFT TSLA NVDA AMD
    python stock_explorer.py --years 2 --outdir data
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import yfinance as yf

DEFAULT_TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA"]


def download_ohlcv(tickers: list[str], years: int) -> dict[str, pd.DataFrame]:
    """Download `years` of daily OHLCV data for each ticker.

    Returns a dict mapping ticker -> cleaned DataFrame indexed by date.
    """
    period = f"{years}y"
    print(f"Downloading {period} of daily data for: {', '.join(tickers)}")

    # group_by='ticker' gives a MultiIndex on columns: (ticker, field).
    raw = yf.download(
        tickers=tickers,
        period=period,
        interval="1d",
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        threads=True,
    )

    frames: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        try:
            df = raw[ticker] if len(tickers) > 1 else raw
        except KeyError:
            print(f"  ! No data returned for {ticker}, skipping.")
            continue

        df = clean_frame(df, ticker)
        if df.empty:
            print(f"  ! {ticker}: no usable rows after cleaning, skipping.")
            continue
        frames[ticker] = df
        print(f"  - {ticker}: {len(df)} rows "
              f"({df.index.min().date()} to {df.index.max().date()})")

    return frames


def clean_frame(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Standardize column names, drop empty rows, and ensure numeric types."""
    df = df.copy()

    # Standard yfinance columns: Open, High, Low, Close, Adj Close, Volume.
    df.columns = [str(c).strip() for c in df.columns]
    rename = {
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Adj Close": "adj_close",
        "Volume": "volume",
    }
    df = df.rename(columns=rename)

    expected = ["open", "high", "low", "close", "adj_close", "volume"]
    for col in expected:
        if col not in df.columns:
            df[col] = pd.NA
    df = df[expected]

    df = df.apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["open", "high", "low", "close"])

    df.index = pd.to_datetime(df.index)
    df.index.name = "date"
    df = df.sort_index()
    df["ticker"] = ticker
    return df


def summarize(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build a per-ticker summary: current price, 52w high/low, avg volume, return."""
    rows = []
    for ticker, df in frames.items():
        last = df.iloc[-1]
        cutoff = df.index.max() - pd.Timedelta(days=365)
        window = df.loc[df.index >= cutoff]
        if window.empty:
            window = df
        first_close = df["close"].iloc[0]
        total_return = (last["close"] / first_close - 1) * 100

        rows.append({
            "ticker": ticker,
            "current_price": round(float(last["close"]), 2),
            "52w_high": round(float(window["high"].max()), 2),
            "52w_low": round(float(window["low"].min()), 2),
            "avg_daily_volume": int(df["volume"].mean()),
            "period_return_%": round(float(total_return), 2),
            "last_date": last.name.date().isoformat(),
        })
    return pd.DataFrame(rows).set_index("ticker")


def plot_candles(df: pd.DataFrame, ticker: str, out_path: Path) -> None:
    """Render an interactive candlestick chart and save to HTML."""
    fig = go.Figure(data=[
        go.Candlestick(
            x=df.index,
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name=ticker,
        )
    ])
    fig.update_layout(
        title=f"{ticker} — Daily OHLC",
        xaxis_title="Date",
        yaxis_title="Price (USD)",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        height=600,
    )
    fig.write_html(out_path, include_plotlyjs="cdn")


def save_csvs(frames: dict[str, pd.DataFrame], outdir: Path) -> Path:
    """Save one CSV per ticker and a combined long-format CSV."""
    outdir.mkdir(parents=True, exist_ok=True)
    for ticker, df in frames.items():
        df.to_csv(outdir / f"{ticker}.csv")

    combined = pd.concat(frames.values())
    combined_path = outdir / "all_tickers.csv"
    combined.to_csv(combined_path)
    return combined_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Stock Data Explorer")
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=DEFAULT_TICKERS,
        help=f"Tickers to fetch (default: {' '.join(DEFAULT_TICKERS)})",
    )
    parser.add_argument(
        "--years",
        type=int,
        default=2,
        help="How many years of history to download (default: 2)",
    )
    parser.add_argument(
        "--outdir",
        type=Path,
        default=Path("output"),
        help="Directory for CSVs and charts (default: ./output)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    outdir: Path = args.outdir
    data_dir = outdir / "data"
    charts_dir = outdir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    frames = download_ohlcv(args.tickers, args.years)
    if not frames:
        print("No data downloaded. Exiting.", file=sys.stderr)
        return 1

    summary = summarize(frames)
    print("\n=== Summary ({}), generated {} ===".format(
        ", ".join(frames.keys()), date.today().isoformat()
    ))
    with pd.option_context("display.width", 120, "display.max_columns", None):
        print(summary.to_string())

    print("\nRendering candlestick charts...")
    for ticker, df in frames.items():
        chart_path = charts_dir / f"{ticker}.html"
        plot_candles(df, ticker, chart_path)
        print(f"  - {chart_path}")

    combined_path = save_csvs(frames, data_dir)
    print(f"\nSaved per-ticker CSVs to {data_dir}/")
    print(f"Saved combined long-format CSV to {combined_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
