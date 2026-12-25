from evaluation.cpu_validation import summarize


def test_empty_acceptance_and_no_answer_denominators():
    report = summarize([
        {"expected": "50", "values": ["50"], "decisions": ["SEND_FOR_REVIEW"], "exact": True, "support": [True]},
        {"expected": None, "values": [], "decisions": ["ABSTAIN"], "exact": True, "support": []},
        {"expected": "20", "values": [], "decisions": [], "exact": False, "support": []},
    ])
    assert report["exact_match"] == 0.66667
    assert report["precision"] == 1
    assert report["recall"] == 0.5
    assert report["accepted_accuracy"] is None
    assert report["coverage"] == 0
    assert report["false_acceptance"] == 0
