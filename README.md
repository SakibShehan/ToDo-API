# Todo API

A RESTful Todo List API built with **Django** and **Django REST Framework**. Users register, log in with JWT, and manage their own todos, with pagination, filtering, sorting, search, tags, due dates and priorities.

## Features

- CRUD for todos (`/api/todos`)
- User registration and login with JWT authentication
- Every todo belongs to a user, and users only ever see their own data
- List endpoint with pagination, status filter, title search and sorting
- Tags: per-user tags (many-to-many) with a tag filter and `/api/tags` endpoints
- Due dates and priorities: sort by priority or due date, filter overdue todos
- Rate limiting: per user and per IP, with `429` and `Retry-After`
- Input validation and one consistent JSON error format: `{"error": "...", "code": 400}`
- Global error handling (no stack traces sent to clients) and request logging
- Unit and integration tests
- Docker support: one command starts the API with a persistent database

## Tech stack

- Python 3.12
- Django 6.1 and Django REST Framework
- djangorestframework-simplejwt (JWT)
- SQLite
- gunicorn (production server in Docker)
- python-dotenv (environment configuration)

## Project structure

```
todo-api/
├── config/               # settings, root URLs, error handling, request logging
│   ├── exceptions.py     # consistent JSON errors + global 500 handler
│   ├── error_views.py    # JSON 404/500 for errors outside the API views
│   ├── middleware.py     # request logging
│   ├── factories.py      # helpers for tests
│   └── tests/
├── todos/                # Todo and Tag models, serializers, views, pagination
│   └── tests/
├── users/                # registration and login
│   └── tests/
├── docs/
│   ├── API.md                                # full API reference
│   └── todo-api.postman_collection.json      # Postman collection
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .env.example
├── requirements.txt
├── requirements-dev.txt
└── manage.py
```

## Getting started (local)

Requirements: Python 3.12 or newer and git.

```bash
# 1. Clone and enter the project
git clone https://github.com/SakibShehan/todo-api.git
cd todo-api

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your environment file and set SECRET_KEY
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(50))"    # paste the output as SECRET_KEY in .env

# 5. Create the database tables
python manage.py migrate

# 6. Start the server
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000`.

## Run with Docker

Requires Docker with Compose.

```bash
cp .env.example .env        # then set SECRET_KEY as shown above
docker compose up --build
```

The API is at `http://127.0.0.1:8000`. The SQLite database lives in a Docker volume, so your data survives restarts.

```bash
docker compose up -d --build     # run in the background
docker compose logs -f           # follow the logs
docker compose down              # stop (keeps your data)
docker compose down -v           # stop and delete the database
docker compose run --rm api python manage.py test    # run the tests inside the container
```

The container runs with `DEBUG=False`, applies migrations on start, and serves the API with gunicorn.

## Environment variables

Set these in `.env` (never commit this file). `.env.example` shows the format.

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key. It also signs the JWTs, so keep it private and stable. Changing it logs everyone out | none (required in Docker) |
| `DEBUG` | `True` for development, `False` for production | `False` |
| `ALLOWED_HOSTS` | Comma-separated hostnames the app serves | `localhost,127.0.0.1` |
| `THROTTLE_RATE_USER` | Rate limit for logged-in users | `5/min (small for test purpose)` |
| `THROTTLE_RATE_ANON` | Rate limit per IP for anonymous requests (register and login) | `30/min` |
| `DB_PATH` | Location of the SQLite file (Docker sets it to `/data/db.sqlite3`) | `db.sqlite3` in the project folder |

Rates use the form `number/unit`, where unit is `sec`, `min`, `hour` or `day`.

## Running the tests

Install optional development tools to run coverage and dependency scans:

```bash
pip install -r requirements-dev.txt
coverage run manage.py test
pip-audit -r requirements.txt
pip-audit -r requirements-dev.txt
deptry . --per-rule-ignores 'DEP002=asgiref|gunicorn|PyJWT|sqlparse'
```

The dependency security workflow runs these scans on pushes, pull requests, and weekly. Dependabot checks Python, Docker, and GitHub Actions dependencies weekly and proposes update pull requests. The Docker base image is pinned by digest.

```bash
python manage.py test              # run everything
python manage.py test todos        # one app
python manage.py test -v 2         # show each test name
```

Tests use a temporary database, so your local data is never touched.

## API overview

All todo and tag endpoints need `Authorization: Bearer <access_token>`.

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | No | Create an account |
| POST | `/api/auth/login` | No | Get JWT tokens |
| POST | `/api/todos` | Yes | Create a todo |
| GET | `/api/todos` | Yes | List todos (pagination, filters, search, sorting) |
| GET | `/api/todos/{id}` | Yes | Get one todo |
| PUT | `/api/todos/{id}` | Yes | Update a todo (send only the fields that change) |
| DELETE | `/api/todos/{id}` | Yes | Delete a todo |
| GET | `/api/tags` | Yes | List your tags |
| POST | `/api/tags` | Yes | Create a tag |
| GET, PUT, DELETE | `/api/tags/{id}` | Yes | Read, rename or delete a tag |

List query parameters: `page`, `limit`, `status`, `priority`, `overdue`, `tag`, `search`, `sort_by`, `order`.

The full reference, with every field, parameter, example and error, is in [docs/API.md](docs/API.md).

## Sample requests

```bash
# Register
curl -X POST http://127.0.0.1:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "alice@example.com", "password": "Str0ng-Pass-2026"}'

# Log in and keep the access token in a variable
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "Str0ng-Pass-2026"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access'])")

# Create a todo with priority, due date and tags
curl -X POST http://127.0.0.1:8000/api/todos \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Pay rent", "priority": 3, "due_date": "2030-01-31", "tags": ["home"]}'

# List pending todos, highest priority first, 5 per page
curl "http://127.0.0.1:8000/api/todos?status=pending&sort_by=priority&order=desc&limit=5" \
  -H "Authorization: Bearer $TOKEN"

# Overdue todos, or todos with a tag, or a title search
curl "http://127.0.0.1:8000/api/todos?overdue=true" -H "Authorization: Bearer $TOKEN"
curl "http://127.0.0.1:8000/api/todos?tag=home" -H "Authorization: Bearer $TOKEN"
curl "http://127.0.0.1:8000/api/todos?search=rent" -H "Authorization: Bearer $TOKEN"

# Mark a todo as completed
curl -X PUT http://127.0.0.1:8000/api/todos/1 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"is_completed": true}'

# List your tags, and delete a todo
curl http://127.0.0.1:8000/api/tags -H "Authorization: Bearer $TOKEN"
curl -X DELETE http://127.0.0.1:8000/api/todos/1 -H "Authorization: Bearer $TOKEN"
```

## Postman

A ready-made collection is in [docs/todo-api.postman_collection.json](docs/todo-api.postman_collection.json).

1. Import the file into Postman.
2. Start the API (locally or with Docker). The collection's `baseUrl` variable is `http://127.0.0.1:8000`, so change it if the API runs elsewhere.
3. Click the collection and choose **Run** to run every request and test in order, or run **Auth > Login** first and then try requests one by one.

## Error format

Every error has the same shape:

```json
{"error": "title: Title cannot be empty.", "code": 400}
```

| Code | Meaning |
|---|---|
| 400 | invalid input or query parameter |
| 401 | missing, invalid or expired token, or wrong login |
| 404 | not found (including another user's todo), or an invalid page |
| 405 | method not allowed |
| 429 | rate limit exceeded (see the `Retry-After` header) |
| 500 | unexpected server error (details are only written to the server log) |

## Rate limiting

Logged-in users get 5 requests ( keeps it small for easy testing purpose) per minute, and anonymous requests (register and login) get 30 per minute per IP. Past the limit the API returns `429` with a `Retry-After` header. Change the limits with `THROTTLE_RATE_USER` and `THROTTLE_RATE_ANON`.

The counters are kept in memory inside each server process, which is fine for this project. A multi-process deployment would use a shared cache such as Redis.

## Design notes

- Passwords are hashed (Bcrypt) by Django and are never returned by the API.
- Another user's todo or tag returns `404`, not `403`, so the API does not reveal which IDs exist.
- Logging in uses the email address. Internally the email is stored as the Django username, in lowercase.
- Access tokens last 30 minutes and refresh tokens last 1 day (`SIMPLE_JWT` in `config/settings.py`). Only access tokens work on the API.
- `PUT` is a partial update, so clients only send the fields they want to change.
- Todos are deleted permanently (hard delete).
- "Overdue" means the due date is before today (server date) and the todo is not completed.

 

## Assignment coverage

| Phase | Covered |
|---|---|
| 1. Foundation | project setup, SQLite, create/list/get/update/delete todos |
| 2. Validation and error handling | title validation, consistent error format, global handler, request logging |
| 3. Filtering, sorting and pagination | `page`/`limit`, status filter, `sort_by`/`order`, title search |
| 4. Authentication and authorization | register, login (JWT), protected routes, user-scoped todos |
| 5. Testing and documentation | unit and integration tests, API reference, Postman collection, this README |
| 6. Bonus | rate limiting, tags, due dates and priority, Docker |

