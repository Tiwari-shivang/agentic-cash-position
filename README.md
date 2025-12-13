# Cash & Portfolio Drift Agent

Deterministic daily evaluator that materializes drift metrics per account at 06:00 in a configured timezone and exposes a read-only API for the latest evaluations.

## Quick start
- Copy `.env.example` to `.env` and set `DB_CONNECTION_STRING` (pytds/SQL Server), scheduler time, and drift thresholds.
- Install deps: `pip install -r requirements.txt`
- Start scheduler + API: `python -m app.main` (serves FastAPI on `http://127.0.0.1:5000`).

## Notes
- Scheduler uses APScheduler Cron trigger; runs insert-only writes to `model_evaluation_data`.
- API is read-only and returns the latest row per account.
- Computation is per-account isolated; errors are captured and stored as empty payloads with error details.
