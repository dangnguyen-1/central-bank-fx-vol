"""
Phase 4 (roadmap 10.1): one row per pair per business day, with the overnight option window it covers.

Usage, from the repo root:
    python -m src.windows

Inputs:  data/interim/daily_clean.parquet, data/external/meetings.csv, us_releases.csv, holidays_<ccy>.csv,
         london_snap_ny_time.csv
Outputs: data/processed/windows_<pair>_<source>.parquet for source bgnl (primary) and bgn (robustness R1).
         These hold Bloomberg-derived values and are not committed.

Window rule (roadmap 3.5): an option snapped on day d captures an announcement if
    snapshot(d) < announcement <= 10:00 New York on the expiry date.
Expiry (D3): the next weekday after d with a BFIX fixing for the pair.
Snapshot: BGNL 18:00 London in New York time (17:00 New York on Fridays); BGN 17:00 New York.
tau_cal = tau_days / 365; tau_bus = (fixing days in the window) / 252, which is 1/252 for every overnight window.
Unscheduled actions: a window is flagged if the action falls inside it or on its snapshot or expiry date
(conservative; exact times of some early actions are not known).
"""

from datetime import date, datetime, time, timedelta
from math import erf, sqrt
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import config

NY = ZoneInfo("America/New_York")
EXPIRY_TIME = time(10, 0)
RELEASE_TIME = time(8, 30)
CENTER = {"EURUSD": "eur", "GBPUSD": "gbp", "USDJPY": "jpy"}
SOURCES = {"bgnl": "London close", "bgn": "New York close"}


def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def straddle(sigma, tau):
    """ATM-forward straddle as a fraction of spot (Appendix B.2)."""
    if sigma is None or np.isnan(sigma):
        return np.nan
    return 2 * (2 * ncdf(sigma * sqrt(tau) / 2) - 1)


def ny(d, hhmm):
    t = hhmm if isinstance(hhmm, time) else time.fromisoformat(hhmm)
    return datetime.combine(d, t, NY)


def snapshot_time(d, source, clock):
    """New York datetime of the snapshot on day d."""
    if source == "bgn":
        return ny(d, time(17, 0))
    return ny(d, clock[d])


def next_fixing(d, fixing_days):
    """First weekday after d that has a BFIX fixing (fixing_days: sorted list of dates)."""
    i = np.searchsorted(np.array(fixing_days, dtype="datetime64[D]"), np.datetime64(d, "D"), side="right")
    return fixing_days[i] if i < len(fixing_days) else None


def events_in(start, end, times, labels):
    """Labels of events with start < time <= end (times sorted)."""
    lo = np.searchsorted(times, np.datetime64(start.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)), side="left")
    hi = np.searchsorted(times, np.datetime64(end.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)), side="right")
    return labels[lo:hi]


def utc_array(dts):
    if len(dts) == 0:
        return np.array([], dtype="datetime64[us]")
    return np.array([d.astimezone(ZoneInfo("UTC")).replace(tzinfo=None) for d in dts], dtype="datetime64[us]")


def load_calendars():
    m = pd.read_csv(config.EXTERNAL / "meetings.csv", dtype=str)
    m["ny_dt"] = [ny(date.fromisoformat(d), t) for d, t in zip(m["announce_date_ny"], m["announce_time_ny"])]
    m = m.sort_values("ny_dt").reset_index(drop=True)
    rel = pd.read_csv(config.EXTERNAL / "us_releases.csv", dtype=str)
    rel["ny_dt"] = [ny(date.fromisoformat(d), RELEASE_TIME) for d in rel["date"]]
    rel = rel.sort_values("ny_dt").reset_index(drop=True)
    hol = {c: set(pd.read_csv(config.EXTERNAL / f"holidays_{c}.csv")["date"].map(date.fromisoformat))
           for c in CENTER.values()}
    clock = {date.fromisoformat(d): t for d, t in pd.read_csv(config.EXTERNAL / "london_snap_ny_time.csv",
                                                                dtype=str).itertuples(index=False)}
    return m, rel, hol, clock


def build_windows(pair, source, daily, meetings, releases, holidays_by_ccy, clock):
    p = pair.lower()
    days = [d.date() for d in daily.index]
    fixing_days = [d.date() for d in daily.index[daily[f"{p}_bfix"].notna()]]
    hol = holidays_by_ccy[CENTER[pair]]

    sched = meetings[meetings["scheduled"] == "Y"]
    unsch = meetings[meetings["scheduled"] == "N"]
    label = lambda df, cols: df[cols].astype(str).agg(" ".join, axis=1).to_numpy() if len(df) else np.array([], dtype=str)
    s_times, s_labels = utc_array(sched["ny_dt"]), label(sched, ["bank", "announce_time_ny", "decision_date"])
    u_times, u_dates = utc_array(unsch["ny_dt"]), set(unsch["ny_dt"].map(lambda x: x.date()))
    u_labels = label(unsch, ["bank", "decision_date"])
    r_times, r_labels = utc_array(releases["ny_dt"]), label(releases, ["release", "date"])

    vol = lambda tenor, f: daily[f"{p}_{tenor}_{source}_{f}"] / 100
    s0 = daily[f"{p}_spot_{source}_last"]
    bfix = daily[f"{p}_bfix"]

    rows = []
    for d in days:
        if d < fixing_days[0]:
            continue   # before the BFIX series begins: no valid expiry
        exp = next_fixing(d, fixing_days)
        if exp is None:
            continue
        snap = snapshot_time(d, source, clock)
        expiry = ny(exp, EXPIRY_TIME)
        ev = list(events_in(snap, expiry, s_times, s_labels))
        rel = list(events_in(snap, expiry, r_times, r_labels))
        unsched = len(events_in(snap, expiry, u_times, u_labels)) > 0 or bool({d, exp} & u_dates)
        tau_days = (exp - d).days
        ts = pd.Timestamp(d)
        sig = {f: vol("on", f).get(ts, np.nan) for f in ("last", "bid", "ask")}
        S0, ST = s0.get(ts, np.nan), bfix.get(pd.Timestamp(exp), np.nan)
        R = np.log(ST / S0) if S0 and ST else np.nan
        tau_cal, tau_bus = tau_days / 365, 1 / 252
        foreign_hol = exp in hol or (d + timedelta(days=1)) in hol
        valid = not any(np.isnan(x) for x in (sig["last"], S0, ST))
        rows.append({
            "pair": pair, "source": source, "snap_date": d, "snap_time_ny": snap.strftime("%H:%M"),
            "snap_dt": snap, "expiry_dt": expiry,
            "expiry_date": exp, "expiry_time_ny": "10:00", "tau_days": tau_days, "tau_cal": tau_cal,
            "tau_bus": tau_bus, "foreign_holiday": foreign_hol,
            "sigma_mid": sig["last"], "sigma_bid": sig["bid"], "sigma_ask": sig["ask"],
            "sigma_1w": vol("1w", "last").get(ts, np.nan), "sigma_2w": vol("2w", "last").get(ts, np.nan),
            "sigma_1m": vol("1m", "last").get(ts, np.nan),
            "S0": S0, "ST": ST, "R": R, "RV": R * R if R == R else np.nan,
            "IV_cal": sig["last"] ** 2 * tau_cal, "IV_bus": sig["last"] ** 2 * tau_bus,
            "straddle_mid_cal": straddle(sig["last"], tau_cal), "straddle_bid_cal": straddle(sig["bid"], tau_cal),
            "straddle_mid_bus": straddle(sig["last"], tau_bus), "straddle_bid_bus": straddle(sig["bid"], tau_bus),
            "payoff": abs(ST - S0) / S0 if valid else np.nan,
            "events_in_window": "; ".join(ev), "n_events": len(ev),
            "us_release_in_window": len(rel) > 0, "us_releases": "; ".join(rel),
            "unscheduled_in_window": unsched, "valid": valid,
        })
    w = pd.DataFrame(rows)
    w["clean"] = ((w["tau_days"] == 1) & ~w["foreign_holiday"] & (w["n_events"] == 0)
                  & ~w["us_release_in_window"] & ~w["unscheduled_in_window"] & w["valid"])
    return w


def window_for(ann_dt, windows):
    """The window with snapshot < announcement <= expiry, or None."""
    hit = windows[(windows["snap_dt"] <= ann_dt) & (ann_dt <= windows["expiry_dt"])]
    return hit.iloc[0] if len(hit) else None


def event_flags(bank, ann_dt, window, clock):
    """D6 flags for one event in one pair (window may be None)."""
    d = ann_dt.date()
    flags = {
        "fomc_1230": bank == "FOMC" and ann_dt.strftime("%H:%M") == "12:30",
        "fomc_clock_change": bank == "FOMC" and ann_dt.strftime("%H:%M") == "14:00" and clock.get(d) == "14:00",
        "weekend_or_holiday_span": window is not None and window["tau_days"] > 1,
        "foreign_holiday": window is not None and bool(window["foreign_holiday"]),
        "no_window": window is None,
    }
    others = []
    if window is not None and window["events_in_window"]:
        for label in window["events_in_window"].split("; "):
            other = label.split(" ")[0]
            if other != bank:
                others.append(other)
    for other in sorted(set(others)):
        flags[f"overlap_{other}"] = True
    return flags


def main():
    daily = pd.read_parquet(config.INTERIM / "daily_clean.parquet")
    meetings, releases, hol, clock = load_calendars()
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    summary = []
    for pair in config.PAIRS:
        for source in SOURCES:
            w = build_windows(pair, source, daily, meetings, releases, hol, clock)
            w.to_parquet(config.PROCESSED / f"windows_{pair.lower()}_{source}.parquet")
            summary.append({"pair": pair, "source": source, "windows": len(w),
                            "tau_1": int((w["tau_days"] == 1).sum()), "tau_3": int((w["tau_days"] == 3).sum()),
                            "tau_other": int((~w["tau_days"].isin([1, 3])).sum()),
                            "with_events": int((w["n_events"] > 0).sum()),
                            "us_release": int(w["us_release_in_window"].sum()),
                            "unscheduled": int(w["unscheduled_in_window"].sum()),
                            "foreign_holiday": int(w["foreign_holiday"].sum()),
                            "invalid": int((~w["valid"]).sum()), "clean": int(w["clean"].sum())})
    print(pd.DataFrame(summary).to_string(index=False))
    print(f"\nSaved data/processed/windows_<pair>_<source>.parquet (6 files)")


if __name__ == "__main__":
    main()
