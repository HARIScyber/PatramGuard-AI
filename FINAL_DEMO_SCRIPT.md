# PatramGuard AI — 3-Minute Demo Script

**Total Duration:** ≤ 3:00 minutes  
**Pre-flight:** Start backend (`uvicorn backend.main:app --port 8000`) and frontend (`npm run dev`), and ensure demo files exist in `datasets/demo/`.

---

## 0:00 – 0:25 | Opening & Honesty Banner
- Show the **Overview Dashboard**.
- Point to the amber banner: *"TEST-ONLY FALLBACK ACTIVE — because this laptop has 7.8 GB RAM and no CUDA GPU, PatramGuard transparently reports that it is not running live 14.45 GiB Patram 1.5 - 7B weights, while still offering real `transformers` and `vLLM` adapters."*
- Highlight the 3 core guarantees: **ACCEPT**, **SEND FOR REVIEW**, **ABSTAIN** — plus **QUARANTINE** on security threats.

## 0:25 – 0:55 | Live Clean Invoice → ACCEPT + Evidence Viewer
- Open **Document Upload**, drop `datasets/demo/clean_invoice.pdf`, select **Invoice Extraction**, click **Run PatramGuard Verification Pipeline**.
- On **Extraction Results**, show grounded fields (`ACCEPT`), PII flags (`GSTIN`, `EMAIL`, `PHONE`), and calibrated risk bars.
- Click **Evidence Viewer** to show the page image with the **bounding-box overlay** and the **2× CLAHE enhanced crop**.

## 0:55 – 1:30 | Conflicting Invoice → SEND FOR REVIEW + Human Review
- Upload `datasets/demo/conflicting_invoice.pdf`.
- Show PatramGuard catching: **math mismatch** (`5000 + 900 != 6400`), **duplicate conflicting total** (`6400` vs `5900`), and **date inversion** (`due_date < invoice_date`).
- Open **Human Review**, enter correction `5900.00`, click **Save Correction** — emphasize reviewer decision is persisted **separately** from model decision.

## 1:30 – 2:00 | Blurred Scan & Malicious PDFs → ABSTAIN & QUARANTINE
- Upload `datasets/demo/blurred_receipt_scan.png` → show `0 ACCEPT`, honest `ABSTAIN`.
- Upload `datasets/demo/malicious_js_test.pdf` → show **SecurityAgent** catching `/OpenAction` + `/JavaScript` via **YARA** and **quarantining before model inference**.
- Briefly open **Security Center** and run the interactive **Prompt-Injection Tester** on hidden white-text override payloads.

## 2:00 – 2:45 | Benchmark Evidence (E1–E5) & Risk-Coverage Curve
- Open **Benchmark Dashboard**, click **Run StressBench Evaluation** (or show latest measured run `eval_2fdc83dc19`).
- Highlight measured **StressBench (test split, N=80, dev-calibrated, simulated extractor)**:
  - **E1 (Direct):** 60.0% silent error rate (48 silent errors), 0% security pass
  - **E5 (PatramGuard):** **0.0% silent error rate**, **100.0% accepted accuracy**, **100.0% security pass** at 30.0% coverage (56.2% sent for review, 13.8% abstained).
- Show the **Risk-Coverage Curve** explaining the honest coverage-vs-safety trade-off.

## 2:45 – 3:00 | Close
- Reiterate: *Every component is modular, tested (`20/20 pytest` passing), audited (`0` High Bandit findings, `0` secrets), and ready to attach directly to a GPU `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code` endpoint.*
