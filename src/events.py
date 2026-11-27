"""
Phase 4 (roadmap 10.2, 10.3): the event dataset, one row per scheduled meeting per pair (and source).

Usage, from the repo root (after src.windows):
    python -m src.events

Measured pairs: FOMC in EURUSD, USDJPY, GBPUSD; ECB in EURUSD; BoJ in USDJPY; BoE in GBPUSD.
Sources: bgnl (primary, all banks); bgn (robustness R1, ECB, BoJ, BoE only; it cannot capture the FOMC).
Window: found from the announcement time (snapshot < announcement <= expiry), not hard-coded.
Baseline B(e) (D7): clean days of the same pair and source among the 60 business days strictly before the snapshot;
at least 20 required. Measures (Appendix B.3, B.4) under both conventions (_cal, _bus).
Exclusions (D6): fomc_1230, fomc_clock_change, no_window, overlap (another bank's scheduled meeting in the window),
weekend_or_holiday_span, foreign_holiday, missing_data, insufficient_baseline. exclusion_reason = first that applies.

Outputs: data/processed/events.parquet (not committed), output/tables/event_counts.csv, docs/data_dictionary.md.
This script prints counts only. Event measures are not printed or summarized here.
"""

from datetime import date

import numpy as np
import pandas as pd

import config
from src import windows as W

MEASURED = {"FOMC": ["EURUSD", "USDJPY", "GBPUSD"], "ECB": ["EURUSD"], "BoJ": ["USDJPY"], "BoE": ["GBPUSD"]}
REASON_ORDER = ["fomc_1230", "fomc_clock_change", "no_window", "overlap", "weekend_or_holiday_span",
                "foreign_holiday", "missing_data", "insufficient_baseline"]


def period_of(d):
    for name, (a, b) in config.PERIODS.items():
        if a <= d <= b:
            return name
    return None


def baseline(windows, snap_date):
    before = windows[windows["snap_date"] < snap_date].tail(config.BASELINE_LOOKBACK_BDAYS)
    return before[before["clean"]]


def event_row(m, pair, source, windows, clock):
    ann = m["ny_dt"]
    win = W.window_for(ann, windows)
    flags = W.event_flags(m["bank"], ann, win, clock)
    overlaps = sorted(k.replace("overlap_", "") for k in flags if k.startswith("overlap_"))
    d = date.fromisoformat(m["decision_date"])
    row = {"bank": m["bank"], "pair": pair, "source": source, "decision_date": d,
           "announce_time_ny": m["announce_time_ny"], "announce_date_ny": m["announce_date_ny"],
           "info_meeting": m["info_meeting"] == "Y", "press_conference": m["press_conference"] == "Y",
           "period": period_of(d), "year": d.year, "holdout": d >= config.HOLDOUT_START,
           "fomc_1230": flags["fomc_1230"], "fomc_clock_change": flags["fomc_clock_change"],
           "no_window": flags["no_window"], "overlap": bool(overlaps), "overlap_with": ",".join(overlaps),
           "weekend_or_holiday_span": flags["weekend_or_holiday_span"], "foreign_holiday": flags["foreign_holiday"]}
    if win is None:
        row.update({"missing_data": False, "insufficient_baseline": False})
        return row
    keep = ["snap_date", "snap_time_ny", "expiry_date", "tau_days", "tau_cal", "tau_bus", "sigma_mid", "sigma_bid",
            "sigma_ask", "sigma_1w", "sigma_2w", "sigma_1m", "S0", "ST", "R", "RV", "IV_cal", "IV_bus",
            "straddle_mid_cal", "straddle_bid_cal", "straddle_mid_bus", "straddle_bid_bus", "payoff",
            "events_in_window", "us_release_in_window", "us_releases", "unscheduled_in_window"]
    row.update({k: win[k] for k in keep})
    base = baseline(windows, win["snap_date"])
    row["n_baseline"] = len(base)
    row["missing_data"] = not bool(win["valid"])
    row["insufficient_baseline"] = len(base) < config.BASELINE_MIN_CLEAN_DAYS
    row["base_RV"] = base["RV"].mean() if len(base) else np.nan
    for conv in ("cal", "bus"):
        base_iv = base[f"IV_{conv}"].mean() if len(base) else np.nan
        iv = win[f"IV_{conv}"]
        eiv = iv - base_iv
        erv = win["RV"] - row["base_RV"]
        row.update({f"base_IV_{conv}": base_iv, f"M_{conv}": iv / base_iv if base_iv else np.nan,
                    f"EIV_{conv}": eiv, f"implied_event_move_{conv}": np.sqrt(max(eiv, 0)) if eiv == eiv else np.nan,
                    f"ERV_{conv}": erv, f"EP_{conv}": eiv - erv, f"EP_norm_{conv}": (eiv - erv) / base_iv if base_iv else np.nan,
                    f"pnl_short_bid_{conv}_bp": 1e4 * (win[f"straddle_bid_{conv}"] - win["payoff"]),
                    f"cost_drag_{conv}_bp": 1e4 * (win[f"straddle_mid_{conv}"] - win[f"straddle_bid_{conv}"])})
    return row


def build(meetings, clock):
    rows = []
    sched = meetings[(meetings["scheduled"] == "Y")]
    sched = sched[(sched["decision_date"] >= config.SAMPLE_START.isoformat())
                  & (sched["decision_date"] <= config.FROZEN_END.isoformat())]
    for source in ("bgnl", "bgn"):
        for pair in config.PAIRS:
            w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_{source}.parquet")
            w["snap_date"] = pd.to_datetime(w["snap_date"]).dt.date
            for _, m in sched.iterrows():
                if pair not in MEASURED[m["bank"]] or (source == "bgn" and m["bank"] == "FOMC"):
                    continue
                rows.append(event_row(m, pair, source, w, clock))
    ev = pd.DataFrame(rows)
    reason = pd.Series("", index=ev.index)
    for r in reversed(REASON_ORDER):
        reason = np.where(ev[r].fillna(False).astype(bool), r, reason)
    ev["exclusion_reason"] = reason
    ev["eligible"] = ev["exclusion_reason"] == ""
    return ev


def counts(ev):
    out = []
    for (source, bank, pair), g in ev.groupby(["source", "bank", "pair"]):
        row = {"source": source, "bank": bank, "pair": pair, "events": len(g)}
        for r in REASON_ORDER:
            row[r] = int((g["exclusion_reason"] == r).sum())
        row["eligible_main"] = int((g["eligible"] & ~g["holdout"]).sum())
        row["eligible_holdout"] = int((g["eligible"] & g["holdout"]).sum())
        out.append(row)
    return pd.DataFrame(out)


def data_dictionary(ev):
    desc = {
        "bank": "FOMC, ECB, BoJ or BoE", "pair": "EURUSD, USDJPY or GBPUSD", "source": "bgnl (London close, primary) or bgn (New York close, R1)",
        "decision_date": "meeting decision date (local)", "announce_time_ny": "announcement time, New York",
        "info_meeting": "projections / report meeting (roadmap 8.1)", "press_conference": "press conference held",
        "period": "P1-P4 or Holdout (roadmap 13.2)", "holdout": "decision date on or after 2024-01-01 (D12)",
        "snap_date": "snapshot date of the window capturing the announcement", "tau_days": "calendar days snapshot to expiry",
        "sigma_mid": "overnight mid vol, decimal", "S0": "spot at snapshot", "ST": "BFIX at expiry", "R": "ln(ST/S0)", "RV": "R squared",
        "IV_cal": "sigma_mid^2 x tau_days/365", "IV_bus": "sigma_mid^2 / 252", "n_baseline": "clean days in B(e)",
        "base_IV_cal": "mean IV over B(e)", "base_RV": "mean RV over B(e)", "M_cal": "event multiple IV / base_IV",
        "EIV_cal": "implied event variance", "ERV_cal": "realized event variance", "EP_cal": "event premium EIV - ERV",
        "EP_norm_cal": "EP / base_IV (ordinary days of variance)", "pnl_short_bid_cal_bp": "S1 P&L, bp of notional",
        "cost_drag_cal_bp": "mid minus bid straddle, bp", "exclusion_reason": "first D6 exclusion that applies, blank if eligible",
        "eligible": "no exclusion", "overlap_with": "other banks with a scheduled meeting in the window",
    }
    lines = ["# Data dictionary: data/processed/events.parquet", "",
             "One row per scheduled meeting per measured pair and source. Measures exist under both conventions "
             "(suffix _cal for 1/365, primary; _bus for 1/252).", "", "| Column | Meaning |", "|---|---|"]
    for c in ev.columns:
        base = c.replace("_bus", "_cal")
        lines.append(f"| {c} | {desc.get(c, desc.get(base, ''))} |")
    (config.DOCS / "data_dictionary.md").write_text("\n".join(lines) + "\n")


def main():
    meetings, _, _, clock = W.load_calendars()
    ev = build(meetings, clock)
    ev.to_parquet(config.PROCESSED / "events.parquet")
    c = counts(ev)
    c.to_csv(config.TABLES / "event_counts.csv", index=False)
    data_dictionary(ev)

    pd.set_option("display.width", 220)
    print("Event counts (scheduled meetings, 2007-06-01 to the frozen end date):\n")
    for source in ("bgnl", "bgn"):
        print(f"Source {source}:")
        print(c[c["source"] == source].drop(columns="source").to_string(index=False))
        print()
    main_bgnl = ev[(ev["source"] == "bgnl") & ev["eligible"] & ~ev["holdout"]]
    print(f"Eligible main-sample events, London close: {len(main_bgnl)} "
          f"({main_bgnl.groupby('bank').size().to_dict()})")
    snap_rule = ev[(ev["source"] == "bgnl") & ~ev["no_window"]].copy()
    snap_rule["same_day"] = snap_rule["snap_date"] == snap_rule["announce_date_ny"].map(date.fromisoformat)
    print("\nWindow placement check (share of events whose window is snapped on the New York announcement day):")
    print(snap_rule.groupby("bank")["same_day"].mean().round(3).to_dict(),
          "  expected: FOMC 1.0; ECB, BoE 0.0; BoJ 1.0 (its New York date is the previous evening)")
    print(f"\nSaved data/processed/events.parquet, {config.TABLES / 'event_counts.csv'}, docs/data_dictionary.md")


if __name__ == "__main__":
    main()
