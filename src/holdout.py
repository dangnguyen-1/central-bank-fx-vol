"""
D12 / roadmap 14.8: the holdout, run once after every other phase is final.

Usage, from the repo root:
    python -m src.holdout            # runs once; writes docs/holdout_run.txt
    python -m src.holdout --force    # rerun; recorded in docs/deviations.md (reason to be filled in)

Sample: eligible events, London close, decision date from 2024-01-01 to the frozen end date; S2 on clean days in the
same period. Tables 1 and 3 computed with the same functions as the main analysis (src.main_tests, src.trading).
Outputs: output/tables/holdout_table1.csv, holdout_tests.csv, holdout_table3.csv; strategy variants in the trial log.
"""

import argparse
from datetime import datetime

import numpy as np
import pandas as pd

import config
from src import main_tests as MT
from src import trading as TR
from src import trial_log

MARKER = config.DOCS / "holdout_run.txt"


def holdout_events(conv):
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[(ev["source"] == "bgnl") & ev["eligible"] & ev["holdout"]].copy()
    for c in ("cal", "bus"):
        ev[f"EIV_norm_{c}"] = ev[f"EIV_{c}"] / ev[f"base_IV_{c}"]
        ev[f"ERV_norm_{c}"] = ev[f"ERV_{c}"] / ev[f"base_IV_{c}"]
    ev["absR"] = ev["R"].abs()
    ev["base_move"] = np.sqrt(ev["base_RV"])
    ev["pnl"] = 1e4 * (ev[f"straddle_bid_{conv}"] - ev["payoff"])
    ev["premium"] = 1e4 * ev[f"straddle_bid_{conv}"]
    ev["premium_mid"] = 1e4 * ev[f"straddle_mid_{conv}"]
    ev["date"] = pd.to_datetime(ev["snap_date"])
    return ev.sort_values(["date", "pair"]).reset_index(drop=True)


def holdout_clean_days(conv):
    rows = []
    for pair in config.PAIRS:
        w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_bgnl.parquet")
        d = pd.to_datetime(w["snap_date"])
        w = w[w["clean"] & (d >= pd.Timestamp(config.HOLDOUT_START)) & (d <= pd.Timestamp(config.FROZEN_END))].copy()
        w["pnl"] = 1e4 * (w[f"straddle_bid_{conv}"] - w["payoff"])
        w["premium"] = 1e4 * w[f"straddle_bid_{conv}"]
        w["premium_mid"] = 1e4 * w[f"straddle_mid_{conv}"]
        w["date"] = pd.to_datetime(w["snap_date"])
        w["bank"], w["pair"] = "clean day", pair
        rows.append(w[["pair", "date", "bank", "pnl", "premium", "premium_mid"]])
    return pd.concat(rows).sort_values(["date", "pair"]).reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if MARKER.exists() and not args.force:
        raise SystemExit(f"The holdout was already run ({MARKER.read_text().strip()}). D12 allows one run; "
                         "use --force only with a reason, and it will be logged.")

    rng = np.random.default_rng(config.RANDOM_SEED)
    conv = config.PRIMARY_TAU
    ev = holdout_events(conv)
    s2 = holdout_clean_days(conv)

    t1 = MT.table1(ev, rng)
    tests = MT.tests(ev, rng)
    rows, trials = [], []
    snap, excl = f"bgnl, {conv}", "D6, holdout 2024+"

    def add(trades, label):
        rows.append(TR.metrics(trades.reset_index(drop=True), label))
        trials.append({"description": label, "snapshot": snap, "exclusions": excl, "pnl": trades["pnl"]})

    for (bank, pair), g in ev.groupby(["bank", "pair"]):
        add(g, f"S1 {bank} {pair}")
    for bank, g in ev.groupby("bank"):
        add(g, f"S1 {bank} all pairs")
    add(ev, "S1 combined")
    for pair, g in s2.groupby("pair"):
        add(g, f"S2 {pair}")
    t3 = pd.DataFrame(rows)

    config.TABLES.mkdir(parents=True, exist_ok=True)
    t1.round(4).to_csv(config.TABLES / "holdout_table1.csv", index=False)
    tests.round(4).to_csv(config.TABLES / "holdout_tests.csv", index=False)
    t3.round(4).to_csv(config.TABLES / "holdout_table3.csv", index=False)
    trial_log.record(trials)

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    if args.force and MARKER.exists():
        with open(config.DOCS / "deviations.md", "a") as f:
            f.write(f"\n## {stamp[:10]}: holdout rerun with --force (previous: {MARKER.read_text().strip()})\n"
                    "- Reason: [fill in]\n")
    MARKER.write_text(f"Holdout run {stamp}; {len(ev)} eligible pair-events from {config.HOLDOUT_START}; "
                      f"convention {conv}\n")

    pd.set_option("display.width", 220)
    print(f"HOLDOUT (D12), run {stamp}: {len(ev)} eligible pair-events, {config.HOLDOUT_START} to "
          f"{config.FROZEN_END}, convention {conv}\n")
    cols = ["bank", "pair", "N", "M_mean", "M_median", f"EIV_norm_{conv}", f"ERV_norm_{conv}", f"EP_norm_{conv}",
            f"EIV_ERV_ratio_{conv}", f"share_EP_pos_{conv}"]
    print("TABLE 1 (holdout; ordinary days of implied variance):")
    print(t1[cols].round(3).to_string(index=False))
    print("\nTests (holdout; means in bp^2):")
    print(tests[tests["convention"] == conv][["hypothesis", "bank", "pair", "measure", "n", "mean_bp2", "p", "ci_lo",
                                              "ci_hi", "robust_rejects", "bootstrap_excludes_0"]].round(3).to_string(index=False))
    print("\nTABLE 3 (holdout):")
    print(t3[["strategy", "trades", "mean_bp", "median_bp", "hit_rate", "sharpe_trade", "skew", "worst_bp",
              "worst_date", "return_on_premium"]].round(2).to_string(index=False))
    print(f"\nSaved holdout_table1.csv, holdout_tests.csv, holdout_table3.csv; marker {MARKER}")


if __name__ == "__main__":
    main()
