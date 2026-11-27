"""
Phase 6 (roadmap 12, Appendix B.5): implied event variance and the event premium.

Usage, from the repo root:
    python -m src.main_tests

Sample: eligible events, London close, decision date before 2024-01-01 (holdout excluded).
Groups: FOMC in EURUSD, USDJPY, GBPUSD; FOMC pooled across pairs; ECB in EURUSD; BoJ in USDJPY; BoE in GBPUSD.
Inference (D14): HC1 standard error of the mean (pooled FOMC: clustered by meeting date); bootstrap 95% interval,
10,000 draws of events (pooled FOMC: draws of meeting dates, keeping all pairs of each meeting). Two-sided, 5%.
Normalized measures are divided by each event's base_IV ("ordinary days of implied variance").

Outputs: output/tables/table1_main.csv, hypothesis_tests.csv, within_pair.csv
         output/figures/fig2_eiv_erv.png, fig3_implied_vs_realized.png
"""

from math import erf, sqrt

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config

BP2 = 1e8
PIP = {"EURUSD": 1e-4, "GBPUSD": 1e-4, "USDJPY": 1e-2}
GROUPS = [("FOMC", "EURUSD"), ("FOMC", "USDJPY"), ("FOMC", "GBPUSD"), ("FOMC", "pooled"),
          ("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD")]
COLORS = {"FOMC": "#1f4e79", "ECB": "#2e8b57", "BoJ": "#c0392b", "BoE": "#8e44ad"}


def load():
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]].copy()
    for conv in ("cal", "bus"):
        ev[f"EIV_norm_{conv}"] = ev[f"EIV_{conv}"] / ev[f"base_IV_{conv}"]
        ev[f"ERV_norm_{conv}"] = ev[f"ERV_{conv}"] / ev[f"base_IV_{conv}"]
    ev["absR"] = ev["R"].abs()
    ev["base_move"] = np.sqrt(ev["base_RV"])
    return ev


def subset(ev, bank, pair):
    g = ev[ev["bank"] == bank]
    return g if pair == "pooled" else g[g["pair"] == pair]


def pvalue(t):
    return 2 * (1 - 0.5 * (1 + erf(abs(t) / sqrt(2))))


def mean_test(x, clusters=None, rng=None):
    """Mean, HC1 (or cluster) SE, p-value and bootstrap 95% interval."""
    x = np.asarray(x, dtype=float)
    keep = ~np.isnan(x)
    x = x[keep]
    n = len(x)
    mu = x.mean()
    if clusters is None:
        se = x.std(ddof=1) / np.sqrt(n)
        draws = x[rng.integers(0, n, (config.BOOTSTRAP_RUNS, n))].mean(axis=1)
    else:
        c = pd.Series(np.asarray(clusters)[keep])
        codes, uniq = pd.factorize(c)
        G = len(uniq)
        sums = np.bincount(codes, weights=x, minlength=G)
        cnts = np.bincount(codes, minlength=G)
        e_sums = np.bincount(codes, weights=x - mu, minlength=G)
        se = np.sqrt(G / (G - 1) * np.sum(e_sums ** 2)) / n
        ids = rng.integers(0, G, (config.BOOTSTRAP_RUNS, G))
        draws = sums[ids].sum(axis=1) / cnts[ids].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"mean": mu, "se": se, "t": mu / se, "p": pvalue(mu / se), "ci_lo": lo, "ci_hi": hi, "n": n}


def table1(ev, rng):
    rows = []
    for bank, pair in GROUPS:
        g = subset(ev, bank, pair)
        cl = g["decision_date"].astype(str) if pair == "pooled" else None
        row = {"bank": bank, "pair": pair, "N": len(g), "M_mean": g["M_cal"].mean(), "M_median": g["M_cal"].median()}
        for conv in ("cal", "bus"):
            mv = g[f"implied_event_move_{conv}"]
            row[f"implied_move_pct_{conv}"] = 100 * mv.mean()
            if pair != "pooled":
                row[f"implied_move_pips_{conv}"] = mv.mean() * g["S0"].mean() / PIP[pair]
        row["realized_move_event_pct"] = 100 * g["absR"].mean()
        row["realized_move_baseline_pct"] = 100 * g["base_move"].mean()
        for conv in ("cal", "bus"):
            for m in ("EIV", "ERV", "EP"):
                t = mean_test(g[f"{m}_{conv}"] * BP2, cl, rng)
                row.update({f"{m}_{conv}_bp2": t["mean"], f"{m}_{conv}_se": t["se"],
                            f"{m}_{conv}_ci_lo": t["ci_lo"], f"{m}_{conv}_ci_hi": t["ci_hi"]})
                tn = mean_test(g[f"{m}_norm_{conv}"], cl, rng)
                row.update({f"{m}_norm_{conv}": tn["mean"], f"{m}_norm_{conv}_ci_lo": tn["ci_lo"],
                            f"{m}_norm_{conv}_ci_hi": tn["ci_hi"]})
            row[f"EIV_ERV_ratio_{conv}"] = g[f"EIV_{conv}"].mean() / g[f"ERV_{conv}"].mean()
            row[f"share_EP_pos_{conv}"] = (g[f"EP_{conv}"] > 0).mean()
        rows.append(row)
    return pd.DataFrame(rows)


def tests(ev, rng):
    rows = []
    specs = [("H1", b, p, "EIV") for b, p in GROUPS if p != "pooled"]
    specs += [("H2", "FOMC", p, "EP") for p in ("EURUSD", "USDJPY", "GBPUSD", "pooled")]
    specs += [("H3", b, p, "EP") for b, p in (("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD"))]
    for hyp, bank, pair, m in specs:
        g = subset(ev, bank, pair)
        cl = g["decision_date"].astype(str) if pair == "pooled" else None
        for conv in ("cal", "bus"):
            t = mean_test(g[f"{m}_{conv}"] * BP2, cl, rng)
            rows.append({"hypothesis": hyp, "bank": bank, "pair": pair, "measure": m, "convention": conv,
                         "n": t["n"], "mean_bp2": t["mean"], "se": t["se"], "t": t["t"], "p": t["p"],
                         "ci_lo": t["ci_lo"], "ci_hi": t["ci_hi"],
                         "robust_rejects": t["p"] < config.ALPHA,
                         "bootstrap_excludes_0": not (t["ci_lo"] <= 0 <= t["ci_hi"])})
    return pd.DataFrame(rows)


def within_pair(ev, rng):
    rows = []
    for bank, pair in (("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD")):
        a, b = subset(ev, bank, pair), subset(ev, "FOMC", pair)
        for conv in ("cal", "bus"):
            xa, xb = a[f"EP_norm_{conv}"].dropna().to_numpy(), b[f"EP_norm_{conv}"].dropna().to_numpy()
            da = xa[rng.integers(0, len(xa), (config.BOOTSTRAP_RUNS, len(xa)))].mean(axis=1)
            db = xb[rng.integers(0, len(xb), (config.BOOTSTRAP_RUNS, len(xb)))].mean(axis=1)
            lo, hi = np.percentile(da - db, [2.5, 97.5])
            rows.append({"pair": pair, "comparison": f"{bank} - FOMC", "convention": conv,
                         "EP_norm_bank": xa.mean(), "EP_norm_FOMC": xb.mean(), "difference": xa.mean() - xb.mean(),
                         "ci_lo": lo, "ci_hi": hi, "excludes_zero": not (lo <= 0 <= hi)})
    return pd.DataFrame(rows)


def figures(t1, ev, conv):
    t = t1[t1["pair"] != "pooled"]
    labels = [f"{b}\n{p}" for b, p in zip(t["bank"], t["pair"])]
    x = np.arange(len(t))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for k, (m, off, col) in enumerate((("EIV", -0.2, "#34495e"), ("ERV", 0.2, "#e67e22"))):
        mean = t[f"{m}_norm_{conv}"]
        err = [mean - t[f"{m}_norm_{conv}_ci_lo"], t[f"{m}_norm_{conv}_ci_hi"] - mean]
        ax.bar(x + off, mean, width=0.4, yerr=err, capsize=3, color=col, label=f"mean {m} / base IV")
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("Ordinary days of implied variance")
    ax.set_title(f"Implied vs realized event variance, normalized (95% bootstrap intervals, {conv})")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig2_eiv_erv.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 4, figsize=(14, 3.8))
    for ax, bank in zip(axes, COLORS):
        g = ev[ev["bank"] == bank]
        xs, ys = g[f"implied_event_move_{conv}"] * 1e4, g["absR"] * 1e4
        ax.scatter(xs, ys, s=8, alpha=0.6, color=COLORS[bank])
        lim = np.nanpercentile(np.r_[xs, ys], 99) * 1.05
        ax.plot([0, lim], [0, lim], color="grey", lw=0.8)
        ax.set_xlim(0, lim)
        ax.set_ylim(0, lim)
        ax.set_title(f"{bank} (n={len(g)})", fontsize=9)
        ax.set_xlabel("Implied event move (bp)")
    axes[0].set_ylabel("Realized |R| (bp)")
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig3_implied_vs_realized.png", dpi=150)
    plt.close(fig)


def main():
    rng = np.random.default_rng(config.RANDOM_SEED)
    conv = config.PRIMARY_TAU
    ev = load()
    t1 = table1(ev, rng)
    ht = tests(ev, rng)
    wp = within_pair(ev, rng)
    for d in (config.TABLES, config.FIGURES):
        d.mkdir(parents=True, exist_ok=True)
    t1.round(4).to_csv(config.TABLES / "table1_main.csv", index=False)
    ht.round(4).to_csv(config.TABLES / "hypothesis_tests.csv", index=False)
    wp.round(4).to_csv(config.TABLES / "within_pair.csv", index=False)
    figures(t1, ev, conv)

    pd.set_option("display.width", 220)
    print(f"Main sample: {len(ev)} eligible pair-events (London close, before 2024). Primary convention: {conv}\n")
    print("TABLE 1 (primary convention; variances in ordinary days of implied variance)")
    cols = ["bank", "pair", "N", "M_mean", "M_median", f"implied_move_pct_{conv}", "realized_move_event_pct",
            "realized_move_baseline_pct", f"EIV_norm_{conv}", f"ERV_norm_{conv}", f"EP_norm_{conv}",
            f"EIV_ERV_ratio_{conv}", f"share_EP_pos_{conv}"]
    print(t1[cols].round(3).to_string(index=False))
    print("\nHYPOTHESIS TESTS (means in bp^2; HC1 or clustered SE; bootstrap 95% interval)")
    show = ht[["hypothesis", "bank", "pair", "measure", "convention", "n", "mean_bp2", "se", "p", "ci_lo", "ci_hi",
               "robust_rejects", "bootstrap_excludes_0"]]
    print(show.round(4).to_string(index=False))
    print("\nWITHIN-PAIR COMPARISONS (difference in mean EP / base IV, non-Fed bank minus FOMC)")
    print(wp.round(3).to_string(index=False))
    print(f"\nSaved tables to {config.TABLES} and figures fig2_eiv_erv.png, fig3_implied_vs_realized.png")


if __name__ == "__main__":
    main()
