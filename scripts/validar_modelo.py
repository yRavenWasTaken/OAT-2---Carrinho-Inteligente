"""Validate the persisted Apriori model artifact. Keep this file ASCII-only
so Windows PowerShell code-page settings cannot corrupt the Python source.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

from src.train_model import ARTIFACT_PATH, MAX_PRODUCTS, MODEL_VERSION  # noqa: E402


def validate_model(model: object) -> tuple[int, int, float]:
    """Raise ValueError when the serialized artifact is incomplete or invalid."""
    if not isinstance(model, dict):
        raise ValueError("Artifact root must be a dictionary.")

    required = {"model_version", "products", "rules", "metrics", "stats", "parameters"}
    missing = required - set(model)
    if missing:
        raise ValueError(f"Missing model fields: {', '.join(sorted(missing))}")

    if model["model_version"] != MODEL_VERSION:
        raise ValueError(
            f"Unsupported model version: {model['model_version']}; expected {MODEL_VERSION}."
        )

    products = model["products"]
    if not isinstance(products, list) or not products:
        raise ValueError("Product catalog is empty or invalid.")
    if len(products) > MAX_PRODUCTS:
        raise ValueError(f"Product catalog exceeds the limit of {MAX_PRODUCTS} items.")
    if any(not isinstance(item, str) or not item.strip() for item in products):
        raise ValueError("Product catalog contains an invalid product name.")
    if len(set(products)) != len(products):
        raise ValueError("Product catalog contains duplicate products.")

    rules = model["rules"]
    required_rule_columns = {"antecedents", "consequents", "confidence", "lift", "support"}
    if not isinstance(rules, pd.DataFrame) or rules.empty:
        raise ValueError("No association rules were saved.")
    missing_rule_columns = required_rule_columns - set(rules.columns)
    if missing_rule_columns:
        raise ValueError(
            f"Missing rule columns: {', '.join(sorted(missing_rule_columns))}"
        )
    if not rules["confidence"].between(0, 1).all():
        raise ValueError("At least one rule has an invalid confidence value.")
    if not (rules["lift"] > 1).all():
        raise ValueError("At least one rule has lift less than or equal to 1.")

    metrics = model["metrics"]
    if not isinstance(metrics, dict):
        raise ValueError("Metrics field is invalid.")
    hit_rate = float(metrics.get("hit_rate_at_5", float("nan")))
    coverage = float(metrics.get("coverage_at_5", float("nan")))
    evaluation_baskets = int(metrics.get("evaluation_baskets", 0))
    hits = int(metrics.get("hits_at_5", -1))
    if not math.isfinite(hit_rate) or not 0 <= hit_rate <= 1:
        raise ValueError("Hit Rate@5 is outside the valid range [0, 1].")
    if not math.isfinite(coverage) or not 0 <= coverage <= 1:
        raise ValueError("Coverage@5 is outside the valid range [0, 1].")
    if evaluation_baskets <= 0:
        raise ValueError("No test baskets were evaluated.")
    if not 0 <= hits <= evaluation_baskets:
        raise ValueError("The number of hits is invalid.")

    stats = model["stats"]
    if not isinstance(stats, dict):
        raise ValueError("Dataset statistics field is invalid.")
    if int(stats.get("raw_rows", 0)) < 300:
        raise ValueError("The dataset contains fewer than 300 source rows.")
    if int(stats.get("transactions", 0)) < 300:
        raise ValueError("Fewer than 300 valid baskets remained after preparation.")
    if int(stats.get("train_transactions", 0)) <= 0:
        raise ValueError("The training split is empty.")
    if int(stats.get("test_transactions", 0)) <= 0:
        raise ValueError("The test split is empty.")

    return len(products), len(rules), hit_rate


def main() -> int:
    if not ARTIFACT_PATH.is_file():
        print(f"ERROR: model artifact not found: {ARTIFACT_PATH}")
        return 1

    try:
        model = joblib.load(ARTIFACT_PATH)
        product_count, rule_count, hit_rate = validate_model(model)
    except Exception as exc:
        print(f"ERROR: model validation failed: {exc}")
        return 1

    print("OK: saved model passed validation.")
    print(f"Products: {product_count}")
    print(f"Association rules: {rule_count}")
    print(f"Hit Rate@5: {hit_rate:.1%}")
    print(f"Artifact: {ARTIFACT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
