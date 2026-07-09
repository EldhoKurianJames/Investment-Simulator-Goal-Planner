"""
sip_engine.py
-------------
Core financial calculation engine for the Nifty SIP Simulator & Goal Planner.

All functions are PURE (stateless, no I/O, no side effects) — designed for
independent testability and reuse from any API layer.

Financial formulas are explained inline so each function can be discussed in
an interview without needing external references.

Functions:
    calculate_xirr          – XIRR via Newton-Raphson
    calculate_sip_returns   – SIP simulation with optional annual step-up
    calculate_lumpsum_returns – Lumpsum investment simulation
    monte_carlo_projection  – Future projection via Monte Carlo sampling
    goal_based_planner      – Required monthly SIP for a financial goal
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from datetime import date
from dateutil.relativedelta import relativedelta
from typing import Any, Dict, List, Tuple


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _get_nearest_price(nifty_data: pd.DataFrame, target_date: date) -> float:
    """
    Return the 'Close' price from nifty_data nearest to target_date.

    nifty_data must have:
        - A pd.DatetimeIndex (sorted)
        - A 'Close' column of float prices

    Uses pandas 'nearest' index lookup so weekends / market holidays are
    handled gracefully — the closest available trading day is used instead.
    """
    target_ts = pd.Timestamp(target_date)
    # get_indexer with method='nearest' returns the positional index of the
    # closest timestamp in the index to each query timestamp.
    pos = nifty_data.index.get_indexer([target_ts], method="nearest")[0]
    return float(nifty_data["Close"].iloc[pos])


# ---------------------------------------------------------------------------
# 1. XIRR – Extended Internal Rate of Return
# ---------------------------------------------------------------------------

def calculate_xirr(
    cashflows: List[Tuple[date, float]],
    guess: float = 0.10,
) -> float:
    """
    Calculate XIRR using the Newton-Raphson root-finding method.

    XIRR finds the annual rate `r` such that the Net Present Value of all
    cashflows (discounted to the date of the first cashflow) equals zero:

        NPV(r) = Σ  CF_i / (1 + r)^(d_i / 365)  =  0

    where  d_i  = (date_i – date_0).days  (days from the first cashflow).

    Newton-Raphson iteration:
        r_{k+1} = r_k  –  NPV(r_k) / NPV'(r_k)

    Derivative of NPV with respect to r:
        NPV'(r) = Σ  –(d_i/365) × CF_i / (1+r)^(d_i/365 + 1)

    Conventions:
        • Outflows (investments) → NEGATIVE amounts
        • Inflows  (redemptions) → POSITIVE amounts

    Args:
        cashflows : List of (date, amount) tuples.
        guess     : Starting rate for iteration (default 10 % p.a.).

    Returns:
        XIRR as a decimal  (e.g. 0.1524  ≡  15.24 % p.a.)

    Raises:
        ValueError : If cashflows is empty.
    """
    if not cashflows:
        raise ValueError("cashflows list cannot be empty")

    t0 = cashflows[0][0]  # reference date (day 0)

    def _npv(rate: float) -> float:
        total = 0.0
        for cf_date, amount in cashflows:
            days = (cf_date - t0).days
            total += amount / (1.0 + rate) ** (days / 365.0)
        return total

    def _npv_prime(rate: float) -> float:
        """First derivative of NPV with respect to rate."""
        total = 0.0
        for cf_date, amount in cashflows:
            days = (cf_date - t0).days
            exp = days / 365.0
            # d/dr [ CF / (1+r)^exp ]  =  –exp × CF / (1+r)^(exp+1)
            total += -exp * amount / (1.0 + rate) ** (exp + 1.0)
        return total

    rate = guess
    MAX_ITER = 1_000
    TOLERANCE = 1e-8

    for _ in range(MAX_ITER):
        npv_val = _npv(rate)
        deriv = _npv_prime(rate)

        if abs(deriv) < 1e-12:
            break  # Flat derivative — cannot continue safely

        rate_new = rate - npv_val / deriv

        if abs(rate_new - rate) < TOLERANCE:
            return rate_new

        rate = rate_new

    return rate  # Best estimate when tolerance not fully met


# ---------------------------------------------------------------------------
# 2. SIP Returns Calculator
# ---------------------------------------------------------------------------

def calculate_sip_returns(
    monthly_investment: float,
    start_date: date,
    end_date: date,
    nifty_data: pd.DataFrame,
    step_up_percent: float = 0.0,
) -> Dict[str, Any]:
    """
    Simulate a monthly SIP into the Nifty 50 index, with optional annual step-up.

    HOW IT WORKS (unit-accumulation method):
        Each month, the investor buys Nifty "units" at that month's price:
            units_bought = investment_this_month / price_this_month
        At redemption:
            corpus = Σ(all_units_accumulated) × end_price

    STEP-UP:
        If step_up_percent = 10, the monthly investment grows by 10% at each
        anniversary of start_date:
            Year 0  →  monthly_investment
            Year 1  →  monthly_investment × 1.10
            Year 2  →  monthly_investment × 1.10²
            ...

    METRICS:
        total_invested    – Σ all monthly deductions (₹ outflow)
        final_corpus      – total_units × end_price (₹ inflow)
        absolute_returns  – (final_corpus – total_invested) / total_invested × 100
        cagr              – (final_corpus / total_invested)^(1/years) – 1
                            ⚠ This is an approximation for SIPs; use xirr for accuracy.
        xirr              – True annualised return (Newton-Raphson, accounts for
                            the exact timing of every investment)

    Args:
        monthly_investment : Initial monthly SIP amount (₹).
        start_date         : Date of first SIP instalment.
        end_date           : Date the portfolio is evaluated / redeemed.
        nifty_data         : pd.DataFrame with DatetimeIndex and 'Close' column.
        step_up_percent    : Annual percentage increase in SIP amount (0 = no step-up).

    Returns:
        Dict with keys: total_invested, final_corpus, absolute_returns, cagr,
        xirr, total_years, monthly_data (list of dicts for charting), cashflows.
    """
    if monthly_investment <= 0:
        raise ValueError("monthly_investment must be positive")
    if start_date >= end_date:
        raise ValueError("start_date must be before end_date")
    if nifty_data is None or nifty_data.empty:
        raise ValueError("nifty_data cannot be empty")

    total_invested = 0.0
    total_units = 0.0
    cashflows: List[Tuple[date, float]] = []
    monthly_data: List[Dict] = []  # For charting corpus growth vs invested

    month_number = 0
    current_date = start_date

    while current_date <= end_date:
        # Full years elapsed since start → determines which step-up tier applies
        years_elapsed = month_number // 12

        # Apply step-up: investment grows by step_up_percent% for every full year
        current_investment = monthly_investment * (1.0 + step_up_percent / 100.0) ** years_elapsed

        # Price on (or nearest to) this investment date
        price = _get_nearest_price(nifty_data, current_date)

        # Purchase units at current price
        units_bought = current_investment / price
        total_units += units_bought
        total_invested += current_investment

        # Record as outflow (negative) for XIRR
        cashflows.append((current_date, -current_investment))

        # Mark-to-market corpus at this month's price
        current_corpus = total_units * price
        monthly_data.append(
            {
                "date": current_date.isoformat(),
                "invested": round(total_invested, 2),
                "corpus": round(current_corpus, 2),
            }
        )

        # Advance by exactly one calendar month
        month_number += 1
        current_date = start_date + relativedelta(months=month_number)

    # --- Redemption at end_date ---
    end_price = _get_nearest_price(nifty_data, end_date)
    final_corpus = total_units * end_price

    # Add final redemption as inflow (positive) for XIRR
    cashflows.append((end_date, final_corpus))

    # --- Derived metrics ---
    total_years = (end_date - start_date).days / 365.25
    absolute_returns = (final_corpus - total_invested) / total_invested * 100.0
    cagr = (final_corpus / total_invested) ** (1.0 / total_years) - 1.0
    xirr = calculate_xirr(cashflows)

    return {
        "total_invested": round(total_invested, 2),
        "final_corpus": round(final_corpus, 2),
        "absolute_returns": round(absolute_returns, 2),
        "cagr": round(cagr * 100.0, 4),   # percentage
        "xirr": round(xirr * 100.0, 4),   # percentage
        "total_years": round(total_years, 2),
        "monthly_data": monthly_data,
        "cashflows": cashflows,  # raw; useful for further analysis
    }


# ---------------------------------------------------------------------------
# 3. Lumpsum Returns Calculator
# ---------------------------------------------------------------------------

def calculate_lumpsum_returns(
    amount: float,
    start_date: date,
    end_date: date,
    nifty_data: pd.DataFrame,
) -> Dict[str, Any]:
    """
    Simulate investing a lumpsum amount on start_date and holding until end_date.

    UNIT METHOD:
        units = amount / start_price
        final_corpus = units × end_price

    METRICS:
        absolute_returns = (end_price / start_price – 1) × 100
        CAGR             = (end_price / start_price)^(1/years) – 1
        XIRR             = CAGR for a single lumpsum (one outflow, one inflow)

    Args:
        amount     : Lumpsum investment (₹).
        start_date : Date of purchase.
        end_date   : Date of redemption / valuation.
        nifty_data : pd.DataFrame with DatetimeIndex and 'Close' column.

    Returns:
        Dict with total_invested, final_corpus, absolute_returns, cagr, xirr,
        total_years, start_price, end_price.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if start_date >= end_date:
        raise ValueError("start_date must be before end_date")
    if nifty_data is None or nifty_data.empty:
        raise ValueError("nifty_data cannot be empty")

    start_price = _get_nearest_price(nifty_data, start_date)
    end_price = _get_nearest_price(nifty_data, end_date)

    units = amount / start_price
    final_corpus = units * end_price

    total_years = (end_date - start_date).days / 365.25
    absolute_returns = (final_corpus - amount) / amount * 100.0

    # CAGR = (final / initial)^(1/n) – 1
    cagr = (final_corpus / amount) ** (1.0 / total_years) - 1.0

    # XIRR for a single cashflow pair equals CAGR (verified via the NPV equation)
    cashflows = [(start_date, -amount), (end_date, final_corpus)]
    xirr = calculate_xirr(cashflows)

    return {
        "total_invested": round(amount, 2),
        "final_corpus": round(final_corpus, 2),
        "absolute_returns": round(absolute_returns, 2),
        "cagr": round(cagr * 100.0, 4),
        "xirr": round(xirr * 100.0, 4),
        "total_years": round(total_years, 2),
        "start_price": round(start_price, 2),
        "end_price": round(end_price, 2),
    }


# ---------------------------------------------------------------------------
# 4. Monte Carlo Projection
# ---------------------------------------------------------------------------

def monte_carlo_projection(
    monthly_investment: float,
    years: int,
    historical_returns: List[float],
    num_simulations: int = 1_000,
) -> Dict[str, Any]:
    """
    Project a range of possible future SIP outcomes using Monte Carlo simulation.

    Rather than assuming a fixed constant return, this function samples from the
    REAL distribution of historical monthly returns — capturing genuine market
    volatility in the projection.

    METHOD:
        1. Compute μ (mean) and σ (std dev) of historical monthly returns.
        2. For each of the `num_simulations` runs:
               corpus_0 = 0
               for each month t in [1 … years×12]:
                   r_t  ~ Normal(μ, σ)        # random monthly return
                   corpus_t = corpus_{t-1} × (1 + r_t) + monthly_investment
        3. After all runs, for every month t, compute the 10th / 50th / 90th
           percentile of corpus_t across all simulations.

    INTERPRETING THE PERCENTILE BANDS:
        p10  –  pessimistic:  only 10 % of scenarios ended worse than this
        p50  –  median:       half of scenarios above, half below
        p90  –  optimistic:   only 10 % of scenarios ended better than this

    Args:
        monthly_investment  : Monthly SIP amount (₹).
        years               : Simulation horizon (years).
        historical_returns  : List of historical monthly returns as decimals
                              (e.g. 0.015 = +1.5 %).
        num_simulations     : Number of Monte Carlo paths (default 1 000).

    Returns:
        Dict containing:
            num_simulations, years, monthly_investment, total_invested,
            distribution_params  (μ, σ used for sampling),
            final_corpus         {p10, p50, p90},
            yearly_data          {years, p10, p50, p90}  (for fan-chart plotting)
    """
    if monthly_investment <= 0:
        raise ValueError("monthly_investment must be positive")
    if years <= 0:
        raise ValueError("years must be positive")
    if len(historical_returns) < 12:
        raise ValueError("Need at least 12 months of historical returns to model distribution")

    returns_arr = np.array(historical_returns, dtype=float)
    mu = float(np.mean(returns_arr))
    sigma = float(np.std(returns_arr, ddof=1))  # sample std dev

    total_months = years * 12
    total_invested = monthly_investment * total_months

    # corpus_matrix[sim, month] = corpus value at end of that month for that simulation
    corpus_matrix = np.zeros((num_simulations, total_months), dtype=float)

    # Vectorised simulation: draw all random returns at once for efficiency
    # Shape: (num_simulations, total_months)
    all_random_returns = np.random.normal(mu, sigma, size=(num_simulations, total_months))

    for month_idx in range(total_months):
        r = all_random_returns[:, month_idx]  # vector of returns for this month
        if month_idx == 0:
            # First month: no previous corpus
            corpus_matrix[:, 0] = monthly_investment * (1.0 + r)
        else:
            # Grow existing corpus and add new investment
            corpus_matrix[:, month_idx] = (
                corpus_matrix[:, month_idx - 1] * (1.0 + r) + monthly_investment
            )

    # Percentile paths across simulations at each month
    p10_path = np.percentile(corpus_matrix, 10, axis=0)
    p50_path = np.percentile(corpus_matrix, 50, axis=0)
    p90_path = np.percentile(corpus_matrix, 90, axis=0)

    # Downsample to yearly snapshots (month 11, 23, 35, … i.e. end of each year)
    yearly_indices = [y * 12 - 1 for y in range(1, years + 1)]
    year_labels = list(range(1, years + 1))

    p10_yearly = [round(float(p10_path[i]), 2) for i in yearly_indices]
    p50_yearly = [round(float(p50_path[i]), 2) for i in yearly_indices]
    p90_yearly = [round(float(p90_path[i]), 2) for i in yearly_indices]

    return {
        "num_simulations": num_simulations,
        "years": years,
        "monthly_investment": monthly_investment,
        "total_invested": round(total_invested, 2),
        "distribution_params": {
            "mean_monthly_return_pct": round(mu * 100.0, 4),
            "std_monthly_return_pct": round(sigma * 100.0, 4),
        },
        "final_corpus": {
            "p10": round(float(p10_path[-1]), 2),
            "p50": round(float(p50_path[-1]), 2),
            "p90": round(float(p90_path[-1]), 2),
        },
        "yearly_data": {
            "years": year_labels,
            "p10": p10_yearly,
            "p50": p50_yearly,
            "p90": p90_yearly,
        },
    }


# ---------------------------------------------------------------------------
# 5. Goal-Based Planner
# ---------------------------------------------------------------------------

def goal_based_planner(
    target_amount: float,
    years: int,
    expected_return_rate: float,
    inflation_rate: float = 6.0,
) -> Dict[str, Any]:
    """
    Calculate the monthly SIP required to reach a financial goal.

    FUTURE VALUE OF AN ANNUITY (SIP):
        FV = PMT × [ ((1 + r)^n – 1) / r ]

    Solving for PMT (the required monthly investment):
        PMT = FV × r / ((1 + r)^n – 1)

    where:
        r  = monthly rate  =  (annual_rate / 100) / 12
        n  = total months  =  years × 12
        FV = target_amount

    INFLATION ADJUSTMENT:
        The user specifies target_amount in TODAY's purchasing-power terms.
        To have that same real purchasing power YEARS from now, they actually
        need more nominal money (because prices rise each year):

            inflation_adjusted_target = target_amount × (1 + inflation_rate/100)^years

        We compute required SIP for BOTH the nominal and inflation-adjusted targets
        so users can see the impact of inflation clearly.

    Args:
        target_amount        : Desired future corpus (₹, in today's value).
        years                : Investment horizon.
        expected_return_rate : Expected annual return, e.g. 12.0 for 12 %.
        inflation_rate       : Annual inflation assumption (default 6 %).

    Returns:
        Dict with nominal and inflation-adjusted target amounts, required SIPs,
        total invested, and expected wealth gain for each scenario.
    """
    if target_amount <= 0:
        raise ValueError("target_amount must be positive")
    if years <= 0:
        raise ValueError("years must be positive")
    if expected_return_rate <= 0:
        raise ValueError("expected_return_rate must be positive")

    monthly_rate = (expected_return_rate / 100.0) / 12.0
    total_months = years * 12

    # (1+r)^n
    growth_factor = (1.0 + monthly_rate) ** total_months

    # PMT formula denominator: (1+r)^n – 1
    denominator = growth_factor - 1.0

    def _required_sip(target: float) -> float:
        """Apply PMT = FV × r / ((1+r)^n – 1)."""
        return target * monthly_rate / denominator

    # --- Nominal scenario (target in current ₹) ---
    nominal_target = target_amount
    sip_nominal = _required_sip(nominal_target)
    invested_nominal = sip_nominal * total_months

    # --- Inflation-adjusted scenario ---
    # To retain the SAME purchasing power as target_amount today,
    # you need this much more nominal ₹ in the future:
    inflation_adjusted_target = target_amount * (1.0 + inflation_rate / 100.0) ** years
    sip_inflation = _required_sip(inflation_adjusted_target)
    invested_inflation = sip_inflation * total_months

    return {
        "years": years,
        "expected_return_rate": expected_return_rate,
        "inflation_rate": inflation_rate,
        "nominal": {
            "target_amount": round(nominal_target, 2),
            "required_monthly_sip": round(sip_nominal, 2),
            "total_invested": round(invested_nominal, 2),
            "wealth_gain": round(nominal_target - invested_nominal, 2),
        },
        "inflation_adjusted": {
            "target_amount": round(inflation_adjusted_target, 2),
            "required_monthly_sip": round(sip_inflation, 2),
            "total_invested": round(invested_inflation, 2),
            "wealth_gain": round(inflation_adjusted_target - invested_inflation, 2),
        },
    }
