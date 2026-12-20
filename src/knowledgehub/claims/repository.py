import json
from pathlib import Path
from functools import lru_cache


DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "structured_data"


@lru_cache(maxsize=4)
def load_json(filename: str) -> dict | list:
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_claims():
    return load_json("claims.json")


def get_policies():
    return load_json("policies.json")


def get_coverage_rules():
    return load_json("coverage_rules.json")


def get_rate_card():
    return load_json("rate_card.json")
