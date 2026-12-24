# CI Validation Report

## Workflow

`.github/workflows/ci.yml` defines backend tests, compilation, Bandit, pip-audit, frontend `npm ci`, TypeScript checking and production build. Workflow permissions are read-only.

## Local checks

- Backend tests: **62 passed**, 1 deprecation warning.
- Python compilation: passed.
- Bandit: no issues identified.
- Secret scan: clean.
- Frontend `npm ci`: passed.
- Frontend TypeScript: passed.
- Frontend production build: passed with a 592.56 kB JavaScript chunk warning.

## Not verified

No GitHub Actions run, required-check configuration, branch protection, artifact-retention policy or immutable action-SHA review was observed from this checkout. Docker build and image scanning were also not run because the Docker daemon was unavailable.
