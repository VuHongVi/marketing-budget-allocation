"""Charts for the README and the executive report. Every number and title is read from the results.

Run:  python -m budget_allocation.figures
"""

from __future__ import annotations

import json

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .config import DATABASE, FIGURES, GROUP_NAMES, METRICS, MODEL_OUTPUT, OPTIMISED  # noqa: E402
from .natural_experiments import OFF_LEVEL  # noqa: E402

INK, SOFT, MUTED, LINE = "#14213D", "#5B6475", "#A9B0BC", "#E3E6EA"
TEAL, RUST = "#12907F", "#C4572E"  # checked for colour-blind readers and for contrast on white

plt.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": SOFT,
        "axes.edgecolor": LINE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": SOFT,
        "ytick.color": SOFT,
        "axes.grid": False,
        "figure.dpi": 100,
        "savefig.dpi": 200,
    }
)


def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(MODEL_OUTPUT / f"{name}.parquet")


def canvas(title: str, subtitle: str, height: float = 4.4, left: float = 0.09):
    """A figure whose title states the finding and whose subtitle says what is plotted."""
    figure, axis = plt.subplots(figsize=(9.6, height))
    figure.subplots_adjust(left=left, right=0.96, top=1 - 1.0 / height, bottom=0.62 / height)
    figure.text(0.02, 1 - 0.18 / height, title, fontsize=15, fontweight="bold", va="top")
    figure.text(0.02, 1 - 0.52 / height, subtitle, fontsize=11, color=SOFT, va="top")
    axis.tick_params(length=0)
    return figure, axis


def save(figure, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURES / f"{name}.png", facecolor="white")
    plt.close(figure)


def order_reconciliation() -> None:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        steps = connection.execute("select * from marts.mart_order_reconciliation order by step_sort").df()
    first, last = steps["orders"].iloc[0], steps["orders"].iloc[-1]
    figure, axis = canvas(
        f"A plain sum of the file overstates orders by {first / last - 1:.0%}",
        "Orders in millions, from the raw total to the orders that really happened",
        height=3.6,
        left=0.30,
    )
    running = 0.0
    for position, row in enumerate(steps.itertuples()):
        total = position in (0, len(steps) - 1)
        start = 0 if total else running + row.orders
        color = MUTED if position == 0 else TEAL if total else RUST
        axis.barh(position, abs(row.orders), left=start, height=0.5, color=color)
        label = f"{row.orders / 1e6:.1f}" if total else f"−{abs(row.orders) / 1e6:.1f}"
        axis.text(start + abs(row.orders) + first * 0.01, position, label, va="center", fontweight="bold")
        running = row.orders if position == 0 else running + (0 if total else row.orders)
    axis.set_yticks(range(len(steps)), steps["step_name"])
    axis.tick_params(axis="y", labelcolor=INK)
    axis.invert_yaxis()
    axis.set_xlim(0, first * 1.08)
    axis.set_xticks([])
    axis.spines[["bottom"]].set_visible(False)
    save(figure, "order_reconciliation")


def event_study(metrics: dict) -> None:
    study = load("event_study")
    drop = metrics["switches"]["average_change_weeks_1_to_7"]
    figure, axis = canvas(
        f"When a channel falls to {OFF_LEVEL:.0%} of its spend or less, sales are about {abs(drop):.0%} down",
        f"Net sales against other businesses in the same weeks. {study['n_switches'].iloc[0]} switches, "
        "those back on are mirrored. Band: 95% interval",
    )
    weeks, change = study["week_from_switch"], study["sales_change"]
    axis.axhline(0, color=LINE, lw=1)
    axis.axvline(-0.5, color=SOFT, lw=1.5, ls=(0, (6, 4)))
    axis.fill_between(weeks, study["change_low"], study["change_high"], color=TEAL, alpha=0.12, lw=0)
    axis.plot(weeks, change, color=TEAL, lw=2, solid_capstyle="round")
    axis.scatter(weeks.iloc[-1], change.iloc[-1], s=70, color=TEAL, edgecolor="white", lw=2, zorder=3)
    last = f"{change.iloc[-1]:.0%}".replace("-", "−")
    axis.text(weeks.iloc[-1], change.iloc[-1] - 0.028, last, ha="center", va="top", fontweight="bold")
    axis.text(-0.35, 0.095, "Channel nearly stops", color=SOFT, va="center")
    # There is no week zero: the last week before the switch is -1, the first week after it is 1.
    axis.set_xticks([-8, -6, -4, -2, 0, 2, 4, 6], ["−8", "−6", "−4", "−2", "1", "3", "5", "7"])
    axis.set_xlabel("Week before or after the switch")
    axis.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    axis.set_ylim(-0.27, 0.12)
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "event_study")


def calibration(metrics: dict) -> None:
    table = metrics["marginal_roas"]
    order = sorted(OPTIMISED, key=lambda g: table[g]["median_before_calibration"], reverse=True)
    ratio = np.mean([table[g]["median_before_calibration"] / table[g]["median"] for g in order])
    figure, axis = canvas(
        f"The regression alone overstates the next dollar by a factor of {ratio:.1f}",
        "Extra net sales per extra dollar, median business. Break-even assumes a gross margin of 40%",
        height=3.7,
        left=0.24,
    )
    top = max(table[g]["median_before_calibration"] for g in order)
    for position, group in enumerate(order):
        before, after = table[group]["median_before_calibration"], table[group]["median"]
        axis.plot([after, before], [position, position], color=LINE, lw=6, solid_capstyle="round", zorder=1)
        axis.scatter(before, position, s=110, color=MUTED, edgecolor="white", lw=2, zorder=2)
        axis.scatter(after, position, s=110, color=TEAL, edgecolor="white", lw=2, zorder=2)
        axis.text(before + top * 0.03, position, f"${before:.1f}", va="center", color=SOFT)
        axis.text(after - top * 0.03, position, f"${after:.1f}", va="center", ha="right", fontweight="bold")
    even = metrics["run"]["break_even_roas"]
    axis.axvline(even, color=SOFT, lw=1.5, ls=(0, (6, 4)), zorder=0)
    axis.text(even + top * 0.012, -0.62, f"Break-even ${even:.1f}", color=SOFT, va="center")
    axis.scatter([], [], s=80, color=TEAL, label="After calibration on real switches")
    axis.scatter([], [], s=80, color=MUTED, label="Regression alone")
    axis.legend(loc="upper center", bbox_to_anchor=(0.45, -0.06), ncols=2, frameon=False, labelcolor=SOFT)
    axis.set_yticks(range(len(order)), [GROUP_NAMES[g] for g in order])
    axis.tick_params(axis="y", labelcolor=INK)
    axis.set_ylim(len(order) - 0.5, -0.9)
    axis.set_xlim(0, top * 1.12)
    axis.set_xticks([])
    axis.spines[["bottom", "left"]].set_visible(False)
    save(figure, "calibration")


def simulation() -> None:
    table = load("simulation_check")
    levels = {
        0.0: "Budgets ignore demand",
        0.5: "Budgets partly follow demand",
        1.0: "Budgets follow demand fully",
    }
    figure, axes = plt.subplots(1, 3, figsize=(9.6, 4.2), sharey=True)
    figure.subplots_adjust(left=0.08, right=0.97, top=0.70, bottom=0.20, wspace=0.08)
    figure.text(
        0.02,
        0.955,
        "The more budgets follow demand, the more the regression needs the correction",
        fontsize=15,
        fontweight="bold",
        va="top",
    )
    subtitle = (
        "Estimated effect on simulated markets with a known answer, average of four markets per panel. "
        "Switches come at random times"
    )
    figure.text(0.02, 0.875, subtitle, color=SOFT, va="top")
    for axis, (level, name) in zip(axes, levels.items(), strict=True):
        rows = table[table["demand_following"] == level].set_index("channel_group_key").loc[OPTIMISED]
        x = np.arange(len(rows))
        axis.hlines(rows["truth"], x - 0.32, x + 0.32, color=INK, lw=2.5, label="True effect", zorder=1)
        dots = {"s": 80, "edgecolor": "white", "lw": 2, "zorder": 3}
        axis.scatter(x - 0.13, rows["regression"], color=MUTED, label="Regression alone", **dots)
        axis.scatter(x + 0.13, rows["calibrated"], color=TEAL, label="After calibration on switches", **dots)
        axis.set_xticks(x, ["Search", "Shopping", "Meta"])
        axis.tick_params(length=0)
        axis.set_title(name, fontsize=11, color=INK, loc="left", pad=8)
        axis.set_ylim(0, table["regression"].max() * 1.12)
        axis.grid(axis="y", color=LINE, lw=1)
        axis.set_axisbelow(True)
        axis.spines[["left", "bottom"]].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncols=3, frameon=False, labelcolor=SOFT)
    save(figure, "simulation_check")


def plan_value(metrics: dict) -> None:
    names = {
        "brand_plan": "Business-by-business plan",
        "balance_rule": "Even out Meta and Shopping",
        "single_rule": "Move Meta to Shopping",
    }
    table = metrics["recommended"]
    best = table["brand_plan"]["weekly_gain_usd"]
    figure, axis = canvas(
        f"A plan per business should bring +${best / 1e3:.0f}K a week, more than one rule for all",
        "Extra net sales per week in thousand dollars when no channel changes by more than "
        f"{table['shift_cap']:.0%}. Lines: 95% interval",
        height=4.2,
        left=0.26,
    )
    model = ("weekly_gain_usd", "gain_low_usd", "gain_high_usd")
    judge = ("unseen_gain_usd", "unseen_low_usd", "unseen_high_usd")
    rows = [
        (model, TEAL, "Model estimate", -0.15),
        (judge, MUTED, "Check on unseen quarters", 0.15),
    ]
    for position, key in enumerate(names):
        for columns, color, _, shift in rows:
            y = position + shift
            point, low, high = (table[key][column] / 1e3 for column in columns)
            axis.plot([low, high], [y, y], color=color, lw=2, solid_capstyle="round")
            axis.scatter(point, y, s=90, color=color, edgecolor="white", lw=2, zorder=3)
            style = {"fontweight": "bold", "color": INK} if color == TEAL else {"color": SOFT}
            axis.text(high + 5, y, f"{point:+.0f}".replace("-", "−"), va="center", **style)
    axis.axvline(0, color=SOFT, lw=1.5, ls=(0, (6, 4)), zorder=0)
    for _, color, label, _ in rows:
        axis.scatter([], [], s=80, color=color, label=label)
    axis.legend(loc="upper center", bbox_to_anchor=(0.4, -0.08), ncols=2, frameon=False, labelcolor=SOFT)
    axis.set_yticks(range(len(names)), list(names.values()))
    axis.tick_params(axis="y", labelcolor=INK)
    axis.set_ylim(len(names) - 0.5, -0.5)
    axis.grid(axis="x", color=LINE, lw=1)
    axis.set_axisbelow(True)
    axis.spines[["bottom", "left"]].set_visible(False)
    save(figure, "plan_value")


def main() -> None:
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    order_reconciliation()
    event_study(metrics)
    calibration(metrics)
    simulation()
    plan_value(metrics)
    print(f"figures saved in {FIGURES}")


if __name__ == "__main__":
    main()
