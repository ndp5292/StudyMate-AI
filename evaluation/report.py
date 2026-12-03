"""
Metrics report and graphs for the single-agent vs. multi-agent study.

Reads results/experiment_results.json (written by evaluation/evaluate.py)
and writes, next to it:

    summary.csv                  mean / std / n per metric and system
    summary.md                   readable tables for the report
    quality_comparison.png       five quality metrics, three systems
    cost_comparison.png          execution time and API calls
    refinement_improvement.png   per-topic change after feedback

It only ever uses numbers found in the results file. Topics with
missing data are excluded from the comparison that needs them, and
the number of topics used (n) is printed in every table.

Run from the repository root:
    python -m evaluation.report
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "results" / "experiment_results.json"

CONDITIONS = [
    ("baseline", "Single-agent baseline"),
    ("multi_initial", "Multi-agent (initial)"),
    ("multi_refined", "Multi-agent (refined)"),
]

METRICS = [
    ("accuracy", "Accuracy"),
    ("coverage", "Coverage"),
    ("keyword_coverage", "Keyword coverage (auto)"),
    ("clarity", "Clarity"),
    ("quiz_correctness", "Quiz correctness"),
    ("overall", "Overall"),
]

# Fixed categorical order (slots 1-3 of the reference palette).
COLORS = {
    "baseline": "#257de0",
    "multi_initial": "#f47230",
    "multi_refined": "#00b894",
}

# Diverging poles for improved / declined.
UP = "#257de0"
DOWN = "#ec4647"

INK = "#191919"
INK_MUTED = "#666666"
GRID = "#e6e6e6"

BOOTSTRAP_SAMPLES = 10000
BOOTSTRAP_SEED = 448


# ------------------------------------------------------------------
# Loading
# ------------------------------------------------------------------

def load_results(path):

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)

    results = data.get("results", [])

    if not results:
        raise ValueError(f"No results found in {path}.")

    return data.get("meta", {}), results


def grades_frame(results):
    """One row per topic and system that has a grade."""

    rows = []

    for record in results:
        for key, _label in CONDITIONS:

            grade = (record.get(key) or {}).get("grade")

            if grade:
                rows.append({
                    "id": record["id"],
                    "topic": record["topic"],
                    "condition": key,
                    **{m: grade.get(m) for m, _ in METRICS}
                })

    if not rows:
        raise ValueError("No graded results to report.")

    return pd.DataFrame(rows)


def cost_frame(results):
    """Time and API calls for the baseline and the multi-agent system."""

    rows = []

    for record in results:

        baseline = record.get("baseline")
        multi = record.get("multi_agent")

        if baseline:
            rows.append({
                "id": record["id"],
                "system": "baseline",
                "duration": baseline["duration"],
                "api_calls": baseline["api_calls"]
            })

        if multi:
            rows.append({
                "id": record["id"],
                "system": "multi_agent",
                "duration": multi["duration"],
                "api_calls": multi["api_calls"]
            })

    return pd.DataFrame(rows)


# ------------------------------------------------------------------
# Statistics
# ------------------------------------------------------------------

def summarize(grades):
    """Mean, standard deviation and n per system and metric."""

    rows = []

    for key, label in CONDITIONS:

        subset = grades[grades["condition"] == key]

        for metric, metric_label in METRICS:

            values = subset[metric].dropna()

            rows.append({
                "system": label,
                "condition": key,
                "metric": metric_label,
                "mean": round(values.mean(), 1) if len(values) else None,
                "std": (
                    round(values.std(ddof=1), 1)
                    if len(values) > 1 else None
                ),
                "n": int(len(values))
            })

    return pd.DataFrame(rows)


def paired_difference(grades, metric, higher, lower):
    """Paired mean difference (higher - lower) over shared topics.

    Returns mean, 95% bootstrap interval, wins/ties/losses, and n.
    """

    wide = grades.pivot(index="id", columns="condition", values=metric)

    if higher not in wide or lower not in wide:
        return None

    pairs = wide[[higher, lower]].dropna()

    if pairs.empty:
        return None

    diff = (pairs[higher] - pairs[lower]).to_numpy()

    rng = np.random.default_rng(BOOTSTRAP_SEED)

    if len(diff) > 1:
        means = rng.choice(
            diff, size=(BOOTSTRAP_SAMPLES, len(diff)), replace=True
        ).mean(axis=1)
        low, high = np.percentile(means, [2.5, 97.5])
    else:
        low = high = float("nan")

    return {
        "mean_diff": round(float(diff.mean()), 1),
        "ci_low": round(float(low), 1),
        "ci_high": round(float(high), 1),
        "wins": int((diff > 0).sum()),
        "ties": int((diff == 0).sum()),
        "losses": int((diff < 0).sum()),
        "n": int(len(diff))
    }


# ------------------------------------------------------------------
# Charts
# ------------------------------------------------------------------

def _style_axes(ax):

    ax.set_facecolor("white")

    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)

    ax.spines["bottom"].set_color(GRID)

    ax.tick_params(colors=INK_MUTED, length=0, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _new_figure(width, height):

    figure, ax = plt.subplots(figsize=(width, height))
    figure.patch.set_facecolor("white")

    return figure, ax


def plot_quality(summary, outdir, topic_count):

    figure, ax = _new_figure(11.5, 5.4)

    metric_labels = [label for _, label in METRICS]
    group_width = 0.78
    bar_width = group_width / len(CONDITIONS)

    for index, (key, label) in enumerate(CONDITIONS):

        means = []

        for _metric, metric_label in METRICS:
            row = summary[
                (summary["condition"] == key)
                & (summary["metric"] == metric_label)
            ]
            value = row["mean"].iloc[0] if len(row) else None
            means.append(np.nan if value is None else value)

        positions = (
            np.arange(len(METRICS))
            - group_width / 2
            + bar_width * (index + 0.5)
        )

        bars = ax.bar(
            positions, means, width=bar_width * 0.88,
            color=COLORS[key], label=label,
            edgecolor="white", linewidth=1.5
        )

        for bar, value in zip(bars, means):
            if not np.isnan(value):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    value + 1.2, f"{value:.0f}",
                    ha="center", va="bottom",
                    fontsize=8, color=INK
                )

    ax.set_xticks(np.arange(len(METRICS)))
    ax.set_xticklabels(metric_labels, color=INK, fontsize=10)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Mean score (0-100)", color=INK_MUTED, fontsize=9)
    ax.set_title(
        "Content quality by system",
        loc="left", fontsize=13, color=INK, pad=22
    )
    ax.text(
        0, 1.03,
        f"Independent reference-based grader, mean over up to "
        f"{topic_count} topics",
        transform=ax.transAxes, fontsize=9, color=INK_MUTED
    )

    _style_axes(ax)
    ax.legend(
        frameon=False, ncol=3, loc="upper center",
        bbox_to_anchor=(0.5, -0.08), fontsize=9, labelcolor=INK
    )

    figure.tight_layout()
    path = outdir / "quality_comparison.png"
    figure.savefig(path, dpi=200, facecolor="white")
    plt.close(figure)

    return path


def plot_cost(costs, outdir):

    figure, axes = plt.subplots(1, 2, figsize=(9, 4.4))
    figure.patch.set_facecolor("white")

    systems = [
        ("baseline", "Single-agent\nbaseline", COLORS["baseline"]),
        ("multi_agent", "Multi-agent\n(with refinement)",
         COLORS["multi_refined"]),
    ]

    panels = [
        ("duration", "Mean execution time (seconds)", "{:.1f}"),
        ("api_calls", "Mean API calls per topic", "{:.1f}"),
    ]

    for ax, (column, title, fmt) in zip(axes, panels):

        means = [
            costs[costs["system"] == key][column].mean()
            for key, _label, _color in systems
        ]

        bars = ax.bar(
            range(len(systems)), means, width=0.55,
            color=[color for _k, _l, color in systems],
            edgecolor="white", linewidth=1.5
        )

        top = max(m for m in means if not np.isnan(m)) if any(
            not np.isnan(m) for m in means
        ) else 1

        for bar, value in zip(bars, means):
            if not np.isnan(value):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    value + top * 0.02, fmt.format(value),
                    ha="center", va="bottom",
                    fontsize=10, color=INK
                )

        ax.set_xticks(range(len(systems)))
        ax.set_xticklabels(
            [label for _k, label, _c in systems],
            color=INK, fontsize=9
        )
        ax.set_ylim(0, top * 1.15)
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
        _style_axes(ax)

    figure.suptitle(
        "Cost of the two systems", x=0.01, ha="left",
        fontsize=13, color=INK
    )
    figure.tight_layout(rect=(0, 0, 1, 0.94))

    path = outdir / "cost_comparison.png"
    figure.savefig(path, dpi=200, facecolor="white")
    plt.close(figure)

    return path


def plot_improvement(grades, outdir):

    wide = grades.pivot(
        index="id", columns="condition", values="overall"
    )

    if "multi_initial" not in wide or "multi_refined" not in wide:
        return None

    pairs = wide[["multi_initial", "multi_refined"]].dropna()

    if pairs.empty:
        return None

    names = grades.drop_duplicates("id").set_index("id")["topic"]

    delta = (pairs["multi_refined"] - pairs["multi_initial"]).sort_values()

    figure, ax = _new_figure(9, max(3.5, 0.34 * len(delta) + 1.6))

    colors = [UP if value >= 0 else DOWN for value in delta]

    ax.barh(
        range(len(delta)), delta.to_numpy(), color=colors,
        height=0.62
    )

    ax.set_yticks(range(len(delta)))
    ax.set_yticklabels(
        [names.loc[i] for i in delta.index], color=INK, fontsize=8.5
    )

    span = max(abs(delta).max(), 1)

    for position, value in enumerate(delta):
        ax.text(
            value + (span * 0.02 if value >= 0 else -span * 0.02),
            position, f"{value:+.1f}",
            va="center",
            ha="left" if value >= 0 else "right",
            fontsize=8, color=INK
        )

    ax.axvline(0, color=INK_MUTED, linewidth=0.8)
    ax.set_xlim(-span * 1.25, span * 1.25)
    ax.set_xlabel(
        "Change in overall score after feedback "
        "(refined minus initial)", color=INK_MUTED, fontsize=9
    )
    ax.set_title(
        "Effect of the feedback loop, by topic",
        loc="left", fontsize=13, color=INK, pad=12
    )

    _style_axes(ax)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)

    handles = [
        plt.Rectangle((0, 0), 1, 1, color=UP),
        plt.Rectangle((0, 0), 1, 1, color=DOWN),
    ]
    ax.legend(
        handles, ["Improved or unchanged", "Declined"],
        frameon=False, loc="lower right", fontsize=9,
        labelcolor=INK
    )

    figure.tight_layout()
    path = outdir / "refinement_improvement.png"
    figure.savefig(path, dpi=200, facecolor="white")
    plt.close(figure)

    return path


# ------------------------------------------------------------------
# Markdown summary
# ------------------------------------------------------------------

def _fmt(value, spec="{:.1f}"):

    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"

    return spec.format(value)


def write_markdown(meta, results, grades, costs, summary, outdir):

    complete = sum(1 for r in results if r.get("status") == "complete")
    errors = [
        (r["topic"], e) for r in results for e in r.get("errors", [])
    ]

    lines = [
        "# Single-agent vs. multi-agent results",
        "",
        f"Topics in results file: {len(results)} "
        f"({complete} fully complete). "
        f"Model: {meta.get('model', 'see .env')}.",
        "",
        "Scores are 0-100 from the independent, reference-based grader "
        "(same rubric for every system, blind to the system). Each "
        "cell is mean (std), with n topics. Keyword coverage is an "
        "automatic, model-independent check using the keyword lists in "
        "data/topics.json; it is not part of the overall score.",
        "",
        "## Quality",
        "",
        "| Metric | "
        + " | ".join(label for _k, label in CONDITIONS) + " |",
        "|---|" + "---|" * len(CONDITIONS),
    ]

    for _metric, metric_label in METRICS:

        cells = []

        for key, _label in CONDITIONS:
            row = summary[
                (summary["condition"] == key)
                & (summary["metric"] == metric_label)
            ].iloc[0]

            cells.append(
                f"{_fmt(row['mean'])} ({_fmt(row['std'])}), n={row['n']}"
            )

        lines.append(f"| {metric_label} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## Paired differences",
        "",
        "Mean difference over topics where both systems have a grade, "
        "with a 95% bootstrap interval, and per-topic wins / ties / "
        "losses.",
        "",
        "| Comparison | Metric | Mean difference | 95% interval "
        "| W / T / L | n |",
        "|---|---|---|---|---|---|",
    ]

    comparisons = [
        ("multi_refined", "baseline", "Multi-agent (refined) - baseline"),
        ("multi_initial", "baseline", "Multi-agent (initial) - baseline"),
        ("multi_refined", "multi_initial",
         "Refined - initial (feedback effect)"),
    ]

    for higher, lower, title in comparisons:
        for metric, metric_label in METRICS:

            stats = paired_difference(grades, metric, higher, lower)

            if not stats:
                continue

            lines.append(
                f"| {title} | {metric_label} | "
                f"{stats['mean_diff']:+.1f} | "
                f"[{_fmt(stats['ci_low'])}, {_fmt(stats['ci_high'])}] | "
                f"{stats['wins']} / {stats['ties']} / {stats['losses']} | "
                f"{stats['n']} |"
            )

    lines += ["", "## Cost", ""]

    if not costs.empty:

        lines += [
            "| System | Mean time (s) | Mean API calls | n |",
            "|---|---|---|---|",
        ]

        for key, label in (
            ("baseline", "Single-agent baseline"),
            ("multi_agent", "Multi-agent (with refinement)"),
        ):
            subset = costs[costs["system"] == key]

            if subset.empty:
                continue

            lines.append(
                f"| {label} | {subset['duration'].mean():.1f} | "
                f"{subset['api_calls'].mean():.1f} | {len(subset)} |"
            )

        lines.append(
            "\nGrading calls are research overhead and are not "
            "included in API calls."
        )

    internal = [
        (
            r["multi_agent"]["internal_initial"]["overall_score"],
            r["multi_agent"]["internal_refined"]["overall_score"],
        )
        for r in results
        if r.get("multi_agent")
        and r["multi_agent"].get("internal_initial")
        and r["multi_agent"].get("internal_refined")
    ]

    if internal:

        initial, refined = zip(*internal)

        lines += [
            "",
            "## Evaluation Agent's own scores (internal)",
            "",
            f"Mean overall score before feedback: "
            f"{np.mean(initial):.1f}; after: {np.mean(refined):.1f} "
            f"(n={len(internal)}). These are the system's own "
            "estimates and are not used for the comparison above.",
        ]

    if errors:

        lines += ["", "## Errors recorded during the run", ""]
        lines += [f"- {topic}: {message}" for topic, message in errors]

    lines += [
        "",
        "## Limitations",
        "",
        "- The grader is a language model from the same family as "
        "the systems it grades; spot-check a sample by hand.",
        "- Each topic was run once, so results include model "
        "randomness.",
        "- Reference answers are short summaries, so coverage depends "
        "on the key-concept lists in data/topics.json.",
        "",
    ]

    path = outdir / "summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")

    return path


# ------------------------------------------------------------------
# Entry point
# ------------------------------------------------------------------

def build_report(input_path=DEFAULT_INPUT, outdir=None):
    """Create all tables and charts. Returns a list of written paths."""

    input_path = Path(input_path)
    outdir = Path(outdir) if outdir else input_path.parent
    outdir.mkdir(parents=True, exist_ok=True)

    meta, results = load_results(input_path)

    grades = grades_frame(results)
    costs = cost_frame(results)
    summary = summarize(grades)

    written = []

    csv_path = outdir / "summary.csv"
    summary.drop(columns="condition").to_csv(csv_path, index=False)
    written.append(csv_path)

    written.append(
        write_markdown(meta, results, grades, costs, summary, outdir)
    )

    topic_count = grades["id"].nunique()

    written.append(plot_quality(summary, outdir, topic_count))

    if not costs.empty:
        written.append(plot_cost(costs, outdir))

    improvement = plot_improvement(grades, outdir)

    if improvement:
        written.append(improvement)

    return written


def main():

    parser = argparse.ArgumentParser(
        description="Build tables and graphs from experiment results."
    )
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--outdir", default=None)

    args = parser.parse_args()

    for path in build_report(args.input, args.outdir):
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
