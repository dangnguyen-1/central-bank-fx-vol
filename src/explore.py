"""
Phase 5 (roadmap 11): exploratory charts, summary tables and sanity checks. No trading strategy here.

Usage, from the repo root:
    python -m src.explore

Sample: eligible events, London close (bgnl), decision date before 2024-01-01 (holdout excluded, D12).
Primary convention from the time-convention test (config.PRIMARY_TAU). Variances in bp^2 (x 1e8).
Outputs: output/figures/fig1_event_vol_path.png, fig2_vol_series.png, fig3_multiples.png, fig4_implied_vs_realized.png
         output/tables/summary_by_bank_pair.csv, clean_day_stats.csv
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config

BP2 = 1e8
COLORS = {"FOMC": "#1f4e79", "ECB": "#2e8b57", "BoJ": "#c0392b", "BoE": "#8e44ad"}
LAGS = range(-5, 6)


def load():
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]].copy()
    wins = {p: pd.read_parquet(config.PROCESSED / f"windows_{p.lower()}_bgnl.parquet") for p in config.PAIRS}
    for w in wins.values():
        w["snap_date"] = pd.to_datetime(w["snap_date"]).dt.date
    return ev, wins


def fig1_event_path(ev, wins, conv):
    """Mean overnight vol from day -5 to +5 around each event window, normalized by the event's baseline vol."""
    paths = {}
    for bank, g in ev.groupby("bank"):
        rel = []
        for _, e in g.iterrows():
            w = wins[e["pair"]]
            i = w.index[w["snap_date"] == e["snap_date"]][0]
            base_vol = np.sqrt(e[f"base_IV_{conv}"] / (1 / 365 if conv == "cal" else 1 / 252))
            seg = w.loc[i - 5:i + 5, "sigma_mid"].to_numpy() / base_vol
            if len(seg) == 11:
                rel.append(seg)
        if rel:
            paths[bank] = np.nanmean(np.array(rel), axis=0)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for bank, path in paths.items():
        ax.plot(list(LAGS), path, marker="o", label=f"{bank} (n={len(ev[ev['bank'] == bank])})", color=COLORS[bank])
    ax.axvline(0, color="grey", lw=0.8, ls="--")
    ax.axhline(1, color="grey", lw=0.8)
    ax.set_xlabel("Business days relative to the window containing the announcement (day 0)")
    ax.set_ylabel("Overnight vol / baseline vol")
    ax.set_title("Overnight implied vol around central bank meetings (London close)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig1_event_vol_path.png", dpi=150)
    plt.close(fig)
    return paths


def fig2_series(ev, wins):
    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    for ax, pair in zip(axes, config.PAIRS):
        w = wins[pair]
        d = pd.to_datetime(w["snap_date"])
        ax.plot(d, w["sigma_mid"] * 100, lw=0.4, color="#7f8c8d", label="overnight")
        ax.plot(d, w["sigma_1m"] * 100, lw=0.9, color="black", label="1 month")
        for bank, g in ev[ev["pair"] == pair].groupby("bank"):
            ax.scatter(pd.to_datetime(g["snap_date"]), g["sigma_mid"] * 100, s=6, color=COLORS[bank], label=bank, zorder=3)
        ax.set_ylabel(f"{pair} vol (%)")
        ax.legend(fontsize=7, ncol=6, loc="upper right")
    axes[0].set_title("Overnight and 1-month implied vol, London close; dots: eligible meeting windows")
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig2_vol_series.png", dpi=150)
    plt.close(fig)


def fig3_multiples(ev, conv):
    banks = list(COLORS)
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.5), sharey=True)
    for ax, bank in zip(axes, banks):
        m = ev[ev["bank"] == bank][f"M_{conv}"].dropna()
        if len(m) == 0:
            continue
        ax.hist(m.clip(upper=20), bins=30 if m.max() > m.min() else 1, color=COLORS[bank])
        ax.axvline(1, color="grey", ls="--", lw=0.8)
        ax.set_title(f"{bank}: median M = {m.median():.2f} (n={len(m)})", fontsize=9)
        ax.set_xlabel("Event multiple M (capped at 20)")
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig3_multiples.png", dpi=150)
    plt.close(fig)


def fig4_scatter(ev, conv):
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.8))
    for ax, bank in zip(axes, COLORS):
        g = ev[ev["bank"] == bank]
        if g.empty:
            continue
        x, y = g[f"implied_event_move_{conv}"] * 1e4, g["R"].abs() * 1e4
        ax.scatter(x, y, s=8, alpha=0.6, color=COLORS[bank])
        lim = np.nanpercentile(np.r_[x, y], 99) * 1.05
        ax.plot([0, lim], [0, lim], color="grey", lw=0.8)
        ax.set_xlim(0, lim); ax.set_ylim(0, lim)
        ax.set_title(bank, fontsize=9)
        ax.set_xlabel("Implied event move (bp)")
    axes[0].set_ylabel("Realized |R| (bp)")
    fig.tight_layout()
    fig.savefig(config.FIGURES / "fig4_implied_vs_realized.png", dpi=150)
    plt.close(fig)


def summary_table(ev, conv):
    cols = {f"IV_{conv}": "IV_bp2", "RV": "RV_bp2", f"M_{conv}": "M", f"EIV_{conv}": "EIV_bp2",
            f"ERV_{conv}": "ERV_bp2", f"EP_{conv}": "EP_bp2"}
    rows = []
    for (bank, pair), g in ev.groupby(["bank", "pair"]):
        for c, name in cols.items():
            x = g[c] * (1 if name == "M" else BP2)
            rows.append({"bank": bank, "pair": pair, "measure": name, "n": int(x.notna().sum()), "mean": x.mean(),
                         "median": x.median(), "sd": x.std(), "p5": x.quantile(0.05), "p95": x.quantile(0.95)})
    return pd.DataFrame(rows)


def clean_day_table(wins):
    rows = []
    for pair, w in wins.items():
        c = w[w["clean"] & (pd.to_datetime(w["snap_date"]) < pd.Timestamp(config.HOLDOUT_START))]
        for conv in ("cal", "bus"):
            rows.append({"pair": pair, "convention": conv, "clean_days": len(c), "mean_IV_bp2": c[f"IV_{conv}"].mean() * BP2,
                         "mean_RV_bp2": c["RV"].mean() * BP2, "premium_IV_minus_RV_bp2": (c[f"IV_{conv}"] - c["RV"]).mean() * BP2})
    return pd.DataFrame(rows)


def main():
    conv = config.PRIMARY_TAU
    ev, wins = load()
    for d in (config.FIGURES, config.TABLES):
        d.mkdir(parents=True, exist_ok=True)
    paths = fig1_event_path(ev, wins, conv)
    fig2_series(ev, wins)
    fig3_multiples(ev, conv)
    fig4_scatter(ev, conv)
    summ = summary_table(ev, conv)
    clean = clean_day_table(wins)
    summ.round(3).to_csv(config.TABLES / "summary_by_bank_pair.csv", index=False)
    clean.round(3).to_csv(config.TABLES / "clean_day_stats.csv", index=False)

    pd.set_option("display.width", 200)
    print(f"Main sample: {len(ev)} eligible pair-events, London close, convention: {conv}\n")
    print("Event multiple M by bank and pair:")
    m = summ[summ["measure"] == "M"][["bank", "pair", "n", "mean", "median", "p5", "p95"]]
    print(m.round(2).to_string(index=False))
    print("\nClean-day statistics (bp^2), main-sample years:")
    print(clean.round(1).to_string(index=False))
    print("\nFigure 1 path, overnight vol / baseline vol, day -2 .. +2:")
    for bank, p in paths.items():
        print(f"  {bank}: " + "  ".join(f"{v:.2f}" for v in p[3:8]))

    print("\nSANITY CHECKS (roadmap 11.3)")
    ok_m = all(summ[summ["measure"] == "M"]["mean"] > 1)
    print(f"  Mean M above 1 for every bank-pair: {'PASS' if ok_m else 'FAIL'}")
    ok_p = all(clean[clean["convention"] == conv]["premium_IV_minus_RV_bp2"] > 0)
    print(f"  Ordinary-day premium (IV - RV on clean days) positive for every pair, {conv}: {'PASS' if ok_p else 'FAIL'}")
    print(f"\nSaved figures to {config.FIGURES} and tables to {config.TABLES}")


if __name__ == "__main__":
    main()
