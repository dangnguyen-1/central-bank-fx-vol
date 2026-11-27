"""
Trial log (roadmap 15.1, D13): every strategy variant backtested gets one row in docs/trial_log.csv.

Columns: trial_id, date_run, description, snapshot, baseline_stat, cost_multiplier, exclusions, n_trades,
mean_pnl, sharpe_per_trade. A rerun of the same variant (same description, snapshot, baseline_stat,
cost_multiplier, exclusions) replaces its row instead of adding one, so the count is the number of distinct variants.
"""

from datetime import date

import pandas as pd

import config

COLUMNS = ["trial_id", "date_run", "description", "snapshot", "baseline_stat", "cost_multiplier", "exclusions",
           "n_trades", "mean_pnl", "sharpe_per_trade"]
KEY = ["description", "snapshot", "baseline_stat", "cost_multiplier", "exclusions"]


def path():
    return config.DOCS / "trial_log.csv"


def read():
    p = path()
    if p.exists() and p.stat().st_size > 0:
        log = pd.read_csv(p, dtype=str)
        if list(log.columns) == COLUMNS:
            return log
    return pd.DataFrame(columns=COLUMNS)


def record(rows):
    """rows: dicts with description, snapshot, baseline_stat, cost_multiplier, exclusions, pnl (Series of bp)."""
    log = read()
    for r in rows:
        p = r["pnl"].dropna()
        entry = {"date_run": date.today().isoformat(), "description": r["description"], "snapshot": r["snapshot"],
                 "baseline_stat": r.get("baseline_stat", "mean"), "cost_multiplier": str(r.get("cost_multiplier", 1)),
                 "exclusions": r.get("exclusions", "D6"), "n_trades": str(len(p)),
                 "mean_pnl": f"{p.mean():.3f}" if len(p) else "",
                 "sharpe_per_trade": f"{p.mean() / p.std(ddof=1):.4f}" if len(p) > 1 else ""}
        same = (log[KEY] == pd.Series({k: entry[k] for k in KEY})).all(axis=1) if len(log) else pd.Series(dtype=bool)
        if same.any():
            entry["trial_id"] = log.loc[same, "trial_id"].iloc[0]
            log.loc[same, COLUMNS] = [entry[c] for c in COLUMNS]
        else:
            entry["trial_id"] = str(len(log) + 1)
            log = pd.concat([log, pd.DataFrame([entry])[COLUMNS]], ignore_index=True)
    log.to_csv(path(), index=False)
    return len(log)
