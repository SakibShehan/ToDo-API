# Todo API Reference

Base URL (local): `http://127.0.0.1:8000`

All requests and responses use JSON. Send `Content-Type: application/json` on requests that have a body. Timestamps are ISO 8601 in UTC.

## Contents

- [Authentication](#authentication)
- [Endpoint summary](#endpoint-summary)
- [Auth endpoints](#auth-endpoints)
- [Password recovery](#password-recovery)
- [Todo endpoints](#todo-endpoints)
- [Tag endpoints](#tag-endpoints)
- [Errors](#errors)
- [Rate limiting](#rate-limiting)
- [Quick start with curl](#quick-start-with-curl)

---

## Authentication

Todo and tag endpoints need a JWT **access token** in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

To get one, register an account and then log in. Access tokens last **30 minutes** and refresh tokens last **1 day**. Refresh tokens rotate on use, and previously used refresh tokens are rejected. Only the `access` token works on the API: a refresh token is rejected with `401`.

Users can only see and change their own todos and tags. Another user's todo or tag returns `404`.

## Endpoint summary

| Method | Path | Auth | Description | Success |
|---|---|---|---|---|
| POST | `/api/auth/register` | No | Create an account | 201 |
| POST | `/api/auth/login` | No | Log in and receive JWT tokens | 200 |
| POST | `/api/auth/refresh` | Refresh token | Rotate a refresh token | 200 |
| POST | `/api/auth/logout` | Yes | Revoke your refresh token | 205 |
| POST | `/api/auth/password-reset` | No | Request password-reset instructions | 202 |
| POST | `/api/auth/password-reset/confirm` | Reset token | Set a new password | 200 |
| POST | `/api/todos` | Yes | Create a todo | 201 |
| GET | `/api/todos` | Yes | List your todos (pagination, filters, search, sorting) | 200 |
| GET | `/api/todos/{id}` | Yes | Get one todo | 200 |
| PUT | `/api/todos/{id}` | Yes | Update a todo (send only the fields that change) | 200 |
| DELETE | `/api/todos/{id}` | Yes | Delete a todo | 204 |
| GET | `/api/tags` | Yes | List your tags (paginated) | 200 |
| POST | `/api/tags` | Yes | Create a tag | 201 |
| GET | `/api/tags/{id}` | Yes | Get one tag | 200 |
| PUT | `/api/tags/{id}` | Yes | Rename a tag | 200 |
| DELETE | `/api/tags/{id}` | Yes | Delete a tag | 204 |

---

## Auth endpoints

### POST `/api/auth/register`

Creates an account. The password is stored hashed and is never returned.

Request:

```json
{
  "name": "Alice",
  "email": "alice@example.com",
  "password": "Str0ng-Pass-2026"
}
```

| Field | Rules |
|---|---|
| `name` | required, up to 150 characters |
| `email` | required, valid email, up to 150 characters, must not be registered already (case-insensitive). Stored in lowercase |
| `password` | required, 8 to 128 characters, and must pass Django's checks (not too common, not all digits) |

Response `201`:

```json
{
  "id": 1,
  "name": "Alice",
  "email": "alice@example.com"
}
```

Errors: `400` for invalid or missing fields, a duplicate email, or a weak password.

```json
{"error": "email: Email is already registered.", "code": 400}
```

### POST `/api/auth/login`

Request:

```json
{
  "email": "alice@example.com",
  "password": "Str0ng-Pass-2026"
}
```

The email is not case-sensitive.

Response `200`:

```json
{
  "access": "<jwt access token>",
  "refresh": "<jwt refresh token>",
  "user": {
    "id": 1,
    "name": "Alice",
    "email": "alice@example.com"
  }
}
```

Use the `access` value as the Bearer token on every other request.

Errors: `400` if a field is missing, and `401` for a wrong email or password. Both cases return the same message on purpose:

```json
{"error": "Invalid email or password.", "code": 401}
```

### POST `/api/auth/refresh`

Send a refresh token received at login. A successful response includes a new access token and a rotated refresh token; the old refresh token can no longer be used.

```json
{"refresh": "<refresh-token>"}
```

### POST `/api/auth/logout`

Requires a valid access token and the same user's refresh token. The refresh token is revoked and cannot be used again.

```json
{"refresh": "<refresh-token>"}
```

Response `205` with no body.

### Password recovery

#### POST `/api/auth/password-reset`

Request reset instructions by email:

```json
{"email": "alice@example.com"}
```

Returns the same `202` response whether or not an active account uses that email. Configure an email backend to deliver the message. Reset tokens expire after one hour and are single-use.

#### POST `/api/auth/password-reset/confirm`

Send the `uid` and `token` from the email with a new password. The new password must pass Django's password validators.

```json
{
  "uid": "<uid-from-email>",
  "token": "<token-from-email>",
  "new_password": "N3w-Str0ng-Pass-2026"
}
```

Successful reset revokes outstanding refresh tokens and invalidates existing access tokens. Invalid, expired, and reused reset tokens return `400`.

---

## Todo endpoints

### The todo object

```json
{
  "id": 1,
  "title": "Pay rent",
  "description": "Transfer before the 5th",
  "is_completed": false,
  "priority": 3,
  "due_date": "2030-01-31",
  "is_overdue": false,
  "tags": ["home"],
  "created_at": "2026-12-10T09:30:12.481233Z",
  "updated_at": "2026-12-10T09:30:12.481233Z"
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | integer | read-only |
| `title` | string | required on create, 1 to 255 characters. Empty and whitespace-only titles are rejected |
| `description` | string | optional, defaults to `""` |
| `is_completed` | boolean | defaults to `false` |
| `priority` | integer | `1` low, `2` medium (default), `3` high |
| `due_date` | string or `null` | `YYYY-MM-DD`, optional. Send `null` to clear it |
| `is_overdue` | boolean | read-only. `true` when the due date is before today and the todo is not completed |
| `tags` | array of strings | up to 10 tags. See [Tags on todos](#tags-on-todos) |
| `created_at`, `updated_at` | string | read-only. `updated_at` refreshes automatically on every change |

Fields you cannot set (`id`, `is_overdue`, `created_at`, `updated_at`, and the owner) are ignored if sent.

### POST `/api/todos`

Request (only `title` is required):

```json
{
  "title": "Pay rent",
  "description": "Transfer before the 5th",
  "priority": 3,
  "due_date": "2030-01-31",
  "tags": ["home"]
}
```

Response `201`: the todo object. The todo belongs to the logged-in user.

Errors (`400`):

| Cause | Example `error` |
|---|---|
| missing title | `title: Title is required.` |
| empty or whitespace title | `title: Title cannot be empty.` |
| title over 255 characters | `title: Title must be at most 255 characters.` |
| invalid priority | `priority: Priority must be 1 (low), 2 (medium) or 3 (high).` |
| invalid date | `due_date: ...` (must be `YYYY-MM-DD`) |
| invalid tags | too many tags, or a blank tag name |
| malformed JSON | `JSON parse error - ...` |

### GET `/api/todos`

Returns your todos, newest first, 10 per page, unless you change that with query parameters. All parameters are optional and can be combined.

| Parameter | Values | Default | Description |
|---|---|---|---|
| `page` | integer, 1 or more | `1` | Page number |
| `limit` | integer, 1 to 100 | `10` | Items per page. Values above 100 are capped at 100, and invalid values fall back to 10 |
| `status` | `completed` or `pending` | all | Filter by completion |
| `priority` | `1`, `2` or `3` | all | Filter by priority |
| `overdue` | `true` | all | Only todos due before today that are not completed. Only `true` is supported |
| `tag` | a tag name | all | Only todos with this tag (not case-sensitive) |
| `search` | text | none | Case-insensitive partial match on the title |
| `sort_by` | `created_at`, `title`, `priority`, `due_date` | `created_at` | Sort field. Todos without a due date always sort last when sorting by `due_date` |
| `order` | `asc` or `desc` | `desc` | Sort direction |

Example:

```
GET /api/todos?status=pending&tag=home&search=rent&sort_by=priority&order=desc&page=1&limit=5
```

Response `200`:

```json
{
  "data": [
    {
      "id": 1,
      "title": "Pay rent",
      "description": "Transfer before the 5th",
      "is_completed": false,
      "priority": 3,
      "due_date": "2030-01-31",
      "is_overdue": false,
      "tags": ["home"],
      "created_at": "2026-12-10T09:30:12.481233Z",
      "updated_at": "2026-12-10T09:30:12.481233Z"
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

`meta.total` counts the todos **after** filtering and searching.

Errors:

| Status | Cause | Example `error` |
|---|---|---|
| 400 | invalid `status` | `status: Must be 'completed' or 'pending'.` |
| 400 | invalid `priority` | `priority: Must be 1 (low), 2 (medium) or 3 (high).` |
| 400 | invalid `overdue` | `overdue: Only 'true' is supported.` |
| 400 | invalid `sort_by` | `sort_by: Must be one of: created_at, title, priority, due_date.` |
| 400 | invalid `order` | `order: Must be 'asc' or 'desc'.` |
| 404 | `page` out of range or not a number | `Invalid page.` |

### GET `/api/todos/{id}`

Response `200`: the todo object. Returns `404` if the todo does not exist or belongs to someone else.

```json
{"error": "No Todo matches the given query.", "code": 404}
```

### PUT `/api/todos/{id}`

Updates a todo. Send **only the fields you want to change**: the other fields keep their values (`PATCH` works the same way).

```json
{"is_completed": true}
```

Response `200`: the updated todo object, with a new `updated_at`.

Errors: `400` for invalid values (for example an empty title), and `404` if the todo is not yours or does not exist.

### DELETE `/api/todos/{id}`

Permanently deletes a todo. Response `204` with no body. `404` if the todo is not yours or does not exist.

### Tags on todos

- Send tags as a list of names: `"tags": ["work", "urgent"]`.
- Names are trimmed and lowercased, and duplicates are removed. A tag that does not exist yet is created automatically.
- Tags belong to you. Another user's tag with the same name is a separate tag.
- On update, `"tags": ["a", "b"]` **replaces** the todo's tags, `"tags": []` removes them all, and leaving out `tags` keeps them as they are.
- Limits: up to 10 tags per todo, and each name up to 50 characters.
- Responses list tag names in alphabetical order.

---

## Tag endpoints

### The tag object

```json
{"id": 1, "name": "home"}
```

### GET `/api/tags`

Lists your tags (alphabetical), using the same `data` and `meta` shape and the `page` and `limit` parameters as the todo list.

```json
{
  "data": [{"id": 1, "name": "home"}, {"id": 2, "name": "work"}],
  "meta": {"total": 2, "page": 1, "limit": 10, "total_pages": 1, "has_next": false, "has_previous": false}
}
```

### POST `/api/tags`

```json
{"name": "Errands"}
```

Response `201`: `{"id": 3, "name": "errands"}` (names are stored lowercase).

Errors: `400` for an empty name, or `tag: Tag already exists.` if you already have that tag (not case-sensitive).

### GET `/api/tags/{id}`

Response `200`: the tag object. `404` if it is not yours or does not exist.

### PUT `/api/tags/{id}`

Renames a tag. The new name must not already be one of your tags.

```json
{"name": "chores"}
```

Response `200`: the updated tag object. Todos that use the tag show the new name.

### DELETE `/api/tags/{id}`

Response `204`. The tag is also removed from every todo that used it. The todos themselves are not deleted.

---

## Errors

Every error uses the same JSON shape:

```json
{"error": "message", "code": 400}
```

| Code | When | Example `error` |
|---|---|---|
| 400 | invalid input or query parameter | `title: Title cannot be empty.` |
| 401 | missing, invalid or expired token, or wrong login | `Authentication credentials were not provided.` |
| 404 | todo or tag not found (or not yours), invalid page, unknown URL | `No Todo matches the given query.` |
| 405 | HTTP method not allowed on that URL | `Method "DELETE" not allowed.` |
| 429 | rate limit exceeded | `Request was throttled. Expected available in 42 seconds.` |
| 500 | unexpected server error | `Internal server error` |

Notes:

- A bad or expired token returns `401` with a message such as `Given token not valid for any token type`.
- For `500` errors the response is always generic. The details are only written to the server log.
- Unknown URLs return a JSON `404` (`Resource not found`) when the server runs with `DEBUG=False`.
- Several validation errors in one request are joined into one message, for example `title: Title is required. priority: ...`.

## Rate limiting

| Who | Limit | Counted by |
|---|---|---|
| Logged-in users | 5 requests per minute (Small for testing purpose)| user |
| Anonymous requests (register and login) | 30 requests per minute | IP address |
| Registration | 5 requests per hour | IP address |
| Login | 5 requests per minute | IP address |
| Refresh | 30 requests per minute | IP address |
| Logout | 10 requests per minute | user |
| Password reset request | 3 requests per hour | IP address |
| Password reset confirmation | 5 requests per hour | IP address |

When you go over the limit, the API returns `429` and a `Retry-After` header with the number of seconds to wait:

```
HTTP/1.1 429 Too Many Requests
Retry-After: 42

{"error": "Request was throttled. Expected available in 42 seconds.", "code": 429}
```

The limits can be changed with the `THROTTLE_RATE_USER` and `THROTTLE_RATE_ANON` environment variables.
Sensitive endpoint limits are configured in `config/settings.py`. Use a shared cache backend when running multiple application instances so throttle counts are shared.

---

## Quick start with curl

```bash
# 1. Register
curl -X POST http://127.0.0.1:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "alice@example.com", "password": "Str0ng-Pass-2026"}'

# 2. Log in and save the access token
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "Str0ng-Pass-2026"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access'])")

# 3. Create a todo
curl -X POST http://127.0.0.1:8000/api/todos \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title": "Pay rent", "priority": 3, "due_date": "2030-01-31", "tags": ["home"]}'

# 4. List, filter and sort
curl "http://127.0.0.1:8000/api/todos?status=pending&sort_by=priority&order=desc" \
  -H "Authorization: Bearer $TOKEN"

# 5. Complete it, then delete it
curl -X PUT http://127.0.0.1:8000/api/todos/1 \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"is_completed": true}'

curl -X DELETE http://127.0.0.1:8000/api/todos/1 -H "Authorization: Bearer $TOKEN"
```

A Postman collection with all of these requests and tests is in `docs/todo-api.postman_collection.json`.