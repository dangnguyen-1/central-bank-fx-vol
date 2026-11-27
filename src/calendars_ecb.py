"""
Phase 2: ECB meetings calendar, built from ecb.europa.eu.

Usage, from the repo root:
    python -m src.calendars_ecb

Decision press releases are named by date (ecb.mpYYMMDD~...). The script reads the year lists the ECB site
loads into its pages (index_include files) for monetary policy decisions and for all press releases, and
keeps every ecb.mp release. If a year list cannot be read, it says so; that year then needs checking by hand.

Columns (roadmap 8.1): bank, decision_date, announce_time_local, local_tz, scheduled, info_meeting,
press_conference, notes, source_url
  announce_time_local  13:45 until 2022-07-20, 14:15 from 2022-07-21 (roadmap 8.1; ECB press release times)
  info_meeting         Y in March, June, September, December (staff macroeconomic projections)
  press_conference     Y for every scheduled decision
Unscheduled actions are not in the decision lists; known ones are added from MANUAL_UNSCHEDULED (to verify).
Raw pages are cached in data/interim/ecb_html/ (not committed).
"""

import re
import time
from datetime import date, datetime

import pandas as pd
import requests

import config

BASE = "https://www.ecb.europa.eu"
LISTS = [BASE + "/press/govcdec/mopo/{year}/html/index_include.en.html",
         BASE + "/press/pr/date/{year}/html/index_include.en.html"]
CACHE = config.INTERIM / "ecb_html"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
DELAY = 1.0
DECISION = re.compile(r"ecb\.mp(\d{6})[^\"'\s]*\.en\.html")
# Before about April 2017, decision releases were named like other press releases (prYYMMDD). Those are
# accepted only from the decisions-only list (LISTS[0]), never from the list of all press releases.
DECISION_OLD = re.compile(r"/(?:ecb\.)?pr(\d{6})[^\"'\s/]*\.en\.html")
TIME_SWITCH = date(2022, 7, 21)
OLD_NAMING_UNTIL = date(2017, 4, 1)   # pr-named decisions accepted only before this date

# Emergency actions outside the regular decision list. Verify each against the ECB press release.
MANUAL_UNSCHEDULED = [
    (date(2008, 10, 8), "13:00", "Coordinated interest rate cut with other central banks (ECB press release 8 October 2008)"),
    (date(2010, 5, 10), "03:15", "Securities Markets Programme announced overnight 9-10 May 2010; time approximate"),
    (date(2020, 3, 18), "23:30", "Pandemic emergency purchase programme announced late evening; time approximate"),
    (date(2022, 6, 15), "17:00", "Ad hoc Governing Council meeting on market fragmentation; time approximate"),
]


def get(url, name):
    path = CACHE / name
    if path.exists():
        return path.read_text(errors="ignore")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code == 404:
        return ""
    resp.raise_for_status()
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(resp.text)
    time.sleep(DELAY)
    return resp.text


IGNORED = []


def decisions_for(year):
    found = {}
    for k, pattern in enumerate(LISTS):
        url = pattern.format(year=year)
        html = get(url, f"list{k}_{year}.html")
        old = []
        if k == 0:
            for yymmdd in DECISION_OLD.findall(html):
                d = datetime.strptime(yymmdd, "%y%m%d").date()
                (old if d < OLD_NAMING_UNTIL else IGNORED).append(yymmdd)
        for yymmdd in DECISION.findall(html) + old:
            d = datetime.strptime(yymmdd, "%y%m%d").date()
            if d.year == year:
                found.setdefault(d, url)
    return found


def debug_counts():
    """How many decision-like links each cached year list contains."""
    for year in range(config.PULL_START.year, config.FROZEN_END.year + 1):
        a = get(LISTS[0].format(year=year), f"list0_{year}.html")
        print(year, "decision list:", len(a), "chars,", len(set(DECISION.findall(a))), "ecb.mp,",
              len(set(DECISION_OLD.findall(a))), "pr links")


def main():
    if "--debug" in __import__("sys").argv:
        return debug_counts()
    rows, empty_years = [], []
    for year in range(config.PULL_START.year, config.FROZEN_END.year + 1):
        print(f"Reading {year}")
        found = decisions_for(year)
        if not found:
            empty_years.append(year)
        for d, url in found.items():
            rows.append({"decision_date": d, "scheduled": "Y", "source_url": url, "notes": ""})

    df = pd.DataFrame(rows)
    df = df[(df["decision_date"] >= config.PULL_START) & (df["decision_date"] <= config.FROZEN_END)]
    df["announce_time_local"] = ["13:45" if d < TIME_SWITCH else "14:15" for d in df["decision_date"]]
    df["info_meeting"] = ["Y" if d.month in (3, 6, 9, 12) else "N" for d in df["decision_date"]]
    df["press_conference"] = "Y"

    # Unscheduled actions: relabel if the ECB lists them among decisions, otherwise add them
    overridden = []
    for d, t, n in MANUAL_UNSCHEDULED:
        m = df["decision_date"] == d
        if m.any():
            df.loc[m, ["scheduled", "announce_time_local", "info_meeting", "press_conference", "notes"]] = \
                ["N", t, "N", "N", n + "; listed among ECB decisions, relabelled unscheduled"]
            overridden.append(d)
        else:
            df = pd.concat([df, pd.DataFrame([{"decision_date": d, "scheduled": "N", "announce_time_local": t,
                                               "info_meeting": "N", "press_conference": "N",
                                               "notes": n + "; added manually, verify",
                                               "source_url": BASE + "/press/pr/html/index.en.html"}])],
                           ignore_index=True)

    df.insert(0, "bank", "ECB")
    df["local_tz"] = "Europe/Berlin"
    out = df.sort_values("decision_date")[["bank", "decision_date", "announce_time_local", "local_tz", "scheduled",
                                            "info_meeting", "press_conference", "notes", "source_url"]]
    path = config.EXTERNAL / "meetings_ecb.csv"
    out.to_csv(path, index=False)

    print(f"\nSaved {path}: {len(out)} rows ({(out['scheduled'] == 'Y').sum()} scheduled)\n")
    y = out.assign(year=pd.to_datetime(out["decision_date"]).dt.year)
    print(y.pivot_table(index="year", columns="scheduled", values="bank", aggfunc="count", fill_value=0).to_string())
    print("\nScheduled decision months by year (gaps show missing meetings):")
    sched = y[y["scheduled"] == "Y"]
    for yr, g in sched.groupby("year"):
        print(f"  {yr}: " + " ".join(pd.to_datetime(g["decision_date"]).dt.strftime("%b").tolist()))
    if empty_years:
        print(f"\nWARNING: no decisions found for {empty_years}; check those year lists by hand.")
    if overridden:
        print(f"\nUnscheduled actions found in the ECB decision lists and relabelled: {overridden}")
    if IGNORED:
        print(f"\nIgnored pr-named links from April 2017 on (not decisions under the ecb.mp naming): {sorted(set(IGNORED))}")
    print("\nUnscheduled rows:")
    print(out[out["scheduled"] == "N"][["decision_date", "announce_time_local", "notes"]].to_string(index=False))


if __name__ == "__main__":
    main()