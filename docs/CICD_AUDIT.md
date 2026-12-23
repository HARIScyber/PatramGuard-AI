# CI/CD Audit

## Findings

At commit `9e7f524eea2b324b9c017d6edf465f5222932a8c`, no `.github/workflows/` directory or workflow file is present. No GitHub Actions run status was verified. The branch name contains “ci” but does not establish a working pipeline. Therefore PR triggers, main-branch checks, secret scanning, artifacts, deployment, and merge gates are **NOT IMPLEMENTED / NOT VERIFIED** in this checkout.

Local checks performed:

- `python -m pytest -q`: 45 passed, 2 deprecation warnings.
- `npm.cmd run build`: passed; Vite warns that a minified JS chunk is 592.56 kB.
- No lint, Python type-check, coverage, container build, or remote CI run performed/available.
- Real model tests must be an explicitly separate GPU/credential-enabled workflow and must never substitute mock outputs for model validation.

## Recommended pipeline

Create PR workflow triggered on pull requests and pushes to the feature branch. Pin actions by reviewed full SHA and pin Python/Node major versions. Jobs: Python dependency install, Ruff lint, mypy (after fixing/setting scope), pytest with coverage threshold, frontend `npm ci`, TypeScript `tsc --noEmit`, Vite build, Bandit, pip-audit, and Gitleaks. Fail on scanner/test errors; upload only sanitized reports. No model token is needed for ordinary CI.

On default branch, repeat required checks and build a Docker image. Run integration tests against temporary SQLite and local mock adapter. Add image scanning (Trivy) if Docker build is supported. Do not publish/deploy without protected environment approval and configured registry credentials.

Add a manually triggered GPU workflow only after obtaining protected HF credentials and a GPU runner. It should verify the configured immutable model revision, endpoint identity and real inference smoke test. Mark artifacts clearly as real-model validation; do not store private documents or secrets.

## Merge readiness

**Not independently established.** Local checks pass, but remote CI does not exist in the inspected tree and GitHub branch protection/settings were not queried. Add workflows, configure required checks in GitHub, then inspect the actual run before describing CI as green.

