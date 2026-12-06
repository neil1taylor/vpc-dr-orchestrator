# Evidence: Connect an IBM Cloud account and discover VPC resources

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
- The account and scan requests were each shown twice, once to print and once to save the ID, which created two accounts or scans. Each now runs once and the ID is read from the saved response in `/tmp/response.json`. The same change was made on pages 03, 04, 05, 07, 08, 09, 10, 11 and 12.
