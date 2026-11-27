"""
Phase 7 (roadmap 13): Q3, grouped averages. No regressions.

Usage, from the repo root:
    python -m src.q3_groups

Sample: eligible events, London close, before 2024 (holdout excluded). Measures: M, EIV / base IV, EP / base IV
(primary convention; EP also under the alternative). Groupings (13.1): info vs other meetings; P1+P4 vs P2 (H4(b));
calm vs nervous (1-month vol below / above the pair's median over its 2007-2023 windows); US release in window vs not.
Intervals: independent bootstraps of the two groups, 10,000 draws (pooled FOMC: meeting dates). Groups with fewer
than 5 events: no interval.
Outputs: output/tables/table2_groups.csv, table2_periods.csv; output/figures/fig4_by_period.png
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config

GROUPS = [("FOMC", "EURUSD"), ("FOMC", "USDJPY"), ("FOMC", "GBPUSD"), ("FOMC", "pooled"),
          ("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD")]
COLORS = {"FOMC": "#1f4e79", "ECB": "#2e8b57", "BoJ": "#c0392b", "BoE": "#8e44ad"}
MIN_N = 5


def load(conv, alt):
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]].copy()
    ev["M"] = ev[f"M_{conv}"]
    ev["EIV_norm"] = ev[f"EIV_{conv}"] / ev[f"base_IV_{conv}"]
    ev["EP_norm"] = ev[f"EP_{conv}"] / ev[f"base_IV_{conv}"]
    ev["EP_norm_alt"] = ev[f"EP_{alt}"] / ev[f"base_IV_{alt}"]
    medians = {}
    for pair in config.PAIRS:
        w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_bgnl.parquet")
        d = pd.to_datetime(w["snap_date"])
        w = w[(d >= pd.Timestamp(config.SAMPLE_START)) & (d < pd.Timestamp(config.HOLDOUT_START))]
        medians[pair] = w["sigma_1m"].median()
    ev["nervous"] = ev["sigma_1m"] > ev["pair"].map(medians)
    ev["active_period"] = np.where(ev["period"].isin(["P1", "P4"]), "P1+P4",
                                   np.where(ev["period"] == "P2", "P2", None))
    return ev, medians


def subset(ev, bank, pair):
    g = ev[ev["bank"] == bank]
    return g if pair == "pooled" else g[g["pair"] == pair]


def boot_means(g, col, pooled, rng):
    x = g[col].to_numpy(dtype=float)
    ok = ~np.isnan(x)
    x = x[ok]
    if len(x) < MIN_N:
        return None
    if not pooled:
        return x[rng.integers(0, len(x), (config.BOOTSTRAP_RUNS, len(x)))].mean(axis=1)
    codes, uniq = pd.factorize(g["decision_date"].astype(str)[ok])
    sums, cnts = np.bincount(codes, weights=x), np.bincount(codes)
    ids = rng.integers(0, len(uniq), (config.BOOTSTRAP_RUNS, len(uniq)))
    return sums[ids].sum(axis=1) / cnts[ids].sum(axis=1)


def compare(ev, split, a_val, b_val, rng):
    rows = []
    for bank, pair in GROUPS:
        g = subset(ev, bank, pair)
        ga, gb = g[g[split] == a_val], g[g[split] == b_val]
        for col in ("M", "EIV_norm", "EP_norm", "EP_norm_alt"):
            ba, bb = boot_means(ga, col, pair == "pooled", rng), boot_means(gb, col, pair == "pooled", rng)
            lo = hi = np.nan
            if ba is not None and bb is not None:
                lo, hi = np.percentile(ba - bb, [2.5, 97.5])
            rows.append({"grouping": split, "group_a": a_val, "group_b": b_val, "bank": bank, "pair": pair,
                         "measure": col, "n_a": len(ga), "n_b": len(gb), "mean_a": ga[col].mean(),
                         "mean_b": gb[col].mean(), "difference": ga[col].mean() - gb[col].mean(),
                         "ci_lo": lo, "ci_hi": hi, "excludes_zero": bool(lo > 0 or hi < 0) if lo == lo else None})
    return rows


def period_table(ev, rng):
    rows = []
    for bank, pair in GROUPS:
        g = subset(ev, bank, pair)
        for p in ("P1", "P2", "P3", "P4"):
            gp = g[g["period"] == p]
            for col in ("EIV_norm", "EP_norm"):
                b = boot_means(gp, col, pair == "pooled", rng)
                lo, hi = (np.percentile(b, [2.5, 97.5]) if b is not None else (np.nan, np.nan))
                rows.append({"bank": bank, "pair": pair, "period": p, "measure": col, "n": len(gp),
                             "mean": gp[col].mean(), "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def figure(pt):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharex=True)
    show = [("FOMC", "pooled"), ("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD")]
    for ax, col, title in zip(axes, ("EIV_norm", "EP_norm"), ("Implied event variance / base IV",
                                                               "Event premium / base IV")):
        for k, (bank, pair) in enumerate(show):
            d = pt[(pt["bank"] == bank) & (pt["pair"] == pair) & (pt["measure"] == col)]
            x = np.arange(4) + (k - 1.5) * 0.12
            ax.errorbar(x, d["mean"], yerr=[d["mean"] - d["ci_lo"], d["ci_hi"] - d["mean"]], fmt="o-", capsize=3,
                        color=COLORS[bank], label=f"{bank}" + (" (pooled)" if pair == "pooled" else ""))
        ax.axhline(0, color="grey", lw=0.8)
        ax.set_xticks(range(4))
        ax.set_xticklabels(["P1\n2007-09", "P2\n2010-15", "P3\n2016-21", "P4\n2022-23"])
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("Ordinary days of implied variance")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig4_by_period.png", dpi=150)
    plt.close(fig)


def main():
    rng = np.random.default_rng(config.RANDOM_SEED)
    conv = config.PRIMARY_TAU
    alt = "bus" if conv == "cal" else "cal"
    ev, medians = load(conv, alt)
    rows = []
    rows += compare(ev, "info_meeting", True, False, rng)
    rows += compare(ev, "active_period", "P1+P4", "P2", rng)
    rows += compare(ev, "nervous", True, False, rng)
    rows += compare(ev, "us_release_in_window", True, False, rng)
    t2 = pd.DataFrame(rows)
    pt = period_table(ev, rng)
    for d in (config.TABLES, config.FIGURES):
        d.mkdir(parents=True, exist_ok=True)
    t2.round(4).to_csv(config.TABLES / "table2_groups.csv", index=False)
    pt.round(4).to_csv(config.TABLES / "table2_periods.csv", index=False)
    figure(pt)

    pd.set_option("display.width", 220)
    print(f"Q3 sample: {len(ev)} eligible pair-events. Convention: {conv}. 1-month vol medians: "
          + ", ".join(f"{p} {100 * v:.2f}%" for p, v in medians.items()) + "\n")
    labels = {"info_meeting": "INFORMATION MEETINGS (a) vs OTHER (b)", "active_period": "P1+P4 (a) vs P2 (b)  [H4(b)]",
              "nervous": "NERVOUS (a) vs CALM (b) markets", "us_release_in_window": "US RELEASE IN WINDOW (a) vs NOT (b)"}
    for split, label in labels.items():
        print(label)
        d = t2[(t2["grouping"] == split) & t2["measure"].isin(["EIV_norm", "EP_norm"])]
        print(d[["bank", "pair", "measure", "n_a", "n_b", "mean_a", "mean_b", "difference", "ci_lo", "ci_hi",
                 "excludes_zero"]].round(2).to_string(index=False))
        print()
    print("PERIOD MEANS (EP / base IV), with event counts:")
    p = pt[pt["measure"] == "EP_norm"].pivot_table(index=["bank", "pair"], columns="period", values="mean").round(2)
    n = pt[pt["measure"] == "EP_norm"].pivot_table(index=["bank", "pair"], columns="period", values="n")
    print(p.astype(str).where(n >= MIN_N, p.astype(str) + "*").to_string())
    print(f"(* fewer than {MIN_N} events)")
    print(f"\nSaved table2_groups.csv, table2_periods.csv and fig4_by_period.png")


if __name__ == "__main__":
    main()
