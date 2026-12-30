"""Compare four scenarios and sweep hub capacity. Writes to results/."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from model import CircularHubModel

SEEDS = range(100)
SCENARIOS = {
    "No hub": dict(hub_capacity=0, early_weeks=0),
    "Early sourcing": dict(hub_capacity=0, early_weeks=8),
    "Hub": dict(hub_capacity=300, early_weeks=0),
    "Hub + early sourcing": dict(hub_capacity=300, early_weeks=8),
}
CAPACITIES = [0, 50, 100, 200, 300, 500, 800, 1200]


def replicate(**params):
    """Same seeds in every scenario, so differences come from the parameters."""
    return pd.DataFrame([CircularHubModel(rng=s, **params).run() for s in SEEDS])


def main():
    out = Path("results")
    out.mkdir(exist_ok=True)

    runs = {name: replicate(**p) for name, p in SCENARIOS.items()}
    summary = pd.DataFrame({name: df.mean() for name, df in runs.items()}).T
    base = runs["No hub"]["reuse_share_of_demand"]
    for name, df in runs.items():
        diff = df["reuse_share_of_demand"] - base  # paired by seed
        summary.loc[name, "gain_vs_no_hub"] = diff.mean()
        summary.loc[name, "gain_ci95"] = 1.96 * diff.sem()
    summary.round(3).to_csv(out / "scenarios.csv", index_label="scenario")
    print(summary.round(3).to_string())

    sweep = {c: replicate(hub_capacity=c)["reuse_share_of_demand"] for c in CAPACITIES}
    mean = pd.Series({c: s.mean() for c, s in sweep.items()})
    ci = pd.Series({c: 1.96 * s.sem() for c, s in sweep.items()})
    pd.DataFrame({"mean": mean, "ci95": ci}).round(3).to_csv(
        out / "capacity_sweep.csv", index_label="hub_capacity_t")
    print(mean.round(3).to_string())

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.errorbar(mean.index, mean * 100, yerr=ci * 100, marker="o", capsize=3,
                color="#1f6f8b")
    ax.set(xlabel="Hub capacity (tonnes)", ylabel="Demand met by reuse (%)",
           title="Effect of hub capacity on reuse (mean, 95% CI, 100 runs)")
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "capacity_sweep.png", dpi=160)


if __name__ == "__main__":
    main()
