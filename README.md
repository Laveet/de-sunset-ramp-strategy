# German Power Ramp Trading System

A day-ahead trading strategy for the German power market (DE_LU), built around the evening solar ramp.

When the sun sets, solar generation collapses, gas plants have to fill the gap, and prices climb. This project asks whether you can predict — before the day-ahead auction closes — when tomorrow's evening ramp will be **steeper than normal**, and whether that prediction is worth trading on.

**Short answer: the forecasting works. Whether it makes money is not established, and the notebooks explain why.**

---

## What this project actually demonstrates

Most of the effort here went into finding out why the first three versions were wrong. That process is the point, and it's documented rather than tidied away:

- **A model that scored 100% accuracy and was worthless.** The train/test split accidentally separated winter from summer, so every test day was a "yes." The fix was to predict how much a day beats its *own recent normal*, not the raw price gap.
- **A feature that used data from the future.** Yesterday's evening ramp happens *after* the noon bidding deadline, so it can't be used. I built the broken version deliberately to measure how much fake signal a leak manufactures — it scored as the best predictor in the set.
- **A stop loss that cannot execute.** A day-ahead auction clears once, then the position runs to delivery. There is no price path to stop out against. Sizing against a €4 stop claims 2% risk while permitting losses roughly ten times larger.
- **Three columns holding the same measurement.** Different generations of the data pipeline wrote load data under `load_mw`, `total_load_mw` and `total_load`. Picking the obvious name silently gives you 19% coverage and no error.
- **A market structure change mid-dataset.** Germany moved from hourly to 15-minute settlement partway through. A fixed completeness filter would have deleted two years of data without warning.

---

## The strategy

**Decision point:** day D−1, before the 12:00 gate closure.

**Position:** a cash-settled hour spread — long the 19:00 hour, short the 17:00 hour. The short leg hedges out the day's overall price level, leaving a bet purely on the *shape* of the evening.

**Signal:** two features only — time of day, and how fast residual load (demand minus renewables) is changing. Deliberately simple; the focus is trading and risk logic, not model complexity.

**Target:** how far the evening price gap exceeds its own 30-day trailing normal. This is also the per-MWh P&L, which keeps the model and the money consistent.

**Risk:** €1m capital, 2% per trade, position sized against a measured 1-in-20 bad day rather than a stop that cannot fire.

---

## Results

Walk-forward validated across five expanding folds, 650 out-of-sample days:

| metric | value |
|---|---|
| AUC (pooled out-of-sample) | 0.746 |
| Brier score | 0.1975 (vs 0.2308 base rate) |
| Trades | 63 |
| Win rate | 81% |

Predicted probability tracks realised profit monotonically — mean outcome rises from −23.8 €/MWh in the lowest bucket to +66.7 in the highest, while the loss rate falls from 72% to 14%.

### Why the headline return is not a profit forecast

The backtest returns +241%. **Do not believe it**, and the notebooks say so repeatedly.

The strategy measures "surprise" as *the gap between today's spread and a 30-day trailing average*. But a real market quote already contains tomorrow's weather forecast; a 30-day average contains none of it. So most of what the model correctly predicts, the market predicted too — and already priced.

Step 5 is built entirely around this problem. Rather than guessing how much of the edge is real, it sweeps the whole range and finds the **breakeven point** where the strategy stops working, along with concentration checks and bootstrapped drawdowns.

---

## What would make this real

1. **Actual ENTSO-E day-ahead forecasts**, so "surprise" means genuine forecast error rather than deviation from a lagging average. This single change would resolve most of the uncertainty above.
2. **Intraday prices** — which would make the stop loss executable, and is also where this trade naturally belongs.
3. **Confidence-scaled position sizing.** The model produces calibrated probabilities that are currently used only as an on/off switch.

---

## Known limitations

- The evening ramp signal measures ramp *size*, not ramp *surprise* — related, but not the same thing.
- Seasonal adjustment is incomplete: a trailing median tracks level but not trend, so spring (fast-growing solar) still looks unusually good.
- 337 timestamps had conflicting prices across source files. We keep the most recently written version; that assumption is unverified and affects ~12% of the exploration window.
- The sunrise window was tested and dropped — it had the expected sign only 43% of the time. Morning demand outruns solar outside high summer.

---

## Notebooks

| file | what it does |
|---|---|
| `01_data_exploration.ipynb` | Schema, quality checks, duplicate diagnosis |
| `02_feature_engineering.ipynb` | Fixes schema drift and gaps, builds the two features |
| `03_ramp_detection.ipynb` | Daily events, seasonal detrending, walk-forward validation |
| `04_decision_engine.ipynb` | Position sizing, entry rules, the stop-loss problem |
| `05_backtest.ipynb` | Stress testing — edge decay, concentration, bootstrapped drawdown |
| `06_visualization.ipynb` | Eight charts, each tied to a decision |

Run them in order. Each writes to `data/` for the next.

---

## Setup

```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
jupyter lab
```

**Data:** notebooks expect an ENTSO-E lakehouse at `../lakehouse`, partitioned as
`{dataset}/zone=DE_LU/year=YYYY/month=MM/*.parquet` with `day_ahead_prices`,
`generation` and `total_load`. Not included in this repo.

---

## Disclaimer

Research and educational project. Not investment advice, and not a validated trading strategy — see the limitations above.
