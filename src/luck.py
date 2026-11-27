"""
Phase 9 (roadmap 15, Appendix B.8): luck checks. Run after src.trading.

Usage, from the repo root:
    python -m src.luck

Statistics, per bank (FOMC pooled across pairs) and combined, primary convention, eligible pre-holdout events:
  mean EP / base IV, mean S1 P&L (bp), S1 Sharpe per trade.
Bootstrap (15.2), 10,000 draws: by event (pooled FOMC and combined: by meeting date) and by calendar year.
Placebo (15.3, B.8), 1,000 repetitions: each event replaced by a random clean day of the same pair and weekday within
+-60 business days (FOMC: one shared date per meeting across pairs, among days clean in all three); placebo days use
their own 60-business-day baseline. p = share of repetitions >= the actual statistic.
Outputs: output/tables/luck_bootstrap.csv, placebo.csv; output/figures/fig7_placebo.png
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config

BANKS = ["FOMC", "ECB", "BoJ", "BoE"]


def events(conv):
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]].copy()
    ev["EP_norm"] = ev[f"EP_{conv}"] / ev[f"base_IV_{conv}"]
    ev["pnl"] = 1e4 * (ev[f"straddle_bid_{conv}"] - ev["payoff"])
    ev["year"] = pd.to_datetime(ev["decision_date"]).dt.year
    ev["meeting"] = ev["bank"] + " " + ev["decision_date"].astype(str)
    return ev.reset_index(drop=True)


def cluster_boot(x, clusters, rng, B):
    """Bootstrap draws of the mean and Sharpe (mean / sd) resampling whole clusters."""
    x = np.asarray(x, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    s, q, n = (np.bincount(codes, weights=x), np.bincount(codes, weights=x * x), np.bincount(codes))
    ids = rng.integers(0, len(uniq), (B, len(uniq)))
    S, Q, N = s[ids].sum(1), q[ids].sum(1), n[ids].sum(1)
    mean = S / N
    sd = np.sqrt(np.maximum(Q - S * S / N, 0) / np.maximum(N - 1, 1))
    return mean, mean / sd


def bootstrap_table(ev, rng):
    rows = []
    groups = [(b, ev[ev["bank"] == b]) for b in BANKS] + [("combined", ev)]
    for name, g in groups:
        if g.empty:
            continue
        for kind in ("event", "year"):
            if kind == "year":
                cl = g["year"]
            elif name in ("FOMC", "combined"):
                cl = g["meeting"]
            else:
                cl = pd.Series(range(len(g)))
            m_ep, _ = cluster_boot(g["EP_norm"], cl, rng, config.BOOTSTRAP_RUNS)
            m_pnl, sh = cluster_boot(g["pnl"], cl, rng, config.BOOTSTRAP_RUNS)
            for stat, actual, draws in (("mean EP / base IV", g["EP_norm"].mean(), m_ep),
                                        ("mean S1 P&L (bp)", g["pnl"].mean(), m_pnl),
                                        ("S1 Sharpe per trade", g["pnl"].mean() / g["pnl"].std(ddof=1), sh)):
                lo, hi = np.percentile(draws, [2.5, 97.5])
                rows.append({"group": name, "resampling": kind, "statistic": stat, "n": len(g),
                             "clusters": pd.Series(cl).nunique(), "actual": actual, "ci_lo": lo, "ci_hi": hi,
                             "excludes_zero": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(rows)


def placebo_days(pair, conv):
    """All windows of a pair with placebo-ready EP / base IV and P&L, and their positions."""
    w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_bgnl.parquet").reset_index(drop=True)
    w["snap_date"] = pd.to_datetime(w["snap_date"])
    iv, rv = w[f"IV_{conv}"], w["RV"]
    clean = w["clean"].astype(bool)
    L = config.BASELINE_LOOKBACK_BDAYS
    cnt = clean.astype(float).rolling(L, min_periods=1).sum().shift(1)
    base_iv = iv.where(clean).rolling(L, min_periods=1).mean().shift(1)
    base_rv = rv.where(clean).rolling(L, min_periods=1).mean().shift(1)
    w["EP_norm"] = ((iv - rv) - (base_iv - base_rv)) / base_iv
    w["pnl"] = 1e4 * (w[f"straddle_bid_{conv}"] - w["payoff"])
    w["ok"] = clean & (cnt >= config.BASELINE_MIN_CLEAN_DAYS) & w["EP_norm"].notna() & w["pnl"].notna()
    w["weekday"] = w["snap_date"].dt.day_of_week
    return w


def candidates(ev, days):
    """Per event: array of row positions (in its pair's window table) eligible as placebo days."""
    pos = {p: pd.Series(d.index, index=d["snap_date"]) for p, d in days.items()}
    out = {}
    for meeting, g in ev.groupby("meeting"):
        snap = pd.Timestamp(g["snap_date"].iloc[0])
        per_pair = {}
        for _, e in g.iterrows():
            d, p = days[e["pair"]], e["pair"]
            i = pos[p].get(pd.Timestamp(e["snap_date"]))
            sel = d["ok"] & (d["weekday"] == pd.Timestamp(e["snap_date"]).day_of_week) & \
                  (abs(d.index - i) <= config.PLACEBO_WINDOW_BDAYS) & (d.index != i)
            per_pair[p] = d.loc[sel, "snap_date"]
        if len(g) > 1:   # FOMC: shared dates clean in every pair
            common = set.intersection(*[set(v) for v in per_pair.values()])
            if common:
                per_pair = {p: v[v.isin(common)] for p, v in per_pair.items()}
                dates = sorted(common)
                out[meeting] = ("shared", dates, {p: pos[p].loc[dates].to_numpy() for p in per_pair})
                continue
        out[meeting] = ("own", None, {p: pos[p].loc[v.to_numpy()].to_numpy() for p, v in per_pair.items()})
    return out


def placebo(ev, conv, rng):
    days = {p: placebo_days(p, conv) for p in config.PAIRS}
    cand = candidates(ev, days)
    R = config.PLACEBO_RUNS
    ep = {b: np.zeros(R) for b in BANKS + ["combined"]}
    pnl = {b: np.zeros(R) for b in BANKS + ["combined"]}
    cnt = {b: 0 for b in BANKS + ["combined"]}
    missing = 0
    for meeting, g in ev.groupby("meeting"):
        bank = g["bank"].iloc[0]
        kind, dates, rows = cand[meeting]
        if kind == "shared":
            k = rng.integers(0, len(dates), R)
            picks = {p: r[k] for p, r in rows.items()}
        else:
            if any(len(r) == 0 for r in rows.values()):
                missing += 1
                continue
            picks = {p: r[rng.integers(0, len(r), R)] for p, r in rows.items()}
        for p, idx in picks.items():
            for b in (bank, "combined"):
                ep[b] += days[p]["EP_norm"].to_numpy()[idx]
                pnl[b] += days[p]["pnl"].to_numpy()[idx]
                cnt[b] += 1
    rows = []
    for b in BANKS + ["combined"]:
        g = ev if b == "combined" else ev[ev["bank"] == b]
        if cnt[b] == 0:
            continue
        for stat, actual, dist in (("mean EP / base IV", g["EP_norm"].mean(), ep[b] / cnt[b]),
                                   ("mean S1 P&L (bp)", g["pnl"].mean(), pnl[b] / cnt[b])):
            rows.append({"group": b, "statistic": stat, "actual": actual, "placebo_mean": dist.mean(),
                         "placebo_p5": np.percentile(dist, 5), "placebo_p95": np.percentile(dist, 95),
                         "p_value": (dist >= actual).mean(), "events_used": cnt[b], "dist": dist})
    return pd.DataFrame(rows), missing


def figure(pl):
    fig, axes = plt.subplots(2, 5, figsize=(16, 5.5))
    for r, stat in enumerate(("mean EP / base IV", "mean S1 P&L (bp)")):
        for c, b in enumerate(BANKS + ["combined"]):
            ax = axes[r, c]
            sel = pl[(pl["group"] == b) & (pl["statistic"] == stat)]
            if sel.empty:
                ax.axis("off")
                continue
            row = sel.iloc[0]
            ax.hist(row["dist"], bins=40, color="#9bb7d4")
            ax.axvline(row["actual"], color="#c0392b", lw=2)
            ax.set_title(f"{b}: p = {row['p_value']:.3f}", fontsize=9)
            if c == 0:
                ax.set_ylabel(stat, fontsize=9)
    fig.suptitle("Placebo distributions (1,000 repetitions); red line: actual", fontsize=11)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig7_placebo.png", dpi=150)
    plt.close(fig)


def main():
    rng = np.random.default_rng(config.RANDOM_SEED)
    conv = config.PRIMARY_TAU
    ev = events(conv)
    bt = bootstrap_table(ev, rng)
    pl, missing = placebo(ev, conv, rng)
    for d in (config.TABLES, config.FIGURES):
        d.mkdir(parents=True, exist_ok=True)
    bt.round(4).to_csv(config.TABLES / "luck_bootstrap.csv", index=False)
    pl.drop(columns="dist").round(4).to_csv(config.TABLES / "placebo.csv", index=False)
    figure(pl)

    pd.set_option("display.width", 200)
    print(f"Luck checks: {len(ev)} eligible pre-holdout pair-events, convention {conv}\n")
    print("BOOTSTRAP 95% INTERVALS (event: by event, or by meeting date for FOMC and combined; year: by calendar year)")
    print(bt.round(3).to_string(index=False))
    print(f"\nPLACEBO TEST ({config.PLACEBO_RUNS} repetitions; p = share of placebo results >= actual)")
    print(pl.drop(columns="dist").round(3).to_string(index=False))
    if missing:
        print(f"Meetings without any placebo candidate (left out of the placebo): {missing}")
    print(f"\nSaved luck_bootstrap.csv, placebo.csv, fig7_placebo.png")


if __name__ == "__main__":
    main()
