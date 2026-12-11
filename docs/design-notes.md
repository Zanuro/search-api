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
