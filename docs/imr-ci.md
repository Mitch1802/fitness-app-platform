# IMR onboarding – Fitness CI foundation

This workflow verifies the current source checkout on a GitHub-hosted disposable runner. It runs on pull requests, pushes to main and manual dispatch. The token is read-only and checkout credentials are not persisted. No registry login/publish, deployment credentials, SSH, server mounts, production access, or cross-repository calls.

Both actual Dockerfiles are built locally. The API image runs Django system checks, migration drift checks and its discovered tests without network access. The smoke test uses a fresh named SQLite volume and an internal Docker network with no published ports. It exercises the real startup migration and static collection, nginx HTML and the anonymous authentication endpoint, migration completeness and SQLite integrity. All fixtures are synthetic and removed after the job. A successful smoke test does not prove complete business behavior or existing-data compatibility.

The current app automatically executes migrations at container startup. Before live TEST updates, the central adapter must establish exact database volume identity, an operator-approved writer fence, a consistent SQLite backup with WAL handling, a separately isolated restore and old/new image migration compatibility. No live mutation or schema downgrade is implied by this CI.

Next: validate CI on main, then establish a dedicated manual main immutable image publisher with source provenance and a reviewed manifest contract. Public-repository workflows must not receive private central SSH or deployment credentials. Keep Katplan as the last application onboarding.
