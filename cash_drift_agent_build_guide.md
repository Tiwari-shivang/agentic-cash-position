# Cash & Portfolio Drift Agent (Scheduler + Materialized Output)

**Goal:** A deterministic Python application that runs daily at **06:00 AM (per configured timezone)**, evaluates **every active account**, computes **position drift** (actual % derived from **TaxLots**) and **cash drift**, calculates **pending orders**, and **stores one evaluation row per account** in `model_evaluation_data`.
Frontend reads only the latest evaluations via `GET /cash-portfolio-analysis`.

---

## 1) What the app must do (scope locked)

### Daily scheduler job (06:00 AM)

For **each** account in `accounts` where `IsDeleted = 0`:

1. Read account + account details
2. Build **target allocation** from:

   * `accounts.model_id` → `ModelSleeves` → `SleeveSecurities`
3. Build **actual holdings** from:

   * `TaxLots` (net quantity per security) × `Securities.Price`
4. Compute:

   * Position drift list (actual % vs target %)
   * Cash drift (actual cash % vs target cash %)
   * Pending orders counts and amounts (BUY/SELL)
5. Store results into:

   * `model_evaluation_data.position_json`
   * `model_evaluation_data.cash_json`
   * plus top-level columns (market value, pending counts/amounts, etc.)

### API (read-only)

* `GET /cash-portfolio-analysis`
* Returns **latest** evaluation for **all accounts**
* Does **not** recompute anything

---

## 2) Timezone requirement (06:00 AM “for every timezone”)

You have two correct, production-safe options:

### Option A (recommended for MVP)

Run scheduler at **06:00 AM in one configured timezone** (e.g., `Asia/Kolkata`).

* Simple, reliable, and common for global systems.

### Option B (true “every timezone” support)

Configure a list of IANA timezones and schedule **one daily trigger per timezone**:

* Example list: `["Asia/Kolkata", "America/New_York", "Europe/London"]`
* Each trigger runs at 06:00 **in its own timezone**
* The job processes accounts assigned to that timezone (requires an account timezone field).
  If you do not store account timezone today, Option B can still run multiple triggers, but it would process the same accounts multiple times (not desired).

**Best practice:** Start with Option A. Add account timezone later if needed.

---

## 3) Minimal project structure (clean, no unnecessary files)

```text
cash_drift_agent/
├── app/
│   ├── main.py                      # App entry: starts scheduler + (optional) API
│   ├── config.py                    # Environment config (DB + scheduler + thresholds)
│   ├── scheduler.py                 # Scheduler wiring (06:00 AM)
│   ├── api.py                       # GET /cash-portfolio-analysis (read-only)
│
│   ├── db/
│   │   ├── connection.py            # DB connection (pytds)
│   │   ├── repositories.py          # SQL queries only (no business logic)
│   │   ├── migrations.sql           # Optional: create indexes/table if needed
│
│   ├── services/
│   │   ├── evaluation_service.py    # Orchestrates per-account evaluation
│   │   ├── target_alloc_service.py  # ModelSleeves + SleeveSecurities → target %
│   │   ├── holdings_service.py      # TaxLots + Securities.Price → actual %
│   │   ├── drift_service.py         # drift computations + tolerance checks
│   │   ├── cash_service.py          # cash drift computation
│   │   ├── orders_service.py        # pending order counts + amounts
│   │   ├── persistence_service.py   # insert into model_evaluation_data
│
│   ├── schemas/
│   │   ├── evaluation_schema.py     # Pydantic response contract + JSON stored schema
│
│   └── logging/
│       └── audit_logger.py          # structured logs + run ids
│
├── db_schema/
│   ├── accounts.md
│   ├── accountDetails.md
│   ├── TaxLots.md
│   ├── Securities.md
│   ├── ModelSleeves.md
│   ├── SleeveSecurities.md
│   ├── Orders.md
│   ├── cash_transactions.md
│   └── model_evaluation_data.md
│
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

---

## 4) Naming conventions (strict and consistent)

### Python
- Files: `snake_case.py`
- Functions: `snake_case()`
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE`

### DB data fields (in JSON response)
Use the keys exactly as you expect on frontend:
- `account_id`, `account_short_name`, `account_total_market_value`, etc.
- `position` and `cash` blocks as you specified

---

## 5) Required configuration (.env.example)

```env
# DB (SQL Server via pytds)
DB_SERVER=your_sql_server_host
DB_NAME=your_database_name
DB_USER=your_db_user
DB_PASSWORD=your_db_password

# Scheduler
SCHEDULER_TIMEZONE=Asia/Kolkata
SCHEDULER_HOUR=6
SCHEDULER_MINUTE=0

# Drift rules (defaults)
DRIFT_THRESHOLD_FRACTION=0.02     # 0.02 = 2%
MIN_TRADE_VALUE=0                # MVP: optional
```

---

## 6) Correct table usage (authoritative mapping)

### Accounts & details
- `accounts.Id` → `account_id`
- `accounts.short_name` → `account_short_name`
- `accounts.TotalMarketValue` → `account_total_market_value`
- `accounts.model_id` → used to compute target allocation
- `accounts.AvailableCash` → `cash.available_cash`
- `accounts.TotalCashAvailable` → `cash.effective_cash`
- `accounts.CashBalance` → used for `cash.actual_cash_percent`

- `accountDetails.accId` joins to `accounts.Id`
- `accountDetails.isTaxable` → `isTaxable`
- `accountDetails.cashRequiredPercentage` → `cash.target_cash_percentage`
- `accountDetails.lastDriftsCash` → `cash.lastDriftsCash`
- `accountDetails.lastDriftPosition` → `position.lastDriftsPoistion`

### Target allocation (model % per security)
- `accounts.model_id` → `ModelSleeves.ModelId`
- For each sleeve:
  - `ModelSleeves.AllocationPercentage` (fraction or percent—treat consistently)
  - `SleeveSecurities.AllocationPercentage`
- Target % per security (fraction):
  - `target_fraction = model_sleeve_alloc * sleeve_security_alloc`

> **Important:** confirm whether your `AllocationPercentage` columns are stored as `0.10` (fraction) or `10` (percent). Pick one standard in code and convert once.

### Actual holdings (from TaxLots)
Per `AccountId` and `SecurityId`:
- Net quantity:
  - `net_qty = SUM(Quantity) - SUM(SoldQuantity) - SUM(ReservedQuantity)`
- Price:
  - `Securities.Price`
- Market value:
  - `mv = net_qty * price`
- Actual % (fraction):
  - `actual_fraction = mv / accounts.TotalMarketValue`

### Pending orders (from Orders)
For each account:
- Filter:
  - `Orders.AccountId = account_id`
  - `Orders.IsDeleted = 0`
  - `Orders.State IN (pending states)`
- Determine BUY vs SELL using `Orders.Tran` (as per your system mapping)
- Counts:
  - `pending_buy_orders`, `pending_sell_orders`
- Amounts:
  - use `Orders.EstCost` (sum by side)

---

## 7) Computation rules (deterministic and explainable)

### Position drift per security (fractions)
- `drift_fraction = actual_fraction - target_fraction`
- Direction:
  - if drift_fraction > 0 → `OVERWEIGHT`
  - if drift_fraction < 0 → `UNDERWEIGHT`
- Breach:
  - `breachesTolerance = abs(drift_fraction) > DRIFT_THRESHOLD_FRACTION`

### Cash drift (fractions)
- `actual_cash_percent = accounts.CashBalance / accounts.TotalMarketValue`
- `target_cash_percentage = accountDetails.cashRequiredPercentage`
- `target_cash_value = target_cash_percentage * accounts.TotalMarketValue`
- `drift_percent_cash = actual_cash_percent - target_cash_percentage`
- `recent_deposits`:
  - sum `cash_transactions.Amount` for deposit types over a defined recent window (e.g., last 30 days)

---

## 8) Persisting to `model_evaluation_data` (scheduler output)

### Insert exactly one row per account per scheduler run
Columns to populate:
- `account_id`
- `account_short_name`
- `isTaxable`
- `account_total_market_value`
- `pending_buy_orders`, `pending_sell_orders`
- `pending_buy_amount`, `pending_sell_amount`
- `position_json` (stringified JSON)
- `cash_json` (stringified JSON)
- `created_at` handled by DB default

**Do not update rows.** Insert-only makes runs auditable and simplifies “latest record” logic.

---

## 9) API: `GET /cash-portfolio-analysis` (latest only)

### Requirement
Return only the **latest date** evaluations for **all accounts**.

### Correct SQL pattern (latest row per account)
Use a window function:

```sql
WITH ranked AS (
  SELECT
    *,
    ROW_NUMBER() OVER (PARTITION BY account_id ORDER BY created_at DESC) AS rn
  FROM model_evaluation_data
)
SELECT *
FROM ranked
WHERE rn = 1
ORDER BY account_id;
```

The API simply:
- reads rows
- parses `position_json` and `cash_json`
- returns list

No heavy joins. No recomputation.

---

## 10) “Application must not fail” (how to make it resilient)

You cannot guarantee “never fails” in real systems (DB downtime, network, bad data), but you **can** guarantee:
- the job completes for as many accounts as possible
- failures are isolated per account
- frontend still receives a correct, schema-valid response

### Mandatory resilience rules
1. **Per-account isolation**
   - Wrap each account evaluation in `try/except`
   - One bad account must NOT fail the whole run

2. **Fail closed with explicit status**
   - If data missing (no model, no price, no tax lots):
     - store an evaluation row with empty arrays and an `errors` list inside `position_json`/`cash_json` (or add columns later)
   - Never invent numbers

3. **DB transaction discipline**
   - Read operations: one read-only transaction per account
   - Insert: separate transaction
   - If insert fails: log and continue

4. **Idempotency**
   - If the scheduler runs twice, you still just insert rows (latest wins)

5. **Timeouts + retries**
   - DB connection retry (limited)
   - Do not infinite-loop

6. **Structured logging**
   - log `run_id`, `account_id`, `status`, `error_code`

---

## 11) Implementation order (step-by-step build plan)

### Step 1 — Create skeleton
- Create directories
- Add `.env.example`, `requirements.txt`

### Step 2 — DB connectivity

* Implement `db/connection.py` using **pytds** (pure Python TDS client)
* Do **not** use ODBC drivers or DSNs
* Create a new connection per operation (no global/shared connections)
* Connections must not be reused across threads
* Implement basic connectivity / health check

### Step 3 — Repositories (SQL only)
Implement these functions in `db/repositories.py`:
- `fetch_active_accounts()`
- `fetch_account_details(account_id)`
- `fetch_model_sleeves(model_id)`
- `fetch_sleeve_securities(sleeve_ids)`
- `fetch_taxlot_net_quantities(account_id)`
- `fetch_security_prices(security_ids)`
- `fetch_pending_orders_summary(account_id)`
- `insert_model_evaluation_row(...)`
- `fetch_latest_evaluations_all_accounts()` (for API)

### Step 4 — Services (pure deterministic logic)
- `target_alloc_service.py`: build `target_fraction_by_security`
- `holdings_service.py`: build `actual_fraction_by_security`
- `drift_service.py`: compute drift list + breach flags
- `cash_service.py`: compute cash block
- `orders_service.py`: pending summary
- `evaluation_service.py`: orchestrates the above

### Step 5 — Persistence
- Serialize `position` and `cash` dicts into JSON
- Insert into `model_evaluation_data`

### Step 6 — Scheduler
- Implement `scheduler.py` using APScheduler:
  - cron trigger at 06:00 in configured timezone
- `main.py` starts scheduler process

### Step 7 — API
- Implement `api.py` with FastAPI (only if needed now)
- Endpoint uses `fetch_latest_evaluations_all_accounts()`

### Step 8 — Tests (minimum)
- holdings from TaxLots (net qty correctness)
- target allocation multiplication correctness
- drift threshold checks
- cash percent computation

---


## 12) Minimal `requirements.txt` (no unnecessary packages)

```txt
pydantic
python-dotenv
python-tds
APScheduler
fastapi
uvicorn
```

---
If you run scheduler only (no API process), you can remove:
- `fastapi`, `uvicorn`

---

## 13) Response shape (exactly as frontend expects)

Your stored `position_json` should match:

- `position.totalDriftedPositions`
- `position.drifted_positions[]`

Your stored `cash_json` should match:
- `cash.available_cash`
- `cash.effective_cash`
- `cash.target_cash_percentage`
- `cash.actual_cash_percent`
- `cash.target_cash_value`
- `cash.recent_deposits`
- `cash.lastDriftsCash`
- `cash.drift_percent_cash`

And the API returns:

```json
{
  "account_id": 423,
  "account_short_name": "elcid_investments",
  "account_total_market_value": 1000000.00,
  "pending_sell_orders": 2,
  "pending_buy_orders": 1,
  "pending_buy_amount": 15000.00,
  "pending_sell_amount": 9000.00,
  "isTaxable": true,
  "position": { ... parsed from position_json ... },
  "cash": { ... parsed from cash_json ... }
}
```

---

## 14) Final senior advice (keep it simple and correct)
- Build **materialized evaluations** first (what you’re doing)
- Keep logic deterministic and auditable
- Add “explanations/LLM” only after data is correct and stable
- Treat missing data as a first-class scenario (store explicit “incomplete” outputs, don’t crash)

---
