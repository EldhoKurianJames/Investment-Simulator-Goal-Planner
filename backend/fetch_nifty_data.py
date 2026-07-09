"""
fetch_nifty_data.py
-------------------
Data layer for the Nifty SIP Simulator.

Responsibilities:
    1. Fetch historical Nifty 50 (^NSEI) data from yfinance OR load from a
       user-supplied CSV file.
    2. Clean the raw data (drop nulls, validate dates, ensure monotonic index).
    3. Resample to MONTHLY granularity — last available trading day of each month.
    4. Cache the clean monthly DataFrame as a Parquet file so subsequent runs
       don't need a network call.

Public API (used by the FastAPI layer in Phase 3):
    load_nifty_data(...)  →  pd.DataFrame  (DatetimeIndex, single 'Close' column)
    get_monthly_returns(df)  →  List[float]  (for Monte Carlo)

Cache location: backend/data/nifty_monthly.parquet
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, date
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# Root of the backend folder (same directory as this file)
BACKEND_DIR = Path(__file__).parent
DATA_DIR = BACKEND_DIR / "data"
DEFAULT_CACHE_PATH = DATA_DIR / "nifty_monthly.parquet"

# ---------------------------------------------------------------------------
# 1. Fetch from yfinance
# ---------------------------------------------------------------------------

def fetch_from_yfinance(
    start_date: str = "2000-01-01",
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """
    Download historical daily Nifty 50 data from Yahoo Finance.

    Ticker : ^NSEI  (NSE Nifty 50 index)
    Fields  : Only 'Close' price is retained.

    Args:
        start_date : ISO date string, default "2000-01-01".
        end_date   : ISO date string, default today.

    Returns:
        Raw daily DataFrame with DatetimeIndex and 'Close' column.

    Raises:
        RuntimeError: If yfinance returns empty data (network issue or bad ticker).
    """
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ImportError("yfinance is not installed. Run: pip install yfinance") from exc

    if end_date is None:
        end_date = datetime.today().strftime("%Y-%m-%d")

    logger.info("Fetching ^NSEI from Yahoo Finance (%s → %s)…", start_date, end_date)

    # auto_adjust=True adjusts for splits/dividends so Close reflects true index value
    ticker = yf.Ticker("^NSEI")
    df = ticker.history(start=start_date, end=end_date, auto_adjust=True)

    if df.empty:
        raise RuntimeError(
            "yfinance returned no data for ^NSEI. "
            "Check your internet connection or try a different date range."
        )

    # Keep only the Close column; drop everything else (Open, High, Low, Volume, etc.)
    df = df[["Close"]].copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)  # strip timezone info
    df.index.name = "Date"

    logger.info("Fetched %d daily rows from Yahoo Finance.", len(df))
    return df


# ---------------------------------------------------------------------------
# 2. Load from CSV
# ---------------------------------------------------------------------------

def read_from_csv(csv_path: str | Path) -> pd.DataFrame:
    """
    Load Nifty 50 historical data from a user-supplied CSV file.

    Expected CSV format (flexible column detection):
        - One column containing dates  → auto-detected via pandas date parsing
        - One column named 'Close', 'close', 'Closing', or 'Price'

    The file may be daily or monthly; it will be resampled downstream.

    Args:
        csv_path : Path to the CSV file.

    Returns:
        Raw DataFrame with DatetimeIndex and 'Close' column.

    Raises:
        FileNotFoundError : If the file doesn't exist.
        ValueError        : If no recognisable date or close price column is found.
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    logger.info("Reading CSV from %s", csv_path)

    # Try to parse the index as dates; if that fails, look for a date column
    df = pd.read_csv(csv_path, index_col=0, parse_dates=True)

    # Validate that the index is actually a DatetimeIndex
    if not isinstance(df.index, pd.DatetimeIndex):
        raise ValueError(
            "Could not parse the first column as dates. "
            "Ensure the first column contains date values (e.g. '2020-01-31')."
        )

    # Normalise column name to 'Close'
    col_map = {c: "Close" for c in df.columns if c.lower() in ("close", "closing", "price", "adj close")}
    if not col_map:
        raise ValueError(
            f"No 'Close' column found. Available columns: {list(df.columns)}. "
            "Rename the price column to 'Close' in your CSV."
        )
    df = df.rename(columns=col_map)[["Close"]].copy()
    df.index.name = "Date"
    df.index = df.index.tz_localize(None)  # strip timezone if present

    logger.info("Loaded %d rows from CSV.", len(df))
    return df


# ---------------------------------------------------------------------------
# 3. Clean & resample to monthly
# ---------------------------------------------------------------------------

def _clean_and_resample(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean raw daily (or mixed-frequency) Nifty data and resample to monthly.

    Steps:
        1. Drop rows where Close is NaN or zero (bad data points).
        2. Sort by date ascending.
        3. Remove duplicate dates (keep last, matching Yahoo Finance behaviour).
        4. Resample to month-end frequency → take the LAST available Close
           price of each calendar month (the actual last trading day's close).

    Args:
        df : Raw DataFrame with DatetimeIndex and 'Close' column.

    Returns:
        Clean monthly DataFrame (DatetimeIndex at month-end, 'Close' column).
    """
    df = df.copy()

    # Drop zero or negative prices (data errors)
    df = df[df["Close"] > 0]

    # Drop NaN close prices
    df = df.dropna(subset=["Close"])

    # Sort chronologically
    df = df.sort_index()

    # Remove any duplicate timestamps (keep the last entry for each date)
    df = df[~df.index.duplicated(keep="last")]

    # Resample: 'ME' = Month End (last calendar day of each month).
    # .last() picks the last available trading day within each month.
    monthly = df.resample("ME").last()

    # Drop any months that ended up NaN (e.g. entire month had no trading data)
    monthly = monthly.dropna(subset=["Close"])

    logger.info(
        "After resampling: %d monthly rows from %s to %s.",
        len(monthly),
        monthly.index.min().date(),
        monthly.index.max().date(),
    )
    return monthly


# ---------------------------------------------------------------------------
# 4. Cache: save / load Parquet
# ---------------------------------------------------------------------------

def _save_to_parquet(df: pd.DataFrame, path: Path) -> None:
    """Persist the clean monthly DataFrame to a Parquet file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", index=True)
    logger.info("Saved %d monthly rows to cache: %s", len(df), path)


def _load_from_parquet(path: Path) -> pd.DataFrame:
    """Load the cached monthly DataFrame from a Parquet file."""
    df = pd.read_parquet(path, engine="pyarrow")
    df.index = pd.to_datetime(df.index).tz_localize(None)
    logger.info("Loaded %d monthly rows from cache: %s", len(df), path)
    return df


# ---------------------------------------------------------------------------
# 5. Main public entry point
# ---------------------------------------------------------------------------

def load_nifty_data(
    cache_path: str | Path = DEFAULT_CACHE_PATH,
    csv_path: Optional[str | Path] = None,
    force_refresh: bool = False,
    start_date: str = "2000-01-01",
) -> pd.DataFrame:
    """
    Load clean monthly Nifty 50 data. Uses a local Parquet cache to avoid
    repeated network calls; refreshes from yfinance when the cache is absent
    or `force_refresh=True`.

    Priority order:
        1. If `csv_path` is given → read from CSV (always; ignores cache).
        2. If cache exists AND not force_refresh → return cached data.
        3. Otherwise → fetch from yfinance and update the cache.

    Args:
        cache_path    : Path to the Parquet cache file.
        csv_path      : Optional path to a user-supplied CSV file.
        force_refresh : If True, re-fetch from yfinance even if cache exists.
        start_date    : Earliest date to fetch (used only for yfinance).

    Returns:
        pd.DataFrame with:
            - DatetimeIndex (month-end dates, timezone-naive)
            - Single 'Close' column (float, Nifty 50 monthly closing price)
    """
    cache_path = Path(cache_path)

    # --- Source: CSV (user-supplied) ---
    if csv_path is not None:
        raw = read_from_csv(csv_path)
        monthly = _clean_and_resample(raw)
        _save_to_parquet(monthly, cache_path)
        return monthly

    # --- Source: Cache (fast path) ---
    if cache_path.exists() and not force_refresh:
        logger.info("Cache hit — loading from %s", cache_path)
        return _load_from_parquet(cache_path)

    # --- Source: yfinance (network fetch) ---
    raw = fetch_from_yfinance(start_date=start_date)
    monthly = _clean_and_resample(raw)
    _save_to_parquet(monthly, cache_path)
    return monthly


# ---------------------------------------------------------------------------
# 6. Derived helpers used by sip_engine
# ---------------------------------------------------------------------------

def get_monthly_returns(df: pd.DataFrame) -> list[float]:
    """
    Compute month-over-month percentage returns from the monthly Close series.

    Formula:  return_t = (Close_t / Close_{t-1}) - 1

    The first row is dropped (no previous month to compare against).

    Args:
        df : Monthly DataFrame from load_nifty_data().

    Returns:
        List of monthly returns as decimals (e.g. 0.032 = +3.2 %).
    """
    returns = df["Close"].pct_change().dropna()
    return returns.tolist()


def get_data_summary(df: pd.DataFrame) -> dict:
    """
    Return a human-readable summary of the loaded Nifty dataset.
    Useful for the /api/nifty-data endpoint in Phase 3.
    """
    returns = get_monthly_returns(df)
    ann_returns = [(1 + r) ** 12 - 1 for r in returns]  # annualised each month's return

    return {
        "total_months": len(df),
        "date_range": {
            "start": df.index.min().date().isoformat(),
            "end": df.index.max().date().isoformat(),
        },
        "price_range": {
            "min": round(float(df["Close"].min()), 2),
            "max": round(float(df["Close"].max()), 2),
            "latest": round(float(df["Close"].iloc[-1]), 2),
        },
        "return_stats": {
            "mean_monthly_return_pct": round(float(np.mean(returns)) * 100, 4),
            "std_monthly_return_pct": round(float(np.std(returns, ddof=1)) * 100, 4),
            "best_month_pct": round(float(max(returns)) * 100, 2),
            "worst_month_pct": round(float(min(returns)) * 100, 2),
            "mean_annual_return_pct": round(float(np.mean(ann_returns)) * 100, 2),
        },
    }


# ---------------------------------------------------------------------------
# CLI: run directly to fetch and cache data
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Fetch and cache Nifty 50 monthly data.")
    parser.add_argument("--csv", type=str, default=None, help="Path to a CSV file to load instead of yfinance.")
    parser.add_argument("--refresh", action="store_true", help="Force re-fetch from yfinance even if cache exists.")
    parser.add_argument("--start", type=str, default="2000-01-01", help="Start date for yfinance fetch.")
    args = parser.parse_args()

    df = load_nifty_data(csv_path=args.csv, force_refresh=args.refresh, start_date=args.start)

    summary = get_data_summary(df)
    print("\n=== Nifty 50 Monthly Data Summary ===")
    print(f"  Date range   : {summary['date_range']['start']}  to  {summary['date_range']['end']}")
    print(f"  Total months : {summary['total_months']}")
    print(f"  Price range  : Rs.{summary['price_range']['min']:,.2f}  to  Rs.{summary['price_range']['max']:,.2f}")
    print(f"  Latest close : Rs.{summary['price_range']['latest']:,.2f}")
    print(f"  Mean monthly return : {summary['return_stats']['mean_monthly_return_pct']:.4f} %")
    print(f"  Std  monthly return : {summary['return_stats']['std_monthly_return_pct']:.4f} %")
    print(f"  Best  month  : {summary['return_stats']['best_month_pct']:.2f} %")
    print(f"  Worst month  : {summary['return_stats']['worst_month_pct']:.2f} %")
    print(f"  Mean annual return  : {summary['return_stats']['mean_annual_return_pct']:.2f} %")
    print(f"\nCache saved to: {DEFAULT_CACHE_PATH}")
