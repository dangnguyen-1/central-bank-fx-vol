# What Do FX Options Charge for Central Bank Meetings?

**Event volatility premia for the Fed, ECB, Bank of Japan and Bank of England in EURUSD, USDJPY and GBPUSD overnight options, 2007–2026, with a trading test.**

On the eve of a central bank meeting, overnight FX options price how much the exchange rate is expected to move. This project measures that price against the move that follows, for four central banks with identical methods, and tests whether selling meeting insurance pays. It is pre-registered: every analysis choice was committed before any result was computed, and the last three years were kept aside as a holdout and tested once.

Full write-up: **[docs/report.md](docs/report.md)**

## Main findings

| Question | Result |
|---|---|
| Do options price central bank meetings? | Yes, all four: implied variance on meeting windows exceeds ordinary days by 0.7 to 1.6 days' worth, significant for every bank and pair |
| Is Fed meeting insurance overpriced (the benchmark)? | No. The typical FOMC meeting is overpriced, but rare large surprises (2009 QE, the 2013 taper signal, the 2022 hikes) make the mean premium negative |
| Is it overpriced for the other banks? | For the **ECB, yes**: +0.89 ordinary days, significantly above the Fed's in the same pair, placebo p < 0.001, robust in 3 of 4 checks, and **confirmed in the 2024–2026 holdout**. BoJ and BoE: no reliable evidence |
| Does selling meeting straddles pay? | Not overall (−2.3 bp per trade at the bid, strongly negative skew). It pays for the ECB and BoJ and loses for the FOMC |

106 strategy variants were backtested (92 on the main sample, 14 on the holdout); all are listed in [docs/trial_log.csv](docs/trial_log.csv).

## How it was done

- **Pre-registered:** [docs/preregistration.md](docs/preregistration.md), committed before analysis. Every later change, with date and reason, is in [docs/deviations.md](docs/deviations.md), including the investigation when the Fed benchmark failed and a correction found while reviewing tail losses.
- **Calendars built from official sources:** every FOMC, ECB, BoE and BoJ meeting since 2007 (800 announcements), US payroll and CPI dates from the BLS, and foreign holidays. Scripts in `src/calendars_*.py`; notes in [docs/data_log.md](docs/data_log.md).
- **Timing tested:** each announcement is assigned to the option window that captures it, with 15 unit tests for the edge cases (clock-change weeks, BoJ announcements in the New York evening, holidays, overlaps).
- **Time convention measured, not assumed:** a pre-registered test of Friday overnight vols (ratio 0.61) showed Bloomberg quotes them on a calendar-day basis.
- **Luck checks:** event and year bootstraps, a same-weekday placebo test, four robustness checks, and a one-time holdout.

## Data

Bloomberg data is **not included** (it cannot be redistributed). To reproduce, pull these 33 tickers from 2006-09-01 into one workbook, `data/raw/FX_Vol_Dataset.xlsx`, with one tab per group:

| Tab | Tickers | Fields |
|---|---|---|
| IV LDN | `EURUSDV{ON,1W,2W,1M} BGNL Curncy`, same for `USDJPYV…`, `GBPUSDV…` (12) | PX_LAST, PX_BID, PX_ASK |
| IV NY | the same 12 with `BGN` | PX_LAST, PX_BID, PX_ASK |
| Spot LDN close | `EURUSD BGNL Curncy`, `USDJPY BGNL Curncy`, `GBPUSD BGNL Curncy` | PX_LAST |
| Spot NY close | the same 3 with `BGN` | PX_LAST, PX_OPEN, PX_HIGH, PX_LOW |
| BFIX 10AM NY | `EUR F100 Curncy`, `JPY F100 Curncy`, `GBP F100 Curncy` | PX_LAST |

Each tab holds one block of columns per ticker: the date, then its fields. The calendars (`data/external/`) are built from public sources and are included.

## Running it

Requires Python 3.11+.

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

`run_all.py` runs the unit tests, then every phase in order (cleaning, windows, outlier review, time-convention test, event dataset, exploratory analysis, main tests, Q3, trading, luck checks, robustness), and stops at the first failure. It uses the committed calendars; the calendar scripts can be rerun separately. The holdout is not rerun (it was run once; see `docs/holdout_run.txt`).

## Repository layout

```
config.py          all parameters, matching the pre-registration
run_all.py         reproduces every result
src/               calendars, cleaning, windows, events, analysis, trading, luck checks, robustness, holdout
tests/             timing unit tests (pytest)
data/external/     meeting calendars, US releases, holidays (public sources, committed)
data/raw/          Bloomberg workbook and saved source pages (not committed)
data/interim/      cleaned daily data (not committed)
data/processed/    windows and event datasets (not committed; Bloomberg-derived)
output/tables/     result tables
output/figures/    figures
docs/              pre-registration, deviations, data log, data dictionary, trial log, report
```
