"""Drift detection logic for schema, null-rate, accepted values, freshness, and impact."""

from __future__ import annotations

from collections import Counter

from app.lineage import downstream_assets_for_model, load_manifest
from app.models import (
    DataContract,
    DatasetSnapshot,
    DriftExplanation,
    DriftFinding,
    DriftType,
    ImpactAssessment,
    Severity,
)


DEFAULT_MANIFEST_PATH = "demo_manifest.json"


def explain_drift(
    contract: DataContract,
    snapshot: DatasetSnapshot,
    manifest_path: str | None = DEFAULT_MANIFEST_PATH,
) -> DriftExplanation:
    findings: list[DriftFinding] = []

    expected_columns = {column.name: column for column in contract.columns}
    actual_columns = {column.name: column for column in snapshot.columns}

    missing_columns = sorted(set(expected_columns) - set(actual_columns))
    new_columns = sorted(set(actual_columns) - set(expected_columns))

    if missing_columns:
        findings.append(
            DriftFinding(
                drift_type=DriftType.SCHEMA,
                severity=Severity.CRITICAL,
                summary=f"Missing expected columns: {', '.join(missing_columns)}",
                details={"missing_columns": missing_columns},
                suggested_fix="Restore the dropped columns upstream or update the contract version if the change is intentional.",
            )
        )

    if new_columns:
        findings.append(
            DriftFinding(
                drift_type=DriftType.SCHEMA,
                severity=Severity.WARN,
                summary=f"New unexpected columns detected: {', '.join(new_columns)}",
                details={"new_columns": new_columns},
                suggested_fix="Review whether downstream parsers need to accept the new columns, then publish a contract update.",
            )
        )

    for column_name, contract_column in expected_columns.items():
        snapshot_column = actual_columns.get(column_name)
        if not snapshot_column:
            continue

        if snapshot_column.data_type != contract_column.data_type:
            findings.append(
                DriftFinding(
                    drift_type=DriftType.SCHEMA,
                    severity=Severity.CRITICAL,
                    summary=f"Column {column_name} changed type from {contract_column.data_type} to {snapshot_column.data_type}",
                    details={
                        "column": column_name,
                        "expected_type": contract_column.data_type,
                        "actual_type": snapshot_column.data_type,
                    },
                    suggested_fix="Cast the column back to the contract type in dbt or publish a versioned contract change.",
                )
            )

        allowed_values = set(contract_column.accepted_values)
        observed_values = set(str(value) for value in snapshot_column.sample_values)
        invalid_values = (
            sorted(observed_values - allowed_values) if allowed_values else []
        )
        if invalid_values:
            findings.append(
                DriftFinding(
                    drift_type=DriftType.DATA,
                    severity=Severity.WARN,
                    summary=f"Column {column_name} contains values outside the contract",
                    details={"column": column_name, "invalid_values": invalid_values},
                    suggested_fix="Add a dbt accepted_values test or fix the upstream mapping introducing the new values.",
                )
            )

        null_limit = contract.data_quality.max_null_rate.get(column_name)
        if null_limit is not None and snapshot_column.null_rate > null_limit:
            findings.append(
                DriftFinding(
                    drift_type=DriftType.DATA,
                    severity=Severity.CRITICAL,
                    summary=f"Column {column_name} null rate {snapshot_column.null_rate:.2%} exceeds contract limit {null_limit:.2%}",
                    details={
                        "column": column_name,
                        "null_rate": snapshot_column.null_rate,
                        "max_null_rate": null_limit,
                    },
                    suggested_fix="Add or tighten upstream not_null handling and backfill missing values before re-running dependent jobs.",
                )
            )

    freshness_sla = contract.data_quality.freshness_sla_minutes
    if (
        freshness_sla is not None
        and snapshot.freshness_minutes is not None
        and snapshot.freshness_minutes > freshness_sla
    ):
        findings.append(
            DriftFinding(
                drift_type=DriftType.FRESHNESS,
                severity=Severity.WARN,
                summary=f"Freshness lag {snapshot.freshness_minutes}m exceeds SLA of {freshness_sla}m",
                details={
                    "freshness_minutes": snapshot.freshness_minutes,
                    "sla_minutes": freshness_sla,
                },
                suggested_fix="Check upstream ingestion schedules and retry the late pipeline before consumers read stale data.",
            )
        )

    severity_counts = Counter(finding.severity for finding in findings)
    if severity_counts[Severity.CRITICAL]:
        status = "failing"
    elif findings:
        status = "drifting"
    else:
        status = "healthy"

    broken_assumptions = [
        finding.summary for finding in findings if finding.severity != Severity.INFO
    ]
    suggested_actions = [
        finding.suggested_fix for finding in findings if finding.suggested_fix
    ]
    impacted_assets = _impacted_assets(contract, manifest_path)

    impact = ImpactAssessment(
        summary=_impact_summary(contract, findings, impacted_assets),
        affected_downstream_systems=impacted_assets,
        broken_contract_assumptions=broken_assumptions,
        suggested_actions=suggested_actions,
    )

    return DriftExplanation(
        contract=contract.name, status=status, findings=findings, impact=impact
    )


def _impacted_assets(contract: DataContract, manifest_path: str | None) -> list[str]:
    manifest_assets: list[str] = []
    if manifest_path:
        manifest = load_manifest(__import__("pathlib").Path(manifest_path))
        manifest_assets = downstream_assets_for_model(manifest, contract.model)

    merged = list(dict.fromkeys([*manifest_assets, *contract.downstream_systems]))
    return merged


def _impact_summary(
    contract: DataContract, findings: list[DriftFinding], impacted_assets: list[str]
) -> str:
    impacted_label = ", ".join(impacted_assets) or "this dataset"
    if not findings:
        return f"No drift detected for contract {contract.name}. Downstream systems should continue operating normally: {impacted_label}."

    critical_count = sum(
        1 for finding in findings if finding.severity == Severity.CRITICAL
    )
    if critical_count:
        return (
            f"{critical_count} critical drift issue(s) detected for {contract.name}. "
            f"Downstream systems using {impacted_label} may fail parsing, violate assumptions, or ingest stale data."
        )

    return (
        f"Non-critical drift detected for {contract.name}. "
        f"Downstream systems using {impacted_label} should be reviewed for compatibility."
    )
