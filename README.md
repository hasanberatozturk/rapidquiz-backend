# rapidquiz-api

Rapid Quiz REST API — Django 5.2 LTS, Django REST Framework, PostgreSQL 18.
Specification: [`docs/Rapid Quiz – Proje Dokümanı.md`](docs/Rapid%20Quiz%20%E2%80%93%20Proje%20Dok%C3%BCman%C4%B1.md)

## Local development

Requirements: Python 3.14, Docker.

```bash
python -m venv .venv
.venv/Scripts/activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements/dev.txt
docker compose up -d db           # PostgreSQL 18 on localhost:5432
python manage.py migrate
python manage.py runserver
```

No `.env` is needed for local work; `config.settings.dev` has safe defaults.
Copy `.env.example` to `.env` to override them.

- Health: http://localhost:8000/api/v1/health/
- API docs: http://localhost:8000/api/docs/
- Admin: http://localhost:8000/yonetim/ (`DJANGO_ADMIN_URL`)

To run everything in containers instead: `docker compose up`.

## Checks

```bash
ruff check . && ruff format --check .
pytest --cov
```

CI (`.github/workflows/ci.yml`) also runs `makemigrations --check` and
`check --deploy` with production settings, and builds the Docker image.

## Settings

| Module | Used by |
| --- | --- |
| `config.settings.dev` | `manage.py` (default) |
| `config.settings.test` | pytest |
| `config.settings.prod` | gunicorn / `config.wsgi` (default) |
