"""Contract loading helpers."""

from __future__ import annotations

from pathlib import Path

import yaml

from app.models import ContractBundle


DEFAULT_CONTRACT_PATH = Path("contracts.yml")


def load_contracts(path: Path = DEFAULT_CONTRACT_PATH) -> ContractBundle:
    if not path.exists():
        example_path = Path("contracts.example.yml")
        if example_path.exists():
            path = example_path
        else:
            return ContractBundle()

    payload = yaml.safe_load(path.read_text()) or {}
    return ContractBundle.model_validate(payload)
