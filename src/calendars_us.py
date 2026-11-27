"""
Phase 2: US data release dates (Employment Situation and CPI), from the BLS archives.

Usage, from the repo root:
    python -m src.calendars_us

Archived releases are stored by release date (news.release/archives/empsit_MMDDYYYY.htm), so the archive
pages give every actual release date, including shutdown delays; cancelled releases simply do not appear.
If bls.gov refuses the request, save these two pages from a browser (File > Save As, "Page Source" or
"Webpage, HTML Only") and run again:
    https://www.bls.gov/bls/news-release/empsit.htm  ->  data/raw/bls/empsit.htm
    https://www.bls.gov/bls/news-release/cpi.htm     ->  data/raw/bls/cpi.htm

Output: data/external/us_releases.csv with columns date, release, time_ny, source_url (roadmap 8.2).
"""

import re
from datetime import date, datetime

import pandas as pd
import requests

import config

PAGES = {"payrolls": ("empsit", "https://www.bls.gov/bls/news-release/empsit.htm"),
         "cpi": ("cpi", "https://www.bls.gov/bls/news-release/cpi.htm")}
SAVED = config.RAW / "bls"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
           "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"}


def page(prefix, url):
    saved = SAVED / f"{prefix}.htm"
    if saved.exists():
        return saved.read_text(errors="ignore"), f"{url} (saved copy)"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code != 200 or f"{prefix}_" not in resp.text:
        raise SystemExit(f"bls.gov did not return {url} (HTTP {resp.status_code}). Save it from a browser as "
                         f"{saved} and run again.")
    SAVED.mkdir(parents=True, exist_ok=True)
    saved.write_text(resp.text)
    return resp.text, url


def main():
    rows = []
    for release, (prefix, url) in PAGES.items():
        html, source = page(prefix, url)
        dates = {datetime.strptime(m, "%m%d%Y").date()
                 for m in re.findall(rf"archives/{prefix}_(\d{{8}})\.(?:htm|pdf)", html)}
        for d in dates:
            rows.append({"date": d, "release": release, "time_ny": "08:30", "source_url": source})

    df = pd.DataFrame(rows)
    df = df[(df["date"] >= config.PULL_START) & (df["date"] <= config.FROZEN_END)].sort_values(["date", "release"])
    path = config.EXTERNAL / "us_releases.csv"
    df.to_csv(path, index=False)

    print(f"Saved {path}: {len(df)} releases\n")
    y = df.assign(year=pd.to_datetime(df["date"]).dt.year)
    print(y.pivot_table(index="year", columns="release", values="date", aggfunc="count", fill_value=0).to_string())

    print("\nMonths without a release (expected only around shutdowns and at the sample edges):")
    for release, g in df.groupby("release"):
        have = {(d.year, d.month) for d in g["date"]}
        months = pd.period_range(config.PULL_START, config.FROZEN_END, freq="M")
        missing = [str(p) for p in months if (p.year, p.month) not in have]
        print(f"  {release}: {missing or 'none'}")
    doubles = y.groupby(["release", y["date"].map(lambda d: (d.year, d.month))]).size()
    doubles = doubles[doubles > 1]
    if len(doubles):
        print("\nMonths with two releases (catch-up after a delay):")
        print(doubles.to_string())


if __name__ == "__main__":
    main()
