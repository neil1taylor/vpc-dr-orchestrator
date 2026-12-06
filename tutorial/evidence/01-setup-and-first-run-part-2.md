# Evidence: Verify the DR Orchestrator API on your own computer (part 2)

**Grade:** none. The page was written from the backend code (`backend/app/api/v1`, the mock provider and the seed script) and the product requirements document. It was not run end to end and no run output was captured.

## page-commands
- **Statement:** the commands and endpoints on the page.
- **Source:** the routes in `backend/app/api/v1` and the mock provider in `backend/app/providers`; the tests in `backend/tests` call the same endpoints.
- **Not tested:** this page's sequence of commands against a running backend.
- **Check again:** when the backend routes change.

## example-responses
- **Statement:** the JSON shown after each command.
- **Source:** the response schemas in `backend/app/schemas`. The values and the timestamps are samples, not captured output.
- **Not tested:** the exact response of a running backend.

## Gaps
- **Statement or step:** the whole page, run in mock mode on a fresh database.
- **Why not tested:** no lab or database was available when the page was reviewed on 6 December 2026.
- **What would settle it:** run the page from a clean database with `make dev-db`, `make migrate` and `make seed`, save the output under `evidence/runs/`, and replace the sample responses.

## Page change, 6 December 2026
- A "Clean up" section was added. `podman-compose stop postgres` and `podman-compose down -v` were not run; the volume name `pgdata` is from `docker-compose.yml`.
