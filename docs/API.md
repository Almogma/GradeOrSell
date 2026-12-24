# API

The complete reference is the committed [`openapi.json`](../apps/api/openapi.json).
While developing, browse it at `/api/docs`.

## Conventions

- Base path `/api/v1`. A breaking change gets a new version.
- JSON in and out. Times are ISO 8601 in UTC. Money will be a decimal **string** with
  a currency code, for example `{"amount": "129.90", "currency": "ILS"}`.
- Authentication is a session cookie set by `POST /auth/login`. Requests that change
  something must come from the application's own origin.
- Something in another user's workspace answers `404`, not `403`, so its existence is
  not revealed.
- Each response has an `X-Request-ID` that also appears in the server logs.

## Errors

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Some values are not valid.",
    "fields": [{ "field": "password", "problem": "too_short" }]
  }
}
```

`code` is stable and is what a client should test. `message` is for developers.

| Status | Codes |
| --- | --- |
| 400 | `wrong_password` |
| 401 | `not_authenticated`, `invalid_credentials` |
| 403 | `forbidden`, `registration_closed`, `cross_origin` |
| 404 | `not_found` |
| 409 | `email_taken`, `collection_name_taken` |
| 422 | `invalid_input` |
| 429 | `rate_limited`, with `Retry-After` in seconds |
| 503 | `service_unavailable` |

## Endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /auth/options` | Whether registration is open |
| `POST /auth/register`, `/auth/login`, `/auth/logout` | Sessions |
| `GET /me` | The signed-in user |
| `PATCH /me/preferences` | Change some preferences |
| `POST /me/password` | Change password and end other sessions |
| `GET, POST /collections` | List and create |
| `GET, PUT, DELETE /collections/{id}` | One collection |
| `GET /admin/system` | System status, administrators only |

Outside the version prefix, `/api/health/live` says the process runs and
`/api/health/ready` says that its database and Redis are usable.
