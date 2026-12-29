"""
ml/recommendation_engine.py
---------------------------
Reusable association-rule recommendation engine with popularity-based fallback.
Note: Association rules provide non-personalized market-basket cross-selling,
distinct from user-personalized collaborative filtering.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import joblib
import pandas as pd

from ml.config import MODELS_DIR


def recommend_items(
    source_item: str,
    level: str = "category",
    top_n: int = 5,
    rules_df: Optional[pd.DataFrame] = None,
    popularity_df: Optional[pd.DataFrame] = None,
) -> List[Dict[str, Any]]:
    """Return top_n recommendations for `source_item` using association rules + popularity fallback."""
    if rules_df is None or popularity_df is None:
        artifact = joblib.load(MODELS_DIR / "market_basket_rules.joblib")
        rules_df = artifact["cat_rules"] if level == "category" else artifact["prod_rules"]
        popularity_df = artifact["cat_pop"] if level == "category" else artifact["prod_pop"]

    key = source_item.strip().upper() if level == "category" else source_item.strip()
    recs: List[Dict[str, Any]] = []
    seen = {key}

    if rules_df is not None and not rules_df.empty:
        matches = rules_df[rules_df["antecedents_str"] == key].sort_values(
            ["lift", "confidence", "support"], ascending=False
        )
        for row in matches.itertuples(index=False):
            target = str(row.consequents_str)
            if target in seen:
                continue
            seen.add(target)
            recs.append(
                {
                    "recommended_item": target,
                    "score_type": "association_rule",
                    "support": round(float(row.support), 6),
                    "confidence": round(float(row.confidence), 6),
                    "lift": round(float(row.lift), 4),
                }
            )
            if len(recs) >= top_n:
                return recs

    # Popularity fallback
    if popularity_df is not None and not popularity_df.empty:
        for row in popularity_df.itertuples(index=False):
            cand = str(row.item)
            if cand in seen:
                continue
            seen.add(cand)
            recs.append(
                {
                    "recommended_item": cand,
                    "score_type": "popularity_fallback",
                    "support": None,
                    "confidence": None,
                    "lift": None,
                }
            )
            if len(recs) >= top_n:
                break

    return recs


def build_recommendation_table(
    cat_rules: pd.DataFrame,
    prod_rules: pd.DataFrame,
    cat_pop: pd.DataFrame,
    prod_pop: pd.DataFrame,
    top_n: int = 5,
) -> pd.DataFrame:
    """Precompute top_n recommendations for all categories and top 50 products."""
    rows: List[Dict[str, Any]] = []

    for cat in cat_pop["item"].tolist():
        recs = recommend_items(str(cat), level="category", top_n=top_n, rules_df=cat_rules, popularity_df=cat_pop)
        for idx, r in enumerate(recs, 1):
            rows.append({"level": "category", "source_item": str(cat), "rank_order": idx, **r})

    for prod in prod_pop["item"].head(50).tolist():
        recs = recommend_items(str(prod), level="product", top_n=top_n, rules_df=prod_rules, popularity_df=prod_pop)
        for idx, r in enumerate(recs, 1):
            rows.append({"level": "product", "source_item": str(prod), "rank_order": idx, **r})

    return pd.DataFrame(rows)
