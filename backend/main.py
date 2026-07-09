"""
main.py
-------
FastAPI application for the Nifty SIP Simulator & Goal Planner.

Endpoints:
    GET  /api/health                     – Liveness check
    GET  /api/nifty-data                 – Historical Nifty 50 prices (with date filter)
    POST /api/simulate/sip               – SIP simulation with optional step-up
    POST /api/simulate/lumpsum-vs-sip    – Side-by-side SIP vs lumpsum comparison
    POST /api/simulate/monte-carlo       – Monte Carlo future projection (fan chart data)
    POST /api/goal-planner               – Required SIP for a financial goal

Interactive docs: http://localhost:8000/docs
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from datetime import date
from typing import Optional

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import get_db, init_db
import orm_models  # registers ORM models with Base.metadata before init_db() runs
from fetch_nifty_data import get_data_summary, get_monthly_returns, load_nifty_data
from models import (
    GoalPlannerRequest,
    GoalPlannerResponse,
    HealthResponse,
    LumpsumVsSIPRequest,
    LumpsumVsSIPResponse,
    MonteCarloRequest,
    MonteCarloResponse,
    NiftyDataPoint,
    NiftyDataResponse,
    SaveScenarioRequest,
    SavedScenarioItem,
    ScenariosListResponse,
    SIPSimulateRequest,
    SIPSimulateResponse,
)
from sip_engine import (
    calculate_lumpsum_returns,
    calculate_sip_returns,
    goal_based_planner,
    monte_carlo_projection,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state — Nifty data loaded once at startup, reused across all requests
# ---------------------------------------------------------------------------

_nifty_df: Optional[pd.DataFrame] = None


def _get_nifty_df() -> pd.DataFrame:
    """Return the cached nifty DataFrame, raising 503 if not yet loaded."""
    if _nifty_df is None:
        raise HTTPException(status_code=503, detail="Nifty data not loaded yet. Try again shortly.")
    return _nifty_df


# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load Nifty data and initialise DB tables on startup; clean up on shutdown."""
    global _nifty_df
    logger.info("Loading Nifty data from cache…")
    _nifty_df = load_nifty_data()
    logger.info(
        "Nifty data ready: %d months (%s to %s)",
        len(_nifty_df),
        _nifty_df.index.min().date(),
        _nifty_df.index.max().date(),
    )
    init_db()
    yield
    _nifty_df = None
    logger.info("App shutdown.")


# ---------------------------------------------------------------------------
# FastAPI app instance
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Nifty SIP Simulator API",
    description=(
        "Simulate long-term SIP investing outcomes using real historical Nifty 50 data. "
        "Provides SIP simulation, lumpsum comparison, Monte Carlo projections, and goal planning."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS: allow the React dev server (Vite default port 5173) and any localhost origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helper: validate that requested dates fall within available data range
# ---------------------------------------------------------------------------

def _validate_date_range(start: date, end: date, df: pd.DataFrame) -> None:
    data_start: date = df.index.min().date()
    data_end: date = df.index.max().date()

    if start < data_start:
        raise HTTPException(
            status_code=422,
            detail=f"start_date {start} is before the earliest available data ({data_start}). "
                   "Use fetch_nifty_data.py --refresh to extend the dataset.",
        )
    if end > data_end:
        raise HTTPException(
            status_code=422,
            detail=f"end_date {end} is beyond the latest available data ({data_end}).",
        )
    if (end - start).days < 30:
        raise HTTPException(
            status_code=422,
            detail="Date range must span at least 30 days for a meaningful simulation.",
        )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health", response_model=HealthResponse, tags=["Utility"])
async def health_check():
    """Quick liveness check. Returns whether Nifty data is loaded."""
    df = _nifty_df
    if df is None:
        return HealthResponse(status="starting", nifty_data_loaded=False)
    return HealthResponse(
        status="ok",
        nifty_data_loaded=True,
        data_date_range=f"{df.index.min().date()} to {df.index.max().date()}",
        total_months=len(df),
    )


@app.get("/api/nifty-data", response_model=NiftyDataResponse, tags=["Data"])
async def get_nifty_data(
    start_date: Optional[date] = Query(None, description="Filter from this date (inclusive)"),
    end_date: Optional[date] = Query(None, description="Filter up to this date (inclusive)"),
):
    """
    Return historical Nifty 50 monthly closing prices for charting.

    Optionally filter by date range via query parameters.
    The `summary` field always reflects the FULL dataset statistics.
    """
    df = _get_nifty_df()
    filtered = df.copy()

    if start_date:
        filtered = filtered[filtered.index >= pd.Timestamp(start_date)]
    if end_date:
        filtered = filtered[filtered.index <= pd.Timestamp(end_date)]

    if filtered.empty:
        raise HTTPException(
            status_code=404,
            detail="No data found for the specified date range.",
        )

    data_points = [
        NiftyDataPoint(date=row.Index.date().isoformat(), close=round(row.Close, 2))
        for row in filtered.itertuples()
    ]

    return NiftyDataResponse(
        data=data_points,
        summary=get_data_summary(df),  # full-dataset summary, always
    )


@app.post("/api/simulate/sip", response_model=SIPSimulateResponse, tags=["Simulation"])
async def simulate_sip(request: SIPSimulateRequest):
    """
    Simulate a monthly SIP into the Nifty 50 index.

    Uses the unit-accumulation method on real historical closing prices.
    Returns total invested, final corpus, absolute returns, CAGR, XIRR,
    and a month-by-month breakdown for charting.

    Step-up SIP: if `step_up_percent` > 0, the monthly amount increases
    by that percentage at each anniversary of `start_date`.
    """
    df = _get_nifty_df()
    _validate_date_range(request.start_date, request.end_date, df)

    try:
        result = calculate_sip_returns(
            monthly_investment=request.monthly_investment,
            start_date=request.start_date,
            end_date=request.end_date,
            nifty_data=df,
            step_up_percent=request.step_up_percent,
        )
    except Exception as exc:
        logger.exception("SIP simulation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Drop raw cashflows — not needed by the frontend
    result.pop("cashflows", None)
    return result


@app.post("/api/simulate/lumpsum-vs-sip", response_model=LumpsumVsSIPResponse, tags=["Simulation"])
async def simulate_lumpsum_vs_sip(request: LumpsumVsSIPRequest):
    """
    Compare SIP vs lumpsum for the **same total capital**.

    - SIP  : invest `monthly_investment` each month over the period.
    - Lumpsum : invest the same total capital (SIP total) all at once on `start_date`.

    This gives a fair apples-to-apples comparison of both strategies.
    """
    df = _get_nifty_df()
    _validate_date_range(request.start_date, request.end_date, df)

    try:
        # --- SIP leg ---
        sip_result = calculate_sip_returns(
            monthly_investment=request.monthly_investment,
            start_date=request.start_date,
            end_date=request.end_date,
            nifty_data=df,
            step_up_percent=0.0,
        )
        total_capital = sip_result["total_invested"]
        sip_result.pop("cashflows", None)

        # --- Lumpsum leg: same total capital, invested on start_date ---
        lumpsum_result = calculate_lumpsum_returns(
            amount=total_capital,
            start_date=request.start_date,
            end_date=request.end_date,
            nifty_data=df,
        )
    except Exception as exc:
        logger.exception("Lumpsum vs SIP simulation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return LumpsumVsSIPResponse(
        total_capital=round(total_capital, 2),
        sip=sip_result,
        lumpsum=lumpsum_result,
    )


@app.post("/api/simulate/monte-carlo", response_model=MonteCarloResponse, tags=["Simulation"])
async def simulate_monte_carlo(request: MonteCarloRequest):
    """
    Project a range of future SIP outcomes using Monte Carlo simulation.

    Samples from the REAL distribution of historical Nifty monthly returns
    (not a fixed assumed rate) to reflect genuine market volatility.

    Returns 10th / 50th / 90th percentile corpus paths over time, suitable
    for plotting a fan chart.
    """
    df = _get_nifty_df()
    historical_returns = get_monthly_returns(df)

    try:
        result = monte_carlo_projection(
            monthly_investment=request.monthly_investment,
            years=request.years,
            historical_returns=historical_returns,
            num_simulations=request.num_simulations,
        )
    except Exception as exc:
        logger.exception("Monte Carlo simulation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return result


@app.post("/api/goal-planner", response_model=GoalPlannerResponse, tags=["Planning"])
async def plan_goal(request: GoalPlannerRequest):
    """
    Calculate the monthly SIP required to reach a financial goal.

    Uses the PMT formula:  PMT = FV × r / ((1+r)^n – 1)

    Returns required SIP for **both** the nominal target and the
    inflation-adjusted target (which requires more capital to preserve
    today's purchasing power in the future).
    """
    try:
        result = goal_based_planner(
            target_amount=request.target_amount,
            years=request.years,
            expected_return_rate=request.expected_return_rate,
            inflation_rate=request.inflation_rate,
        )
    except Exception as exc:
        logger.exception("Goal planner failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return result


# ---------------------------------------------------------------------------
# Scenario CRUD (Phase 5)
# ---------------------------------------------------------------------------

@app.post("/api/scenarios", response_model=SavedScenarioItem, status_code=201, tags=["Scenarios"])
async def save_scenario(request: SaveScenarioRequest, db: Session = Depends(get_db)):
    """
    Persist any simulation result to SQLite.
    The full `result` dict is stored as JSON so no schema migration is needed
    when calculation engine fields change.
    """
    scenario = orm_models.SavedScenario(
        name=request.name,
        scenario_type=request.scenario_type,
        parameters=json.dumps(request.parameters, default=str),
        result=json.dumps(request.result, default=str),
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario.to_dict()


@app.get("/api/scenarios", response_model=ScenariosListResponse, tags=["Scenarios"])
async def list_scenarios(db: Session = Depends(get_db)):
    """Return all saved scenarios, newest first."""
    rows = (
        db.query(orm_models.SavedScenario)
        .order_by(orm_models.SavedScenario.created_at.desc())
        .all()
    )
    return {"scenarios": [s.to_dict() for s in rows], "total": len(rows)}


@app.get("/api/scenarios/{scenario_id}", response_model=SavedScenarioItem, tags=["Scenarios"])
async def get_scenario(scenario_id: int, db: Session = Depends(get_db)):
    """Fetch a single saved scenario by ID."""
    s = db.query(orm_models.SavedScenario).filter(orm_models.SavedScenario.id == scenario_id).first()
    if not s:
        raise HTTPException(status_code=404, detail=f"Scenario {scenario_id} not found")
    return s.to_dict()


@app.delete("/api/scenarios/{scenario_id}", status_code=204, tags=["Scenarios"])
async def delete_scenario(scenario_id: int, db: Session = Depends(get_db)):
    """Delete a saved scenario by ID."""
    s = db.query(orm_models.SavedScenario).filter(orm_models.SavedScenario.id == scenario_id).first()
    if not s:
        raise HTTPException(status_code=404, detail=f"Scenario {scenario_id} not found")
    db.delete(s)
    db.commit()


# ---------------------------------------------------------------------------
# Root redirect to interactive docs
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")
