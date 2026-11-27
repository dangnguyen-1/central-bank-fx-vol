"""
Phase 2: FOMC meetings calendar, built from federalreserve.gov.

Usage, from the repo root:
    python -m src.calendars_fomc               # build data/external/meetings_fomc.csv
    python -m src.calendars_fomc --debug 2008  # show how one year's page was parsed

Sources:
  2007-2020  https://www.federalreserve.gov/monetarypolicy/fomchistorical<YEAR>.htm
             entries are labeled "Meeting" (scheduled) or "Conference Call" (unscheduled)
  2021-      https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (scheduled meetings)
Only entries that issued a policy statement are kept. Each statement's press-release page is opened to
read its release time ("For release at 2:15 p.m. EST"); if a page gives no time, the roadmap rule is used
and the row is flagged.

Output columns (roadmap 8.1): bank, decision_date, announce_time_local, local_tz, scheduled, info_meeting,
press_conference, notes, source_url
Raw pages are cached in data/interim/fomc_html/ (not committed).
"""

import argparse
import re
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

import config

BASE = "https://www.federalreserve.gov"
HISTORICAL = BASE + "/monetarypolicy/fomchistorical{year}.htm"
CURRENT = BASE + "/monetarypolicy/fomccalendars.htm"
CACHE = config.INTERIM / "fomc_html"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
DELAY = 1.0
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
M3 = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
# Entry headings on the yearly pages, e.g. "January 29-30 Meeting - 2008", "Jan/Feb 31-1 Meeting - 2017",
# "March 15 (unscheduled) Meeting - 2020", "January 21 Conference Call - 2008", "March 31 (notation vote) - 2020"
HEADING = re.compile(
    rf"(?:(?P<m1>{MONTHS}|{M3})/(?P<m2>{MONTHS}|{M3})\s+(?P<d1>\d{{1,2}})\s*-\s*(?P<d2>\d{{1,2}})"
    rf"|(?P<mf>{MONTHS})\s+(?P<df1>\d{{1,2}})(?:\s*-\s*(?:(?P<mf2>{MONTHS})\s+)?(?P<df2>\d{{1,2}}))?)"
    r"\s+(?P<pre>\(unscheduled\)\s+)?(?P<kind>Meeting|Conference Call|\(notation vote\))"
    r"(?P<post>\s*\(unscheduled\))?\s*-\s*(?P<year>\d{4})")
STATEMENT = re.compile(r"(?:pressreleases/monetary|press/monetary/)(\d{8}[a-z])\d?\.(?:htm|pdf)")
OLD_STATEMENT = re.compile(r"boarddocs/press/monetary/\d{4}/(\d{8})/")   # pre-2008 address format
STATEMENT_PDF = re.compile(r"files/monetary(\d{8})a1\.pdf")
PRESSCONF = re.compile(r"fomcpres+conf(\d{8})\.htm")
PROJ = re.compile(r"fomcproj(?:tabl|table)(\d{8})|fomcminutes(\d{8})ep\.htm|FOMC(\d{8})SEP(?:compilation|key)")
RELEASE_TIME = re.compile(r"For\s+release\s+at\s+(\d{1,2}):(\d{2})\s*([ap])\.?\s*m\.?\s*(E[SD]T)?", re.I)


def get(url, name):
    path = CACHE / name
    if path.exists():
        return path.read_text(errors="ignore")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(resp.text)
    time.sleep(DELAY)
    return resp.text


def flatten(html):
    """Page text with each link kept as [[href]] in reading order."""
    html = re.sub(r"<a\s[^>]*href=\"([^\"]+)\"[^>]*>", r" [[\1]] ", html, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def heading_dates(h, year):
    """Start and end dates of an entry from its heading."""
    if h.group("m1"):
        m1 = datetime.strptime(h.group("m1")[:3], "%b").month
        m2 = datetime.strptime(h.group("m2")[:3], "%b").month
        return date(year, m1, int(h.group("d1"))), date(year, m2, int(h.group("d2")))
    m1 = datetime.strptime(h.group("mf"), "%B").month
    start = date(year, m1, int(h.group("df1")))
    if not h.group("df2"):
        return start, start
    m2 = datetime.strptime(h.group("mf2"), "%B").month if h.group("mf2") else m1
    return start, date(year, m2, int(h.group("df2")))


def parse_historical(year, debug=False):
    text = flatten(get(HISTORICAL.format(year=year), f"historical_{year}.htm"))
    heads = list(HEADING.finditer(text))
    rows = []
    for k, h in enumerate(heads):
        seg = text[h.end(): heads[k + 1].start() if k + 1 < len(heads) else len(text)]
        start, end = heading_dates(h, year)
        found = set(STATEMENT.findall(seg)) | {d + "a" for d in OLD_STATEMENT.findall(seg)}
        # a statement counts only if dated from the entry's start to the day after it ends
        stmts = sorted(x for x in found
                       if start <= datetime.strptime(x[:8], "%Y%m%d").date() <= end + timedelta(days=1))
        if debug:
            print(h.group(0), "| statements:", stmts, "| pressconf:", PRESSCONF.findall(seg)[:1])
        if not stmts:
            continue
        unscheduled = h.group("kind") != "Meeting" or bool(h.group("pre") or h.group("post"))
        rows.append({"decision_date": datetime.strptime(stmts[0][:8], "%Y%m%d").date(),
                     "scheduled": "N" if unscheduled else "Y",
                     "press_conference": "Y" if PRESSCONF.search(seg) else "N",
                     "info_meeting": "Y" if PROJ.search(seg) else "N",
                     "entry": h.group(0), "statement_id": stmts[0],
                     "source_url": HISTORICAL.format(year=year)})
    return rows


def parse_current(debug=False):
    text = flatten(get(CURRENT, "current.htm"))
    rows = []
    marks = list(STATEMENT_PDF.finditer(text))
    for k, m in enumerate(marks):
        seg = text[m.start(): marks[k + 1].start() if k + 1 < len(marks) else len(text)]
        sid = m.group(1) + "a"
        d = datetime.strptime(sid[:8], "%Y%m%d").date()
        if debug:
            print(sid, "| pressconf:", bool(PRESSCONF.search(seg)), "| proj:", bool(PROJ.search(seg)))
        rows.append({"decision_date": d, "scheduled": "Y",
                     "press_conference": "Y" if PRESSCONF.search(seg) else "N",
                     "info_meeting": "Y" if PROJ.search(seg) else "N",
                     "entry": "calendar page", "statement_id": sid, "source_url": CURRENT})
    return rows


# Statements the yearly pages do not link (checked by hand); added with a note.
MANUAL_ROWS = [
    {"decision_date": date(2007, 6, 28), "scheduled": "Y", "press_conference": "N", "info_meeting": "N",
     "entry": "June 27-28 Meeting - 2007 (no statement link on the yearly page; added manually)",
     "statement_id": "20070628a", "source_url": HISTORICAL.format(year=2007)},
]


def rule_time(d, press_conference):
    """Roadmap 3.3, used only when a statement page gives no time."""
    if d < date(2011, 4, 1):
        return "14:15"
    if d < date(2013, 3, 1):
        return "12:30" if press_conference == "Y" else "14:15"
    return "14:00"


def release_time(sid):
    """sid = date plus letter, e.g. 20080122b."""
    url = f"{BASE}/newsevents/pressreleases/monetary{sid}.htm"
    try:
        html = get(url, f"statement_{sid}.htm")
    except requests.HTTPError:
        return None, url
    m = RELEASE_TIME.search(flatten(html))
    if not m:
        return None, url
    hh, mm, ap = int(m.group(1)), m.group(2), m.group(3).lower()
    hh = hh + 12 if ap == "p" and hh != 12 else (0 if ap == "a" and hh == 12 else hh)
    return f"{hh:02d}:{mm}", url


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", type=int, help="print the parsed entries for one year (2007-2020) or 2021+")
    args = parser.parse_args()
    if args.debug:
        rows = parse_historical(args.debug, debug=True) if args.debug <= 2020 else parse_current(debug=True)
        print(f"\n{len(rows)} entries with a statement")
        return

    rows = []
    for year in range(2007, 2021):
        print(f"Reading {year}")
        rows += parse_historical(year)
    print("Reading 2021 onward")
    rows += parse_current()

    found = {r["statement_id"] for r in rows}
    rows += [m for m in MANUAL_ROWS if m["statement_id"] not in found]
    df = pd.DataFrame(rows).drop_duplicates("statement_id").sort_values("decision_date")
    df = df[(df["decision_date"] >= config.PULL_START) & (df["decision_date"] <= config.FROZEN_END)]

    times, notes, stmt_urls = [], [], []
    for _, r in df.iterrows():
        t, url = release_time(r["statement_id"])
        note = r["entry"]
        if t is None:
            t = rule_time(r["decision_date"], r["press_conference"])
            note += "; time from roadmap rule (not stated on the statement page)"
        times.append(t)
        notes.append(note)
        stmt_urls.append(url)
    df["announce_time_local"] = times
    df["notes"] = notes
    df["source_url"] = stmt_urls

    df.insert(0, "bank", "FOMC")
    df["local_tz"] = "America/New_York"
    out = df[["bank", "decision_date", "announce_time_local", "local_tz", "scheduled", "info_meeting",
              "press_conference", "notes", "source_url"]]
    path = config.EXTERNAL / "meetings_fomc.csv"
    out.to_csv(path, index=False)

    print(f"\nSaved {path}: {len(out)} statements ({(out['scheduled'] == 'Y').sum()} scheduled)\n")
    y = out.assign(year=pd.to_datetime(out["decision_date"]).dt.year)
    print(y.pivot_table(index="year", columns="scheduled", values="bank", aggfunc="count", fill_value=0).to_string())
    print("\nRelease times (scheduled meetings):")
    print(out[out["scheduled"] == "Y"]["announce_time_local"].value_counts().to_string())
    print("\nUnscheduled statements:")
    print(out[out["scheduled"] == "N"][["decision_date", "announce_time_local", "notes"]].to_string(index=False))
    sched = y[y["scheduled"] == "Y"].groupby("year").size()
    short = sched[(sched != 8) & (sched.index < config.FROZEN_END.year)]
    if len(short):
        print("\nWARNING: years without 8 scheduled meetings:", short.to_dict())
    ruled = out["notes"].str.contains("roadmap rule").sum()
    print(f"\nRows using the roadmap time rule: {ruled}")


if __name__ == "__main__":
    main()