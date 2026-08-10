"""
Phase 0 — Verify the data sources before building anything.

Answers three questions:
  1. Does ENTSO-E serve day-ahead forecasts (wind, solar, load) for DE_LU, 2024-2026?
  2. Are those forecasts the ORIGINALLY PUBLISHED version, or later revisions?
  3. Do we have reBAP imbalance prices, and at what resolution?

Nothing gets built until these are answered. A "no" on question 2 in particular
would contaminate every result downstream, exactly like the lookahead problems
we found in the day-ahead project.

Run:
    myvenv\\Scripts\\activate
    python scripts/00_verify_data_sources.py

Requires ENTSOE_API_KEY in a .env file at the project root:
    ENTSOE_API_KEY=your-key-here
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TZ = "Europe/Berlin"
ZONE = "DE_LU"

# Probe windows: one recent, one older, to check history depth
PROBES = [
    ("recent", "20260701", "20260705"),
    ("2025", "20250601", "20250605"),
    ("2024 start", "20240115", "20240119"),
]


def header(txt: str) -> None:
    print(f"\n{'=' * 70}\n{txt}\n{'=' * 70}")


# --------------------------------------------------------------------------
# 1. Environment
# --------------------------------------------------------------------------
header("1. ENVIRONMENT")

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    print("  .env loaded" if (ROOT / ".env").exists() else "  WARNING: no .env file found")
except ImportError:
    print("  python-dotenv not installed -- relying on shell environment")

API_KEY = os.getenv("ENTSOE_API_KEY")
if not API_KEY:
    print("\n  ERROR: ENTSOE_API_KEY not set.")
    print(f"  Create {ROOT / '.env'} containing:")
    print("      ENTSOE_API_KEY=your-key-here")
    sys.exit(1)
print(f"  API key found ({len(API_KEY)} chars)")

try:
    from entsoe import EntsoePandasClient
    import entsoe
    print(f"  entsoe-py version: {getattr(entsoe, '__version__', 'unknown')}")
except ImportError:
    print("  ERROR: entsoe-py not installed. pip install entsoe-py")
    sys.exit(1)

client = EntsoePandasClient(api_key=API_KEY)


# --------------------------------------------------------------------------
# 2. Which forecast methods does this version expose?
# --------------------------------------------------------------------------
header("2. AVAILABLE FORECAST METHODS")

wanted = [
    "query_wind_and_solar_forecast",   # day-ahead wind + solar forecast
    "query_load_forecast",             # day-ahead load forecast
    "query_load_and_forecast",         # some versions combine actual + forecast
    "query_generation_forecast",       # total generation forecast
    "query_day_ahead_prices",
    "query_load",
    "query_generation",
    "query_imbalance_prices",          # long shot -- would save us the reBAP download
    "query_imbalance_volumes",
]
available = []
for m in wanted:
    ok = hasattr(client, m)
    print(f"  {'OK ' if ok else '-- '} {m}")
    if ok:
        available.append(m)


# --------------------------------------------------------------------------
# 3. Can we actually pull forecasts, and how far back?
# --------------------------------------------------------------------------
header("3. FORECAST AVAILABILITY AND HISTORY DEPTH")

results = {}


def probe(label: str, fn, start: str, end: str):
    """Try one query, report shape and columns, never raise."""
    key = f"{fn.__name__} [{label}]"
    try:
        s = pd.Timestamp(start, tz=TZ)
        e = pd.Timestamp(end, tz=TZ)
        out = fn(ZONE, start=s, end=e)
        if isinstance(out, pd.Series):
            out = out.to_frame(name="value")
        n = len(out)
        freq = None
        if n > 1:
            deltas = pd.Series(out.index).diff().dropna()
            if len(deltas):
                freq = deltas.mode().iloc[0]
        print(f"  OK  {key}")
        print(f"      rows={n}  resolution={freq}")
        print(f"      columns={list(out.columns)[:6]}")
        print(f"      range={out.index.min()} -> {out.index.max()}")
        results[key] = out
        return out
    except Exception as exc:
        print(f"  FAIL {key}")
        print(f"      {type(exc).__name__}: {str(exc)[:160]}")
        return None


for label, start, end in PROBES:
    print(f"\n--- probe window: {label} ({start} to {end}) ---")
    if "query_wind_and_solar_forecast" in available:
        probe(label, client.query_wind_and_solar_forecast, start, end)
    if "query_load_forecast" in available:
        probe(label, client.query_load_forecast, start, end)
    elif "query_load_and_forecast" in available:
        probe(label, client.query_load_and_forecast, start, end)


# --------------------------------------------------------------------------
# 4. THE CRITICAL CHECK — forecast vintage
# --------------------------------------------------------------------------
header("4. FORECAST VINTAGE -- is this what was published AT THE TIME?")

print("""
  Why this matters more than anything else here:

  A 'day-ahead forecast' should be what the TSOs published the day before
  delivery. If ENTSO-E instead returns a LATER REVISION -- corrected once
  actuals were known -- then our 'forecast error' contains information that
  nobody had at decision time.

  That is lookahead. It would make the model look excellent in backtest and
  lose money live. Exactly the trap we already hit twice in the day-ahead
  project (the seasonal split, and the D-1 sunset ramp feature).

  Two indirect tests below. Neither is conclusive on its own, but together
  they are usually enough.
""")

fc = results.get("query_wind_and_solar_forecast [recent]")
if fc is not None and len(fc):
    print("  TEST A -- does the forecast differ from the actual?")
    print("  A forecast that matches actuals suspiciously well has been revised.\n")
    try:
        s = pd.Timestamp(PROBES[0][1], tz=TZ)
        e = pd.Timestamp(PROBES[0][2], tz=TZ)
        actual = client.query_generation(ZONE, start=s, end=e, psr_type=None)

        solar_fc = [c for c in fc.columns if "Solar" in str(c)]
        if solar_fc:
            f = fc[solar_fc[0]].resample("1h").mean()
            act_cols = [c for c in actual.columns if "Solar" in str(c)]
            if act_cols:
                a = actual[act_cols[0]]
                if isinstance(a, pd.DataFrame):
                    a = a.iloc[:, 0]
                a = a.resample("1h").mean()
                joined = pd.DataFrame({"forecast": f, "actual": a}).dropna()
                if len(joined) > 10:
                    err = joined["actual"] - joined["forecast"]
                    corr = joined["forecast"].corr(joined["actual"])
                    print(f"      n={len(joined)}  correlation={corr:.4f}")
                    print(f"      mean error={err.mean():+.1f} MW   std={err.std():.1f} MW")
                    print(f"      mean |error|={err.abs().mean():.1f} MW")
                    if corr > 0.999 or err.abs().mean() < 1:
                        print("\n      >>> SUSPICIOUS: forecast is near-identical to actual.")
                        print("      >>> Likely a revised series. DO NOT build on this.")
                    else:
                        print("\n      >>> Looks like a genuine forecast (real error present).")
                else:
                    print("      not enough overlapping rows to judge")
        else:
            print("      no solar column found in forecast output")
    except Exception as exc:
        print(f"      could not run test: {type(exc).__name__}: {str(exc)[:160]}")

print("""
  TEST B -- manual, do this once:
      Note today's forecast for a delivery day 2 days from now.
      Re-pull the same delivery day AFTER it has passed.
      If the numbers changed, ENTSO-E is serving revisions and we must
      capture forecasts live going forward rather than trusting history.
""")


# --------------------------------------------------------------------------
# 5. reBAP
# --------------------------------------------------------------------------
header("5. reBAP IMBALANCE PRICES")

if "query_imbalance_prices" in available:
    print("  entsoe-py exposes query_imbalance_prices -- trying it:\n")
    probe("recent", client.query_imbalance_prices, PROBES[0][1], PROBES[0][2])
else:
    print("  entsoe-py has no imbalance price method in this version.")

print("""
  Primary source is netztransparenz.de (published by the four German TSOs):

      https://www.netztransparenz.de  ->  Regelenergie / Bilanzkreisabrechnung
      Look for: reBAP (regelzonenuebergreifender einheitlicher Bilanzausgleichsenergiepreis)

  What to check when you get there:
      - resolution: should be 15-minute
      - history: we need 2024-01 through 2026-08
      - format: likely German CSV, so sep=';' decimal=',' thousands='.'

  Drop whatever you download into:  data/raw/rebap/
  and the Phase 1 script will normalise it.
""")

(ROOT / "data" / "raw" / "rebap").mkdir(parents=True, exist_ok=True)
print(f"  Created: {(ROOT / 'data' / 'raw' / 'rebap')}")


# --------------------------------------------------------------------------
# 6. Verdict
# --------------------------------------------------------------------------
header("6. VERDICT")

got_forecast = any(k.startswith("query_wind_and_solar_forecast") for k in results)
got_load_fc = any("load" in k.lower() for k in results)

print(f"  wind/solar forecast reachable : {'YES' if got_forecast else 'NO'}")
print(f"  load forecast reachable       : {'YES' if got_load_fc else 'NO'}")
print(f"  earliest window that worked   : "
      f"{min((k.split('[')[1].rstrip(']') for k in results), default='none')}")

print("""
  Send the full output of this script back and we will decide together:

    - forecasts work + real error present  ->  proceed to Phase 1
    - forecasts are revised                ->  stop, rethink (this is fatal)
    - forecasts thin before 2025           ->  shorten the study period
    - no reBAP                             ->  we need a different price target
""")
