"""FastAPI entrypoint and CLI workflow for contract evaluation and drift explanation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.contracts import load_contracts
from app.demo_data import drifting_orders_snapshot, healthy_orders_snapshot
from app.drift import explain_drift
from app.models import DatasetSnapshot
from app.slack import SlackNotifier
from app.sqlite_demo import DemoSqliteStore


SCENARIO_DESCRIPTIONS = {
    "healthy": {
        "title": "Healthy upstream delivery",
        "summary": "Schema matches the contract, quality checks pass, and downstream systems remain safe.",
    },
    "drift": {
        "title": "Silent upstream schema drift",
        "summary": "A realistic breaking change: dropped field, type drift, invalid enum value, and freshness lag.",
    },
    "sqlite_live": {
        "title": "Live SQLite contract demo",
        "summary": "Mutate a real local table, detect the renamed column drift, and show how mitigation restores the contract.",
    },
}

app = FastAPI(title="Data Contract Enforcer", version="0.1.0")
notifier = SlackNotifier()
demo_store = DemoSqliteStore()
templates = Jinja2Templates(directory="app/templates")


class EvaluateRequest(BaseModel):
    contract_name: str
    snapshot: DatasetSnapshot
    send_slack: bool = False
    slack_channel: str = "#data-alerts"
    manifest_path: str = "demo_manifest.json"


def _scenario_snapshot(scenario: str) -> DatasetSnapshot:
    if scenario == "healthy":
        return healthy_orders_snapshot()
    if scenario == "drift":
        return drifting_orders_snapshot()
    if scenario == "sqlite_live":
        demo_store.reset()
        return demo_store.snapshot()
    raise HTTPException(
        status_code=400,
        detail="Scenario must be 'healthy', 'drift', or 'sqlite_live'",
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/contracts")
def list_contracts(contract_path: str = "contracts.example.yml") -> dict:
    bundle = load_contracts(Path(contract_path))
    payload = bundle.model_dump(by_alias=True)
    payload["scenarios"] = SCENARIO_DESCRIPTIONS
    payload["demo_database"] = {
        "engine": "sqlite",
        "path": str(demo_store.db_path),
        "table": "raw_orders",
    }
    return payload


@app.get("/ui", response_class=HTMLResponse)
def ui_home(request: Request) -> HTMLResponse:
    bundle = load_contracts()
    contract_names = [contract.name for contract in bundle.contracts]
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "contract_names": contract_names,
            "scenario_descriptions": SCENARIO_DESCRIPTIONS,
        },
    )


@app.get("/ui/evaluate")
async def ui_evaluate(
    scenario: str = "drift",
    contract_name: str = "orders",
    send_slack: bool = False,
    manifest_path: str = "demo_manifest.json",
) -> dict:
    snapshot = _scenario_snapshot(scenario)
    response = _evaluate_snapshot(
        contract_name,
        snapshot,
        manifest_path,
        send_slack=send_slack,
    )
    response["scenario"] = {
        "key": scenario,
        **SCENARIO_DESCRIPTIONS.get(scenario, {}),
    }

    alert = response.pop("_alert", None)
    if alert is not None:
        response["slack"] = await notifier.send(alert)

    return response


def _evaluate_snapshot(
    contract_name: str,
    snapshot: DatasetSnapshot,
    manifest_path: str,
    send_slack: bool = False,
    slack_channel: str = "#data-alerts",
) -> dict:
    bundle = load_contracts()
    contract = next(
        (item for item in bundle.contracts if item.name == contract_name), None
    )
    if contract is None:
        raise HTTPException(
            status_code=404, detail=f"Contract '{contract_name}' not found"
        )

    explanation = explain_drift(contract, snapshot, manifest_path=manifest_path)
    response: dict = explanation.model_dump(mode="json")
    response["snapshot"] = snapshot.model_dump(mode="json")
    alert = notifier.build_alert(explanation, channel=slack_channel)
    response["slack_preview"] = alert.model_dump()
    response["slack_delivery_available"] = bool(notifier.webhook_url)
    if send_slack:
        response["slack"] = None
        response["_alert"] = alert

    return response


@app.post("/evaluate")
async def evaluate_contract(request: EvaluateRequest) -> dict:
    response = _evaluate_snapshot(
        request.contract_name,
        request.snapshot,
        request.manifest_path,
        send_slack=request.send_slack,
        slack_channel=request.slack_channel,
    )

    alert = response.pop("_alert", None)
    if alert is not None:
        response["slack"] = await notifier.send(alert)

    return response


@app.get("/demo/{scenario}")
async def demo_scenario(scenario: str, send_slack: bool = False) -> dict:
    snapshot = _scenario_snapshot(scenario)
    response = _evaluate_snapshot(
        "orders",
        snapshot,
        "demo_manifest.json",
        send_slack=send_slack,
    )
    response["scenario"] = {
        "key": scenario,
        **SCENARIO_DESCRIPTIONS.get(scenario, {}),
    }

    alert = response.pop("_alert", None)
    if alert is not None:
        response["slack"] = await notifier.send(alert)

    return response


@app.post("/demo/sqlite/reset")
def reset_sqlite_demo() -> dict:
    demo_store.reset()
    snapshot = demo_store.snapshot()
    response = _evaluate_snapshot("orders", snapshot, "demo_manifest.json")
    response["scenario"] = {
        "key": "sqlite_live",
        **SCENARIO_DESCRIPTIONS["sqlite_live"],
    }
    response["database"] = {
        "engine": "sqlite",
        "path": str(demo_store.db_path),
        "table": "raw_orders",
    }
    response["rename_action"] = None
    response["mitigation"] = {
        "message": "SQLite demo source reset to the healthy contract-compliant state.",
    }
    return response


@app.post("/demo/sqlite/rename")
async def rename_sqlite_demo_column(
    old_name: str = "ordered_at",
    new_name: str = "submitted_at",
    contract_name: str = "orders",
    manifest_path: str = "demo_manifest.json",
    send_slack: bool = False,
    slack_channel: str = "#data-alerts",
) -> dict:
    result = demo_store.rename_demo(old_name=old_name, new_name=new_name)
    response = _evaluate_snapshot(
        contract_name,
        result["after"],
        manifest_path,
        send_slack=send_slack,
        slack_channel=slack_channel,
    )
    response["scenario"] = {
        "key": "sqlite_live",
        **SCENARIO_DESCRIPTIONS["sqlite_live"],
    }
    response["database"] = {
        "engine": "sqlite",
        "path": str(demo_store.db_path),
        "table": "raw_orders",
    }
    response["rename_action"] = {
        "old_name": old_name,
        "new_name": new_name,
        "columns_before": result["columns_before"],
        "columns_after": result["columns_after"],
    }
    response["mitigation"] = {
        "recommended_fix": f'Rename column "{new_name}" back to "{old_name}" upstream or publish a versioned contract update.',
        "dbt_patch_sql": f"SELECT order_id, customer_id, order_status, order_total, {new_name} AS {old_name} FROM raw_orders",
    }

    alert = response.pop("_alert", None)
    if alert is not None:
        response["slack"] = await notifier.send(alert)

    return response


@app.post("/demo/sqlite/mitigate")
async def mitigate_sqlite_demo(
    contract_name: str = "orders",
    manifest_path: str = "demo_manifest.json",
    send_slack: bool = False,
    slack_channel: str = "#data-alerts",
) -> dict:
    demo_store.reset()
    snapshot = demo_store.snapshot()
    response = _evaluate_snapshot(
        contract_name,
        snapshot,
        manifest_path,
        send_slack=send_slack,
        slack_channel=slack_channel,
    )
    response["scenario"] = {
        "key": "sqlite_live",
        **SCENARIO_DESCRIPTIONS["sqlite_live"],
    }
    response["database"] = {
        "engine": "sqlite",
        "path": str(demo_store.db_path),
        "table": "raw_orders",
    }
    response["mitigation"] = {
        "status": "restored",
        "message": "The SQLite source table has been restored to the contract-compliant shape.",
    }

    alert = response.pop("_alert", None)
    if alert is not None:
        response["slack"] = await notifier.send(alert)

    return response


def run_cli() -> None:
    parser = argparse.ArgumentParser(description="Data Contract Enforcer CLI demo")
    parser.add_argument(
        "scenario", choices=["healthy", "drift"], help="Demo scenario to evaluate"
    )
    parser.add_argument(
        "--contract", default="orders", help="Contract name to evaluate"
    )
    parser.add_argument(
        "--send-slack",
        action="store_true",
        help="Send a Slack alert if webhook is configured",
    )
    parser.add_argument(
        "--manifest-path",
        default="demo_manifest.json",
        help="Manifest path for downstream lineage",
    )
    args = parser.parse_args()

    bundle = load_contracts()
    contract = next(
        (item for item in bundle.contracts if item.name == args.contract), None
    )
    if contract is None:
        raise SystemExit(f"Contract '{args.contract}' not found")

    snapshot = (
        healthy_orders_snapshot()
        if args.scenario == "healthy"
        else drifting_orders_snapshot()
    )
    explanation = explain_drift(contract, snapshot, manifest_path=args.manifest_path)
    payload = explanation.model_dump(mode="json")

    if args.send_slack:
        alert = notifier.build_alert(explanation)
        import asyncio

        payload["slack"] = asyncio.run(notifier.send(alert))
        payload["slack_preview"] = alert.model_dump()

    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    run_cli()
