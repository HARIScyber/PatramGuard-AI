# CI validation | 25 December 2026

**Local checks PASS. Hosted result NOT RUN.** The read-only [GitHub Actions query for f395473](https://api.github.com/repos/HARIScyber/PatramGuard-AI/actions/runs?head_sha=f395473b65a101f193a49f567cf4a4c49457d2c7) returned total_count 0. No run ID or conclusion exists in that response. No commit, branch change or push occurred.

The existing workflow runs on pull requests and the local edit already added main and phase5 branch pushes. Preserved those triggers. Added Ruff 0.5.4, dependency consistency, workflow and JSON structure, application imports, OpenAPI validation and a frontend rendering test. Kept the existing compilation, pytest, TypeScript, build and repository hygiene jobs. Ordinary tests require no model access. The explicit CPU integration environment is separate.

| Local check | Result |
|---|---|
| Compileall, OpenAPI and configuration | PASS. Local YAML structure validation does not execute GitHub Actions. |
| Ruff | PASS. Initial 18 findings comprised nine unused imports, two unused variables and seven imports following CLI path setup. Removed unused imports, used the GPU properties and moved CLI imports into their entry points. |
| Pytest | PASS. 113 passed, 0 failed, 0 skipped in each final run. Two Starlette dependency warnings. |
| Package consistency | PASS for base and CPU environments. RapidOCR initially required the named OpenCV distribution in addition to inherited headless metadata. Installed matching OpenCV 5.1.0.95 only inside the virtual environment. |
| Repository pattern scan | PASS within the existing scanner's scope. Local environment directories excluded. |
| Frontend | PASS. TypeScript, one Node rendering test and Vite production build. Bundle size warning at 594.39 kB minified. |
| Other checks | NOT RUN locally for Bandit and dependency vulnerability discovery. The workflow retains its existing checks. No claim of a clean vulnerability assessment. |

Local Windows checks used Python 3.11.9, Node 24.22.1 and existing frontend dependencies. Hosted Linux uses Node 20 and a fresh install. The master report lists exact commands and prior failures.
