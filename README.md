# Proctoring System as a Service

Production-ready Flask service for proctoring video intake and analysis pipeline integration.

## What Is Production-Ready Here

- Environment-driven config and secure cookie settings
- Reverse-proxy support (`ProxyFix`)
- CSRF protection for upload form
- Upload validation with size and extension controls
- Health endpoint: `GET /health`
- Rotating logs + stdout logging
- Gunicorn WSGI entrypoint (`wsgi.py`)
- Container support (`Dockerfile`, `.dockerignore`)

## Local Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Set environment variables (use `.env.example` as reference).
3. Start app:
   ```bash
   python app.py
   ```

## Production Run

```bash
gunicorn --bind 0.0.0.0:5000 --workers 2 --threads 4 --timeout 120 wsgi:app
```

## Docker

```bash
docker build -t proctoring-saas .
docker run -p 5000:5000 --env-file .env proctoring-saas
```

## Important Environment Variables

- `SECRET_KEY`
- `MAX_CONTENT_LENGTH_MB`
- `ALLOWED_VIDEO_EXTENSIONS`
- `SESSION_COOKIE_SECURE` (`true` in HTTPS production)
- `UPLOAD_FOLDER`

## Health Check

- `GET /health`
