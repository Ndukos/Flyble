# Flyble — Render test deployment

## Deploy on Render Free

1. Create a GitHub repository named `flyble`.
2. Upload the contents of this folder to the repository root (`app.py`, `requirements.txt`, `templates/`, `static/`, and `render.yaml`).
3. In Render, choose **New → Blueprint** and connect the GitHub repository, or choose **New → Web Service** and use:
   - Runtime: Python
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`
   - Instance type: Free
4. Ensure `SECRET_KEY`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD` are configured. The included `render.yaml` generates a secret key and admin password automatically.

## Local run

```bash
pip install -r requirements.txt
python app.py
```

## Important free-tier limitations

Render free web services sleep after 15 minutes without traffic and can take about a minute to wake. Their local filesystem is temporary: SQLite records and local uploads can be lost when the service sleeps, restarts, or redeploys. Use this deployment only for testing; do not enter real customer data or rely on it for actual booking records.

Seeded flights are illustrative only, not live aircraft availability. Booking submissions are enquiries, not confirmed reservations. No payment processing is included.

Before launch, add persistent database/storage, CSRF protection, rate limiting, email verification/password reset, operator inventory and verification, payment processing with verified webhooks, monitoring, legal terms and aviation regulatory review.
