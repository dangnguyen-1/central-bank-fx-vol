"""
Phase 2: Bank of Japan calendar.

Usage, from the repo root:
    python -m src.calendars_boj

Sources (cached in data/raw/boj/; if boj.or.jp refuses scripts, save the pages there from a browser):
  past.htm         https://www.boj.or.jp/en/mopo/mpmsche_minu/past.htm, 2010-2025. One row per meeting; the
                   statement link (k<YYMMDD>a.pdf) gives the decision date (final day); the Outlook Report column
                   shows whether the report was released at that meeting.
  state_<YEAR>.htm https://www.boj.or.jp/en/mopo/mpmdeci/state_<YEAR>/index.htm, used for 2006-2009 and 2026,
                   and for release times where titles give them ("Announced at 12:22 p.m."). Every statement link
                   on a date counts, except reference documents.
The two sources are compared over 2010-2025, as a check on the statement-page method used for the other years.

info_meeting: Outlook Report released at the meeting (past.htm column; for 2006-2009 and 2026: the last meeting
of April and October through 2015, and of January, April, July and October from 2016).
Times: as stated in statement titles, otherwise 12:00 (roadmap 8.1: midday JST, inside the option window).
"""

import html as htmllib
import re
import time
from datetime import date

import pandas as pd
import requests

import config

PAST = "https://www.boj.or.jp/en/mopo/mpmsche_minu/past.htm"
STATE = "https://www.boj.or.jp/en/mopo/mpmdeci/state_{year}/index.htm"
SAVED = config.RAW / "boj"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}
DELAY = 1.0
PAST_YEARS = range(2010, 2026)
MON = "Jan|Feb|Mar|Apr|May|June|Jun|July|Jul|Aug|Sept|Sep|Oct|Nov|Dec"
MONTH = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "June": 6, "Jun": 6, "July": 7, "Jul": 7, "Aug": 8,
         "Sept": 9, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
STATEMENT_LINK = re.compile(r"/k(\d{6})[a-z]?\.(?:pdf|htm)")
TIME = re.compile(r"Announced at (\d{1,2}):(\d{2})\s*([ap])\.?\s*m", re.I)

# Extraordinary meetings and meetings moved for emergencies. Verify each against past.htm / BoJ releases.
MANUAL_UNSCHEDULED = {
    date(2008, 9, 18): "Coordinated central bank action on US dollar funding (Lehman crisis)",
    date(2008, 9, 29): "Coordinated expansion of US dollar funding operations",
    date(2008, 10, 14): "Coordinated measures on US dollar funding",
    date(2008, 12, 2): "Extraordinary meeting (corporate financing measures)",
    date(2009, 12, 1): "Extraordinary meeting (fixed-rate funds-supplying operation)",
    date(2010, 5, 10): "Extraordinary meeting (US dollar funds-supplying operations, euro area crisis)",
    date(2010, 8, 30): "Extraordinary meeting (expansion of fixed-rate operation)",
    date(2011, 11, 30): "Extraordinary meeting (coordinated central bank action on US dollar liquidity)",
    date(2020, 3, 16): "Meeting brought forward from 18-19 March (Covid-19)",
    date(2020, 5, 22): "Extraordinary meeting (new funds-supplying operation, Covid-19)",
}


def get(url, name):
    path = SAVED / name
    if path.exists():
        return path.read_text(errors="ignore")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code != 200:
        raise SystemExit(f"boj.or.jp returned HTTP {resp.status_code} for {url}. Save it from a browser as {path}.")
    SAVED.mkdir(parents=True, exist_ok=True)
    path.write_text(resp.text)
    time.sleep(DELAY)
    return resp.text


def yymmdd(s):
    return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def from_past():
    """{decision_date: outlook_released} from past.htm table rows."""
    html = get(PAST, "past.htm")
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S | re.I)
        if not cells:
            continue
        m = STATEMENT_LINK.search(cells[0])
        if not m:
            continue
        d = yymmdd(m.group(1))
        rest = " ".join(cells[1:])
        out[d] = bool(re.search(r"/outlook/gor\d{4}", rest))
    return out


def from_statements(year):
    """{date: (time, note)} from a statements-by-year page: every statement link except reference documents."""
    html = get(STATE.format(year=year), f"state_{year}.htm")
    found = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        text = htmllib.unescape(re.sub(r"<[^>]+>", " ", row)).replace("\xa0", " ")
        text = re.sub(r"\s+", " ", text).strip()
        dm = re.match(rf"({MON})\.?\s+(\d{{1,2}}),\s*(\d{{4}})\s+(.*)", text)
        link = STATEMENT_LINK.search(row)
        if not dm or not link or dm.group(4).startswith("(Reference)"):
            continue
        d = date(int(dm.group(3)), MONTH[dm.group(1)], int(dm.group(2)))
        t = TIME.search(dm.group(4))
        if t:
            hh = int(t.group(1)) % 12 + (12 if t.group(3).lower() == "p" else 0)
            found[d] = (f"{hh:02d}:{t.group(2)}", "")
        else:
            found.setdefault(d, ("12:00", "time approximate (midday JST)"))
    return found


def main():
    past = from_past()
    print(f"past.htm: {len(past)} meetings")
    years = range(config.PULL_START.year, config.FROZEN_END.year + 1)
    stated = {}
    skipped = []
    for year in years:
        print(f"Reading statements {year}")
        try:
            stated.update(from_statements(year))
        except SystemExit:
            if year not in PAST_YEARS:
                raise        # 2006-2009 and 2026 have no other source
            skipped.append(year)   # 2010-2025: past.htm is the source; statement pages only add times
    if skipped:
        print(f"Statement pages not available for {skipped}: release times there default to 12:00")

    in_past_years = lambda d: d.year in PAST_YEARS
    only_past = sorted(d for d in past if d not in stated)
    only_state = sorted(d for d in stated if in_past_years(d) and d not in past)

    rows = []
    for d, outlook in past.items():
        t, note = stated.get(d, ("12:00", "time approximate (midday JST)"))
        rows.append({"decision_date": d, "announce_time_local": t, "notes": note, "info_meeting": "Y" if outlook else "N",
                     "source_url": PAST})
    for d, (t, note) in stated.items():
        if not in_past_years(d):
            rows.append({"decision_date": d, "announce_time_local": t, "notes": note, "info_meeting": None,
                         "source_url": STATE.format(year=d.year)})
    df = pd.DataFrame(rows)
    df = df[(df["decision_date"] >= config.PULL_START) & (df["decision_date"] <= config.FROZEN_END)]
    df = df.sort_values("decision_date").reset_index(drop=True)

    df["scheduled"] = ["N" if d in MANUAL_UNSCHEDULED else "Y" for d in df["decision_date"]]
    df["notes"] = [(MANUAL_UNSCHEDULED[d] + "; verify. " + n).strip() if d in MANUAL_UNSCHEDULED else n
                   for d, n in zip(df["decision_date"], df["notes"])]
    missing = [d for d in MANUAL_UNSCHEDULED if config.PULL_START <= d <= config.FROZEN_END
               and d not in set(df["decision_date"])]

    # info meetings outside past.htm: last scheduled meeting of the Outlook months
    dd = pd.to_datetime(df["decision_date"])
    ym = dd.dt.to_period("M").where(df["scheduled"] == "Y")
    last = ~ym.duplicated(keep="last") & ym.notna()
    rule = [s == "Y" and l and m in ((4, 10) if y <= 2015 else (1, 4, 7, 10))
            for s, l, m, y in zip(df["scheduled"], last, dd.dt.month, dd.dt.year)]
    df["info_meeting"] = [("Y" if r else "N") if pd.isna(i) else i for i, r in zip(df["info_meeting"], rule)]
    df.loc[df["scheduled"] == "N", "info_meeting"] = "N"
    df["press_conference"] = "Y"
    df.insert(0, "bank", "BoJ")
    df["local_tz"] = "Asia/Tokyo"
    out = df[["bank", "decision_date", "announce_time_local", "local_tz", "scheduled", "info_meeting",
              "press_conference", "notes", "source_url"]]
    path = config.EXTERNAL / "meetings_boj.csv"
    out.to_csv(path, index=False)

    print(f"\nSaved {path}: {len(out)} rows ({(out['scheduled'] == 'Y').sum()} scheduled)\n")
    y = out.assign(year=pd.to_datetime(out["decision_date"]).dt.year)
    print(y.pivot_table(index="year", columns="scheduled", values="bank", aggfunc="count", fill_value=0).to_string())
    print("\nMeetings by year (* = Outlook Report, ! = unscheduled):")
    for yr, g in y.groupby("year"):
        tags = g["info_meeting"].map({"Y": "*", "N": ""}) + g["scheduled"].map({"N": "!", "Y": ""})
        print(f"  {yr}: " + " ".join(pd.to_datetime(g["decision_date"]).dt.strftime("%b%d").str.cat(tags)))
    print(f"\nCheck over 2010-2025: in past.htm but not the statement pages: {only_past}")
    print(f"                      on statement pages but not in past.htm: {only_state}")
    timed = (out["notes"].fillna("").str.contains("approximate") == False).sum()
    print(f"Release time stated by the BoJ for {timed} rows; 12:00 approximate for the rest.")
    if missing:
        print(f"Manual unscheduled dates not found in either source: {missing}")


if __name__ == "__main__":
    main()