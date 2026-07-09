# Nifty SIP Simulator & Goal Planner

> Simulate long-term SIP investing outcomes using **real historical Nifty 50 data**.
> No paid APIs. Runs fully offline after the first data fetch.

---

## Features

| Feature | Description |
|---|---|
| **SIP Simulator** | Unit-accumulation method on real prices · annual step-up support · XIRR |
| **Lumpsum vs SIP** | Apples-to-apples comparison on the same total capital |
| **Monte Carlo** | Fan-chart projections sampled from real return distribution |
| **Goal Planner** | PMT formula · nominal + inflation-adjusted targets |
| **Save Scenarios** | Persist any result to local SQLite · view / delete later |
| **Export CSV** | One-click download of monthly or yearly data (Excel-friendly UTF-8) |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Calculation engine | Python 3.14, NumPy, pandas |
| Data layer | yfinance (`^NSEI`), Parquet cache |
| API | FastAPI 0.115+, Pydantic v2, Uvicorn |
| Database | SQLite via SQLAlchemy 2 (swap to PostgreSQL with `DATABASE_URL` env var) |
| Frontend | React 18, Vite 6, TailwindCSS 3, Recharts 2, React Router 6 |
| Icons | Lucide React |

---

## Project Structure

```
nifty-project/
├── backend/
│   ├── sip_engine.py          # Core financial functions (Phase 1)
│   ├── fetch_nifty_data.py    # yfinance fetch + parquet cache (Phase 2)
│   ├── database.py            # SQLAlchemy engine + session (Phase 3)
│   ├── orm_models.py          # SavedScenario ORM model (Phase 5)
│   ├── models.py              # Pydantic request / response schemas
│   ├── main.py                # FastAPI app + all endpoints
│   ├── requirements.txt       # Pinned Python dependencies
│   ├── data/
│   │   ├── nifty_monthly.parquet   # Cached Nifty 50 monthly closes
│   │   └── nifty_simulator.db      # SQLite database (auto-created)
│   └── tests/
│       ├── test_sip_engine.py       # 25 unit tests
│       └── test_fetch_nifty_data.py # 19 unit tests
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── utils/
    │   │   ├── api.js          # Typed fetch wrappers
    │   │   └── formatting.js   # Indian ₹ format, CSV download
    │   ├── components/
    │   │   ├── Navbar.jsx
    │   │   ├── StatCard.jsx
    │   │   ├── FormField.jsx
    │   │   ├── PageHeader.jsx
    │   │   └── SaveBar.jsx     # Save + Export CSV strip
    │   └── pages/
    │       ├── Dashboard.jsx
    │       ├── SIPSimulator.jsx
    │       ├── LumpsumVsSIP.jsx
    │       ├── MonteCarlo.jsx
    │       ├── GoalPlanner.jsx
    │       └── SavedScenarios.jsx
    └── package.json
```

---

## Quick Start

### 1 — Backend

```powershell
cd backend

# Create virtualenv and install dependencies
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# Fetch Nifty 50 data (downloads ~4 600 daily rows, caches as Parquet)
.\venv\Scripts\python.exe fetch_nifty_data.py --refresh

# Run tests (44 tests, should all pass)
.\venv\Scripts\python.exe -m pytest tests/ -v

# Start API server (hot-reload enabled)
.\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API docs: **http://localhost:8000/docs**

### 2 — Frontend

```powershell
cd frontend
npm install
npm run dev
```

App: **http://localhost:5173**

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Liveness check + data status |
| `GET` | `/api/nifty-data` | Historical monthly closes (date filter via query params) |
| `POST` | `/api/simulate/sip` | SIP simulation with optional step-up |
| `POST` | `/api/simulate/lumpsum-vs-sip` | Side-by-side comparison |
| `POST` | `/api/simulate/monte-carlo` | Monte Carlo fan-chart data |
| `POST` | `/api/goal-planner` | Required monthly SIP for a goal |
| `POST` | `/api/scenarios` | Save a simulation result |
| `GET` | `/api/scenarios` | List all saved scenarios |
| `GET` | `/api/scenarios/{id}` | Get one saved scenario |
| `DELETE` | `/api/scenarios/{id}` | Delete a saved scenario |

---

## Financial Formulas

### SIP Returns — Unit Accumulation Method
```
units_t  = monthly_investment_t / price_t
corpus_t = total_units_held × price_t
```
Each instalment buys units at that month's Nifty closing price.
Step-up: `monthly_investment` increases by `step_up_percent` at each anniversary.

### XIRR — Newton-Raphson
```
NPV(r) = Σ [ cashflow_t / (1 + r)^(days_t / 365) ] = 0
```
Solves for `r` iteratively. Negative cashflows = investments; positive = redemption.

### CAGR
```
CAGR = (final_corpus / total_invested)^(1 / years) − 1
```
Uses total invested as the "initial value" for SIP. Exact formula for lumpsum.

### Monte Carlo
```
return_t ~ N(μ, σ²)   where μ, σ from real historical monthly returns
corpus_t = corpus_{t-1} × (1 + return_t) + monthly_investment
```
Runs `num_simulations` paths; reports p10 / p50 / p90 percentiles.

### Goal Planner — PMT Formula
```
PMT = FV × r / ((1 + r)^n − 1)
```
where `r = annual_rate / 12`, `n = years × 12`.
Inflation-adjusted target: `FV_adj = FV × (1 + inflation)^years`.

---

## Data Notes

- **Source**: Yahoo Finance ticker `^NSEI` via `yfinance`
- **Available from**: September 2007 (Yahoo Finance limitation for Indian indices)
- **Granularity**: Monthly — last trading day of each calendar month
- **Cache**: `backend/data/nifty_monthly.parquet` — re-fetch with `--refresh` flag

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/nifty_simulator.db` | SQLAlchemy connection string |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend URL for the React app |

---

*For educational use only. Past performance of Nifty 50 is not indicative of future results.*

