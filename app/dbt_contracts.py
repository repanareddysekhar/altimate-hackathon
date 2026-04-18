"""Contract-to-dbt helpers to turn contract specs into dbt test suggestions."""

from __future__ import annotations

from app.models import DataContract


def generate_dbt_tests(contract: DataContract) -> dict:
    columns: list[dict] = []
    for column in contract.columns:
        tests: list[object] = []
        if column.required:
            tests.append("not_null")
        if column.name in contract.keys:
            tests.append("unique")
        if column.accepted_values:
            tests.append({"accepted_values": {"values": column.accepted_values}})
        columns.append({"name": column.name, "tests": tests})

    return {
        "version": 2,
        "models": [
            {
                "name": contract.model,
                "description": f"Contract-backed model for {contract.name}",
                "columns": columns,
            }
        ],
    }
