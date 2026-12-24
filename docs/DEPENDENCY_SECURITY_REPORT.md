# Dependency Security Report

**Inspection date:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**Baseline SHA:** `b48bc985fdcd13d6752f7286f55dfaf8e2219999`

## Actual checks

- `python -m bandit -r backend evaluation scripts -ll`: completed with no issues identified and no medium/high findings.
- `python -m pip_audit -r requirements.txt --cache-dir .audit-cache`: completed against the declared requirements.
- `python scripts/secret_scan.py`: clean, 0 potential secrets.
- `npm ci` in `frontend`: completed; npm reported 2 vulnerabilities (1 moderate, 1 critical).
- `npm audit`: registry audit endpoint was unavailable from this environment, so package-level frontend remediation is not verified.
- Docker daemon: unavailable; no image scan.

## pip-audit result

The current audit reported:

```text
pillow 13.0.0 CVE-2026-137940
Found 1 known vulnerability in 1 package
```

No fix version was reported in the output. Do not invent a Pillow pin. The repository currently uses Pillow for normal image opening/conversion, does not call `ImageMath`, rejects TIFF, and applies upload-size, dimension and decoded-pixel limits. These are mitigations, not a resolution of the advisory.

## Dependency strategy gap

Python dependencies remain minimum-version requirements in `requirements.txt`; there is no generated lock or constraints file. Resolve the Pillow advisory and establish a tested Python 3.11 lock/constraints strategy before production packaging. Re-run pip-audit after every dependency change.
