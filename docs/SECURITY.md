# Security requirements and threat model

Review these requirements before adding an API feature that handles authentication, authorization, user data, or state changes. Update the tests and this document when behavior or trust boundaries change.

## Security requirements

- Authentication uses short-lived JWT access tokens (30 minutes) and rotating, one-day refresh tokens. Reuse, logout, and password reset revoke refresh tokens; password reset also invalidates access tokens.
- Account recovery sends expiring, single-use tokens by email. Requests must not reveal whether an account exists. Passwords must pass Django's configured validators.
- A regular user can access only their own todos and tags. Administrative privileges are granted only through Django's staff/superuser controls, never through public registration.
- Validate request data through DRF serializers. Use Django ORM querysets; if raw SQL becomes necessary, use parameterized queries and review it explicitly.
- Apply throttling to registration, login, refresh, logout, password recovery, and ordinary authenticated API traffic.
- Derive todo ownership from the authenticated user. Keep field validation, ownership, completion state, date/priority, tag limits, and deletion behavior covered by tests.
- Do not log passwords, JWTs, password-reset tokens, or request bodies. Keep production secrets and SMTP credentials outside source control.
- Add tests for allowed behavior, invalid input, unauthenticated access, cross-user access, privilege escalation, token replay, and throttling for each security-sensitive feature.

## Current todo rules

- A todo requires a nonblank title of at most 255 characters. Description defaults to an empty string; priority is 1 (low), 2 (medium/default), or 3 (high).
- A due date is optional and may be set or cleared. A todo is overdue only when its due date is before the current local date and it is not completed.
- Tags are trimmed and lowercased, duplicates are removed, a user's tag names are unique, and a todo can have at most 10 tags of up to 50 characters each.
- Updates preserve omitted fields; a supplied `tags` list replaces the set of tags. Completion may be toggled. Deletion permanently removes the todo.
- The API ignores client-supplied ownership and assigns new todos and tags to the authenticated user.

## Roles and access

- **USER**: an authenticated account with `is_staff=False` and `is_superuser=False`; may manage only their own todos and tags.
- **ADMIN**: an account explicitly granted Django staff privileges; access to the Django admin is still governed by Django permissions. Only a superuser can grant or remove privilege fields.
- Public registration cannot set staff, superuser, group, or permission fields.

## Threat model

### Assets and trust boundaries

- Account passwords, access/refresh JWTs, password-reset tokens, Django's `SECRET_KEY`, and SMTP credentials.
- Private todo/tag content and the association between that content and its owner.
- Untrusted clients cross the HTTP boundary into DRF views, serializers, ORM queries, and the SQLite database. Password recovery additionally crosses the application-to-email-provider boundary.

### Main threats and controls

| Threat | Controls |
|---|---|
| Password guessing or account enumeration | Generic login/reset responses, endpoint-specific throttles, password validators |
| Stolen or replayed JWTs | Short-lived access tokens, refresh rotation and blacklisting, logout, password-change token revocation |
| IDOR / cross-user reads or writes | User-scoped querysets, object ownership permissions, regression tests |
| Privilege escalation | Registration serializer allow-list, Django staff/superuser separation, admin privilege tests |
| Injection or malformed data | DRF validation and Django ORM parameterization |
| Reset-token theft or replay | One-hour expiry, single-use token checks, reset-token throttling, no token/request-body logging |
| Brute force against public endpoints | Scoped DRF throttles and `429` responses |

### Deployment assumptions and residual risks

- Production must use HTTPS, a strong secret key, correct `ALLOWED_HOSTS`, and a real SMTP backend configured through environment variables. The console mail backend is for development only.
- DRF's default in-memory cache is suitable only for a single process. Configure a shared cache before running multiple application instances; otherwise throttling is per process.
- SQLite and the Django admin are intended for this project's current deployment scale. Reassess database access, backups, admin exposure, email delivery, and cache behavior before expanding deployment or adding integrations.
