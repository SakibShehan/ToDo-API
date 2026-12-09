# Todo API Reference

Base URL (local): `http://127.0.0.1:8000`

All requests and responses use JSON. Send `Content-Type: application/json` on requests with a body.

## Authentication

Todo endpoints need a JWT **access token**:

```
Authorization: Bearer <access_token>
```

Get one by registering, then logging in. Access tokens last 30 minutes, and refresh tokens last 1 day. Use the `access` token only, since a refresh token is rejected on todo endpoints.

## Endpoints

| Method | Path | Auth | Description | Success |
|---|---|---|---|---|
| POST | `/api/auth/register` | No | Create an account | 201 |
| POST | `/api/auth/login` | No | Log in, receive JWT tokens | 200 |
| POST | `/api/todos` | Yes | Create a todo | 201 |
| GET | `/api/todos` | Yes | List your todos (paginated, filterable, sortable, searchable) | 200 |
| GET | `/api/todos/{id}` | Yes | Get one of your todos | 200 |
| PUT | `/api/todos/{id}` | Yes | Update title, description or is_completed (send only what changes) | 200 |
| DELETE | `/api/todos/{id}` | Yes | Delete one of your todos | 204 |

Users can only access their own todos. Another user's todo returns `404`.

---

## Auth

### POST `/api/auth/register`

Request:
```json
{"name": "Alice", "email": "alice@example.com", "password": "Str0ng-Pass-2026"}
```

Response `201`:
```json
{"id": 1, "name": "Alice", "email": "alice@example.com"}
```

Rules: `name` and `email` are required, the email must be valid and unused (case-insensitive), and the password must be at least 8 characters and pass Django's strength checks (not too common, not all digits). The password is stored hashed.

### POST `/api/auth/login`

Request:
```json
{"email": "alice@example.com", "password": "Str0ng-Pass-2026"}
```

Response `200`:
```json
{
  "access": "<jwt>",
  "refresh": "<jwt>",
  "user": {"id": 1, "name": "Alice", "email": "alice@example.com"}
}
```

Wrong email or password returns `401` `{"error": "Invalid email or password.", "code": 401}`.

---

## Todos

### Todo object

```json
{
  "id": 1,
  "title": "Buy milk",
  "description": "2 liters",
  "is_completed": false,
  "created_at": "2026-12-09T10:15:02.114321Z",
  "updated_at": "2026-12-09T10:15:02.114321Z"
}
```

### POST `/api/todos`

Request (`title` required, 1 to 255 characters, `description` optional):
```json
{"title": "Buy milk", "description": "2 liters"}
```
Response `201`: the todo object.

### GET `/api/todos`

Query parameters (all optional):

| Parameter | Values | Default | Description |
|---|---|---|---|
| `page` | integer >= 1 | `1` | Page number |
| `limit` | integer 1 to 100 | `10` | Items per page |
| `status` | `completed` or `pending` | all | Filter by completion |
| `search` | text | none | Case-insensitive partial match on title |
| `sort_by` | `created_at` or `title` | `created_at` | Sort field |
| `order` | `asc` or `desc` | `desc` | Sort direction |

Example: `GET /api/todos?status=pending&search=milk&sort_by=title&order=asc&page=1&limit=5`

Response `200`:
```json
{
  "data": [
    {
      "id": 1,
      "title": "Buy milk",
      "description": "2 liters",
      "is_completed": false,
      "created_at": "2026-12-09T10:15:02.114321Z",
      "updated_at": "2026-12-09T10:15:02.114321Z"
    }
  ],
  "meta": {
    "total": 1,
    "page": 1,
    "limit": 5,
    "total_pages": 1,
    "has_next": false,
    "has_previous": false
  }
}
```

Notes: `meta.total` counts the items **after** filtering. An out-of-range `page` returns `404`. A `limit` above 100 is capped at 100. Invalid `status`, `sort_by` or `order` values return `400`.

### GET `/api/todos/{id}`

Response `200`: the todo object. `404` if it doesn't exist or isn't yours.

### PUT `/api/todos/{id}`

Send only the fields you want to change:
```json
{"is_completed": true}
```
Response `200`: the updated todo object. `updated_at` is refreshed automatically.

### DELETE `/api/todos/{id}`

Response `204` with no body (a permanent delete).

---

## Errors

Every error uses the same shape:

```json
{"error": "message", "code": 400}
```

| Code | When | Example `error` |
|---|---|---|
| 400 | Invalid input or query parameter | `title: Title cannot be empty.` |
| 401 | Missing, invalid or expired token, or bad login | `Authentication credentials were not provided.` |
| 404 | Todo not found (or not yours), invalid page, unknown URL | `No Todo matches the given query.` |
| 405 | HTTP method not allowed on that URL | `Method "DELETE" not allowed.` |
| 500 | Unexpected server error (details are only in the server log) | `Internal server error` |

## Quick start with curl

```bash
# 1. Register
curl -X POST http://127.0.0.1:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "alice@example.com", "password": "Str0ng-Pass-2026"}'

# 2. Log in and copy the "access" value
curl -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "Str0ng-Pass-2026"}'

# 3. Create and list todos
curl -X POST http://127.0.0.1:8000/api/todos \
  -H "Authorization: Bearer <access>" -H "Content-Type: application/json" \
  -d '{"title": "Buy milk"}'

curl "http://127.0.0.1:8000/api/todos?status=pending" -H "Authorization: Bearer <access>"
```