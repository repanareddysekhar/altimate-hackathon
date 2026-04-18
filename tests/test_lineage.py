from pathlib import Path

from app.lineage import downstream_assets_for_model, load_manifest


def test_downstream_assets_for_model() -> None:
    manifest = load_manifest(Path("demo_manifest.json"))
    impacted = downstream_assets_for_model(manifest, "mart_orders")

    assert impacted == ["exposure.billing_sync", "exposure.finance_dashboard"]
