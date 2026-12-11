# Niche Intelligence Subscriptions

A source-aware research and briefing service MVP. It lets an operator register permitted public RSS feeds, ingest and deduplicate article metadata, assemble a curated briefing and manage subscription records.

## Run
Python 3.11+
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Open /docs. Configure `DATABASE_PATH` and `ADMIN_API_KEY`.

## Workflow
1. Register a source only after confirming its terms permit automated feed retrieval and your intended use.
2. Trigger ingestion manually with `POST /api/ingest`.
3. Review stored items and curate a briefing with `POST /api/briefings`.
4. Create subscriber records and manage status through the API.

The app stores feed title, link, publication date and a short description; it does not republish full articles. It does not bypass paywalls, logins, robots controls, CAPTCHAs or rate limits. Keep source-specific permissions and attribution. It currently uses manual ingestion; schedule it with an external cron service or platform scheduler.

This is a functional MVP, not a complete paid SaaS. Production requires customer authentication, tenant isolation, a real payment-provider integration and webhook validation, email delivery, source licensing review, rate limiting, monitoring, backups and privacy/compliance controls.
