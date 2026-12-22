# Django Finance Plus

[![CI](https://github.com/SajidAhmedd/django-finance-plus/actions/workflows/ci.yml/badge.svg)](https://github.com/SajidAhmedd/django-finance-plus/actions/workflows/ci.yml)

An enhanced version of [earthcomfy/django_finance](https://github.com/earthcomfy/django_finance), built for the
CN7021 Advanced Software Engineering group project at the University of East London (Group G.2.D, 2026-27).

## What we added

| ID | Feature | Where |
|----|---------|-------|
| F1 | Category budgets with warning/exceeded alerts and e-mail | `apps/insights/engines/budgets.py`, `services.py` |
| F2 | Recurring subscription detector | `apps/insights/engines/subscriptions.py` |
| F3 | Unusual-transaction detection (modified z-score, duplicates, new large merchants) | `apps/insights/engines/anomalies.py` |
| F4 | Next-month spending forecast (simple exponential smoothing, or Holt's method with 24+ months of history; backtested) | `apps/insights/engines/forecast.py` |
| F5 | AI money assistant "Penny" using the Claude API | `apps/insights/assistant.py` |
| F1+ | Add transactions by hand (budgets, insights and the assistant react straight away, no bank link needed) | Budgets page, `services.add_manual_transaction` |
| SE | GitHub Actions CI, Docker, 54 new tests, security and correctness fixes | `.github/`, `Dockerfile`, `tests/insights/` |

Fixes to the original: `DEBUG` env var was always truthy; dashboard income/expense were inverted;
`fido2` 2.x broke two-factor authentication; removing a bank failed silently (`return` inside `finally`) and
did not check that the bank belonged to the current user.

## Run it locally (no Plaid keys needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.template .env            # add ANTHROPIC_API_KEY to try the assistant
cd theme/static_src && npm install && npm run build && cd ../..
python manage.py migrate
python manage.py seed_demo_data --email demo@example.com --password demo12345
python manage.py runserver       # log in, then open Insights / Budgets / Money assistant
```

Run the tests: `pytest` (103 tests, 92% coverage). Run with Docker: `docker compose up --build`.

## Deploy (Render, free plan)

1. Sign in at [render.com](https://render.com) with GitHub.
2. **New → Blueprint**, choose this repository. Render reads `render.yaml` and builds the `Dockerfile`.
3. When asked, set `DEMO_PASSWORD` (password for the demo account) and optionally `ANTHROPIC_API_KEY`.
4. Open the `.onrender.com` link and log in as `demo@example.com`.

Notes: the free plan sleeps after 15 minutes idle (first visit takes about a minute) and its disk is
temporary, so the SQLite database and demo data are recreated on each restart. E-mails are written to the
service logs. Use PostgreSQL and real SMTP for anything beyond a demo.

## Credit and licence

The original project is by earthcomfy (Hana Belay). The upstream repository has **no licence file**, so all
rights remain with the original author; this fork is used for non-commercial educational purposes only, with
full attribution. Our additions are offered under the same terms.

---

## Original README

# Personal Finance Management App with Django, HTMX, Alpine, Tailwind, and Plaid

This project is a personal finance management app that integrates [Plaid](https://plaid.com/) to link bank accounts and provide financial insights. I used [Plaid’s official examples](https://github.com/plaid/pattern) from their repository as a reference.

![Plaid](https://github.com/user-attachments/assets/331395bf-74e7-4298-aab6-fe559716038f)


## Features

- [Plaid](https://plaid.com/docs/) Integration to link bank accounts, fetch real-time account data, and track transactions.
- Automated webhooks to:
  - Automatically sync and update bank data whenever new transactions are available.
  - Easily update and re-authenticate accounts when they enter a bad state (e.g., login required).
  - Automatically detect new bank accounts and prompt users to add newly detected accounts.
- Provides financial insights such as net worth, account-specific details, and category-based spending breakdowns.
- Two-factor authentication (2FA) with an authenticator app for an added layer of security.

## Technologies Used

- Django
- HTMX
- Alpine
- Tailwind + Flowbite

## Learn More
Check out my article on [DEV](https://dev.to/earthcomfy/personal-finance-management-app-with-django-htmx-alpine-tailwind-and-plaid-2bl0)
