# Contributing locally

1. Read the [start guide](plan/00-START-HERE.md), then the [task card](plan/03-IMPLEMENTATION-PLAN.md) and cited specs. `python scripts/status.py --ready` shows unclaimed tasks whose recorded prerequisites are complete; use `--wave` or `--lane` to narrow it.
2. Branch from the approved local `main` revision and use a separate worktree for a concurrent writer. Do not copy another worker's `.env` or use their test database. Keep example files blank and use synthetic fixtures only.
3. Run `python scripts/check --lane <code>` and the card's own checks. Database checks require an explicitly named disposable local database and matching `TEST_DATABASE_URL`. Check `python scripts/gate.py 0` for Wave 0 as a whole.
4. Have someone who did not author the change inspect the exact candidate and record the base, commit, changed files, test output and verdict. Use `python scripts/local_review.py` to verify that a trusted local approval matches the candidate. Use a `Task:` trailer only for a completed and verified card. Publishing and merging are separate actions.
