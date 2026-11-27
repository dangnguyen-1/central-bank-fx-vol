"""
Phase 10 (roadmap 16): robustness checks R1-R4 on the event premium (Table 1) and S1 trading (Table 3).

Usage, from the repo root:
    python -m src.robustness

Main: London close, mean baselines, BFIX expiry, all years (eligible pre-holdout events, primary convention).
R1  New York close (bgn) for ECB, BoJ, BoE.
R2  realized move from the snapshot London close to the London close of the expiry date (events and baseline days);
    S1 P&L uses that move as a hypothetical settlement.
R3  median base_IV and base_RV over B(e). S1 P&L is unchanged (it uses no baseline).
R4  events from 2010 on.
Summary vs main (logged before running): reverses = sign flips and the variant's interval excludes zero;
weakens = same sign, but a main interval excluding zero now includes it, or |value| falls by more than half;
holds = otherwise.
Outputs: output/tables/robustness.csv, robustness_summary.csv; strategy variants in docs/trial_log.csv
"""

from math import erf, sqrt

import numpy as np
import pandas as pd

import config
from src import trial_log

GROUPS = [("FOMC", "EURUSD"), ("FOMC", "USDJPY"), ("FOMC", "GBPUSD"), ("FOMC", "pooled"),
          ("ECB", "EURUSD"), ("BoJ", "USDJPY"), ("BoE", "GBPUSD"), ("combined", "all")]


def baselines(pair, source, conv):
    """Per snapshot date: mean and median baseline IV, RV and London-to-London RV (previous 60 business days)."""
    w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_{source}.parquet").reset_index(drop=True)
    w["snap_date"] = pd.to_datetime(w["snap_date"]).dt.date
    w["expiry_date"] = pd.to_datetime(w["expiry_date"]).dt.date
    close = dict(zip(w["snap_date"], w["S0"]))          # London-close spot on each business day
    w["S_next_close"] = w["expiry_date"].map(close)
    w["R2"] = np.log(w["S_next_close"] / w["S0"])
    w["RV2"] = w["R2"] ** 2
    w["payoff2"] = (w["S_next_close"] - w["S0"]).abs() / w["S0"]
    clean = w["clean"].astype(bool)
    L = config.BASELINE_LOOKBACK_BDAYS
    out = pd.DataFrame({"snap_date": w["snap_date"], "RV2": w["RV2"], "payoff2": w["payoff2"]})
    for col, src in ((f"IV_{conv}", f"IV_{conv}"), ("RV", "RV"), ("RV2", "RV2")):
        x = w[src].where(clean)
        out[f"mean_{col}"] = x.rolling(L, min_periods=1).mean().shift(1)
        out[f"median_{col}"] = x.rolling(L, min_periods=1).median().shift(1)
    return out


def event_frame(conv):
    ev = pd.read_parquet(config.PROCESSED / "events.parquet")
    ev = ev[ev["eligible"] & ~ev["holdout"]].copy()
    ev["snap_date"] = pd.to_datetime(ev["snap_date"]).dt.date
    ev["year"] = pd.to_datetime(ev["decision_date"]).dt.year
    parts = []
    for (pair, source), g in ev.groupby(["pair", "source"]):
        b = baselines(pair, source, conv)
        parts.append(g.merge(b, on="snap_date", how="left"))
    return pd.concat(parts, ignore_index=True)


def measures(ev, conv, variant):
    """EP_norm, EP (bp^2) and S1 P&L (bp) for one variant."""
    iv = ev[f"IV_{conv}"]
    if variant == "R3":
        b_iv, b_rv, rv, payoff = ev[f"median_IV_{conv}"], ev["median_RV"], ev["RV"], ev["payoff"]
    elif variant == "R2":
        b_iv, b_rv, rv, payoff = ev[f"base_IV_{conv}"], ev["mean_RV2"], ev["RV2"], ev["payoff2"]
    else:
        b_iv, b_rv, rv, payoff = ev[f"base_IV_{conv}"], ev["base_RV"], ev["RV"], ev["payoff"]
    ep = (iv - b_iv) - (rv - b_rv)
    return pd.DataFrame({"EP_norm": ep / b_iv, "EP_bp2": ep * 1e8,
                         "pnl": 1e4 * (ev[f"straddle_bid_{conv}"] - payoff)}, index=ev.index)


def boot(x, clusters, rng):
    x = np.asarray(x, float)
    ok = ~np.isnan(x)
    x, clusters = x[ok], np.asarray(clusters)[ok]
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    s, n = np.bincount(codes, weights=x), np.bincount(codes)
    ids = rng.integers(0, len(uniq), (config.BOOTSTRAP_RUNS, len(uniq)))
    return np.percentile(s[ids].sum(1) / n[ids].sum(1), [2.5, 97.5])


def pval(x):
    x = pd.Series(x).dropna()
    t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
    return 2 * (1 - 0.5 * (1 + erf(abs(t) / sqrt(2))))


def table(ev, m, label, rng):
    rows = []
    for bank, pair in GROUPS:
        if bank == "combined":
            sel = pd.Series(True, index=ev.index)
        else:
            sel = (ev["bank"] == bank) & ((ev["pair"] == pair) | (pair == "pooled"))
        g, mg = ev[sel], m[sel]
        if g.empty:
            continue
        cl = (g["bank"] + g["decision_date"].astype(str)) if pair in ("pooled", "all") else pd.Series(range(len(g)))
        ep_lo, ep_hi = boot(mg["EP_norm"], cl, rng)
        pn_lo, pn_hi = boot(mg["pnl"], cl, rng)
        p = mg["pnl"].dropna()
        rows.append({"variant": label, "bank": bank, "pair": pair, "n": len(g),
                     "EP_norm": mg["EP_norm"].mean(), "EP_norm_lo": ep_lo, "EP_norm_hi": ep_hi,
                     "EP_bp2": mg["EP_bp2"].mean(), "EP_bp2_p": pval(mg["EP_bp2"]),
                     "S1_mean_bp": p.mean(), "S1_lo": pn_lo, "S1_hi": pn_hi,
                     "S1_sharpe": p.mean() / p.std(ddof=1), "S1_hit": (p > 0).mean()})
    return rows


def verdict(main_v, main_lo, main_hi, v, lo, hi):
    if np.isnan(v) or np.isnan(main_v):
        return "n/a"
    main_sig = main_lo > 0 or main_hi < 0
    if np.sign(v) != np.sign(main_v) and (lo > 0 or hi < 0):
        return "reverses"
    if np.sign(v) != np.sign(main_v):
        return "weakens"
    if (main_sig and not (lo > 0 or hi < 0)) or abs(v) < 0.5 * abs(main_v):
        return "weakens"
    return "holds"


def main():
    rng = np.random.default_rng(config.RANDOM_SEED)
    conv = config.PRIMARY_TAU
    ev = event_frame(conv)
    lond = ev[ev["source"] == "bgnl"]
    ny = ev[(ev["source"] == "bgn") & (ev["bank"] != "FOMC")]
    variants = {"main": (lond, "main"), "R1 New York close": (ny, "main"), "R2 no BFIX": (lond, "R2"),
                "R3 median baseline": (lond, "R3"), "R4 from 2010": (lond[lond["year"] >= 2010], "main")}
    rows, trials = [], []
    for label, (g, how) in variants.items():
        m = measures(g, conv, how)
        rows += table(g, m, label, rng)
        if label != "main" and how != "R3":
            snap = f"{'bgn' if label.startswith('R1') else 'bgnl'}, {conv}"
            excl = "D6, from 2010" if label.startswith("R4") else "D6"
            desc = "S1 combined" + (" (London close to London close settlement)" if how == "R2" else "")
            trials.append({"description": desc, "snapshot": snap, "exclusions": excl, "pnl": m["pnl"]})
            for bank, gb in g.groupby("bank"):
                trials.append({"description": f"S1 {bank} all pairs" + (" (London-close settlement)" if how == "R2" else ""),
                               "snapshot": snap, "exclusions": excl, "pnl": m.loc[gb.index, "pnl"]})
    res = pd.DataFrame(rows)
    n_trials = trial_log.record(trials)

    main_rows = res[res["variant"] == "main"].set_index(["bank", "pair"])
    summ = []
    for _, r in res[res["variant"] != "main"].iterrows():
        mr = main_rows.loc[(r["bank"], r["pair"])] if (r["bank"], r["pair"]) in main_rows.index else None
        if mr is None:
            continue
        summ.append({"variant": r["variant"], "bank": r["bank"], "pair": r["pair"],
                     "EP_main": mr["EP_norm"], "EP_variant": r["EP_norm"],
                     "EP_verdict": verdict(mr["EP_norm"], mr["EP_norm_lo"], mr["EP_norm_hi"],
                                           r["EP_norm"], r["EP_norm_lo"], r["EP_norm_hi"]),
                     "S1_main": mr["S1_mean_bp"], "S1_variant": r["S1_mean_bp"],
                     "S1_verdict": "unchanged (no baseline)" if r["variant"].startswith("R3") else
                     verdict(mr["S1_mean_bp"], mr["S1_lo"], mr["S1_hi"], r["S1_mean_bp"], r["S1_lo"], r["S1_hi"])})
    summ = pd.DataFrame(summ)
    config.TABLES.mkdir(parents=True, exist_ok=True)
    res.round(4).to_csv(config.TABLES / "robustness.csv", index=False)
    summ.round(4).to_csv(config.TABLES / "robustness_summary.csv", index=False)

    pd.set_option("display.width", 220)
    print(f"Robustness checks, convention {conv}\n")
    print(res.round(3).to_string(index=False))
    print("\nSUMMARY vs main (EP / base IV and S1 mean P&L):")
    print(summ.round(3).to_string(index=False))
    print(f"\nSaved robustness.csv, robustness_summary.csv; trial log now holds {n_trials} variants")


if __name__ == "__main__":
    main()
