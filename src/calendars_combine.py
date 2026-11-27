"""
Phase 2: combined meetings calendar, foreign holidays (D6(f)) and the London snapshot clock (roadmap 3.2, 3.4, 8.4).

Usage, from the repo root:
    python -m src.calendars_combine

Outputs (data/external/):
  meetings.csv               all four banks; adds announce_time_ny (announcement converted to New York time)
  holidays_eur.csv           TARGET closing days (holidays package, market XECB)
  holidays_gbp.csv           England public holidays (holidays package, GB subdivision ENG)
  holidays_jpy.csv           Japan national holidays plus Tokyo bank holidays 31 Dec, 2 Jan, 3 Jan
  london_snap_ny_time.csv    New York time of the 18:00 London snapshot for each weekday (17:00 on Fridays)
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import holidays
import pandas as pd

import config

NY = ZoneInfo("America/New_York")
LONDON = ZoneInfo("Europe/London")
BANK_FILES = {"FOMC": "meetings_fomc.csv", "ECB": "meetings_ecb.csv", "BoE": "meetings_boe.csv",
              "BoJ": "meetings_boj.csv"}
COLUMNS = ["bank", "decision_date", "announce_time_local", "local_tz", "announce_time_ny", "announce_date_ny",
           "scheduled", "info_meeting", "press_conference", "notes", "source_url"]


def combine_meetings():
    frames = []
    for bank, name in BANK_FILES.items():
        df = pd.read_csv(config.EXTERNAL / name, dtype=str)
        frames.append(df)
    m = pd.concat(frames, ignore_index=True)
    local = [datetime.combine(date.fromisoformat(d), time.fromisoformat(t), ZoneInfo(tz))
             for d, t, tz in zip(m["decision_date"], m["announce_time_local"], m["local_tz"])]
    ny = [x.astimezone(NY) for x in local]
    m["announce_time_ny"] = [x.strftime("%H:%M") for x in ny]
    m["announce_date_ny"] = [x.date().isoformat() for x in ny]
    m = m.sort_values(["decision_date", "bank"])[COLUMNS]
    m.to_csv(config.EXTERNAL / "meetings.csv", index=False)
    return m


def holiday_files():
    years = range(config.PULL_START.year, config.FROZEN_END.year + 2)
    cals = {
        "eur": holidays.financial_holidays("XECB", years=years),
        "gbp": holidays.country_holidays("GB", subdiv="ENG", years=years),
        "jpy": holidays.country_holidays("JP", years=years),
    }
    out = {}
    for ccy, cal in cals.items():
        rows = [{"date": d, "name": n} for d, n in cal.items()]
        if ccy == "jpy":   # Tokyo bank holidays at the turn of the year (markets closed; not national holidays)
            for y in years:
                for d, n in [(date(y, 12, 31), "Bank holiday (year end)"), (date(y, 1, 2), "Bank holiday (New Year)"),
                             (date(y, 1, 3), "Bank holiday (New Year)")]:
                    rows.append({"date": d, "name": n})
        df = (pd.DataFrame(rows).drop_duplicates("date").sort_values("date"))
        df = df[(df["date"] >= config.PULL_START) & (df["date"] <= config.FROZEN_END + timedelta(days=31))]
        df.to_csv(config.EXTERNAL / f"holidays_{ccy}.csv", index=False)
        out[ccy] = df
    return out


def snapshot_clock():
    days = pd.bdate_range(config.PULL_START, config.FROZEN_END)
    rows = []
    for d in days:
        if d.day_of_week == 4:   # Friday: London-source snapshot at 17:00 New York (roadmap 3.2)
            rows.append({"date": d.date(), "snap_time_ny": "17:00"})
            continue
        snap = datetime.combine(d.date(), time(18, 0), LONDON).astimezone(NY)
        rows.append({"date": d.date(), "snap_time_ny": snap.strftime("%H:%M")})
    df = pd.DataFrame(rows)
    df.to_csv(config.EXTERNAL / "london_snap_ny_time.csv", index=False)
    return df


def main():
    m = combine_meetings()
    print(f"meetings.csv: {len(m)} rows")
    print(m.pivot_table(index="bank", columns="scheduled", values="decision_date", aggfunc="count").to_string())
    print("\nAnnouncement times in New York (scheduled meetings), most common:")
    for bank, g in m[m["scheduled"] == "Y"].groupby("bank"):
        print(f"  {bank}: {g['announce_time_ny'].value_counts().head(4).to_dict()}")

    hol = holiday_files()
    print("\nHolidays saved:", {k: len(v) for k, v in hol.items()})
    for ccy, df in hol.items():
        sample = df[pd.to_datetime(df["date"]).dt.year == 2019]
        print(f"  {ccy} 2019: " + ", ".join(f"{d} {n}" for d, n in zip(sample["date"], sample["name"])))

    clock = snapshot_clock()
    print("\nLondon snapshot in New York time:", clock["snap_time_ny"].value_counts().to_dict())
    cc = clock[clock["snap_time_ny"] == "14:00"]
    print(f"Clock-change weekdays (snapshot at 14:00 NY): {len(cc)}; 2019: "
          + ", ".join(str(d) for d in cc[pd.to_datetime(cc['date']).dt.year == 2019]["date"]))


if __name__ == "__main__":
    main()
