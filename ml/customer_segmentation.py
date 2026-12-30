"""
ml/customer_segmentation.py
---------------------------
Unsupervised K-Means customer segmentation on RFM features:
  - Extracts customer_unique_id RFM from MySQL
  - Applies log1p transformation + StandardScaler
  - Evaluates K = 2..10 via Elbow (inertia), Silhouette Score, Davies-Bouldin Index
  - Selects optimal K based on Silhouette Score and business interpretability
  - Computes 2D PCA projection & compares ML segments against SQL RFM segments
  - Generates charts, saves joblib pipeline, and persists results to MySQL
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from ml.config import (
    FIGURES_DIR,
    METRICS_DIR,
    MODELS_DIR,
    MODEL_VERSION,
    RANDOM_SEED,
    ensure_directories,
    get_mysql_connection,
)
from ml.data_loader import load_customer_rfm_data
from ml.evaluation import compute_clustering_metrics


def prepare_rfm_features(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and deduplicate customer RFM DataFrame."""
    clean = df.copy()
    clean = clean.drop_duplicates(subset=["customer_unique_id"]).reset_index(drop=True)
    clean["recency_days"] = clean["recency_days"].clip(lower=0)
    clean["frequency"] = clean["frequency"].clip(lower=1)
    clean["monetary"] = clean["monetary"].clip(lower=0.0)
    return clean


def build_preprocessing_pipeline() -> Pipeline:
    """Log1p + StandardScaler pipeline (reproducible & serializable)."""
    return Pipeline(
        steps=[
            ("log1p", FunctionTransformer(np.log1p, validate=False)),
            ("scaler", StandardScaler()),
        ]
    )


def evaluate_k_range(
    X_scaled: np.ndarray,
    k_min: int = 2,
    k_max: int = 10,
    random_state: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Evaluate K-Means across K=2..10 using Inertia, Silhouette, and Davies-Bouldin."""
    rows: List[Dict[str, Any]] = []
    for k in range(k_min, k_max + 1):
        km = KMeans(n_clusters=k, random_state=random_state, n_init=10)
        labels = km.fit_predict(X_scaled)
        metrics = compute_clustering_metrics(X_scaled, labels, random_state=random_state)
        rows.append(
            {
                "k": k,
                "inertia": round(float(km.inertia_), 2),
                "silhouette_score": metrics["silhouette_score"],
                "davies_bouldin_index": metrics["davies_bouldin_index"],
            }
        )
    return pd.DataFrame(rows)


def assign_cluster_profiles(df_clustered: pd.DataFrame) -> Tuple[Dict[int, str], Dict[int, str]]:
    """Assign data-driven segment names and business recommendations per cluster."""
    med_r = float(df_clustered["recency_days"].median())
    med_m = float(df_clustered["monetary"].median())

    summary = (
        df_clustered.groupby("cluster_id")
        .agg(
            avg_r=("recency_days", "mean"),
            avg_f=("frequency", "mean"),
            avg_m=("monetary", "mean"),
        )
        .reset_index()
    )

    labels: Dict[int, str] = {}
    recs: Dict[int, str] = {}
    used_names: Dict[str, int] = {}

    for _, row in summary.iterrows():
        cid = int(row["cluster_id"])
        r, f, m = float(row["avg_r"]), float(row["avg_f"]), float(row["avg_m"])

        if f > 1.25 and r <= med_r and m >= med_m:
            base = "Champions"
            rec = "Reward with VIP loyalty perks, early access, and referral incentives."
        elif f > 1.25:
            base = "Loyal Customers"
            rec = "Cross-sell complementary categories and offer repeat-buyer bundles."
        elif r <= med_r * 0.75 and f <= 1.1:
            base = "Recent Customers"
            rec = "Onboard with targeted second-order discount within 30 days."
        elif m >= med_m * 2.0 and r <= med_r:
            base = "High-Value Customers"
            rec = "Nurture for second purchase via personalized post-delivery follow-ups."
        elif r > med_r * 1.25 and m >= med_m:
            base = "At-Risk Customers"
            rec = "Trigger win-back campaigns highlighting top-rated products in prior categories."
        else:
            base = "Hibernating Customers"
            rec = "Re-engage selectively with low-cost email/seasonal promotions."

        count = used_names.get(base, 0) + 1
        used_names[base] = count
        final_name = base if count == 1 else f"{base} ({count})"
        labels[cid] = final_name
        recs[cid] = rec

    return labels, recs


def generate_segmentation_charts(
    eval_df: pd.DataFrame,
    df_clustered: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> List[str]:
    """Generate and save all 4 segmentation figures."""
    saved: List[str] = []

    # 1. Elbow Method
    plt.figure(figsize=(8, 4.5))
    plt.plot(eval_df["k"], eval_df["inertia"], marker="o", color="#FF7900", linewidth=2)
    plt.title("K-Means Elbow Method (Inertia vs. K)")
    plt.xlabel("Number of Clusters (K)")
    plt.ylabel("Inertia")
    plt.grid(True, alpha=0.3)
    p1 = FIGURES_DIR / "segmentation_elbow.png"
    plt.tight_layout(); plt.savefig(p1, dpi=150); plt.close()
    saved.append(str(p1))

    # 2. Silhouette & Davies-Bouldin
    fig, ax1 = plt.subplots(figsize=(8, 4.5))
    ax1.plot(eval_df["k"], eval_df["silhouette_score"], marker="o", color="#22C55E", label="Silhouette (higher=better)")
    ax1.set_xlabel("Number of Clusters (K)")
    ax1.set_ylabel("Silhouette Score", color="#22C55E")
    ax2 = ax1.twinx()
    ax2.plot(eval_df["k"], eval_df["davies_bouldin_index"], marker="s", linestyle="--", color="#38BDF8", label="Davies-Bouldin (lower=better)")
    ax2.set_ylabel("Davies-Bouldin Index", color="#38BDF8")
    plt.title("Cluster Quality: Silhouette Score & Davies-Bouldin Index")
    p2 = FIGURES_DIR / "segmentation_silhouette.png"
    fig.tight_layout(); fig.savefig(p2, dpi=150); plt.close(fig)
    saved.append(str(p2))

    # 3. PCA 2D Cluster Visualization (subsampled to 10k points for clarity)
    plot_df = df_clustered.sample(n=min(10000, len(df_clustered)), random_state=RANDOM_SEED)
    plt.figure(figsize=(8.5, 5.5))
    for seg_name, grp in plot_df.groupby("segment_label"):
        plt.scatter(grp["pca_1"], grp["pca_2"], s=10, alpha=0.55, label=seg_name)
    plt.title("Customer Segments — 2D PCA Projection")
    plt.xlabel("PCA Component 1")
    plt.ylabel("PCA Component 2")
    plt.legend(markerscale=2, fontsize=8)
    plt.grid(True, alpha=0.2)
    p3 = FIGURES_DIR / "segmentation_pca_clusters.png"
    plt.tight_layout(); plt.savefig(p3, dpi=150); plt.close()
    saved.append(str(p3))

    # 4. Segment Distribution
    plt.figure(figsize=(8.5, 4.5))
    ordered = summary_df.sort_values("customer_count", ascending=True)
    plt.barh(ordered["segment_label"], ordered["customer_count"], color="#FF7900")
    plt.title("Customer Count by ML Segment")
    plt.xlabel("Unique Customers")
    plt.tight_layout()
    p4 = FIGURES_DIR / "segmentation_distribution.png"
    plt.savefig(p4, dpi=150); plt.close()
    saved.append(str(p4))

    return saved


def persist_segmentation_to_mysql(
    conn: Any,
    df_clustered: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> None:
    """Idempotently persist customer segments and cluster summaries to MySQL."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM ml_customer_segments")
        cur.execute("DELETE FROM ml_customer_segment_summary")

        seg_sql = """
        INSERT INTO ml_customer_segments
            (customer_unique_id, recency_days, frequency, monetary, cluster_id,
             segment_label, sql_rfm_segment, pca_1, pca_2, model_version, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        rows = [
            (
                r.customer_unique_id,
                int(r.recency_days),
                int(r.frequency),
                round(float(r.monetary), 2),
                int(r.cluster_id),
                r.segment_label,
                r.sql_rfm_segment,
                round(float(r.pca_1), 4),
                round(float(r.pca_2), 4),
                MODEL_VERSION,
                now_str,
            )
            for r in df_clustered.itertuples(index=False)
        ]
        for idx in range(0, len(rows), 5000):
            cur.executemany(seg_sql, rows[idx : idx + 5000])

        sum_sql = """
        INSERT INTO ml_customer_segment_summary
            (cluster_id, segment_label, customer_count, customer_share_pct,
             avg_recency_days, avg_frequency, avg_monetary, total_revenue,
             recommendation, model_version, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        sum_rows = [
            (
                int(r.cluster_id),
                r.segment_label,
                int(r.customer_count),
                round(float(r.customer_share_pct), 2),
                round(float(r.avg_recency_days), 2),
                round(float(r.avg_frequency), 2),
                round(float(r.avg_monetary), 2),
                round(float(r.total_revenue), 2),
                r.recommendation,
                MODEL_VERSION,
                now_str,
            )
            for r in summary_df.itertuples(index=False)
        ]
        cur.executemany(sum_sql, sum_rows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def run_customer_segmentation(conn: Any = None, persist: bool = True) -> Dict[str, Any]:
    """End-to-end K-Means customer segmentation pipeline."""
    ensure_directories()
    own_conn = conn is None
    if own_conn:
        conn = get_mysql_connection()

    try:
        raw_df = load_customer_rfm_data(conn)
        df = prepare_rfm_features(raw_df)
        features = df[["recency_days", "frequency", "monetary"]].to_numpy(dtype=float)

        prep = build_preprocessing_pipeline()
        X_scaled = prep.fit_transform(features)

        eval_df = evaluate_k_range(X_scaled, k_min=2, k_max=10, random_state=RANDOM_SEED)
        # Prefer K >= 3 for business actionability while maximizing Silhouette
        candidates = eval_df[eval_df["k"] >= 3]
        best_row = candidates.sort_values("silhouette_score", ascending=False).iloc[0]
        best_k = int(best_row["k"])

        kmeans = KMeans(n_clusters=best_k, random_state=RANDOM_SEED, n_init=10)
        df["cluster_id"] = kmeans.fit_predict(X_scaled)

        pca = PCA(n_components=2, random_state=RANDOM_SEED)
        coords = pca.fit_transform(X_scaled)
        df["pca_1"] = coords[:, 0]
        df["pca_2"] = coords[:, 1]

        label_map, rec_map = assign_cluster_profiles(df)
        df["segment_label"] = df["cluster_id"].map(label_map)

        total_n = len(df)
        summary_df = (
            df.groupby(["cluster_id", "segment_label"])
            .agg(
                customer_count=("customer_unique_id", "count"),
                avg_recency_days=("recency_days", "mean"),
                avg_frequency=("frequency", "mean"),
                avg_monetary=("monetary", "mean"),
                total_revenue=("monetary", "sum"),
            )
            .reset_index()
        )
        summary_df["customer_share_pct"] = (summary_df["customer_count"] / total_n) * 100.0
        summary_df["recommendation"] = summary_df["cluster_id"].map(rec_map)

        # Cross-tab comparison vs SQL RFM
        crosstab_df = pd.crosstab(df["segment_label"], df["sql_rfm_segment"])

        charts = generate_segmentation_charts(eval_df, df, summary_df)
        joblib.dump(
            {"preprocessing": prep, "kmeans": kmeans, "pca": pca, "label_map": label_map},
            MODELS_DIR / "customer_segmentation_pipeline.joblib",
        )

        report = {
            "customers_processed": int(total_n),
            "selected_k": best_k,
            "silhouette_score": float(best_row["silhouette_score"]),
            "davies_bouldin_index": float(best_row["davies_bouldin_index"]),
            "pca_explained_variance_ratio": [round(float(v), 4) for v in pca.explained_variance_ratio_],
            "k_evaluation": eval_df.to_dict(orient="records"),
            "segment_summary": summary_df.round(2).to_dict(orient="records"),
            "sql_rfm_comparison": crosstab_df.to_dict(),
            "charts": charts,
        }
        (METRICS_DIR / "customer_segmentation_metrics.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )

        if persist:
            persist_segmentation_to_mysql(conn, df, summary_df)

        return report
    finally:
        if own_conn:
            conn.close()


if __name__ == "__main__":
    res = run_customer_segmentation()
    print(f"Segmentation complete: K={res['selected_k']}, N={res['customers_processed']}, Silhouette={res['silhouette_score']}")
