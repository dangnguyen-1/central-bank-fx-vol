"""
Time-convention test (roadmap 9.6; pre-registration Section 3). Run before any event analysis:
    python -m src.friday_test

1. Ordinary weeks, per pair: no scheduled meeting of the four banks (decision date or New York announcement date),
   no US payrolls or CPI release, no unscheduled action, no weekday without a BFIX fixing, no public holiday in the
   pair's currency centre, and a London-close overnight vol on all five weekdays.
2. Ratio = mean Friday vol / mean Monday-Thursday vol over the ordinary weeks of each pair and year.
3. Rule (fixed in advance): median ratio across pairs and years < 0.75 -> calendar days (1/365) primary;
   >= 0.85 -> business days (1/252) primary; in between -> calendar days primary, ambiguity reported.
   Pair-years with fewer than MIN_WEEKS ordinary weeks are left out of the median (also shown with them included).
Sample: 2007-06-01 to the frozen end date. Output: output/tables/friday_test.csv
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

import config

MIN_WEEKS = 3
CENTER = {"EURUSD": "eur", "GBPUSD": "gbp", "USDJPY": "jpy"}


def week_of(d):
    return d - timedelta(days=d.weekday())


def busy_weeks(pair, daily):
    m = pd.read_csv(config.EXTERNAL / "meetings.csv", dtype=str)
    rel = pd.read_csv(config.EXTERNAL / "us_releases.csv", dtype=str)
    hol = pd.read_csv(config.EXTERNAL / f"holidays_{CENTER[pair]}.csv", dtype=str)
    dates = (list(m["decision_date"]) + list(m["announce_date_ny"]) + list(rel["date"]) + list(hol["date"]))
    weeks = {week_of(date.fromisoformat(d)) for d in dates}
    nofix = daily.index[daily[f"{pair.lower()}_bfix"].isna()]
    weeks |= {week_of(d.date()) for d in nofix}
    return weeks


def ratios(pair, daily):
    vol = daily[f"{pair.lower()}_on_bgnl_last"]
    vol = vol[(vol.index >= pd.Timestamp(config.SAMPLE_START)) & (vol.index <= pd.Timestamp(config.FROZEN_END))]
    busy = busy_weeks(pair, daily)
    df = pd.DataFrame({"vol": vol})
    df["week"] = [week_of(d.date()) for d in df.index]
    df["weekday"] = df.index.day_of_week
    full = df.groupby("week")["vol"].apply(lambda s: s.notna().sum() == 5 and len(s) == 5)
    ordinary = [w for w, ok in full.items() if ok and w not in busy]
    o = df[df["week"].isin(ordinary)]
    o = o.assign(year=[w.year for w in o["week"]])
    rows = []
    for y, g in o.groupby("year"):
        fri, mt = g[g["weekday"] == 4]["vol"], g[g["weekday"] < 4]["vol"]
        rows.append({"pair": pair, "year": y, "ordinary_weeks": g["week"].nunique(),
                     "mean_fri": fri.mean(), "mean_mon_thu": mt.mean(), "ratio": fri.mean() / mt.mean()})
    return pd.DataFrame(rows), len(ordinary), df["week"].nunique()


def decide(median):
    if median < config.FRIDAY_RATIO_CALENDAR_BELOW:
        return "calendar days (1/365) primary"
    if median >= config.FRIDAY_RATIO_BUSINESS_FROM:
        return "business days (1/252) primary"
    return "calendar days (1/365) primary; ratio in the ambiguous range (report the ambiguity)"


def main():
    daily = pd.read_parquet(config.INTERIM / "daily_clean.parquet")
    tables = []
    for pair in config.PAIRS:
        t, n_ord, n_all = ratios(pair, daily)
        print(f"{pair}: {n_ord} ordinary weeks of {n_all}")
        tables.append(t)
    res = pd.concat(tables, ignore_index=True)
    res["used"] = res["ordinary_weeks"] >= MIN_WEEKS
    config.TABLES.mkdir(parents=True, exist_ok=True)
    res.round(4).to_csv(config.TABLES / "friday_test.csv", index=False)

    print("\nRatio of mean Friday to mean Monday-Thursday London-close overnight vol, ordinary weeks:")
    wide = res.pivot(index="year", columns="pair", values="ratio").round(3)
    weeks = res.pivot(index="year", columns="pair", values="ordinary_weeks")
    print(wide.astype(str).where(weeks >= MIN_WEEKS, wide.astype(str) + "*").to_string())
    print(f"(* fewer than {MIN_WEEKS} ordinary weeks: shown, not used)")

    used = res[res["used"]]
    med, med_all = used["ratio"].median(), res["ratio"].median()
    print(f"\nPair-years used: {len(used)} of {len(res)}")
    print("Median ratio by pair:", used.groupby("pair")["ratio"].median().round(3).to_dict())
    print(f"Median ratio across pairs and years: {med:.3f}   (all pair-years included: {med_all:.3f})")
    print(f"Interquartile range: {used['ratio'].quantile(0.25):.3f} to {used['ratio'].quantile(0.75):.3f}")
    print(f"\nRULE: below {config.FRIDAY_RATIO_CALENDAR_BELOW} -> calendar; {config.FRIDAY_RATIO_BUSINESS_FROM} or above "
          f"-> business; in between -> calendar, ambiguity reported")
    print(f"DECISION: {decide(med)}")
    if decide(med) != decide(med_all):
        print(f"NOTE: with all pair-years the decision would be: {decide(med_all)}")
    print(f"\nSaved {config.TABLES / 'friday_test.csv'}")


if __name__ == "__main__":
    main()
