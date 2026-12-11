# Design notes

Design decisions and their rationale, linked to the PRD/task that made them. Decisions with lasting
architectural weight also get an ADR in [`adr/`](adr/).

## TASK-001 — tracer: `POST /clients` → Postgres (PRD 001)

- **Service mints ids and timestamps** (`uuid4`, `datetime.now(UTC)`) rather than column defaults,
  so the in-memory and Postgres repositories store identical values and the contract suite can
  compare whole `Client` objects (D-022).
- **Unique email is not in `0001_init`.** A unique index without the `409` mapping would turn a
  duplicate into an unhandled `500`; TASK-002 adds the case-insensitive index in its own migration
  together with the `409` problem.
- **problem+json starts here for the two failure paths the tracer introduces**: `422` for an
  invalid/missing/unparseable body (with `errors[]`) and `503` for `DatabaseUnavailable`.
  The Postgres adapter turns `psycopg.OperationalError` (which includes `PoolTimeout`) into
  `DatabaseUnavailable`; the log line names only the exception class (no row data, no URL).
- **Pool opens without waiting** for Postgres, so the API starts while the database is down and
  answers `503` until it comes back. Connections are checked on checkout so one dropped while idle
  (Neon, a Postgres restart) is replaced; a request racing a restart can still get one `503`.
- **`SEARCH_API_DATABASE_URL` is a `SecretStr`** (it carries the password); the migrate CLI's
  "database unreachable" message never prints it (tested).
- **Migrations**: `migrations/NNNN_name.sql`, one transaction per file, ledger row in the same
  transaction, so a failing file leaves neither a half-applied schema nor a ledger entry. File
  reading happens in the sync CLI before the event loop starts (async discipline).
  `MIGRATIONS_DIR` resolves relative to the source tree (editable install, as in the Docker
  image); a wheel install would need the directory passed explicitly.
- **Repository contract suite** (`tests/contracts/client_repository.py`) is subclassed in both
  lanes, so the Fake and the SQL adapter are held to the same behaviour (D-015).

## TASK-002 — client validation, problem+json errors, `GET /clients/{id}`, `/health` (PRD 001)

- **Field rules live on the domain model** (`domain/clients.py`, `Annotated` types): names are
  trimmed then 1–100 chars, `email` per D-027, `description` ≤ 2,000, `social_links` ≤ 10 http(s)
  URLs. Links are validated with Pydantic's `HttpUrl` but kept as submitted (it would add a
  trailing `/`). Custom checks raise `PydanticCustomError`, so `errors[].message` reads
  "Not a valid email address: …" rather than "Value error, …".
- **Malformed id = unknown id.** `GET /clients/{id}` takes the id as `str`; `ClientService.get`
  parses it and raises `ClientNotFound` for both cases, so a typo'd id is a `404`, not a `422`
  (PRD contract). TASK-003 reuses `ClientService.get` for `/clients/{id}/documents`.
- **The duplicate check trusts the database.** The Postgres adapter maps `UniqueViolation` to
  `DuplicateEmail` only when the violated constraint is `clients_email_lower_key`; any other
  unique violation (e.g. a primary-key bug) stays unexpected → `500`. No check-then-insert race.
- **One error shape, including the framework's own.** Starlette `HTTPException`s (unknown route
  `404`, wrong method `405`) are reshaped into problem+json, keeping headers such as `Allow`.
  Unexpected exceptions get a generic `500` body; the handler logs one labelled line (exception
  class, method, path) and Starlette re-raises so uvicorn logs the traceback once — never sent to
  the client.
- **`/health` goes through a `DatabaseProbe` port** (`db/health.py`): `PostgresDatabaseProbe` runs
  `SELECT 1` on a pooled connection; `InMemoryDatabaseProbe` (fakes mode) always passes; tests
  inject a down probe. A failure is the same `DatabaseUnavailable` → `503` problem as everywhere
  else. The pooled-connection helper moved to `db/pool.py` so the repository and the probe share
  one `OperationalError` → `DatabaseUnavailable` mapping.
- **Migration `0002` fails loudly on existing duplicates** (labelled migrate error, API does not
  start). Only local dev data existed; dedupe by hand before migrating if it ever happens.
- **Deferred to TASK-004:** OpenAPI still advertises FastAPI's `HTTPValidationError` for `422` and
  does not list the `404`/`409`/`503` problem responses.
