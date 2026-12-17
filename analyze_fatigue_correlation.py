import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns
import os
import warnings
warnings.filterwarnings("ignore")

plt.rcParams["axes.unicode_minus"] = False
sns.set_theme(style="whitegrid", font_scale=1.02)

def analyze_all_metrics(csv_path="extracted_fatigue_metrics.csv", output_dir="correlation_results"):
    if not os.path.exists(csv_path):
        print(f"[错误] 找不到文件: {csv_path}")
        return

    os.makedirs(output_dir, exist_ok=True)
    df = pd.read_csv(csv_path).dropna(subset=["fatigue_score"]).copy()
    print(f"成功加载有效样本数: N = {len(df)}")

    # 自动识别所有数值特征列（排除元数据列）
    exclude_cols = {"session_id", "date", "topic", "fatigue_score", "saccade_valid_trials", "pursuit_direction", "pursuit_steady_sec"}
    candidate_cols = [
        c for c in df.columns
        if c not in exclude_cols and pd.api.types.is_numeric_dtype(df[c])
    ]

    results = []
    for col in candidate_cols:
        sub = df[["fatigue_score", col]].dropna()
        n_valid = len(sub)
        if n_valid < 5 or sub[col].nunique() <= 1:
            continue

        rho, p_spearman = stats.spearmanr(sub["fatigue_score"], sub[col])
        r_pearson, p_pearson = stats.pearsonr(sub["fatigue_score"], sub[col])
        sig = "***" if p_spearman < 0.001 else ("**" if p_spearman < 0.01 else ("*" if p_spearman < 0.05 else "ns"))

        results.append({
            "Metric": col,
            "Valid_N": n_valid,
            "Spearman_rho": round(float(rho), 4),
            "Spearman_p": round(float(p_spearman), 4),
            "Significance": sig,
            "Pearson_r": round(float(r_pearson), 4),
            "Pearson_p": round(float(p_pearson), 4),
        })

    res_df = pd.DataFrame(results).sort_values(by="Spearman_p", ascending=True)
    summary_csv = os.path.join(output_dir, "all_metrics_correlation_summary.csv")
    res_df.to_csv(summary_csv, index=False, encoding="utf-8-sig")

    print("\n=== 全量 30 维眼动与生理特征相关性总榜 (按 Spearman p 值排序) ===")
    print(res_df.to_string(index=False))

    # 绘制 Top 6 最显著指标的箱线图
    top_metrics = res_df.head(6)["Metric"].tolist()
    if top_metrics:
        fig, axes = plt.subplots(2, 3, figsize=(16, 9))
        axes = axes.flatten()
        for i, col in enumerate(top_metrics):
            ax = axes[i]
            row_info = res_df[res_df["Metric"] == col].iloc[0]
            sns.boxplot(data=df, x="fatigue_score", y=col, ax=ax, palette="YlOrRd", width=0.45, fliersize=0)
            sns.stripplot(data=df, x="fatigue_score", y=col, ax=ax, color="#222222", size=6, jitter=0.15, alpha=0.75)
            levels = sorted(df["fatigue_score"].unique())
            x_idx = df["fatigue_score"].map({v: idx for idx, v in enumerate(levels)})
            sns.regplot(x=x_idx, y=df[col], ax=ax, scatter=False, color="#0055aa", line_kws={"linestyle": "--", "linewidth": 1.5})
            ax.set_title(f"{col}\n(rho = {row_info['Spearman_rho']:.3f}, p = {row_info['Spearman_p']:.4f} [{row_info['Significance']}])", fontsize=10.5)
            ax.set_xlabel("Subjective Fatigue Score (1–5)")
            ax.set_ylabel(col)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, "top6_metrics_boxplot.png"), dpi=300)
        plt.close()

if __name__ == "__main__":
    analyze_all_metrics()