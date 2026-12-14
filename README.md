# GroupPay

A shared-expense API (mini-Splitwise) used throughout the Secure Coding course.
Do **not** deploy this app anywhere public: the code is not complete, 
and it contains intentional flaws that we will be fixing during the course.

## Project layout

```
app/
  main.py            entrypoint, CORS, error handling, admin console
  config.py          settings (secrets future home)
  db.py              minimal sqlite helpers
  security.py        password hashing + JWT helpers
  routers/           auth.py, groups.py, expenses.py, settlements.py, reporting.py
tests/               pytest lives here
docs/                threat model, lab notes, SDR report
.github/workflows/   ci.yml — grows all semester
```

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest
```

## Security

- [`SECURITY.md`](SECURITY.md): scope, roles, assets and testable security requirements
- [`docs/threat-model.md`](docs/threat-model.md): data-flow diagram, trust boundaries and threats
- [`docs/sdr-report.md`](docs/sdr-report.md): security design review and follow-up
