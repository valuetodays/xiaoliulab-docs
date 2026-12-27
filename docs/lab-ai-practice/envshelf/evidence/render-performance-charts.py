"""Render the EnvShelf performance article figures from chart-data.json."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont


DATA_FILE = Path(__file__).with_name("chart-data.json")
OUTPUT_DIR = DATA_FILE.parent.parent / "performance-figures"
NAVY = "#334E68"
TEAL = "#168C8C"
GOLD = "#D97732"
GRAY = "#94A3B8"


def configure_style():
    for family in ("Noto Sans CJK SC", "Microsoft YaHei", "SimHei"):
        try:
            findfont(FontProperties(family=[family]), fallback_to_default=False)
        except ValueError:
            continue
        plt.rcParams.update({
            "font.family": family,
            "font.size": 11,
            "text.color": "#172B4D",
            "axes.labelcolor": "#334155",
            "axes.edgecolor": "#CBD5E1",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.axisbelow": True,
            "axes.unicode_minus": False,
            "xtick.color": "#475569",
            "ytick.color": "#475569",
            "legend.frameon": False,
        })
        return
    raise SystemExit("Install Noto Sans CJK SC, Microsoft YaHei, or SimHei to render Chinese labels.")


def save_figure(fig, name, title, subtitle, source):
    fig.text(0.045, 0.97, title, fontsize=18, weight="bold", va="top")
    fig.text(0.045, 0.905, subtitle, fontsize=10.5, color="#475569", va="top")
    fig.text(0.045, 0.035, source, fontsize=9, color="#475569")
    fig.savefig(OUTPUT_DIR / name, dpi=180, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)


def grouped_bars(ax, categories, series, ylabel, value_format):
    width = 0.66 / len(series)
    for index, (label, values, color) in enumerate(series):
        offset = (index - (len(series) - 1) / 2) * width
        positions = [position + offset for position in range(len(categories))]
        bars = ax.bar(positions, values, width, color=color, label=label)
        ax.bar_label(bars, fmt=value_format, padding=3, fontsize=9)
    ax.set_xticks(range(len(categories)), categories)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max(max(values) for _, values, _ in series) * 1.18)
    ax.grid(axis="y", color="#E2E8F0")


def plot_baseline(rows):
    minutes = [int(row["bucket"].split("–")[1]) for row in rows]
    fig, (cpu, rate) = plt.subplots(2, 1, figsize=(9.4, 6.5), sharex=True)
    fig.subplots_adjust(left=0.12, right=0.96, top=0.83, bottom=0.16, hspace=0.27)
    cpu.plot(minutes, [row["cpu"] for row in rows], "o-", color=NAVY, markersize=4)
    rate.plot(minutes, [row["reqs"] for row in rows], "o-", color=TEAL, markersize=4)
    cpu.set(ylabel="进程 CPU 均值（%）", ylim=(0, 13))
    rate.set(ylabel="采样请求速率（req/s）", ylim=(0, 25), xlabel="试验进行时间（分钟）")
    rate.set_xticks(range(0, minutes[-1] + 1, 15))
    rate.set_xlim(0, minutes[-1] + 2)
    for ax in (cpu, rate):
        ax.axvspan(0, minutes[0], color="#E2E8F0", alpha=0.7, zorder=0)
        ax.grid(axis="y", color="#E2E8F0")
    save_figure(
        fig, "01-baseline-cpu-and-rate.png", "120 分钟原始试验的 CPU 与请求速率",
        "五个持久浏览器 worker，每个五分钟区间均完成 50 个循环",
        "来源为 PERF-03.03。CPU 100% 代表单逻辑核心，阴影标示首个滚动窗口。",
    )


def plot_activity_index(rows):
    labels = {"latest": "最新页", "deep_page": "深分页", "date_range": "仅日期范围", "absent_actor": "不存在的操作者"}
    fig, ax = plt.subplots(figsize=(10.8, 5.8))
    fig.subplots_adjust(left=0.10, right=0.96, top=0.73, bottom=0.17)
    grouped_bars(ax, [labels[row["case"]] for row in rows], [
        ("无新增索引", [row["baseline"] for row in rows], GRAY),
        ("时间索引 + 默认规划", [row["time_auto"] for row in rows], GOLD),
        ("时间索引 + 保守扫描策略", [row["time_guard"] for row in rows], TEAL),
    ], "P95（ms）", "%.3f")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3)
    save_figure(
        fig, "02-activity-index-p95.png", "审计日志查询在各索引策略下的耗时",
        "五万条合成日志，每种策略下每个场景测量 21 次（预热后）",
        "来源为 PERF-03.04.03 / CI #476。计时范围为隔离查询。",
    )


def plot_bulk_reads(rows):
    labels = {"export": "导出 dotenv", "reveal": "查看全部值", "compare": "环境对比"}
    fig, ax = plt.subplots(figsize=(9.1, 5.5))
    fig.subplots_adjust(left=0.12, right=0.96, top=0.73, bottom=0.17)
    grouped_bars(ax, [labels[row["operation"]] for row in rows], [
        ("逐条读取", [row["reference"] for row in rows], NAVY),
        ("批量读取", [row["optimized"] for row in rows], TEAL),
    ], "CPU ms / 操作", "%.2f")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2)
    save_figure(
        fig, "03-bulk-read-cpu.png", "逐条读取与批量读取的 CPU 耗时",
        "每环境 1,000 个变量，各变体重复两次，每次 20 个操作",
        "来源为 PERF-03.05.05 / CI #498。进程 CPU 耗时包含用户态与内核态。",
    )


def plot_exports(rows):
    sizes = sorted({row["variables"] for row in rows})
    measurements = {(row["variables"], row["clients"]): row for row in rows}
    fig, (rate, latency) = plt.subplots(1, 2, figsize=(11.7, 5.8))
    fig.subplots_adjust(left=0.10, right=0.96, top=0.71, bottom=0.19, wspace=0.35)
    for ax, field, title, ylabel in (
        (rate, "rps", "有限窗口实际速率", "请求数 / 秒"),
        (latency, "p95", "完整响应耗时", "P95（ms）"),
    ):
        series = [
            (f"{clients} 个客户端", [measurements[size, clients][field] for size in sizes], color)
            for clients, color in ((1, NAVY), (5, TEAL))
        ]
        grouped_bars(ax, [f"{size:,}" for size in sizes], series, ylabel, "%.2f")
        ax.set_title(title, loc="left", fontsize=12, weight="bold")
        ax.set_xlabel("每环境变量数")
    fig.legend(*rate.get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(0.5, 0.83), ncol=2)
    save_figure(
        fig, "04-u02-throughput-latency.png", "部署导出的六组固定请求试验",
        "每组 50 次请求，300 次完整响应均通过校验",
        "来源为 CI #575 第 2 次运行。速率由短时窗口换算，仅反映本次观测。",
    )


def plot_cpu_comparison(comparison):
    old = comparison["old"]
    candidate = comparison["candidate"]
    minutes = range(5, 5 * (len(old) + 1), 5)
    fig, ax = plt.subplots(figsize=(9.4, 5.7))
    fig.subplots_adjust(left=0.12, right=0.96, top=0.73, bottom=0.17)
    ax.axvspan(0, 5, color="#E2E8F0", alpha=0.7, zorder=0)
    ax.plot(minutes, old, "o-", color=NAVY, label="旧版试验前 60 分钟", markersize=4)
    ax.plot(minutes, candidate, "s-", color=TEAL, label="优化后完整 60 分钟", markersize=4)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2)
    ax.set(xlabel="试验进行时间（分钟，区间结束）", ylabel="进程 CPU 五分钟均值（%）", ylim=(0, 11))
    ax.set_xticks(range(0, minutes[-1] + 1, 10))
    ax.set_xlim(0, minutes[-1] + 2)
    ax.grid(axis="y", color="#E2E8F0")
    save_figure(
        fig, "05-observed-cpu-comparison.png", "两段一小时观测的 CPU 趋势",
        "旧版 120 分钟试验的前半段，与优化后完整 60 分钟观测对比",
        "来源为 PERF-03.07 § 9。初始数据、数据库结构及进程运行历史不同。",
    )


def main():
    configure_style()
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    OUTPUT_DIR.mkdir(exist_ok=True)
    plot_baseline(data["baseline"])
    plot_activity_index(data["activities"])
    plot_bulk_reads(data["bulk"])
    plot_exports(data["u02"])
    plot_cpu_comparison(data["comparison"])


if __name__ == "__main__":
    main()
