# Extraction correctness | 25 December 2026

**PASS on the tested layouts.** Baseline 80 tests. After the change 103 passed, zero failed or skipped. The API test now asserts INV-2026-0412 and 11800.00 on the repository's clean PDF. Both passed with automatic selection of the test-only reader.

The old unbounded INV alternative consumed the start of INVOICE. A bare total alternative matched inside Subtotal. Global value searches then attached the first matching line even when another page carried the actual label. Native extraction, secondary reading and contradiction checks now use one label grammar, exact monetary comparisons and page-specific evidence. Shared parsing is a source of correlated errors. The heuristic no longer invents model confidence.

Distinct candidates survive for review. A conflicting total prevents a single independent answer. Missing requested fields and core invoice fields abstain. Item rows retain their printed text. The suite covers suppliers, customers, GSTIN, dates, purchase orders, balances, paid amounts, five total labels, four currency markers, discounts, one-cent errors and two pages. See tests/test_invoice_correctness.py and tests/test_api_e2e.py.

Scope is labeled text. Rows support item labels and delimited quantities, not general table reconstruction. Decimal-comma currencies, complex tax schedules and unlabeled columns need separate fixtures. An amount due alone is deliberately insufficient proof of invoice total.


## Follow-up verification

The first CPU policy run exposed an additional prefix match on Certificate Number. The short Num variant returned “ber”. Matching the complete identifier label fixed that case. Three new regression tests cover receipt, certificate and ID number labels. The final application suite also checked all 12 native fields, including their source boxes. Under RapidOCR the native clean PDF accepted the printed total. With OCR explicitly disabled, no field was accepted.
