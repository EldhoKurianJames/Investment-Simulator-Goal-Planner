"""
test_sip_engine.py
------------------
Pytest unit tests for sip_engine.py.

Each test uses manually-verifiable inputs so the expected values can be
derived by hand, making them suitable for interview walkthroughs.
"""

import sys
import os
import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

# Allow running tests from project root or backend/ directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sip_engine import (
    calculate_xirr,
    calculate_sip_returns,
    calculate_lumpsum_returns,
    monte_carlo_projection,
    goal_based_planner,
)


# ---------------------------------------------------------------------------
# Shared fixture: a simple flat-price Nifty DataFrame
# ---------------------------------------------------------------------------

def make_nifty_df(prices: list, start: str = "2020-01-01", freq: str = "MS") -> pd.DataFrame:
    """
    Build a minimal nifty_data DataFrame for testing.
    freq='MS' = Month Start frequency.
    """
    dates = pd.date_range(start=start, periods=len(prices), freq=freq)
    return pd.DataFrame({"Close": prices}, index=dates)


# ---------------------------------------------------------------------------
# 1. Tests for calculate_xirr
# ---------------------------------------------------------------------------

class TestCalculateXirr:

    def test_single_year_10_pct(self):
        """
        Invest ₹1 000 today, receive ₹1 100 after exactly 365 days.
        NPV(r) = -1000/(1+r)^0 + 1100/(1+r)^1 = 0  →  r = 0.10  (10 %)

        NOTE: We use 2021-01-01 → 2022-01-01 (2021 is NOT a leap year = exactly 365 days)
        so that d_1/365 = 1.0 exactly, giving a clean 10 % solution.
        """
        cashflows = [
            (date(2021, 1, 1), -1_000),
            (date(2022, 1, 1),  1_100),
        ]
        result = calculate_xirr(cashflows)
        assert abs(result - 0.10) < 1e-6, f"Expected 10 %, got {result:.6f}"

    def test_flat_market_sip_zero_return(self):
        """
        Invest ₹1 000/month for 12 months at a constant price.
        Total invested = ₹12 000, redeemed = ₹12 000 → XIRR ≈ 0 %.

        At rate=0: NPV = -1000×12 + 12000 = 0  ✓
        """
        cf = [(date(2020, m, 1), -1_000) for m in range(1, 13)]
        cf.append((date(2021, 1, 1), 12_000))  # redeem full amount
        result = calculate_xirr(cf)
        assert abs(result) < 1e-4, f"Expected ~0 %, got {result:.6f}"

    def test_empty_cashflows_raises(self):
        with pytest.raises(ValueError, match="empty"):
            calculate_xirr([])

    def test_two_year_return(self):
        """
        Invest ₹10 000, receive ₹12 544 after 2 years.
        CAGR = (12544/10000)^(1/2) - 1 = 1.1200 - 1 = 12.00 %
        XIRR for single lumpsum equals CAGR.
        """
        cashflows = [
            (date(2020, 1, 1), -10_000),
            (date(2022, 1, 1),  12_544),
        ]
        result = calculate_xirr(cashflows)
        # 12 % p.a. expected; 12544 = 10000 × 1.12²
        assert abs(result - 0.12) < 0.001, f"Expected ~12 %, got {result:.4f}"


# ---------------------------------------------------------------------------
# 2. Tests for calculate_sip_returns
# ---------------------------------------------------------------------------

class TestCalculateSipReturns:

    def test_flat_market_zero_return(self):
        """
        In a flat market (constant price), total corpus = total invested.
        Absolute return = 0 %, XIRR ≈ 0 %.
        """
        prices = [10_000] * 13  # 13 months of flat price
        nifty = make_nifty_df(prices)

        result = calculate_sip_returns(
            monthly_investment=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2020, 12, 1),
            nifty_data=nifty,
        )

        assert result["total_invested"] == pytest.approx(120_000, abs=1)
        assert result["final_corpus"] == pytest.approx(120_000, abs=1)
        assert result["absolute_returns"] == pytest.approx(0.0, abs=0.01)
        assert abs(result["xirr"]) < 0.1  # XIRR very close to 0 %

    def test_rising_market_positive_return(self):
        """
        In a bull market, corpus > invested → positive absolute return and XIRR.
        """
        # Price doubles from 10 000 to 20 000 over 12 months
        prices = [10_000 + i * 909 for i in range(13)]  # ~10k → ~19.9k
        nifty = make_nifty_df(prices)

        result = calculate_sip_returns(
            monthly_investment=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2020, 12, 1),
            nifty_data=nifty,
        )

        assert result["final_corpus"] > result["total_invested"]
        assert result["absolute_returns"] > 0
        assert result["xirr"] > 0

    def test_step_up_increases_corpus(self):
        """
        A 10 % step-up SIP should produce a larger corpus than a flat SIP
        (same starting amount, same market, same period).
        """
        prices = [10_000] * 30
        nifty = make_nifty_df(prices, freq="MS")

        flat = calculate_sip_returns(
            monthly_investment=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2022, 5, 1),
            nifty_data=nifty,
            step_up_percent=0,
        )
        stepped = calculate_sip_returns(
            monthly_investment=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2022, 5, 1),
            nifty_data=nifty,
            step_up_percent=10,
        )

        assert stepped["total_invested"] > flat["total_invested"]
        assert stepped["final_corpus"] > flat["final_corpus"]

    def test_monthly_data_length_matches_months(self):
        """monthly_data list should have one entry per investment date."""
        prices = [10_000] * 7
        nifty = make_nifty_df(prices)

        result = calculate_sip_returns(
            monthly_investment=5_000,
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            nifty_data=nifty,
        )
        assert len(result["monthly_data"]) == 6

    def test_invalid_inputs_raise(self):
        prices = [10_000] * 5
        nifty = make_nifty_df(prices)

        with pytest.raises(ValueError):
            calculate_sip_returns(-100, date(2020, 1, 1), date(2020, 6, 1), nifty)

        with pytest.raises(ValueError):
            calculate_sip_returns(1_000, date(2020, 6, 1), date(2020, 1, 1), nifty)


# ---------------------------------------------------------------------------
# 3. Tests for calculate_lumpsum_returns
# ---------------------------------------------------------------------------

class TestCalculateLumpsumReturns:

    def test_known_cagr_12pct(self):
        """
        Invest ₹10 000 when price = 10 000.
        After 2 years price = 12 544  (= 10 000 × 1.12²).
        Expected CAGR = 12 %, absolute return = 25.44 %.
        """
        # 2 years of monthly data; first price = 10 000, last = 12 544
        n = 25
        prices = [10_000 + i * (12_544 - 10_000) // (n - 1) for i in range(n)]
        prices[-1] = 12_544  # ensure exact end price
        nifty = make_nifty_df(prices)

        result = calculate_lumpsum_returns(
            amount=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2022, 1, 1),
            nifty_data=nifty,
        )

        assert result["start_price"] == pytest.approx(10_000, abs=1)
        assert result["end_price"] == pytest.approx(12_544, abs=1)
        assert result["cagr"] == pytest.approx(12.0, abs=0.1)
        assert result["absolute_returns"] == pytest.approx(25.44, abs=0.1)

    def test_xirr_equals_cagr_for_lumpsum(self):
        """For a single lumpsum, XIRR must equal CAGR (same cashflow structure)."""
        prices = [10_000, 10_000, 15_000]
        nifty = make_nifty_df(prices, freq="YS")  # yearly start

        result = calculate_lumpsum_returns(
            amount=10_000,
            start_date=date(2020, 1, 1),
            end_date=date(2022, 1, 1),
            nifty_data=nifty,
        )

        # CAGR uses 365.25-day year convention; XIRR uses 365 days.
        # For a 2-year hold with a leap year in the span (730 or 731 days),
        # this causes a small but expected ~0.02 pp divergence.
        assert abs(result["cagr"] - result["xirr"]) < 0.05

    def test_flat_price_zero_return(self):
        prices = [12_000] * 25
        nifty = make_nifty_df(prices)

        result = calculate_lumpsum_returns(
            amount=50_000,
            start_date=date(2020, 1, 1),
            end_date=date(2021, 12, 1),
            nifty_data=nifty,
        )

        assert result["absolute_returns"] == pytest.approx(0.0, abs=0.01)
        assert abs(result["cagr"]) < 0.01

    def test_invalid_inputs_raise(self):
        prices = [10_000] * 5
        nifty = make_nifty_df(prices)

        with pytest.raises(ValueError):
            calculate_lumpsum_returns(-1, date(2020, 1, 1), date(2021, 1, 1), nifty)

        with pytest.raises(ValueError):
            calculate_lumpsum_returns(10_000, date(2021, 1, 1), date(2020, 1, 1), nifty)


# ---------------------------------------------------------------------------
# 4. Tests for monte_carlo_projection
# ---------------------------------------------------------------------------

class TestMonteCarloProjection:

    def _make_historical_returns(self, mean: float = 0.01, std: float = 0.05, n: int = 240):
        """Generate deterministic-ish returns for reproducible tests."""
        np.random.seed(42)
        return np.random.normal(mean, std, n).tolist()

    def test_percentile_ordering(self):
        """p90 >= p50 >= p10 must always hold for all years."""
        hist = self._make_historical_returns()
        np.random.seed(0)

        result = monte_carlo_projection(
            monthly_investment=10_000,
            years=10,
            historical_returns=hist,
            num_simulations=500,
        )

        yd = result["yearly_data"]
        for y in range(10):
            assert yd["p90"][y] >= yd["p50"][y], f"Year {y+1}: p90 < p50"
            assert yd["p50"][y] >= yd["p10"][y], f"Year {y+1}: p50 < p10"

    def test_corpus_positive(self):
        """All percentile final corpus values must be positive."""
        hist = self._make_historical_returns()
        np.random.seed(1)

        result = monte_carlo_projection(10_000, 5, hist, num_simulations=200)

        fc = result["final_corpus"]
        assert fc["p10"] > 0
        assert fc["p50"] > 0
        assert fc["p90"] > 0

    def test_total_invested_correct(self):
        """total_invested = monthly_investment × years × 12."""
        hist = self._make_historical_returns()
        result = monte_carlo_projection(5_000, 10, hist, num_simulations=100)

        assert result["total_invested"] == pytest.approx(5_000 * 10 * 12, abs=1)

    def test_yearly_data_length(self):
        """yearly_data lists should have exactly `years` entries."""
        hist = self._make_historical_returns()
        result = monte_carlo_projection(1_000, 15, hist, num_simulations=100)

        assert len(result["yearly_data"]["years"]) == 15
        assert len(result["yearly_data"]["p50"]) == 15

    def test_distribution_params_captured(self):
        """Returned μ and σ should reflect the historical series passed in."""
        hist = [0.01] * 12 + [0.02] * 12  # known mean ≈ 0.015
        result = monte_carlo_projection(1_000, 1, hist, num_simulations=50)

        mu = result["distribution_params"]["mean_monthly_return_pct"]
        assert abs(mu - 1.5) < 0.01  # 1.5 %

    def test_too_few_historical_returns_raises(self):
        with pytest.raises(ValueError):
            monte_carlo_projection(1_000, 5, [0.01] * 6)


# ---------------------------------------------------------------------------
# 5. Tests for goal_based_planner
# ---------------------------------------------------------------------------

class TestGoalBasedPlanner:

    def test_round_trip_fv(self):
        """
        Verify PMT formula correctness: investing the computed SIP for
        the specified years at the specified rate must reproduce the target.

        FV = PMT × ((1+r)^n – 1) / r
        """
        result = goal_based_planner(
            target_amount=1_000_000,
            years=10,
            expected_return_rate=12.0,
            inflation_rate=0.0,
        )

        pmt = result["nominal"]["required_monthly_sip"]
        r = (12.0 / 100.0) / 12.0  # monthly rate
        n = 10 * 12                 # total months
        fv = pmt * ((1 + r) ** n - 1) / r

        # The FV of the SIP should equal the target within ₹2.
        # A small residual (< ₹2) is expected because required_monthly_sip
        # is rounded to 2 decimal places before being returned.
        assert abs(fv - 1_000_000) < 2.0, f"FV={fv:.2f} != 1 000 000"

    def test_inflation_adjusted_target_larger(self):
        """
        Inflation-adjusted target > nominal target when inflation_rate > 0.
        More SIP is needed to beat inflation.
        """
        result = goal_based_planner(
            target_amount=5_000_000,
            years=15,
            expected_return_rate=12.0,
            inflation_rate=6.0,
        )

        assert result["inflation_adjusted"]["target_amount"] > result["nominal"]["target_amount"]
        assert (
            result["inflation_adjusted"]["required_monthly_sip"]
            > result["nominal"]["required_monthly_sip"]
        )

    def test_zero_inflation_targets_match(self):
        """With inflation_rate=0, both targets should be identical."""
        result = goal_based_planner(
            target_amount=2_000_000,
            years=10,
            expected_return_rate=10.0,
            inflation_rate=0.0,
        )

        assert result["nominal"]["target_amount"] == pytest.approx(
            result["inflation_adjusted"]["target_amount"], abs=1
        )

    def test_longer_horizon_lower_sip(self):
        """More years → lower required monthly SIP for same target and rate."""
        r10 = goal_based_planner(1_000_000, 10, 12.0)["nominal"]["required_monthly_sip"]
        r20 = goal_based_planner(1_000_000, 20, 12.0)["nominal"]["required_monthly_sip"]

        assert r20 < r10, "Longer horizon should require lower monthly SIP"

    def test_known_sip_value(self):
        """
        Manual check: ₹10 L target, 10 years, 12 % p.a.
        r = 0.01, n = 120
        PMT = 1 000 000 × 0.01 / ((1.01)^120 – 1) ≈ ₹4 347
        """
        result = goal_based_planner(
            target_amount=1_000_000,
            years=10,
            expected_return_rate=12.0,
            inflation_rate=0.0,
        )

        sip = result["nominal"]["required_monthly_sip"]
        assert abs(sip - 4_347) < 5, f"Expected ~₹4347, got ₹{sip:.2f}"

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError):
            goal_based_planner(-1_000, 10, 12.0)

        with pytest.raises(ValueError):
            goal_based_planner(1_000_000, 0, 12.0)

        with pytest.raises(ValueError):
            goal_based_planner(1_000_000, 10, 0.0)
