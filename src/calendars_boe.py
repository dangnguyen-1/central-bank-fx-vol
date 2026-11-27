"""
Phase 2: Bank of England MPC calendar, from the MPC voting history spreadsheet.

Usage, from the repo root:
    python -m src.calendars_boe --inspect   # show the spreadsheet's sheets and first rows
    python -m src.calendars_boe             # build data/external/meetings_boe.csv

The spreadsheet is downloaded to data/raw/boe/mpcvoting.xlsx. If the download is refused, save it from a browser
(linked from bankofengland.co.uk/monetary-policy, "Monetary Policy Committee voting history") to that path.

Columns (roadmap 8.1): bank, decision_date, announce_time_local, local_tz, scheduled, info_meeting,
press_conference, notes, source_url
  announce_time_local  12:00 London (exceptions in MANUAL_UNSCHEDULED)
  info_meeting         Y in February, May, August, November (Inflation Report / Monetary Policy Report)
  press_conference     Y at information meetings
"""

import sys
import warnings
from datetime import date

import pandas as pd
import requests

import config

URLS = ["https://www.bankofengland.co.uk/-/media/boe/files/monetary-policy/mpcvoting.xlsx",
        "https://www.bankofengland.co.uk/monetarypolicy/Documents/mpcvoting.xlsx"]
SAVED = config.RAW / "boe" / "mpcvoting.xlsx"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
warnings.filterwarnings("ignore", message="Could not infer format")
SOURCE = "https://www.bankofengland.co.uk/monetary-policy (MPC voting history spreadsheet)"

# Unscheduled actions. Verify each against the Bank's announcement.
MANUAL_UNSCHEDULED = [
    (date(2008, 10, 8), "12:00", "Coordinated interest rate cut with other central banks"),
    (date(2020, 3, 11), "07:00", "Emergency Bank Rate cut (Covid-19)"),
    (date(2020, 3, 19), "12:00", "Special MPC meeting: Bank Rate cut and asset purchases (Covid-19); time to verify"),
    (date(2022, 9, 28), "11:00", "Gilt market intervention (Bank of England, financial stability); not an MPC decision; time approximate"),
]


# The spreadsheet records the first day of some two-day meetings (Wednesday) instead of the announcement day
# (Thursday 12:00). Verified for October 2013 (BoE press release dated 10 October 2013).
DATE_CORRECTIONS = {
    date(2013, 10, 9): date(2013, 10, 10),
    date(2014, 4, 9): date(2014, 4, 10),
    date(2014, 10, 8): date(2014, 10, 9),
    date(2015, 6, 3): date(2015, 6, 4),
    date(2015, 7, 8): date(2015, 7, 9),
    date(2015, 5, 8): date(2015, 5, 11),   # election: vote Friday, announced Monday 12:00
}


def workbook():
    if SAVED.exists():
        return SAVED
    for url in URLS:
        resp = requests.get(url, headers=HEADERS, timeout=60)
        if resp.status_code == 200 and resp.content[:2] == b"PK":   # xlsx files are zip archives
            SAVED.parent.mkdir(parents=True, exist_ok=True)
            SAVED.write_bytes(resp.content)
            return SAVED
    raise SystemExit(f"Could not download the MPC voting spreadsheet. Save it from a browser as {SAVED}.")


def inspect():
    sheets = pd.read_excel(workbook(), sheet_name=None, header=None)
    for name, df in sheets.items():
        print(f"\n== sheet {name!r}: {df.shape[0]} rows x {df.shape[1]} columns")
        print(df.head(8).iloc[:, :8].to_string())


def meeting_dates():
    """Dates from the column with the most date values, across all sheets."""
    best, best_sheet = pd.Series(dtype="datetime64[ns]"), None
    for name, df in pd.read_excel(workbook(), sheet_name=None, header=None).items():
        for col in df.columns:
            d = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
            d = d[(d >= pd.Timestamp("1997-01-01")) & (d <= pd.Timestamp("2030-12-31"))]
            if len(d) > len(best):
                best, best_sheet = d, f"{name} / column {col}"
    return sorted(set(best.dt.date)), best_sheet


def main():
    if "--inspect" in sys.argv:
        return inspect()
    dates, where = meeting_dates()
    print(f"Meeting dates read from {where}: {len(dates)} in total")
    corrected = [d for d in dates if d in DATE_CORRECTIONS]
    dates = sorted({DATE_CORRECTIONS.get(d, d) for d in dates})
    rows = [{"decision_date": d, "scheduled": "Y", "announce_time_local": "12:00",
             "notes": "spreadsheet date was the first meeting day; corrected to announcement day"
             if d in DATE_CORRECTIONS.values() else "",
             "info_meeting": "Y" if d.month in (2, 5, 8, 11) else "N"} for d in dates
            if config.PULL_START <= d <= config.FROZEN_END]
    df = pd.DataFrame(rows)

    relabelled = []
    for d, t, n in MANUAL_UNSCHEDULED:
        m = df["decision_date"] == d
        if m.any():
            df.loc[m, ["scheduled", "announce_time_local", "info_meeting", "notes"]] = \
                ["N", t, "N", n + "; in the voting spreadsheet, relabelled unscheduled"]
            relabelled.append(d)
        else:
            df = pd.concat([df, pd.DataFrame([{"decision_date": d, "scheduled": "N", "announce_time_local": t,
                                               "info_meeting": "N", "notes": n + "; added manually, verify"}])],
                           ignore_index=True)
    df["press_conference"] = df["info_meeting"]
    df.insert(0, "bank", "BoE")
    df["local_tz"] = "Europe/London"
    df["source_url"] = SOURCE
    out = df.sort_values("decision_date")[["bank", "decision_date", "announce_time_local", "local_tz", "scheduled",
                                            "info_meeting", "press_conference", "notes", "source_url"]]
    path = config.EXTERNAL / "meetings_boe.csv"
    out.to_csv(path, index=False)

    print(f"Saved {path}: {len(out)} rows ({(out['scheduled'] == 'Y').sum()} scheduled)\n")
    y = out.assign(year=pd.to_datetime(out["decision_date"]).dt.year)
    print(y.pivot_table(index="year", columns="scheduled", values="bank", aggfunc="count", fill_value=0).to_string())
    print("\nScheduled meeting months by year:")
    for yr, g in y[y["scheduled"] == "Y"].groupby("year"):
        print(f"  {yr}: " + " ".join(pd.to_datetime(g["decision_date"]).dt.strftime("%b %d").tolist()))
    sched = out[out["scheduled"] == "Y"]
    wd = pd.to_datetime(sched["decision_date"]).dt.day_name()
    print("\nWeekday of scheduled meetings:", wd.value_counts().to_dict())
    print("Scheduled meetings not on a Thursday:", [f"{d} ({w})" for d, w in zip(sched["decision_date"], wd) if w != "Thursday"])
    print(f"Dates corrected to the announcement day: {corrected}")
    print(f"Relabelled as unscheduled: {relabelled}")


if __name__ == "__main__":
    main()