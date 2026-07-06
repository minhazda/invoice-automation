from invoice_automation import metrics
from invoice_automation.generate import generate
from invoice_automation.pipeline import run


def test_generate_then_run_accounts_for_every_document(tmp_data):
    summary = generate(count=12, broken_rate=0.25, seed=1)
    assert summary["generated"] == 12

    result = run()
    # Every generated invoice is either booked or queued — nothing lost.
    assert result["processed"] == 12
    assert result["straight_through"] + result["exceptions"] == 12
    assert result["exceptions"] >= 1  # broken_rate guarantees some
    assert result["ledger_rows"] == result["straight_through"]


def test_metrics_reports_perfect_field_accuracy_on_clean_text(tmp_data):
    generate(count=10, broken_rate=0.0, seed=2)
    report = metrics.evaluate()
    assert report["documents"] == 10
    # Deterministic parser on the generator's own layout is exact.
    assert report["field_accuracy"]["invoice_number"] == 1.0
    assert report["field_accuracy"]["total"] == 1.0
    assert report["stp_rate"] == 1.0


def test_rerun_does_not_double_book(tmp_data):
    generate(count=8, broken_rate=0.0, seed=3)
    first = run()
    # Inbox is now empty (archived); regenerate same invoices and re-run.
    generate(count=8, broken_rate=0.0, seed=3)
    second = run()
    assert second["ledger_rows"] == first["ledger_rows"]  # upsert, not append
