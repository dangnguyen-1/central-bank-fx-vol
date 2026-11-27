"""
Phase 3 outlier review (roadmap 9.4, 9.5, Appendix B.7). Run after src.clean and src.windows:
    python -m src.clean && python -m src.windows && python -m src.outliers && python -m src.windows

robust_z_t = (x_t - median(x over the previous 60 days)) / (1.4826 * MAD over the previous 60 days)
x = daily change in log vol (vol series) or daily log return (spot). Candidates: |z| > 6.

A candidate on day t is removed only if all hold:
  reverses   the next day's change has the opposite sign and undoes at least 75% of it
  no_event   no scheduled meeting, US release or unscheduled action in the pair's window snapped on t-1 or t
  isolated   vol: same pair's 1W vol (2W for 1W series) has |z| < 3 on t; vol and spot: the same series from the
             other source (BGN / BGNL) has |z| < 3 on t
Removed values are set missing (vol: last, bid, ask) and flagged <series>_outlier_removed.
Outputs: data/interim/daily_clean.parquet (updated), data/interim/outlier_review.csv (every candidate, decision, reason)
"""

import numpy as np
import pandas as pd

import config

Z_FLAG, Z_MATCH, LOOKBACK, REVERSAL = 6.0, 3.0, 60, 0.75


def rolling_robust_z(x):
    past = x.shift(1)
    med = past.rolling(LOOKBACK, min_periods=40).median()
    mad = past.rolling(LOOKBACK, min_periods=40).apply(lambda w: np.median(np.abs(w - np.median(w))), raw=True)
    return (x - med) / (1.4826 * mad.replace(0, np.nan))


def event_days(pair):
    """Snapshot dates whose BGNL window holds a scheduled meeting, US release or unscheduled action."""
    w = pd.read_parquet(config.PROCESSED / f"windows_{pair.lower()}_bgnl.parquet")
    busy = w[(w["n_events"] > 0) | w["us_release_in_window"] | w["unscheduled_in_window"]]
    return set(pd.to_datetime(busy["snap_date"]))


def review(series, x, z, z_other, z_1w, busy):
    rows = []
    days = x.index
    for i in np.where(z.abs() > Z_FLAG)[0]:
        t = days[i]
        nxt = x.iloc[i + 1] if i + 1 < len(x) else np.nan
        reverses = bool(np.sign(nxt) == -np.sign(x.iloc[i]) and abs(x.iloc[i] + nxt) <= (1 - REVERSAL) * abs(x.iloc[i]))
        prev = days[i - 1] if i > 0 else t
        no_event = t not in busy and prev not in busy
        iso_src = not (abs(z_other.get(t, np.nan)) >= Z_MATCH)
        iso_1w = True if z_1w is None else not (abs(z_1w.get(t, np.nan)) >= Z_MATCH)
        remove = reverses and no_event and iso_src and iso_1w
        reasons = [r for r, ok in (("does not reverse", reverses), ("event in window", no_event),
                                   ("other source moved too", iso_src), ("1W vol moved too", iso_1w)) if not ok]
        rows.append({"series": series, "date": t.date(), "z": round(float(z.iloc[i]), 1),
                     "change": round(float(x.iloc[i]), 4), "next_change": round(float(nxt), 4) if nxt == nxt else None,
                     "removed": remove, "kept_because": "; ".join(reasons)})
    return rows


def main():
    path = config.INTERIM / "daily_clean.parquet"
    daily = pd.read_parquet(path)
    if any(c.endswith("_outlier_removed") for c in daily.columns):
        raise SystemExit("daily_clean.parquet already reviewed. Rerun `python -m src.clean` first.")

    rows, flags = [], {}
    for pair in config.PAIRS:
        p = pair.lower()
        busy = event_days(pair)
        for tenor in ("on", "1w", "2w", "1m"):
            ref = "2w" if tenor == "1w" else "1w"
            for src, other in (("bgnl", "bgn"), ("bgn", "bgnl")):
                s = f"{p}_{tenor}_{src}"
                x = np.log(daily[f"{s}_last"]).diff()
                z = rolling_robust_z(x)
                z_other = rolling_robust_z(np.log(daily[f"{p}_{tenor}_{other}_last"]).diff())
                z_1w = rolling_robust_z(np.log(daily[f"{p}_{ref}_{src}_last"]).diff())
                rows += review(s, x, z, z_other, z_1w, busy)
        for src, other in (("bgnl", "bgn"), ("bgn", "bgnl")):
            s = f"{p}_spot_{src}"
            x = np.log(daily[f"{s}_last"]).diff()
            z = rolling_robust_z(x)
            z_other = rolling_robust_z(np.log(daily[f"{p}_spot_{other}_last"]).diff())
            rows += review(s, x, z, z_other, None, busy)

    rev = pd.DataFrame(rows)
    removed = rev[rev["removed"]]
    for s, g in removed.groupby("series"):
        dates = pd.to_datetime(g["date"])
        fields = ["last", "bid", "ask"] if "_spot_" not in s else ["last"]
        for f in fields:
            col = f"{s}_{f}"
            if col in daily:
                daily.loc[dates, col] = np.nan
        flags[f"{s}_outlier_removed"] = daily.index.isin(dates)
    daily = pd.concat([daily, pd.DataFrame(flags, index=daily.index)], axis=1)
    daily.to_parquet(path)
    rev.to_csv(config.INTERIM / "outlier_review.csv", index=False)

    print(f"Candidates (|z| > {Z_FLAG}, rolling {LOOKBACK}-day robust z): {len(rev)}; removed: {len(removed)}\n")
    kind = rev.assign(kind=np.where(rev["series"].str.contains("_spot_"), "spot",
                                    rev["series"].str.extract(r"_(on|1w|2w|1m)_")[0]))
    print(kind.groupby("kind").agg(candidates=("series", "size"), removed=("removed", "sum")).to_string())
    print("\nWhy candidates were kept (a candidate can have several reasons):")
    kept = rev[~rev["removed"]]["kept_because"].str.split("; ").explode().value_counts()
    print(kept.to_string())
    if len(removed):
        print("\nRemoved:")
        print(removed[["series", "date", "z", "change", "next_change"]].to_string(index=False))
    print(f"\nSaved {path} (with *_outlier_removed flags) and {config.INTERIM / 'outlier_review.csv'}")
    print("Now rerun `python -m src.windows` so the windows use the reviewed data.")


if __name__ == "__main__":
    main()
