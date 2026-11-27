"""
Phase 1 and 3: load the Bloomberg workbook into one clean daily table and run the data checks (roadmap 9.1-9.5).

Usage, from the repo root:
    python -m src.clean

Input:   data/raw/FX_Vol_Dataset.xlsx (5 tabs; each ticker is a block of columns: date, then its fields)
Outputs: data/interim/daily_clean.parquet  one row per weekday 2006-09-01 to the frozen end date, all series,
                                           plus flag columns (<series>_stale, <series>_missing)
         data/interim/outlier_candidates.csv  |z| > 6 moves, for the removal step once all calendars exist
         output/tables/data_quality.csv     per-series counts and checks (report appendix)

Column names (9.1): <pair>_<tenor>_<source>_<field> for vols (eurusd_on_bgnl_last), <pair>_spot_<source>_<field>
for spot, <pair>_bfix for BFIX. Vols stay in vol points.

BFIX (pre-registration D3 clarification): pulled with calendar days and Bloomberg's previous-value fill. A day on
which all three fixings are unchanged from the previous calendar day is treated as having no fixing (set missing).
Stale vols (9.4): in runs of identical PX_LAST longer than 5 days, the first value is kept and the rest of that
series' last/bid/ask set missing. Outliers (9.4, 9.5) are flagged only; removal needs all four bank calendars.
"""

import re

import numpy as np
import openpyxl
import pandas as pd

import config

FIELD = {"PX_LAST": "last", "PX_BID": "bid", "PX_ASK": "ask", "PX_OPEN": "open", "PX_HIGH": "high", "PX_LOW": "low"}
BFIX_PAIR = {v: k for k, v in config.BFIX_TICKERS.items()}
STALE_RUN_FLAG = 3
STALE_RUN_CUT = 5
Z_OUTLIER = 6.0


def read_blocks(path):
    """{ticker: DataFrame(date, fields...)} for every block in every sheet."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    blocks = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        header, data = rows[0], rows[1:]
        starts = [i for i, h in enumerate(header) if isinstance(h, str) and h.endswith("Curncy")]
        for j, s in enumerate(starts):
            end = starts[j + 1] if j + 1 < len(starts) else len(header)
            fields = [f for f in header[s + 1:end] if f]
            df = pd.DataFrame([r[s:s + 1 + len(fields)] for r in data], columns=["date"] + fields)
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"])
            for f in fields:
                df[f] = pd.to_numeric(df[f], errors="coerce")   # "#N/A N/A" and blanks become missing
            blocks[header[s]] = df.dropna(how="all", subset=fields).set_index("date")
    return blocks


def column_names(ticker, fields):
    """Roadmap 9.1 names for one ticker's fields."""
    if ticker in BFIX_PAIR:
        return {"PX_LAST": f"{BFIX_PAIR[ticker].lower()}_bfix"}
    m = re.match(r"([A-Z]{6})V(ON|1W|2W|1M) (BGNL?) Curncy", ticker)
    if m:
        pair, tenor, src = m.groups()
        return {f: f"{pair.lower()}_{tenor.lower()}_{src.lower()}_{FIELD[f]}" for f in fields}
    m = re.match(r"([A-Z]{6}) (BGNL?) Curncy", ticker)
    pair, src = m.groups()
    return {f: f"{pair.lower()}_spot_{src.lower()}_{FIELD[f]}" for f in fields}


def bfix_series(blocks):
    """Calendar-day BFIX with no-fixing days set missing, then restricted to weekdays."""
    cal = pd.concat({p: blocks[t]["PX_LAST"] for t, p in BFIX_PAIR.items()}, axis=1).sort_index()
    unchanged = (cal.diff() == 0).all(axis=1)
    cal[unchanged] = np.nan
    weekend = cal.index.day_of_week >= 5
    return cal[~weekend], int(unchanged[~weekend].sum()), int(weekend.sum())


def run_lengths(s):
    """Length of the run of identical consecutive values each observation belongs to (NaN breaks runs)."""
    same = s.eq(s.shift()) & s.notna()
    run_id = (~same).cumsum()
    return s.groupby(run_id).transform("size").where(s.notna())


def robust_z(x):
    med = x.median()
    mad = (x - med).abs().median()
    return (x - med) / (1.4826 * mad) if mad > 0 else x * np.nan


def main():
    blocks = read_blocks(config.RAW_WORKBOOK)
    print(f"Read {len(blocks)} tickers from {config.RAW_WORKBOOK.name}")
    days = pd.bdate_range(config.PULL_START, config.FROZEN_END)
    table = pd.DataFrame(index=days)
    weekend_rows = {}

    for ticker, df in blocks.items():
        if ticker in BFIX_PAIR:
            continue
        weekend_rows[ticker] = int((df.index.day_of_week >= 5).sum())
        df = df[df.index.day_of_week < 5]
        table = table.join(df.rename(columns=column_names(ticker, df.columns)), how="left")

    bfix, nofix_weekdays, bfix_weekend_rows = bfix_series(blocks)
    table = table.join(bfix.rename(columns=lambda p: f"{p.lower()}_bfix"), how="left")

    table = table.copy()
    quality, candidates, flags = [], [], {}
    vol_series = sorted({c.rsplit("_", 1)[0] for c in table.columns if re.match(r"[a-z]{6}_(on|1w|2w|1m)_", c)})

    for s in vol_series:
        last, bid, ask = table[f"{s}_last"], table[f"{s}_bid"], table[f"{s}_ask"]
        runs = run_lengths(last)
        stale = runs >= STALE_RUN_FLAG
        cut = (runs > STALE_RUN_CUT) & last.eq(last.shift())
        flags[f"{s}_stale"] = stale
        for f in ("last", "bid", "ask"):
            table.loc[cut, f"{s}_{f}"] = np.nan
        last = table[f"{s}_last"]
        mid_diff = (bid + ask) / 2 - last
        width = ask - bid
        dlog = np.log(last).diff()
        z = robust_z(dlog)
        for d in z.index[z.abs() > Z_OUTLIER]:
            candidates.append({"series": s, "date": d.date(), "z": round(z[d], 1), "value": last[d],
                               "prev": last.shift()[d], "next": last.shift(-1)[d]})
        quality.append({
            "series": s, "obs_last": int(last.notna().sum()), "missing_last": int(last.isna().sum()),
            "stale_share": round(stale.mean(), 4), "stale_cut": int(cut.sum()),
            "bid_gt_ask": int((bid > ask).sum()), "nonpositive": int(((bid <= 0) | (ask <= 0) | (last <= 0)).sum()),
            "mid_minus_last_median_abs": round(mid_diff.abs().median(), 4),
            "mid_minus_last_share_gt_0.05": round((mid_diff.abs() > 0.05).mean(), 4),
            "width_median": round(width.median(), 3), "width_zero_share": round((width == 0).mean(), 4),
            "width_constant_share": round((width.diff() == 0).mean(), 4),
            "min": last.min(), "max": last.max(), "outlier_candidates": int((z.abs() > Z_OUTLIER).sum())})

    for pair in config.PAIRS:
        p = pair.lower()
        for src in ("bgn", "bgnl"):
            s = table[f"{p}_spot_{src}_last"]
            z = robust_z(np.log(s).diff())
            for d in z.index[z.abs() > Z_OUTLIER]:
                candidates.append({"series": f"{p}_spot_{src}", "date": d.date(), "z": round(z[d], 1),
                                   "value": s[d], "prev": s.shift()[d], "next": s.shift(-1)[d]})
            quality.append({"series": f"{p}_spot_{src}", "obs_last": int(s.notna().sum()),
                            "missing_last": int(s.isna().sum()), "min": s.min(), "max": s.max(),
                            "outlier_candidates": int((z.abs() > Z_OUTLIER).sum())})
        bf = table[f"{p}_bfix"]
        gap = (bf / table[f"{p}_spot_bgn_last"].shift() - 1).abs()
        flags[f"{p}_bfix_missing"] = bf.isna()
        quality.append({"series": f"{p}_bfix", "obs_last": int(bf.notna().sum()), "missing_last": int(bf.isna().sum()),
                        "min": bf.min(), "max": bf.max(), "bfix_vs_prev_ny_gt_2pct": int((gap > 0.02).sum())})
        for d in gap.index[gap > 0.02]:
            candidates.append({"series": f"{p}_bfix_vs_prev_ny", "date": d.date(), "z": np.nan,
                               "value": bf[d], "prev": table[f"{p}_spot_bgn_last"].shift()[d], "next": np.nan})

    table = pd.concat([table, pd.DataFrame(flags)], axis=1)
    config.INTERIM.mkdir(parents=True, exist_ok=True)
    config.TABLES.mkdir(parents=True, exist_ok=True)
    table.index.name = "date"
    table.to_parquet(config.INTERIM / "daily_clean.parquet")
    q = pd.DataFrame(quality)
    q.to_csv(config.TABLES / "data_quality.csv", index=False)
    cand = pd.DataFrame(candidates)
    cand.to_csv(config.INTERIM / "outlier_candidates.csv", index=False)

    print(f"Daily table: {len(table)} weekdays x {table.shape[1]} columns, {table.index[0].date()} to {table.index[-1].date()}")
    print(f"Weekend rows dropped: {sum(weekend_rows.values())} vol/spot, {bfix_weekend_rows} BFIX; "
          f"weekdays with no BFIX fixing (all three unchanged): {nofix_weekdays}\n")
    pd.set_option("display.width", 220)
    vol_cols = ["series", "obs_last", "stale_share", "stale_cut", "bid_gt_ask", "nonpositive",
                "mid_minus_last_median_abs", "width_median", "width_zero_share", "width_constant_share",
                "min", "max", "outlier_candidates"]
    print("Vol series:")
    print(q[q["series"].str.contains("_on_|_1w_|_2w_|_1m_")][vol_cols].to_string(index=False))
    print("\nSpot and BFIX:")
    other = q[~q["series"].str.contains("_on_|_1w_|_2w_|_1m_")]
    print(other[["series", "obs_last", "missing_last", "min", "max", "outlier_candidates",
                 "bfix_vs_prev_ny_gt_2pct"]].to_string(index=False))
    print(f"\nSaved {config.INTERIM / 'daily_clean.parquet'}, {config.TABLES / 'data_quality.csv'}, "
          f"{config.INTERIM / 'outlier_candidates.csv'} ({len(cand)} candidates)")


if __name__ == "__main__":
    main()
