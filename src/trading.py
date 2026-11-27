"""
Phase 8 (roadmap 14, D10, D11, D13): the trading test.

Usage, from the repo root:
    python -m src.trading

S1: sell one overnight ATM straddle at the bid at the London-close snapshot before each eligible pre-holdout event,
    hold to the 10:00 New York expiry, no hedging. FOMC events traded in all three pairs.
S2: the same trade on every clean day (D7), 2007-06-01 to 2023-12-31.
pnl_bp = 10,000 x (straddle at bid - |S_T - S_0| / S_0). Both conventions; primary from config.PRIMARY_TAU.
Metrics (14.3, B.6): trades, mean, median, hit rate, sd, Sharpe per trade, annualized Sharpe (x sqrt(trades/year)),
skewness, worst trade, expected shortfall (5%), maximum drawdown, return on premium, cost drag.
Outputs: output/tables/table3_trading.csv, s1_vs_s2.csv, tail_losses.csv, breakeven.csv;
         output/figures/fig5_cumulative_pnl.png, fig6_breakeven.png; rows in docs/trial_log.csv
"""

from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config
from src import trial_log

COLORS = {"FOMC": "#1f4e79", "ECB": "#2e8b57", "BoJ": "#c0392b", "BoE": "#8e44ad", "combined": "black"}
M_GRID = [0, 0.5, 1, 1.5, 2, 3]


def s1_trades(conv):
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]].copy()
    ev["pnl"] = 1e4 * (ev[f"straddle_bid_{conv}"] - ev["payoff"])
    ev["premium"] = 1e4 * ev[f"straddle_bid_{conv}"]
    ev["premium_mid"] = 1e4 * ev[f"straddle_mid_{conv}"]
    ev["date"] = pd.to_datetime(ev["snap_date"])
    return ev.sort_values(["date", "pair"]).reset_index(drop=True)


def s2_trades(conv):
    rows = []
    for pair in config.PAIRS:
        w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_bgnl.parquet")
        d = pd.to_datetime(w["snap_date"])
        w = w[w["clean"] & (d >= pd.Timestamp(config.SAMPLE_START)) & (d < pd.Timestamp(config.HOLDOUT_START))].copy()
        w["pnl"] = 1e4 * (w[f"straddle_bid_{conv}"] - w["payoff"])
        w["premium"] = 1e4 * w[f"straddle_bid_{conv}"]
        w["premium_mid"] = 1e4 * w[f"straddle_mid_{conv}"]
        w["date"] = pd.to_datetime(w["snap_date"])
        w["bank"] = "clean day"
        w["pair"] = pair
        rows.append(w[["pair", "date", "bank", "pnl", "premium", "premium_mid"]])
    return pd.concat(rows).sort_values(["date", "pair"]).reset_index(drop=True)


def metrics(t, label):
    p = t["pnl"].dropna()
    if p.empty:
        return {"strategy": label, "trades": 0}
    years = max((t["date"].max() - t["date"].min()).days / 365.25, 1e-9)
    sd = p.std(ddof=1)
    cum = p.cumsum().to_numpy()
    worst = t.loc[p.idxmin()]
    k = max(int(np.ceil(0.05 * len(p))), 1)
    return {"strategy": label, "trades": len(p), "mean_bp": p.mean(), "median_bp": p.median(),
            "hit_rate": (p > 0).mean(), "sd_bp": sd, "sharpe_trade": p.mean() / sd,
            "sharpe_annual": p.mean() / sd * np.sqrt(len(p) / years), "skew": p.skew(),
            "worst_bp": p.min(), "worst_date": worst["date"].date(), "worst_event": f"{worst['bank']} {worst['pair']}",
            "es5_bp": np.sort(p.to_numpy())[:k].mean(),
            "max_drawdown_bp": float(np.max(np.maximum.accumulate(cum) - cum)) if len(cum) else np.nan,
            "return_on_premium": p.sum() / t.loc[p.index, "premium"].sum(),
            "cost_drag_bp": (t.loc[p.index, "premium_mid"] - t.loc[p.index, "premium"]).mean()}


def table3(conv):
    s1, s2 = s1_trades(conv), s2_trades(conv)
    rows = []
    for (bank, pair), g in s1.groupby(["bank", "pair"]):
        rows.append({**metrics(g.reset_index(drop=True), f"S1 {bank} {pair}"), "convention": conv})
    for bank, g in s1.groupby("bank"):
        rows.append({**metrics(g.reset_index(drop=True), f"S1 {bank} all pairs"), "convention": conv})
    rows.append({**metrics(s1, "S1 combined"), "convention": conv})
    for pair, g in s2.groupby("pair"):
        rows.append({**metrics(g.reset_index(drop=True), f"S2 {pair}"), "convention": conv})
    return pd.DataFrame(rows), s1, s2


def s1_vs_s2(s1, s2, conv, rng):
    rows = []
    for pair in config.PAIRS:
        a = s1[s1["pair"] == pair]["pnl"].dropna().to_numpy()
        b = s2[s2["pair"] == pair]["pnl"].dropna().to_numpy()
        da = a[rng.integers(0, len(a), (config.BOOTSTRAP_RUNS, len(a)))].mean(axis=1)
        db = b[rng.integers(0, len(b), (config.BOOTSTRAP_RUNS, len(b)))].mean(axis=1)
        lo, hi = np.percentile(da - db, [2.5, 97.5])
        rows.append({"pair": pair, "convention": conv, "S1_trades": len(a), "S2_trades": len(b),
                     "S1_mean_bp": a.mean(), "S2_mean_bp": b.mean(), "difference_bp": a.mean() - b.mean(),
                     "ci_lo": lo, "ci_hi": hi, "excludes_zero": bool(lo > 0 or hi < 0)})
    return pd.DataFrame(rows)


def breakeven(s1, conv):
    rows = []
    groups = [("combined", s1)] + list(s1.groupby("bank"))
    for name, g in groups:
        means = []
        for m in M_GRID:
            prem = g["premium_mid"] - m * (g["premium_mid"] - g["premium"])
            means.append((prem - 1e4 * g["payoff"]).mean())
        mstar = np.nan
        for (m0, v0), (m1, v1) in zip(zip(M_GRID, means), zip(M_GRID[1:], means[1:])):
            if v0 >= 0 > v1:
                mstar = m0 + v0 / (v0 - v1) * (m1 - m0)
                break
        if means[0] < 0:
            mstar = 0.0
        elif all(v >= 0 for v in means):
            mstar = np.inf        # still profitable at the largest multiplier tested
        rows.append({"group": name, "convention": conv, **{f"mean_bp_m{m}": v for m, v in zip(M_GRID, means)},
                     "breakeven_m": mstar})
    return pd.DataFrame(rows)


def figures(s1, be, conv):
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(s1["date"], s1["pnl"].cumsum(), color="black", lw=1.6, label="S1 combined")
    for bank, g in s1.groupby("bank"):
        ax.plot(g["date"], g["pnl"].cumsum(), color=COLORS[bank], lw=1, label=bank)
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_ylabel("Cumulative P&L (bp of notional)")
    ax.set_title(f"S1: selling overnight straddles before central bank meetings ({conv}, at the bid)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig5_cumulative_pnl.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for _, r in be[be["convention"] == conv].iterrows():
        ax.plot(M_GRID, [r[f"mean_bp_m{m}"] for m in M_GRID], marker="o", color=COLORS.get(r["group"], "grey"),
                lw=2 if r["group"] == "combined" else 1, label=r["group"])
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("Cost multiplier m (premium = mid - m x (mid - bid))")
    ax.set_ylabel("Mean P&L per trade (bp)")
    ax.set_title(f"S1 breakeven cost ({conv})")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig6_breakeven.png", dpi=150)
    plt.close(fig)


def trial_rows(s1, s2, conv):
    """One trial-log row per strategy variant backtested (roadmap 15.1)."""
    snap = f"bgnl, {conv}"
    rows = []
    for (bank, pair), g in s1.groupby(["bank", "pair"]):
        rows.append({"description": f"S1 {bank} {pair}", "snapshot": snap, "pnl": g["pnl"]})
    for bank, g in s1.groupby("bank"):
        rows.append({"description": f"S1 {bank} all pairs", "snapshot": snap, "pnl": g["pnl"]})
    rows.append({"description": "S1 combined", "snapshot": snap, "pnl": s1["pnl"]})
    for pair, g in s2.groupby("pair"):
        rows.append({"description": f"S2 {pair}", "snapshot": snap, "pnl": g["pnl"], "exclusions": "clean days (D7)"})
    for name, g in [("combined", s1)] + list(s1.groupby("bank")):
        for m in M_GRID:
            if m == 1:
                continue   # m = 1 is the bid, already logged above
            prem = g["premium_mid"] - m * (g["premium_mid"] - g["premium"])
            rows.append({"description": f"S1 {name}" if name == "combined" else f"S1 {name} all pairs",
                         "snapshot": snap, "cost_multiplier": m, "pnl": prem - 1e4 * g["payoff"]})
    return rows


def main():
    rng = np.random.default_rng(config.RANDOM_SEED)
    primary = config.PRIMARY_TAU
    t3s, svs, bes, s1_primary, trials = [], [], [], None, []
    for conv in ("cal", "bus"):
        t3, s1, s2 = table3(conv)
        t3s.append(t3)
        svs.append(s1_vs_s2(s1, s2, conv, rng))
        bes.append(breakeven(s1, conv))
        trials += trial_rows(s1, s2, conv)
        if conv == primary:
            s1_primary = s1
    t3, sv, be = pd.concat(t3s), pd.concat(svs), pd.concat(bes)
    tail = s1_primary.nsmallest(10, "pnl")[["date", "bank", "pair", "decision_date", "R", "pnl", "premium"]].copy()
    tail["date"] = tail["date"].dt.date
    tail["description"] = ""
    for d in (config.TABLES, config.FIGURES):
        d.mkdir(parents=True, exist_ok=True)
    t3.round(4).to_csv(config.TABLES / "table3_trading.csv", index=False)
    sv.round(4).to_csv(config.TABLES / "s1_vs_s2.csv", index=False)
    be.round(4).to_csv(config.TABLES / "breakeven.csv", index=False)
    tail.round(4).to_csv(config.TABLES / "tail_losses.csv", index=False)
    figures(s1_primary, be, primary)
    n_trials = trial_log.record(trials)

    pd.set_option("display.width", 230)
    cols = ["strategy", "trades", "mean_bp", "median_bp", "hit_rate", "sd_bp", "sharpe_trade", "sharpe_annual", "skew",
            "worst_bp", "worst_date", "es5_bp", "max_drawdown_bp", "return_on_premium", "cost_drag_bp"]
    for conv in (primary, "bus" if primary == "cal" else "cal"):
        print(f"TABLE 3, {conv} convention{' (primary)' if conv == primary else ''}:")
        print(t3[t3["convention"] == conv][cols].round(2).to_string(index=False))
        print()
    print("S1 vs S2 (mean P&L per trade, bp):")
    print(sv.round(2).to_string(index=False))
    print("\nBreakeven (mean P&L per trade, bp, by cost multiplier m; m* where it reaches zero):")
    print(be.round(2).replace(np.inf, "> 3").to_string(index=False))
    print(f"\n10 largest S1 losses ({primary}):")
    print(tail.drop(columns="description").round(4).to_string(index=False))
    print(f"\nSaved table3_trading.csv, s1_vs_s2.csv, breakeven.csv, tail_losses.csv, fig5, fig6; "
          f"trial log now holds {n_trials} variants (docs/trial_log.csv)")


if __name__ == "__main__":
    main()
