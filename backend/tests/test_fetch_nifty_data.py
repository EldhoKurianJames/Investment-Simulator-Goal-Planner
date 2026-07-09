"""
test_fetch_nifty_data.py
------------------------
Unit tests for fetch_nifty_data.py (Phase 2 data layer).

Tests use local fixtures only — no network calls are made.
"""

import sys
import os
import tempfile
from pathlib import Path

import pandas as pd
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fetch_nifty_data import (
    _clean_and_resample,
    read_from_csv,
    get_monthly_returns,
    get_data_summary,
    load_nifty_data,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_daily_df(n_days: int = 365, start: str = "2020-01-01", base_price: float = 12000.0) -> pd.DataFrame:
    """Create a synthetic daily DataFrame mimicking raw yfinance output."""
    dates = pd.date_range(start=start, periods=n_days, freq="B")  # business days
    prices = base_price + np.arange(n_days) * 10.0  # linearly rising prices
    return pd.DataFrame({"Close": prices}, index=dates)


# ---------------------------------------------------------------------------
# Tests for _clean_and_resample
# ---------------------------------------------------------------------------

class TestCleanAndResample:

    def test_produces_monthly_index(self):
        """Resampled output must have a month-end DatetimeIndex."""
        df = make_daily_df(365)
        monthly = _clean_and_resample(df)
        # All index dates should be the last day of their respective month
        assert isinstance(monthly.index, pd.DatetimeIndex)
        for ts in monthly.index:
            assert ts == ts + pd.offsets.MonthEnd(0), f"{ts} is not a month-end date"

    def test_drops_zero_prices(self):
        """Rows with Close == 0 should be removed before resampling."""
        df = make_daily_df(60)
        df.iloc[10]["Close"]  # just read — now actually set a zero
        df = df.copy()
        df.loc[df.index[10], "Close"] = 0.0
        monthly = _clean_and_resample(df)
        assert (monthly["Close"] > 0).all()

    def test_drops_nan_prices(self):
        """Rows with NaN Close should be removed."""
        df = make_daily_df(60)
        df.loc[df.index[5], "Close"] = float("nan")
        monthly = _clean_and_resample(df)
        assert not monthly["Close"].isna().any()

    def test_output_has_close_column(self):
        df = make_daily_df(90)
        monthly = _clean_and_resample(df)
        assert "Close" in monthly.columns

    def test_monthly_count_approx(self):
        """~12 months of business-day data should produce ~12 monthly rows.
        252 business days ≈ 1 calendar year."""
        df = make_daily_df(252)  # ~1 year of trading days
        monthly = _clean_and_resample(df)
        assert 11 <= len(monthly) <= 13


# ---------------------------------------------------------------------------
# Tests for read_from_csv
# ---------------------------------------------------------------------------

class TestReadFromCsv:

    def test_reads_valid_csv(self, tmp_path):
        """A well-formed CSV with Date index and Close column should load cleanly."""
        csv_file = tmp_path / "nifty.csv"
        csv_file.write_text(
            "Date,Close\n"
            "2020-01-31,12000.00\n"
            "2020-02-29,11500.00\n"
            "2020-03-31,8500.00\n"
        )
        df = read_from_csv(csv_file)
        assert isinstance(df.index, pd.DatetimeIndex)
        assert "Close" in df.columns
        assert len(df) == 3

    def test_accepts_lowercase_close_column(self, tmp_path):
        """Column named 'close' (lowercase) should be normalised to 'Close'."""
        csv_file = tmp_path / "nifty_lower.csv"
        csv_file.write_text("Date,close\n2020-01-31,12000.00\n")
        df = read_from_csv(csv_file)
        assert "Close" in df.columns

    def test_file_not_found_raises(self):
        with pytest.raises(FileNotFoundError):
            read_from_csv("/nonexistent/path/file.csv")

    def test_missing_close_column_raises(self, tmp_path):
        """CSV without a recognisable price column should raise ValueError."""
        csv_file = tmp_path / "bad.csv"
        csv_file.write_text("Date,Volume\n2020-01-31,1000000\n")
        with pytest.raises(ValueError, match="No 'Close' column"):
            read_from_csv(csv_file)


# ---------------------------------------------------------------------------
# Tests for get_monthly_returns
# ---------------------------------------------------------------------------

class TestGetMonthlyReturns:

    def test_length_is_n_minus_1(self):
        """Returns list should be one shorter than the input (first row dropped)."""
        df = make_daily_df(365)
        monthly = _clean_and_resample(df)
        returns = get_monthly_returns(monthly)
        assert len(returns) == len(monthly) - 1

    def test_flat_price_returns_zero(self):
        """Constant price series should produce all-zero returns."""
        dates = pd.date_range("2020-01-31", periods=12, freq="ME")
        df = pd.DataFrame({"Close": [10000.0] * 12}, index=dates)
        returns = get_monthly_returns(df)
        assert all(abs(r) < 1e-9 for r in returns)

    def test_doubling_price_returns_100pct(self):
        """Price doubling in one month = 100 % return."""
        dates = pd.date_range("2020-01-31", periods=2, freq="ME")
        df = pd.DataFrame({"Close": [10000.0, 20000.0]}, index=dates)
        returns = get_monthly_returns(df)
        assert len(returns) == 1
        assert abs(returns[0] - 1.0) < 1e-9  # 100 % = 1.0 as decimal

    def test_returns_are_decimals_not_pct(self):
        """Returns must be decimals (e.g. 0.05, not 5.0)."""
        dates = pd.date_range("2020-01-31", periods=13, freq="ME")
        prices = [10000.0 * (1.01 ** i) for i in range(13)]  # 1 % per month
        df = pd.DataFrame({"Close": prices}, index=dates)
        returns = get_monthly_returns(df)
        assert all(0.005 < r < 0.02 for r in returns)  # all near 1 %


# ---------------------------------------------------------------------------
# Tests for get_data_summary
# ---------------------------------------------------------------------------

class TestGetDataSummary:

    def _make_monthly_df(self, n: int = 24) -> pd.DataFrame:
        dates = pd.date_range("2020-01-31", periods=n, freq="ME")
        prices = [10000.0 * (1.01 ** i) for i in range(n)]
        return pd.DataFrame({"Close": prices}, index=dates)

    def test_summary_has_required_keys(self):
        df = self._make_monthly_df()
        summary = get_data_summary(df)
        assert "total_months" in summary
        assert "date_range" in summary
        assert "price_range" in summary
        assert "return_stats" in summary

    def test_total_months_correct(self):
        df = self._make_monthly_df(36)
        summary = get_data_summary(df)
        assert summary["total_months"] == 36

    def test_latest_price_is_last_row(self):
        df = self._make_monthly_df(12)
        summary = get_data_summary(df)
        assert abs(summary["price_range"]["latest"] - float(df["Close"].iloc[-1])) < 0.01

    def test_mean_monthly_return_positive_for_rising_market(self):
        df = self._make_monthly_df(24)  # 1 % growth per month
        summary = get_data_summary(df)
        assert summary["return_stats"]["mean_monthly_return_pct"] > 0


# ---------------------------------------------------------------------------
# Tests for load_nifty_data (cache behaviour)
# ---------------------------------------------------------------------------

class TestLoadNiftyDataCache:

    def test_cache_round_trip(self, tmp_path):
        """Data saved to parquet and reloaded should be identical."""
        # Create a small monthly DataFrame
        dates = pd.date_range("2020-01-31", periods=6, freq="ME")
        df_original = pd.DataFrame({"Close": [12000.0, 11500.0, 8500.0, 9500.0, 10500.0, 11000.0]}, index=dates)

        cache_file = tmp_path / "test_cache.parquet"
        df_original.to_parquet(cache_file, engine="pyarrow", index=True)

        # Load via load_nifty_data using the cache
        df_loaded = load_nifty_data(cache_path=cache_file)

        assert len(df_loaded) == len(df_original)
        assert list(df_loaded["Close"]) == pytest.approx(list(df_original["Close"]), abs=0.01)

    def test_csv_source_bypasses_cache(self, tmp_path):
        """When csv_path is given, data should come from CSV not the cache."""
        csv_file = tmp_path / "nifty.csv"
        csv_file.write_text(
            "Date,Close\n"
            "2020-01-31,12000.00\n"
            "2020-02-29,11500.00\n"
        )
        cache_file = tmp_path / "cache.parquet"
        df = load_nifty_data(cache_path=cache_file, csv_path=csv_file)

        assert len(df) == 2
        assert cache_file.exists()  # cache should be written
