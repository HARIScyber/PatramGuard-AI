# Final Remaining Tasks

| Task | Status | What remains |
|---|---|---|
| Review local code/report changes | NOT_RUN | Inspect diff; no commit/push was performed. |
| Source bundle rebuild and manifest check | PASS | Rebuilt from this working tree; manifest commit equals HEAD and records dirty worktree state. Rebuild after further edits. |
| Open notebook in Colab and execute CPU OCR | NOT_RUN | Upload bundle+sidecar; run through OCR cells; save real OCR reports. CPU-only or T4 is sufficient for this path. |
| Execute genuine Patram inference | BLOCKED | Only if free runtime meets gates and user has accepted gated model access. Add `HF_TOKEN` as Colab Secret; capture genuine inference report. |
| Verify Patram adapter smoke | NOT_RUN | Run `scripts/verify_real_patram.py` with pinned revision and compare real output. |
| Verify full application API integration | NOT_RUN | Authenticated upload and extract request; assert ownership control and persisted records against genuine adapter. |
| GitHub CI workflow run | NOT_RUN | Workflow now triggers on `phase5/**`; push/PR is required to observe a hosted check. User authorization is required before push. |
| Bandit, pip-audit, frontend build | NOT_RUN | Run locally or inspect hosted workflow results. |
| Production / Milestone D | NOT_RUN | Out of scope; do not start. |

## Commands to run next (PowerShell, repository root)

```powershell
git status --short --branch
git rev-parse HEAD
python -m compileall -q backend evaluation scripts colab/scripts
python -m pytest -q
python -m scripts.secret_scan
python colab/scripts/build_source_bundle.py
```

Then open `colab/patramguard_colab_gpu.ipynb` in Colab and run sequentially. The notebook runs real CPU OCR before considering Patram. If model hardware/access gates pass, it loads the official model at the resolved immutable revision. After downloading the result ZIP and its sidecar, import with:

```powershell
python colab/scripts/validate_artifacts.py .\colab_validation_results.zip --sha256 <sha-from-sidecar>
```

Keep final classification **LOCAL_MVP** until genuine model and complete application API evidence exists.
