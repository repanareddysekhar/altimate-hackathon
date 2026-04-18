# Data Contract Enforcer + Drift Explainer

A working prototype for defining data contracts, detecting schema/data drift, explaining downstream impact, and sending Slack alerts.

## Prototype use case covered

This prototype demonstrates the exact flow you asked for:
- define a data contract for a dataset/model
- detect schema and data drift against incoming snapshots
- explain what changed
- explain downstream impact using both contract metadata and dbt-style lineage when available
- suggest fixes
- optionally send Slack alerts via webhook
- run as a CLI demo or API

## Working demo modes

### 1) CLI demo

Create a virtualenv and install dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
```

Run a healthy scenario:

```bash
.venv/bin/python app/main.py healthy
```

Run a drift scenario:

```bash
.venv/bin/python app/main.py drift
```

Run drift scenario with Slack:

```bash
export SLACK_WEBHOOK_URL='https://hooks.slack.com/services/...'
.venv/bin/python app/main.py drift --send-slack
```

### 2) API demo

```bash
.venv/bin/uvicorn app.main:app --reload
```

Endpoints:
- `GET /health`
- `GET /contracts`
- `GET /ui`
- `GET /ui/evaluate`
- `GET /demo/healthy`
- `GET /demo/drift`
- `POST /evaluate`

The `/ui` page is the fastest live demo path: it shows the contract status, observed snapshot, impact narrative, and a Slack payload preview in one screen.

## What changed detection includes

- missing expected columns
- unexpected new columns
- column type changes
- invalid accepted values
- null-rate threshold violations
- freshness SLA violations

## Impact explanation sources

The prototype combines:
- contract metadata (`downstream_systems` in YAML)
- dbt-style downstream lineage from `demo_manifest.json`

If manifest lineage is present, it adds impacted exposures/models to the explanation.

## Important files

- `contracts.example.yml` — data contract definition
- `demo_manifest.json` — sample dbt lineage graph
- `app/drift.py` — core drift detection + impact explanation
- `app/lineage.py` — manifest lineage parser
- `app/slack.py` — Slack alert builder/sender
- `app/main.py` — API + CLI entrypoint
- `app/dbt_contracts.py` — generate dbt tests from contracts
- `tests/` — prototype tests

## Example prototype outcome

For the drift scenario, the service explains:
- what changed: dropped `ordered_at`, type drift on `order_total`, invalid `order_status`, freshness lag, unexpected columns
- impact: billing sync + finance dashboard exposures may break or read stale data
- suggested fixes: restore schema, cast in dbt, add accepted_values tests, fix freshness upstream, or version the contract

## Notes

This is a working prototype with mocked snapshots and a demo dbt manifest.
The next production step would be wiring snapshot generation to real dbt runs / warehouse profiling.
