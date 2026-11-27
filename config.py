"""
Project-wide parameters. Values mirror docs/preregistration.md.
Changing any of them after the first commit requires an entry in docs/deviations.md.
"""

from datetime import date
from pathlib import Path

# --- Paths ---
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RAW = DATA / "raw"
RAW_WORKBOOK = RAW / "FX_Vol_Dataset.xlsx"
EXTERNAL = DATA / "external"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
OUTPUT = ROOT / "output"
FIGURES = OUTPUT / "figures"
TABLES = OUTPUT / "tables"
DOCS = ROOT / "docs"

# --- Pairs and banks ---
PAIRS = ["EURUSD", "USDJPY", "GBPUSD"]
FOREIGN_BANK = {"EURUSD": "ECB", "USDJPY": "BoJ", "GBPUSD": "BoE"}   # FOMC is measured in all three
BANKS = ["FOMC", "ECB", "BoJ", "BoE"]
HOLIDAY_CENTER = {"EURUSD": "TARGET", "GBPUSD": "England", "USDJPY": "Japan"}   # D6(f)

# --- Bloomberg tickers by workbook tab (33 tickers) ---
TENORS = ["ON", "1W", "2W", "1M"]
VOL_TICKERS = {src: {p: {t: f"{p}V{t} {src} Curncy" for t in TENORS} for p in PAIRS} for src in ["BGN", "BGNL"]}
SPOT_TICKERS = {src: {p: f"{p} {src} Curncy" for p in PAIRS} for src in ["BGN", "BGNL"]}
BFIX_TICKERS = {"EURUSD": "EUR F100 Curncy", "USDJPY": "JPY F100 Curncy", "GBPUSD": "GBP F100 Curncy"}
SHEETS = {"vol_BGN": "IV NY", "vol_BGNL": "IV LDN", "spot_BGN": "Spot NY close",
          "spot_BGNL": "Spot LDN close", "bfix": "BFIX 10AM NY"}

# --- Sample (D1, D12) ---
PULL_START = date(2006, 9, 1)
SAMPLE_START = date(2007, 6, 1)
FROZEN_END = date(2026, 11, 17)
HOLDOUT_START = date(2024, 1, 1)

# --- Time conventions (D4) and the Friday test (roadmap 9.6) ---
TAU_CALENDAR = 1 / 365
TAU_BUSINESS = 1 / 252
FRIDAY_RATIO_CALENDAR_BELOW = 0.75
FRIDAY_RATIO_BUSINESS_FROM = 0.85

# --- Baseline (D7) ---
BASELINE_LOOKBACK_BDAYS = 60
BASELINE_MIN_CLEAN_DAYS = 20

# --- Periods (roadmap 13.2) ---
PERIODS = {
    "P1": (date(2007, 6, 1), date(2009, 12, 31)),
    "P2": (date(2010, 1, 1), date(2015, 12, 31)),
    "P3": (date(2016, 1, 1), date(2021, 12, 31)),
    "P4": (date(2022, 1, 1), date(2023, 12, 31)),
    "Holdout": (date(2024, 1, 1), FROZEN_END),
}

# --- Inference and luck checks (D14, roadmap 15.3) ---
BOOTSTRAP_RUNS = 10_000
PLACEBO_RUNS = 1_000
PLACEBO_WINDOW_BDAYS = 60
ALPHA = 0.05
RANDOM_SEED = 42

# --- Primary time convention (set by src/friday_test.py on 2026-11-27: median ratio 0.612) ---
PRIMARY_TAU = "cal"   # "cal" = 1/365 per calendar day; "bus" = 1/252 per business day
