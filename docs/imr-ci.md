# IMR onboarding – Fitness CI foundation

This workflow verifies the current source checkout on a GitHub-hosted disposable runner. It runs on pull requests, pushes to main and manual dispatch. The token is read-only and checkout credentials are not persisted. No registry login/publish, deployment credentials, SSH, server mounts, production access, or cross-repository calls.

Both actual Dockerfiles are built locally. The API image runs Django system checks, migration drift checks and its discovered tests without network access. The smoke test uses a fresh named SQLite volume and an internal Docker network with no published ports. It exercises the real startup migration and static collection, nginx HTML and the anonymous authentication endpoint, migration completeness and SQLite integrity. All fixtures are synthetic and removed after the job. A successful smoke test does not prove complete business behavior or existing-data compatibility.

The current app automatically executes migrations at container startup. Before live TEST updates, the central adapter must establish exact database volume identity, an operator-approved writer fence, a consistent SQLite backup with WAL handling, a separately isolated restore and old/new image migration compatibility. No live mutation or schema downgrade is implied by this CI.

Next: validate CI on main, then establish a dedicated manual main immutable image publisher with source provenance and a reviewed manifest contract. Public-repository workflows must not receive private central SSH or deployment credentials. Keep Katplan as the last application onboarding.

## Smoke-test correction (2026-12-16)

Source PR #29 passed PR CI 49808993364 but main CI [49809506560](https://github.com/Mitch1802/fitness-app-platform/actions/runs/49809506560) failed with exit 141 in the smoke test. Logs show auth status recovered from HTTP 502 to HTTP 200 and the frontend returned HTTP 200 with 70,751 bytes. Under pipefail, the original streaming grep -q can close the pipe early and cause SIGPIPE. The common smoke script now saves the full HTML response before checking it, and explicitly fails if the API readiness deadline is exhausted. Both CI and the manual publisher use the same test. No validation disabled; migration and SQLite checks remain mandatory. A fresh successful first-attempt main CI on the corrected commit is required before publication.
