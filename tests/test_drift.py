from app.contracts import load_contracts
from app.demo_data import drifting_orders_snapshot, healthy_orders_snapshot
from app.drift import explain_drift
from app.slack import SlackNotifier


def test_healthy_snapshot_has_no_findings() -> None:
    contract = load_contracts().contracts[0]
    explanation = explain_drift(contract, healthy_orders_snapshot())

    assert explanation.status == "healthy"
    assert explanation.findings == []
    assert "exposure.billing_sync" in explanation.impact.affected_downstream_systems


def test_drifting_snapshot_surfaces_schema_and_data_issues() -> None:
    contract = load_contracts().contracts[0]
    explanation = explain_drift(contract, drifting_orders_snapshot())

    assert explanation.status == "failing"
    summaries = [finding.summary for finding in explanation.findings]
    assert any("Missing expected columns" in summary for summary in summaries)
    assert any("changed type" in summary for summary in summaries)
    assert any("outside the contract" in summary for summary in summaries)
    assert any("Freshness lag" in summary for summary in summaries)
    assert "finance_dashboard" in explanation.impact.summary


def test_slack_alert_includes_fix_guidance() -> None:
    contract = load_contracts().contracts[0]
    explanation = explain_drift(contract, drifting_orders_snapshot())

    alert = SlackNotifier().build_alert(explanation)

    assert len(alert.blocks) == 3
    assert "Suggested fix / mitigation" in alert.blocks[2]["text"]["text"]
    assert "Restore the dropped columns upstream" in alert.blocks[2]["text"]["text"]
