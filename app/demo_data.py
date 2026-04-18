"""Sample snapshots for local demo/testing."""

from __future__ import annotations

from app.models import ColumnProfile, DatasetSnapshot


def healthy_orders_snapshot() -> DatasetSnapshot:
    return DatasetSnapshot(
        contract_name="orders",
        row_count=1000,
        freshness_minutes=20,
        columns=[
            ColumnProfile(
                name="order_id",
                data_type="string",
                null_rate=0.0,
                sample_values=["o_1", "o_2"],
            ),
            ColumnProfile(
                name="customer_id",
                data_type="string",
                null_rate=0.0,
                sample_values=["c_1", "c_2"],
            ),
            ColumnProfile(
                name="order_status",
                data_type="string",
                null_rate=0.0,
                sample_values=["paid", "pending"],
            ),
            ColumnProfile(
                name="order_total",
                data_type="number",
                null_rate=0.0,
                sample_values=[125.0, 99.5],
            ),
            ColumnProfile(
                name="ordered_at",
                data_type="timestamp",
                null_rate=0.0,
                sample_values=["2026-04-17T10:00:00Z"],
            ),
        ],
    )


def drifting_orders_snapshot() -> DatasetSnapshot:
    return DatasetSnapshot(
        contract_name="orders",
        row_count=975,
        freshness_minutes=180,
        columns=[
            ColumnProfile(
                name="order_id",
                data_type="string",
                null_rate=0.0,
                sample_values=["o_1", "o_2"],
            ),
            ColumnProfile(
                name="customer_id",
                data_type="string",
                null_rate=0.0,
                sample_values=["c_1", "c_2"],
            ),
            ColumnProfile(
                name="order_status",
                data_type="string",
                null_rate=0.0,
                sample_values=["paid", "chargeback"],
            ),
            ColumnProfile(
                name="order_total",
                data_type="string",
                null_rate=0.14,
                sample_values=["125.0", "99.5"],
            ),
            ColumnProfile(
                name="unexpected_discount_code",
                data_type="string",
                null_rate=0.85,
                sample_values=["SPRING26"],
            ),
        ],
        metadata={"source": "demo"},
    )
