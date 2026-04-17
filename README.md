# Stock Data Explorer

A small, reusable pipeline that downloads historical OHLCV data, cleans it,
charts it, and saves CSVs for use in later projects.

## What it does

1. Downloads 2 years of daily OHLCV data for 5 tickers via `yfinance`.
2. Cleans the data (standardized column names, numeric types, sorted by date).
3. Prints a summary table: current price, 52-week high/low, average daily
   volume, and period return.
4. Renders an interactive candlestick chart (HTML) per ticker via `plotly`.
5. Saves one CSV per ticker plus a combined long-format CSV in `output/data/`.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python stock_explorer.py
```

Customize tickers, horizon, or output directory:

```bash
python stock_explorer.py --tickers AAPL MSFT TSLA NVDA AMD --years 2 --outdir output
```

## Output layout

```
output/
  charts/
    AAPL.html
    MSFT.html
    ...
  data/
    AAPL.csv
    MSFT.csv
    ...
    all_tickers.csv
```

The `all_tickers.csv` file is the one to reuse in later projects — it's in
long format with a `ticker` column, so you can filter or group easily.

## Tests

Offline tests verify the cleaning, summary, chart, and CSV pipeline on
synthetic OHLCV data (no network required):

```bash
python tests/test_pipeline.py
# or, if you have pytest installed:
pytest
```

## How to read a candlestick

Each bar summarizes one trading day:

- The thin line ("wick") shows the day's full high-to-low range.
- The thick body spans `open` to `close`.
- Green (filled up) = close above open. Red (filled down) = close below open.

A long upper wick with a small body means the price rallied intraday but
gave most of it back. A long lower wick means buyers defended a dip. Clusters
of small bodies near a prior high/low often precede breakouts or breakdowns.
