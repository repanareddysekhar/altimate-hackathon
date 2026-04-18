from app.contracts import load_contracts
from app.dbt_contracts import generate_dbt_tests


def test_generate_dbt_tests_for_required_and_key_columns() -> None:
    bundle = load_contracts()
    contract = bundle.contracts[0]

    config = generate_dbt_tests(contract)
    model = config["models"][0]
    columns = {column["name"]: column["tests"] for column in model["columns"]}

    assert "not_null" in columns["order_id"]
    assert "unique" in columns["order_id"]
    assert {
        "accepted_values": {"values": ["pending", "paid", "cancelled", "refunded"]}
    } in columns["order_status"]
