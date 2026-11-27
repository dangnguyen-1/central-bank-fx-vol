"""
Unit tests for the timing logic (roadmap 10.4). Run from the repo root:  pytest -q

Each test builds a small synthetic data set (all weekdays have a BFIX fixing unless a test removes one), a real
London snapshot clock (zoneinfo), and hand-chosen announcements, then checks which window captures them.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from src import windows as W

NY, LONDON = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")


def clock_for(start, end):
    out = {}
    for d in pd.bdate_range(start, end):
        d = d.date()
        out[d] = "17:00" if d.weekday() == 4 else datetime.combine(d, time(18), LONDON).astimezone(NY).strftime("%H:%M")
    return out


def daily_for(start, end, no_fixing=()):
    idx = pd.bdate_range(start, end)
    df = pd.DataFrame(index=idx)
    for p in ("eurusd", "gbpusd", "usdjpy"):
        for src in ("bgnl", "bgn"):
            for t in ("on", "1w", "2w", "1m"):
                for f in ("last", "bid", "ask"):
                    df[f"{p}_{t}_{src}_{f}"] = 8.0
            df[f"{p}_spot_{src}_last"] = 1.10
        df[f"{p}_bfix"] = 1.10
        for d in no_fixing:
            df.loc[pd.Timestamp(d), f"{p}_bfix"] = np.nan
    return df


def meetings_df(rows):
    """rows: (bank, local date, local time, tz, scheduled)"""
    out = []
    for bank, d, t, tz, sched in rows:
        local = datetime.combine(date.fromisoformat(d), time.fromisoformat(t), ZoneInfo(tz))
        n = local.astimezone(NY)
        out.append({"bank": bank, "decision_date": d, "announce_time_ny": n.strftime("%H:%M"),
                    "announce_date_ny": n.date().isoformat(), "scheduled": sched, "ny_dt": n})
    cols = ["bank", "decision_date", "announce_time_ny", "announce_date_ny", "scheduled", "ny_dt"]
    return pd.DataFrame(out, columns=cols).sort_values("ny_dt").reset_index(drop=True)


EMPTY_RELEASES = pd.DataFrame({"date": pd.Series([], dtype=str), "release": pd.Series([], dtype=str),
                               "ny_dt": pd.Series([], dtype=object)})
NO_HOLIDAYS = {"eur": set(), "gbp": set(), "jpy": set()}


def setup(start, end, rows, pair="EURUSD", no_fixing=(), holidays=None, releases=EMPTY_RELEASES):
    m = meetings_df(rows)
    clock = clock_for(start, end)
    w = W.build_windows(pair, "bgnl", daily_for(start, end, no_fixing), m, releases, holidays or NO_HOLIDAYS, clock)
    return m, w, clock


def window_of(m, w, bank):
    ann = m[m["bank"] == bank]["ny_dt"].iloc[0]
    return ann, W.window_for(ann, w)


def test_ecb_before_july_2022_uses_wednesday_window():
    m, w, _ = setup("2019-01-21", "2019-01-25", [("ECB", "2019-01-24", "13:45", "Europe/Berlin", "Y")])
    ann, win = window_of(m, w, "ECB")
    assert ann.strftime("%H:%M") == "07:45"
    assert win["snap_date"] == date(2019, 1, 23)


def test_ecb_after_july_2022_uses_wednesday_window():
    m, w, _ = setup("2022-09-05", "2022-09-09", [("ECB", "2022-09-08", "14:15", "Europe/Berlin", "Y")])
    ann, win = window_of(m, w, "ECB")
    assert ann.strftime("%H:%M") == "08:15"
    assert win["snap_date"] == date(2022, 9, 7)


def test_boe_thursday_uses_wednesday_window():
    m, w, _ = setup("2019-02-04", "2019-02-08", [("BoE", "2019-02-07", "12:00", "Europe/London", "Y")])
    _, win = window_of(m, w, "BoE")
    assert win["snap_date"] == date(2019, 2, 6)


def test_boj_uses_previous_business_day_window():
    m, w, _ = setup("2019-01-21", "2019-01-25", [("BoJ", "2019-01-23", "12:00", "Asia/Tokyo", "Y")], pair="USDJPY")
    ann, win = window_of(m, w, "BoJ")
    assert ann.date() == date(2019, 1, 22) and ann.strftime("%H:%M") == "22:00"
    assert win["snap_date"] == date(2019, 1, 22) and win["tau_days"] == 1


def test_boj_monday_meeting_uses_friday_window_and_is_flagged():
    m, w, clock = setup("2020-03-09", "2020-03-20", [("BoJ", "2020-03-16", "12:00", "Asia/Tokyo", "Y")], pair="USDJPY")
    ann, win = window_of(m, w, "BoJ")
    assert win["snap_date"] == date(2020, 3, 13) and win["tau_days"] == 3
    assert W.event_flags("BoJ", ann, win, clock)["weekend_or_holiday_span"]


def test_fomc_1400_outside_clock_change_uses_same_day_window():
    m, w, clock = setup("2019-01-28", "2019-02-01", [("FOMC", "2019-01-30", "14:00", "America/New_York", "Y")])
    ann, win = window_of(m, w, "FOMC")
    assert win["snap_date"] == date(2019, 1, 30) and win["snap_time_ny"] == "13:00"
    assert not W.event_flags("FOMC", ann, win, clock)["fomc_clock_change"]


def test_fomc_1400_in_clock_change_week_is_flagged():
    m, w, clock = setup("2019-03-18", "2019-03-22", [("FOMC", "2019-03-20", "14:00", "America/New_York", "Y")])
    ann, win = window_of(m, w, "FOMC")
    assert clock[date(2019, 3, 20)] == "14:00"
    flags = W.event_flags("FOMC", ann, win, clock)
    assert flags["fomc_clock_change"]


def test_fomc_1230_is_flagged():
    m, w, clock = setup("2011-04-25", "2011-04-29", [("FOMC", "2011-04-27", "12:30", "America/New_York", "Y")])
    ann, win = window_of(m, w, "FOMC")
    assert W.event_flags("FOMC", ann, win, clock)["fomc_1230"]
    assert win is None or win["snap_date"] != date(2011, 4, 27)   # precedes the same-day 13:00 snapshot


def test_fomc_1415_in_clock_change_week_uses_same_day_window_unflagged():
    m, w, clock = setup("2008-03-17", "2008-03-21", [("FOMC", "2008-03-18", "14:15", "America/New_York", "Y")])
    ann, win = window_of(m, w, "FOMC")
    assert clock[date(2008, 3, 18)] == "14:00"
    assert win["snap_date"] == date(2008, 3, 18)
    flags = W.event_flags("FOMC", ann, win, clock)
    assert not flags["fomc_clock_change"] and not flags["fomc_1230"]


def test_wednesday_fomc_and_thursday_ecb_overlap_in_eurusd():
    rows = [("FOMC", "2019-01-30", "14:00", "America/New_York", "Y"), ("ECB", "2019-01-31", "13:45", "Europe/Berlin", "Y")]
    m, w, clock = setup("2019-01-28", "2019-02-01", rows)
    f_ann, f_win = window_of(m, w, "FOMC")
    e_ann, e_win = window_of(m, w, "ECB")
    assert f_win["snap_date"] == e_win["snap_date"] == date(2019, 1, 30)
    assert W.event_flags("FOMC", f_ann, f_win, clock).get("overlap_ECB")
    assert W.event_flags("ECB", e_ann, e_win, clock).get("overlap_FOMC")


def test_day_before_us_holiday_gets_next_fixing_as_expiry():
    # Thanksgiving 2019: no fixing on Thursday 28 November in this example
    _, w, _ = setup("2019-11-25", "2019-12-03", [], no_fixing=["2019-11-28"])
    row = w[w["snap_date"] == date(2019, 11, 27)].iloc[0]
    assert row["expiry_date"] == date(2019, 11, 29) and row["tau_days"] == 2
    assert not row["clean"]


def test_uk_bank_holiday_expiry_flagged_for_gbpusd_only():
    hol = {"eur": set(), "gbp": {date(2019, 8, 26)}, "jpy": set()}
    for pair, expected in (("GBPUSD", True), ("EURUSD", False), ("USDJPY", False)):
        _, w, _ = setup("2019-08-19", "2019-08-30", [], pair=pair, holidays=hol)
        row = w[w["snap_date"] == date(2019, 8, 23)].iloc[0]
        assert row["expiry_date"] == date(2019, 8, 26)
        assert bool(row["foreign_holiday"]) is expected


def test_straddle_matches_worked_example():
    assert abs(W.straddle(0.08, 1 / 365) - 0.003341) < 2e-6


def test_unscheduled_action_flags_windows_inside_and_on_its_date():
    # Emergency cut at 10:00 New York on Tuesday 3 March 2020: just after Monday's window expires at 10:00
    m, w, _ = setup("2020-03-02", "2020-03-06", [("FOMC", "2020-03-03", "10:00", "America/New_York", "N")])
    flagged = set(w[w["unscheduled_in_window"]]["snap_date"])
    assert date(2020, 3, 3) in flagged          # inside Tuesday's window and on its snapshot date
    assert date(2020, 3, 2) in flagged          # its expiry date is the action's date
    assert date(2020, 3, 4) not in flagged
    assert not w[w["snap_date"] == date(2020, 3, 3)]["clean"].iloc[0]


def test_event_after_fomc_at_clock_change_snapshot_is_an_overlap():
    # 16 March 2016: FOMC 14:00 at the 14:00 clock-change snapshot; BoE 17 March 12:00 London (08:00 NY)
    rows = [("FOMC", "2016-03-16", "14:00", "America/New_York", "Y"), ("BoE", "2016-03-17", "12:00", "Europe/London", "Y")]
    m, w, clock = setup("2016-03-14", "2016-03-18", rows, pair="GBPUSD")
    ann, win = window_of(m, w, "BoE")
    assert win["snap_date"] == date(2016, 3, 16) and win["snap_time_ny"] == "14:00"
    assert W.event_flags("BoE", ann, win, clock).get("overlap_FOMC")
