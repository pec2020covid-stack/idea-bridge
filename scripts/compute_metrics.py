"""Step: compute Precision@5, mean normalised relevance and NDCG@5 from the two filled labelling sheets.

Run from the project root:   python scripts/compute_metrics.py
Outputs:
  - results/eval_summary.csv
  - results/eval_per_query.csv
  - results/eval_agreement.json
  - results/eval_comparison.png
  - results/eval_report.md
All metrics come strictly from the two real human labellers' scores (0, 1, or 2).
"""
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import _path  # noqa: F401
from src.data_loader import ROOT
from src.evaluation import evaluate

METHOD_LABELS = {
    "tfidf": "TF-IDF Baseline",
    "embedding": "Semantic Embeddings",
    "hybrid": "Hybrid (0.5 / 0.5)",
}


def _kappa_band(k: float) -> str:
    if k < 0.0:
        return "Poor (< 0.00)"
    if k <= 0.20:
        return "Slight (0.00–0.20)"
    if k <= 0.40:
        return "Fair (0.21–0.40)"
    if k <= 0.60:
        return "Moderate (0.41–0.60)"
    if k <= 0.80:
        return "Substantial (0.61–0.80)"
    return "Almost Perfect (0.81–1.00)"


def _save_comparison_chart(summary: pd.DataFrame, chart_path: Path, n_pairs: int, kappa: float) -> None:
    """Save a crisp publication-grade grouped bar chart comparing retrieval methods."""
    order = [m for m in ("tfidf", "embedding", "hybrid") if m in summary["method"].values]
    other = [m for m in summary["method"].values if m not in order]
    methods = order + other
    df = summary.set_index("method").loc[methods].reset_index()

    metrics = [
        ("precision_at_k_mean", "precision_at_k_std", "Precision@5"),
        ("mean_norm_relevance_mean", "mean_norm_relevance_std", "Mean Norm. Relevance"),
        ("ndcg_at_k_mean", "ndcg_at_k_std", "NDCG@5"),
    ]
    colors = ["#7A1C2E", "#3B4252", "#C59B5F", "#2D6A4F"]

    x = np.arange(len(metrics))
    width = 0.72 / max(len(methods), 1)

    fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FCF9FA")

    for i, r in df.iterrows():
        means = [float(r[m_col]) for m_col, _, _ in metrics]
        stds = [float(r[s_col]) if pd.notna(r[s_col]) else 0.0 for _, s_col, _ in metrics]
        offset = (i - (len(methods) - 1) / 2.0) * width
        bars = ax.bar(
            x + offset,
            means,
            width=width * 0.92,
            label=METHOD_LABELS.get(r["method"], r["method"]),
            color=colors[i % len(colors)],
            edgecolor="#FFFFFF",
            linewidth=0.8,
            zorder=3,
        )
        for bar, val in zip(bars, means):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                min(val + 0.025, 1.03),
                f"{val:.3f}",
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
                color="#1E1E24",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, _, lbl in metrics], fontsize=10.5, fontweight="bold", color="#1E1E24")
    ax.set_ylim(0.0, 1.12)
    ax.set_ylabel("Score (0.0 – 1.0)", fontsize=10, color="#1E1E24")
    ax.set_title(
        f"Idea Bridge FYP Recommender — Blind Human Evaluation ({n_pairs} pairs, κ = {kappa:.3f})",
        fontsize=11.5,
        fontweight="bold",
        color="#6E162A",
        pad=14,
    )
    ax.grid(axis="y", linestyle="--", alpha=0.45, color="#B8A9AE", zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E6DADF", loc="upper right", fontsize=9)
    plt.tight_layout()
    fig.savefig(chart_path, dpi=180)
    plt.close(fig)


def run_evaluation_report(results_dir: Path = None) -> dict:
    """Compute official blind human evaluation metrics and save CSV, JSON, PNG chart, and MD report."""
    out = Path(results_dir) if results_dir is not None else (ROOT / "results")
    runs = pd.read_csv(out / "eval_runs.csv")
    l1 = pd.read_csv(out / "labelling_sheet_labeller1.csv")[["query_id", "item_id", "label"]].rename(
        columns={"label": "label_1"}
    )
    l2 = pd.read_csv(out / "labelling_sheet_labeller2.csv")[["query_id", "item_id", "label"]].rename(
        columns={"label": "label_2"}
    )
    labels = l1.merge(l2, on=["query_id", "item_id"])

    per_q, summary, agree = evaluate(runs, labels, k=5)
    per_q.to_csv(out / "eval_per_query.csv", index=False)
    summary.to_csv(out / "eval_summary.csv", index=False)

    methods = sorted(per_q.method.unique())
    wilcoxon_rows = []
    if len(methods) > 1:
        piv = per_q.pivot(index="query_id", columns="method", values="ndcg_at_k")
        for a, b in itertools.combinations(methods, 2):
            d = piv[a] - piv[b]
            n_diff = int((d != 0).sum())
            if n_diff < 5:
                wilcoxon_rows.append(dict(pair=f"{a} vs {b}", mean_diff=round(float(d.mean()), 4),
                                          p_value=None, note="Too few differing queries (<5) for test"))
            else:
                stat, p = wilcoxon(piv[a], piv[b])
                wilcoxon_rows.append(dict(pair=f"{a} vs {b}", mean_diff=round(float(d.mean()), 4),
                                          p_value=round(float(p), 4), note="Indicative (small sample)"))

    meta = dict(
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        exact_agreement=agree["exact_agreement"],
        cohen_kappa_weighted=agree["cohen_kappa_weighted"],
        kappa_interpretation=_kappa_band(agree["cohen_kappa_weighted"]),
        n_pairs=agree["n_pairs"],
        n_queries=int(per_q["query_id"].nunique()),
        wilcoxon_ndcg5=wilcoxon_rows,
    )
    (out / "eval_agreement.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    chart_path = out / "eval_comparison.png"
    _save_comparison_chart(summary, chart_path, agree["n_pairs"], agree["cohen_kappa_weighted"])

    md_lines = [
        "# Idea Bridge — Blind Human Recommendation Evaluation Report",
        f"- **Generated:** {meta['generated_at']}",
        f"- **Protocol:** Blind, shuffled top-5 pool across **{meta['n_queries']}** queries (**{meta['n_pairs']}** unique pairs), independently scored `0 / 1 / 2` by 2 human labellers.",
        f"- **Inter-Labeller Agreement:** Exact agreement = **{meta['exact_agreement']:.3f}** · Quadratic-weighted Cohen's κ = **{meta['cohen_kappa_weighted']:.3f}** (*{meta['kappa_interpretation']}*).",
        "",
        "## Method Comparison (Mean ± SD across queries)",
        "",
        "| Method | Queries | Precision@5 | Mean Norm. Relevance | NDCG@5 |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in summary.itertuples():
        md_lines.append(
            f"| {METHOD_LABELS.get(r.method, r.method)} (`{r.method}`) | {r.n_queries} | "
            f"{r.precision_at_k_mean:.3f} ± {r.precision_at_k_std:.3f} | "
            f"{r.mean_norm_relevance_mean:.3f} ± {r.mean_norm_relevance_std:.3f} | "
            f"{r.ndcg_at_k_mean:.3f} ± {r.ndcg_at_k_std:.3f} |"
        )

    if wilcoxon_rows:
        md_lines += [
            "",
            "## Paired Wilcoxon Signed-Rank Tests on Per-Query NDCG@5",
            "*Note: Small query sample (18 queries) — treat p-values as indicative only.*",
            "",
            "| Pair | Mean NDCG@5 Diff | p-value | Note |",
            "|---|---:|---:|---|",
        ]
        for w in wilcoxon_rows:
            p_str = f"{w['p_value']:.4f}" if w["p_value"] is not None else "n/a"
            md_lines.append(f"| `{w['pair']}` | {w['mean_diff']:+.4f} | {p_str} | {w['note']} |")

    report_md = "\n".join(md_lines) + "\n"
    (out / "eval_report.md").write_text(report_md, encoding="utf-8")

    return dict(per_q=per_q, summary=summary, agreement=meta, wilcoxon=wilcoxon_rows,
                chart_path=chart_path, report_md=report_md)


if __name__ == "__main__":
    res = run_evaluation_report()
    print("Inter-labeller agreement:", {
        k: res["agreement"][k] for k in ("exact_agreement", "cohen_kappa_weighted", "kappa_interpretation", "n_pairs")
    }, "\n")
    print(res["summary"].to_string(index=False))
    if res["wilcoxon"]:
        print("\nPaired Wilcoxon signed-rank tests on per-query NDCG@5 (small samples -> treat as indicative only):")
        for w in res["wilcoxon"]:
            if w["p_value"] is None:
                print(f"  {w['pair']}: {w['note']}")
            else:
                print(f"  {w['pair']}: mean diff = {w['mean_diff']:+.4f}, p = {w['p_value']:.4f}")
    print("\nSaved: results/eval_summary.csv, results/eval_per_query.csv, results/eval_agreement.json, "
          "results/eval_comparison.png, results/eval_report.md")
