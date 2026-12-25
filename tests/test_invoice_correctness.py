import pytest

from backend.model.mock_model import extract_with_mock_heuristic
from backend.schemas.models import ExtractionTask
from backend.verification.evidence_checker import check_evidence_grounding, detect_document_contradictions
from backend.verification.field_validator import validate_cross_fields
from backend.verification.independent_reader import extract_field_value_from_text


def extract(*pages, request=None):
    source = [{"text": text, "page_number": n} for n, text in enumerate(pages, 1)]
    fields = extract_with_mock_heuristic(source, ExtractionTask.INVOICE, requested_fields=request)["fields"]
    for f in fields:
        if f.value is None:
            assert f.model_abstained
        else:
            assert f.evidence_text and f.value in f.evidence_text
            assert check_evidence_grounding(f, source)[0]
    return fields


@pytest.mark.parametrize("label", ["Invoice Total", "Grand Total", "Total", "Invoice Amount", "Net Payable"])
@pytest.mark.parametrize("unit", ["USD", "₹", "EUR", "£"])
def test_distinct_labels_and_pages(label, unit):
    fields = extract("TAX INVOICE\nPO Number: 812\nInvoice Number:\nA-432\nDue Date: 05/06/2026\n"
                     "Invoice Date: 01/06/2026\nTaxable Amount: 1000.00\nTax: 125.00\nDiscount: 25.00",
                     f"Amount paid: 800\nBalance Due: 300\n{label}: {unit} 1,100.00")
    by_name = {f.field_name: f for f in fields}
    assert by_name["invoice_number"].value == "A-432"
    assert by_name["invoice_date"].value == "01/06/2026"
    assert by_name["total_amount"].value == "1,100.00"
    assert by_name["total_amount"].page_number == 2
    assert by_name["currency"].value == unit
    assert by_name["balance_due"].value == "300"
    assert not any(validate_cross_fields(fields).values())


def test_abstention_no_placeholder_or_duplicate():
    fields = extract("Invoice\nPO Number: PO-5231\nDue Date: 20/05/2026\nSubtotal: 990.00\nAmount due: 200.00")
    assert {f.field_name for f in fields if f.model_abstained} == {"invoice_number", "invoice_date", "total_amount"}
    assert len(extract("PO: 123", request=["invoice_number", "invoice_number"])) == 1


def test_duplicate_conflicts_and_wrong_source():
    text = "Subtotal: 1.00\nTax: 0.05\nTotal: 1.04\nTotal: 1.04\nGrand Total: 1.06"
    fields = extract(text)
    totals = [f for f in fields if f.field_name == "total_amount"]
    assert len(totals) == 2
    assert len(validate_cross_fields(fields)["total_amount"]) == 2
    assert detect_document_contradictions(totals[0], [{"text": text}])[0]
    assert extract_field_value_from_text("total_amount", text) is None
    assert not check_evidence_grounding(totals[0], [{"text": "Subtotal: 1.04\nTotal: 11.04"}])[0]


def test_parties_and_item_rows():
    fields = extract("Supplier Name: North Ltd\nBill To: Shop Ltd\nGSTIN: 29ABCDE1234F1Z5\n"
                     "Item | Qty | Amount\nPen | 2 | 40\nBook | 1 | 50")
    values = {f.field_name: f.value for f in fields}
    assert values["vendor_name"] == "North Ltd"
    assert values["customer_name"] == "Shop Ltd"
    assert values["gstin"] == "29ABCDE1234F1Z5"
    assert len([f for f in fields if f.field_name == "line_items"]) == 2


@pytest.mark.parametrize("label", ["Certificate", "Receipt", "ID"])
def test_identifier_number_is_a_complete_label(label):
    key = label.lower() + "_number"
    fields = extract(f"{label} Number: BOX-407", request=[key])
    assert fields[0].value == "BOX-407"
