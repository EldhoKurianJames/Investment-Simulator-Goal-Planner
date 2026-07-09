"""
models.py
---------
Pydantic v2 request and response schemas for all FastAPI endpoints.

Validation rules are embedded in each field so error messages are
self-explanatory without needing to read the engine code.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Shared / reusable sub-models
# ---------------------------------------------------------------------------

class MonthlyDataPoint(BaseModel):
    """One month's snapshot of portfolio for charting corpus vs. invested."""
    date: str          # ISO date string e.g. "2020-03-01"
    invested: float    # cumulative amount invested up to this month (INR)
    corpus: float      # mark-to-market portfolio value at this month's price (INR)


class LumpsumSummary(BaseModel):
    """Core metrics for a lumpsum investment result."""
    total_invested: float
    final_corpus: float
    absolute_returns: float    # percentage
    cagr: float                # percentage
    xirr: float                # percentage
    total_years: float
    start_price: float
    end_price: float


class SIPSummary(BaseModel):
    """Core metrics for a SIP result."""
    total_invested: float
    final_corpus: float
    absolute_returns: float
    cagr: float
    xirr: float
    total_years: float
    monthly_data: List[MonthlyDataPoint]


# ---------------------------------------------------------------------------
# 1. SIP Simulator
# ---------------------------------------------------------------------------

class SIPSimulateRequest(BaseModel):
    monthly_investment: float = Field(
        ..., gt=0, description="Monthly SIP instalment in INR (must be > 0)"
    )
    start_date: date = Field(..., description="First SIP date (YYYY-MM-DD)")
    end_date: date = Field(..., description="Valuation / redemption date (YYYY-MM-DD)")
    step_up_percent: float = Field(
        default=0.0, ge=0.0, le=100.0,
        description="Annual step-up % (0 = flat SIP, 10 = 10 % increase each year)"
    )

    @model_validator(mode="after")
    def end_after_start(self) -> "SIPSimulateRequest":
        if self.start_date >= self.end_date:
            raise ValueError("end_date must be after start_date")
        return self


class SIPSimulateResponse(SIPSummary):
    pass  # SIPSummary already has all required fields


# ---------------------------------------------------------------------------
# 2. Lumpsum vs SIP Comparison
# ---------------------------------------------------------------------------

class LumpsumVsSIPRequest(BaseModel):
    monthly_investment: float = Field(
        ..., gt=0, description="Monthly SIP amount (INR). The lumpsum will use the same total capital."
    )
    start_date: date = Field(..., description="Investment start date")
    end_date: date = Field(..., description="Valuation date")

    @model_validator(mode="after")
    def end_after_start(self) -> "LumpsumVsSIPRequest":
        if self.start_date >= self.end_date:
            raise ValueError("end_date must be after start_date")
        return self


class LumpsumVsSIPResponse(BaseModel):
    total_capital: float          # Same capital used by both strategies (INR)
    sip: SIPSummary               # SIP result (monthly_data included for chart)
    lumpsum: LumpsumSummary       # Lumpsum result with same total capital


# ---------------------------------------------------------------------------
# 3. Monte Carlo Projection
# ---------------------------------------------------------------------------

class MonteCarloRequest(BaseModel):
    monthly_investment: float = Field(..., gt=0, description="Monthly SIP amount (INR)")
    years: int = Field(..., ge=1, le=50, description="Projection horizon in years (1–50)")
    num_simulations: int = Field(
        default=1000, ge=100, le=5000,
        description="Number of Monte Carlo simulation paths (100–5000)"
    )


class DistributionParams(BaseModel):
    mean_monthly_return_pct: float
    std_monthly_return_pct: float


class FinalCorpusPercentiles(BaseModel):
    p10: float
    p50: float
    p90: float


class YearlyBands(BaseModel):
    years: List[int]
    p10: List[float]
    p50: List[float]
    p90: List[float]


class MonteCarloResponse(BaseModel):
    num_simulations: int
    years: int
    monthly_investment: float
    total_invested: float
    distribution_params: DistributionParams
    final_corpus: FinalCorpusPercentiles
    yearly_data: YearlyBands


# ---------------------------------------------------------------------------
# 4. Goal-Based Planner
# ---------------------------------------------------------------------------

class GoalPlannerRequest(BaseModel):
    target_amount: float = Field(
        ..., gt=0, description="Desired corpus in INR (in today's purchasing-power terms)"
    )
    years: int = Field(..., ge=1, le=50, description="Investment horizon in years")
    expected_return_rate: float = Field(
        ..., gt=0.0, le=50.0,
        description="Expected annual return % (e.g. 12 for 12 %)"
    )
    inflation_rate: float = Field(
        default=6.0, ge=0.0, le=30.0,
        description="Expected annual inflation % (default 6 %)"
    )


class GoalScenario(BaseModel):
    target_amount: float
    required_monthly_sip: float
    total_invested: float
    wealth_gain: float


class GoalPlannerResponse(BaseModel):
    years: int
    expected_return_rate: float
    inflation_rate: float
    nominal: GoalScenario
    inflation_adjusted: GoalScenario


# ---------------------------------------------------------------------------
# 5. Nifty Historical Data
# ---------------------------------------------------------------------------

class NiftyDataPoint(BaseModel):
    date: str
    close: float


class DateRange(BaseModel):
    start: str
    end: str


class PriceRange(BaseModel):
    min: float
    max: float
    latest: float


class ReturnStats(BaseModel):
    mean_monthly_return_pct: float
    std_monthly_return_pct: float
    best_month_pct: float
    worst_month_pct: float
    mean_annual_return_pct: float


class DataSummary(BaseModel):
    total_months: int
    date_range: DateRange
    price_range: PriceRange
    return_stats: ReturnStats


class NiftyDataResponse(BaseModel):
    data: List[NiftyDataPoint]
    summary: DataSummary


# ---------------------------------------------------------------------------
# 6. Health check
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    nifty_data_loaded: bool
    data_date_range: Optional[str] = None
    total_months: Optional[int] = None


# ---------------------------------------------------------------------------
# 7. Saved Scenarios (Phase 5)
# ---------------------------------------------------------------------------

class SaveScenarioRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    scenario_type: str = Field(..., description="sip | lumpsum_vs_sip | monte_carlo | goal_planner")
    parameters: dict = Field(..., description="Original request parameters")
    result: dict     = Field(..., description="Full API response to persist")


class SavedScenarioItem(BaseModel):
    id: int
    name: str
    scenario_type: str
    parameters: dict
    result: dict
    created_at: str


class ScenariosListResponse(BaseModel):
    scenarios: List[SavedScenarioItem]
    total: int
