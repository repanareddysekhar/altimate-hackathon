"""SQLite-backed live demo store for schema contract drift scenarios."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from app.models import ColumnProfile, DatasetSnapshot


class DemoSqliteStore:
    def __init__(self, db_path: str | Path = "demo_contracts.db") -> None:
        self.db_path = Path(db_path)

    def reset(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute("drop table if exists raw_orders")
            connection.execute(
                """
                create table raw_orders (
                    order_id text primary key,
                    customer_id text not null,
                    order_status text not null,
                    order_total real,
                    ordered_at timestamp not null
                )
                """
            )
            rows = [
                ("o_1", "c_1", "paid", 125.0, "2026-04-17T10:00:00Z"),
                ("o_2", "c_2", "pending", 99.5, "2026-04-17T10:15:00Z"),
                ("o_3", "c_3", "refunded", 45.0, "2026-04-17T10:20:00Z"),
            ]
            connection.executemany(
                "insert into raw_orders values (?, ?, ?, ?, ?)", rows
            )
            connection.commit()

    def rename_column(self, old_name: str, new_name: str) -> dict[str, str]:
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                f'alter table raw_orders rename column "{old_name}" to "{new_name}"'
            )
            connection.commit()
        return {"old_name": old_name, "new_name": new_name}

    def table_columns(self) -> list[str]:
        with sqlite3.connect(self.db_path) as connection:
            rows = connection.execute("pragma table_info(raw_orders)").fetchall()
        return [row[1] for row in rows]

    def snapshot(self) -> DatasetSnapshot:
        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            columns_meta = connection.execute(
                "pragma table_info(raw_orders)"
            ).fetchall()
            row_count = connection.execute(
                "select count(*) as row_count from raw_orders"
            ).fetchone()["row_count"]

            columns: list[ColumnProfile] = []
            for meta in columns_meta:
                column_name = meta[1]
                data_type = self._normalize_type(meta[2])
                query = (
                    f'select "{column_name}" as value from raw_orders '
                    f'where "{column_name}" is not null limit 3'
                )
                sample_rows = connection.execute(query).fetchall()
                sample_values = [row["value"] for row in sample_rows]
                null_rate = 0.0
                if row_count:
                    null_count = connection.execute(
                        f'select count(*) as null_count from raw_orders where "{column_name}" is null'
                    ).fetchone()["null_count"]
                    null_rate = null_count / row_count
                columns.append(
                    ColumnProfile(
                        name=column_name,
                        data_type=data_type,
                        null_rate=null_rate,
                        sample_values=sample_values,
                    )
                )

        return DatasetSnapshot(
            contract_name="orders",
            row_count=row_count,
            freshness_minutes=15,
            columns=columns,
            metadata={
                "source": "sqlite",
                "db_path": str(self.db_path),
                "table": "raw_orders",
            },
        )

    def rename_demo(
        self, old_name: str = "ordered_at", new_name: str = "submitted_at"
    ) -> dict[str, Any]:
        before = self.snapshot()
        self.rename_column(old_name, new_name)
        after = self.snapshot()
        return {
            "action": "rename_column",
            "before": before,
            "after": after,
            "columns_before": [column.name for column in before.columns],
            "columns_after": [column.name for column in after.columns],
            "rename": {"old_name": old_name, "new_name": new_name},
        }

    @staticmethod
    def _normalize_type(sqlite_type: str) -> str:
        normalized = (sqlite_type or "").lower()
        if "int" in normalized or "real" in normalized or "numeric" in normalized:
            return "number"
        if "date" in normalized or "time" in normalized or "stamp" in normalized:
            return "timestamp"
        return "string"
