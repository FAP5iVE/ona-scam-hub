# Ona Scam Hub

"Ona kaye usanatumize": see the risk before you send.

Ona Scam Hub is a web app for Malawi. A person checks a phone number, email address, social account or website before sending mobile money, and can report a scam attempt. Honest sellers can earn a verified-seller page they can share.

## Status

The project is under construction. Nothing is deployed and nothing here is ready to use.

All data in the code, tests, seeds and screenshots is synthetic. No Malawian lawyer has reviewed the project yet, so it must not hold real personal data or real reports. No licence file has been added; the owner has not chosen one.

## Layout

| Path | Holds |
|---|---|
| `backend/` | FastAPI service, raw SQL through psycopg |
| `db/` | migrations, seeds, queries, SQL tests, database scripts |
| `frontend/` | Next.js app |
| `contracts/` | OpenAPI contract, error codes, response fixtures |
| `shared/` | files used by both sides: public wording, normalisation cases, synthetic data rules |
| `tools/mock-api/` | small Node server that serves the contract fixtures |
| `scripts/` | project tooling: environment check, database tool, guards, status |
| `docs/` | specs, plan, decisions, change requests, UI patterns |

## Where to start

Start with the [plan overview](docs/plan/00-START-HERE.md). The [agent prompts](docs/plan/08-AGENT-PROMPTS.md) explain how to dispatch ready tasks concurrently and review the work locally.

## Tools

Python 3.12, Node.js 24 (LTS) and PostgreSQL with `psql`. PostgreSQL 16 or newer works locally; CI and the hosted database run 18. Copy `.env.example` to `.env` and fill in development values. Then run `python scripts/doctor.py`; it lists anything missing and exits 0 when the machine is ready.
