# rapidquiz-backend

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
python manage.py seed_questions --placeholders   # real banks + placeholders for the rest
python manage.py runserver
```

No `.env` is needed for local work; `config.settings.dev` has safe defaults.
Copy `.env.example` to `.env` to override them.

- Health: http://localhost:8000/api/v1/health/
- API docs: http://localhost:8000/api/docs/
- Admin: http://localhost:8000/yonetim/ (`DJANGO_ADMIN_URL`)

To run everything in containers instead: `docker compose up`.

## API

Base path `/api/v1/`; the OpenAPI schema is at `/api/schema/` and Swagger UI at
`/api/docs/`. Every error has the body `{"error": {"code": "...", "message": "..."}}`.

| Method and path | Auth | Purpose |
| --- | --- | --- |
| GET `/categories/` | – | Active categories with `question_count` |
| GET `/categories/{slug}/leaderboard/` | – | Top 10 (cached 10 s) |
| POST `/games/` | – | Start a game → `game_id`, `play_token`, `question_ids` (20/min per IP) |
| GET `/games/{id}/current/` | Game | Current question; its timer starts on the first call |
| POST `/games/{id}/answer/` | Game | `{"position", "choice_id"}` → result and the correct choice |
| GET `/games/{id}/result/` | Game | Summary of a finished game |
| POST `/games/{id}/submit/` | Game | `{"nickname"}` → rank (10/min per IP) |
| GET `/health/` | – | Health check (database included) |

Game endpoints need `Authorization: Game <play_token>`. Choice `id`s are display
slots 1-4 of that game, not database ids. Clients keep the last game's
`question_ids` and send them as `exclude_question_ids` when starting the next one.

## Question bank

Questions live in `apps/quiz/fixtures/`: `categories.json` and one
`questions/<slug>.json` per category (40 questions, 14 easy / 16 medium / 10 hard).
The format is described at the top of `apps/quiz/question_bank.py`.

- `python manage.py seed_questions` loads categories and the questions of every
  category that has none yet. `--if-empty` skips filled categories silently
  (used by the pre-deploy job), so edits made in the admin are never overwritten.
- `--placeholders` (DEBUG only) fills categories without a bank file with
  placeholder questions for development.
- `python manage.py check_questions` verifies that every active category has exactly
  40 active questions with 4 choices and 1 correct answer (`--strict` also fails
  on warnings such as placeholders).
- `pytest tests/test_question_bank.py` validates the files and runs every code
  question to make sure the marked answer is the real output: Python and Algoritma
  in-process, JavaScript with Node.js, SQL on the PostgreSQL test database.

## Checks

```bash
ruff check . && ruff format --check .
pytest --cov
```

CI (`.github/workflows/ci.yml`) also runs `makemigrations --check` and
`check --deploy` with production settings, and builds the Docker image.

## Deployment

See [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Settings

| Module | Used by |
| --- | --- |
| `config.settings.dev` | `manage.py` (default) |
| `config.settings.test` | pytest |
| `config.settings.prod` | gunicorn / `config.wsgi` (default) |
