"""
Reproduce every result from the raw data, in order.

Usage, from the repo root (Bloomberg workbook at data/raw/FX_Vol_Dataset.xlsx):
    python run_all.py

Uses the committed calendars in data/external/ (built by src.calendars_fomc, _ecb, _boe, _boj and _us from official
websites and saved pages; rerun those separately only to rebuild the calendars). The holdout (src.holdout) is not
run: D12 allows one run, recorded in docs/holdout_run.txt.
"""

import subprocess
import sys

STEPS = [
    ["-m", "pytest", "-q"],              # timing unit tests (roadmap 10.4) must pass first
    ["-m", "src.calendars_combine"],     # meetings.csv, holidays, London snapshot clock
    ["-m", "src.clean"],                 # Phase 1/3: load and check the workbook
    ["-m", "src.windows"],               # Phase 4: option windows (needed by the outlier review)
    ["-m", "src.outliers"],              # Phase 3: outlier review
    ["-m", "src.windows"],               # windows rebuilt from the reviewed data
    ["-m", "src.friday_test"],           # time-convention test (decided calendar days; config.PRIMARY_TAU)
    ["-m", "src.events"],                # Phase 4: event dataset and counts
    ["-m", "src.explore"],               # Phase 5
    ["-m", "src.main_tests"],            # Phase 6
    ["-m", "src.q3_groups"],             # Phase 7
    ["-m", "src.trading"],               # Phase 8
    ["-m", "src.luck"],                  # Phase 9
    ["-m", "src.robustness"],            # Phase 10
]

for step in STEPS:
    print(f"\n=== {' '.join(step[1:])} ===", flush=True)
    result = subprocess.run([sys.executable, *step])
    if result.returncode != 0:
        sys.exit(f"{' '.join(step[1:])} failed (exit code {result.returncode}); stopping.")
print("\nAll steps completed. Results in output/tables and output/figures.")
