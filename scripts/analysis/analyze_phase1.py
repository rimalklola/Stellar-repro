#!/usr/bin/env python3
"""
Phase 1 analysis: arm64 vs x86_64 Lambda cold/warm latency comparison.
Usage: python3 analyze_phase1.py <run_dir>
  e.g. python3 analyze_phase1.py ~/STeLLAR/latency-samples/1787247014
"""
import sys
import glob
import os
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COL = "Client Latency (ms)"
N_BOOT = 10000
RNG = np.random.default_rng(42)


def load(run_dir, prefix):
    matches = glob.glob(os.path.join(run_dir, f"{prefix}*", "latencies.csv"))
    if not matches:
        raise FileNotFoundError(f"No latencies.csv found for prefix '{prefix}' in {run_dir}")
    return pd.read_csv(matches[0])[COL].to_numpy()


def cliffs_delta(a, b):
    all_vals = np.concatenate([a, b])
    ranks = stats.rankdata(all_vals)
    ra = ranks[: len(a)].sum()
    u = ra - len(a) * (len(a) + 1) / 2
    delta = (2 * u) / (len(a) * len(b)) - 1
    return delta


def bootstrap_median_diff_ci(a, b, n_boot=N_BOOT, alpha=0.05):
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        sa = RNG.choice(a, size=len(a), replace=True)
        sb = RNG.choice(b, size=len(b), replace=True)
        diffs[i] = np.median(sa) - np.median(sb)
    lo, hi = np.percentile(diffs, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return np.median(diffs), lo, hi


def compare(label, arm_a, arm_b, name_a="arm64", name_b="x86_64"):
    print(f"\n{'='*60}\n{label}\n{'='*60}")
    print(f"{name_a}: n={len(arm_a)}, median={np.median(arm_a):.1f}ms, "
          f"mean={np.mean(arm_a):.1f}ms, p95={np.percentile(arm_a,95):.1f}ms")
    print(f"{name_b}: n={len(arm_b)}, median={np.median(arm_b):.1f}ms, "
          f"mean={np.mean(arm_b):.1f}ms, p95={np.percentile(arm_b,95):.1f}ms")

    u_stat, p_value = stats.mannwhitneyu(arm_a, arm_b, alternative="two-sided")
    print(f"\nMann-Whitney U: U={u_stat:.1f}, p={p_value:.2e}")

    delta = cliffs_delta(arm_a, arm_b)
    print(f"Cliff's delta: {delta:.3f} "
          f"({'negligible' if abs(delta)<0.147 else 'small' if abs(delta)<0.33 else 'medium' if abs(delta)<0.474 else 'large'} effect)")

    med_diff, lo, hi = bootstrap_median_diff_ci(arm_a, arm_b)
    pct = 100 * med_diff / np.median(arm_b)
    print(f"Median difference ({name_a} - {name_b}): {med_diff:.1f}ms "
          f"[95% CI: {lo:.1f}, {hi:.1f}]  ({pct:.1f}% relative to {name_b})")

    return {"name": label, "a": arm_a, "b": arm_b, "p": p_value, "delta": delta,
            "med_diff": med_diff, "ci": (lo, hi)}


def plot_cdf_overlay(results, out_path):
    fig, axes = plt.subplots(1, len(results), figsize=(6 * len(results), 5))
    if len(results) == 1:
        axes = [axes]
    for ax, r in zip(axes, results):
        for arr, label, color in [(r["a"], "arm64", "tab:blue"), (r["b"], "x86_64", "tab:orange")]:
            xs = np.sort(arr)
            ys = np.arange(1, len(xs) + 1) / len(xs)
            ax.plot(xs, ys, label=label, color=color, linewidth=2)
        ax.set_title(r["name"])
        ax.set_xlabel("Latency (ms)")
        ax.set_ylabel("CDF")
        ax.legend()
        ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    print(f"\nSaved CDF overlay: {out_path}")


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 analyze_phase1.py <run_dir>")
        sys.exit(1)
    run_dir = sys.argv[1]

    cold_arm = load(run_dir, "cold-arm64")
    cold_x86 = load(run_dir, "cold-x86")
    warm_arm = load(run_dir, "warm-arm64")
    warm_x86 = load(run_dir, "warm-x86")

    results = [
        compare("Cold start (IAT=600s)", cold_arm, cold_x86),
        compare("Warm (IAT=3s)", warm_arm, warm_x86),
    ]

    out_path = os.path.join(run_dir, "phase1_cdf_overlay.png")
    plot_cdf_overlay(results, out_path)


if __name__ == "__main__":
    main()
