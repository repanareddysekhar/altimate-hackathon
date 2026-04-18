from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ui_page_loads() -> None:
    response = client.get("/ui")

    assert response.status_code == 200
    assert "Data Contract Enforcer + Drift Explainer" in response.text
    assert "Data Contract Bot" in response.text
    assert "View raw Slack payload" in response.text


def test_ui_evaluate_drift_returns_payload() -> None:
    response = client.get(
        "/ui/evaluate",
        params={
            "scenario": "drift",
            "contract_name": "orders",
            "manifest_path": "demo_manifest.json",
            "send_slack": "false",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "failing"
    assert "impact" in payload
    assert "findings" in payload
    assert payload["scenario"]["key"] == "drift"
    assert payload["snapshot"]["row_count"] == 975
    assert "slack_preview" in payload


def test_contracts_endpoint_returns_scenarios() -> None:
    response = client.get("/contracts")

    assert response.status_code == 200
    payload = response.json()
    assert "contracts" in payload
    assert payload["scenarios"]["drift"]["title"] == "Silent upstream schema drift"
    assert payload["demo_database"]["engine"] == "sqlite"


def test_sqlite_rename_demo_breaks_contract() -> None:
    reset_response = client.post("/demo/sqlite/reset")
    assert reset_response.status_code == 200
    assert reset_response.json()["status"] == "healthy"

    response = client.post("/demo/sqlite/rename")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "failing"
    assert payload["rename_action"]["old_name"] == "ordered_at"
    assert "submitted_at" in payload["rename_action"]["columns_after"]
    assert "ordered_at" not in payload["rename_action"]["columns_after"]
    assert "submitted_at AS ordered_at" in payload["mitigation"]["dbt_patch_sql"]
    assert (
        "Suggested fix / mitigation"
        in payload["slack_preview"]["blocks"][2]["text"]["text"]
    )


def test_sqlite_mitigation_restores_contract() -> None:
    client.post("/demo/sqlite/reset")
    client.post("/demo/sqlite/rename")

    response = client.post("/demo/sqlite/mitigate")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["mitigation"]["status"] == "restored"
