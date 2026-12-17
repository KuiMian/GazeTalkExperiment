import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

# 设置学术出版级图表风格（全英文）
sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]

def plot_fatigue_distribution(csv_path="extracted_fatigue_metrics.csv", output_dir="correlation_results"):
    if not os.path.exists(csv_path):
        print(f"[Error] File not found: {csv_path}")
        return

    os.makedirs(output_dir, exist_ok=True)
    df = pd.read_csv(csv_path).dropna(subset=["fatigue_score"])
    total_n = len(df)

    # 统计 1~5 各个疲劳等级的数量
    levels = [1, 2, 3, 4, 5]
    counts = [int((df["fatigue_score"] == lvl).sum()) for lvl in levels]
    x_labels = [
        "1\n(Alert / Relaxed)",
        "2\n(Mild)",
        "3\n(Moderate)",
        "4\n(Tired)",
        "5\n(Extremely Tired)"
    ]

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    palette = sns.color_palette("YlOrRd", n_colors=5)
    bars = ax.bar(x_labels, counts, color=palette, edgecolor="#333333", linewidth=0.9, width=0.58)

    # 在柱顶标注频数与占比
    for bar, count in zip(bars, counts):
        pct = count / total_n * 100
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.25,
            f"{count}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=10.5,
            fontweight="bold",
            color="#222222"
        )

    ax.set_title(f"Dataset Distribution Across Subjective Fatigue Levels (N = {total_n})", fontsize=13, fontweight="bold", pad=15)
    ax.set_xlabel("Subjective Fatigue Score (1–5 Scale)", fontsize=11.5, labelpad=10)
    ax.set_ylabel("Number of Sessions (Count)", fontsize=11.5, labelpad=10)
    ax.set_ylim(0, max(counts) + 2.2)

    # 去除顶部和右侧边框，使版面更清爽
    sns.despine(top=True, right=True)
    plt.tight_layout()

    save_path = os.path.join(output_dir, "fatigue_distribution_hist.png")
    plt.savefig(save_path, dpi=300)
    plt.close()
    print(f"Saved distribution chart to: {save_path}")

if __name__ == "__main__":
    plot_fatigue_distribution()