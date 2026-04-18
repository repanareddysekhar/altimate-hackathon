"""Manifest-based lineage helpers for downstream impact explanations."""

from __future__ import annotations

import json
from pathlib import Path


def load_manifest(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def downstream_assets_for_model(manifest: dict, model_name: str) -> list[str]:
    nodes = manifest.get("nodes", {})
    target_ids = {
        node_id
        for node_id, node in nodes.items()
        if node.get("name") == model_name and node.get("resource_type") == "model"
    }
    if not target_ids:
        return []

    impacted: set[str] = set()
    queue = list(target_ids)
    while queue:
        current = queue.pop(0)
        for node_id, node in nodes.items():
            dependencies = set(node.get("depends_on", {}).get("nodes", []))
            if current in dependencies and node_id not in impacted:
                impacted.add(node_id)
                queue.append(node_id)

    results: list[str] = []
    for node_id in impacted:
        node = nodes.get(node_id, {})
        resource_type = node.get("resource_type", "unknown")
        results.append(f"{resource_type}.{node.get('name', node_id)}")
    return sorted(results)
