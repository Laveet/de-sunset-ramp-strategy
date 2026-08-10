# German Power Market Research

Two investigations into the German day-ahead and imbalance markets (DE/LU), built on
public ENTSO-E and netztransparenz data.

**Part 1 — Sunset ramp.** When the sun sets, solar output collapses, gas plants fill the
gap, and prices climb. Can that daily pattern be forecast before the auction prices it?

**Part 2 — Imbalance risk.** A renewable portfolio never matches its forecast, and the
difference settles at a penalty price. Can that exposure be 
predicted, and is prediction
worth anything against simply hedging?

The two parts share a data pipeline and a methodology. Read in order, they trace one line:
each attempt removed a layer of self-deception from the one before it.

---

## Repository layout

```
sunset_ramp-notebooks/        Part 1  — notebooks 01 to 06
imbalance risk-notebooks/     Part 2  — notebooks 07 to 13
14_conclusions.ipynb          both parts, collected
scripts/
  00_verify_data_sources.py   pre-flight check on data availability and vintage
  build_decks.py              regenerates the presentation decks
presentations/                two decks, one per part
figures/                      saved charts, written by the notebooks
data/                         intermediate parquet and config (gitignored)
FINDINGS.md                   running record of every result and every mistake
```

---

## Part 1 — Sunset ramp

| notebook | what it does |
|---|---|
| `01_data_exploration` | Opens the lakehouse, checks schema, resolution, gaps and duplicates. Establishes what the data actually contains before anything is assumed. |
| `02_feature_engineering` | Fixes two silent data problems, then builds two features: time-of-day window, and rate of change in residual load. |
| `03_ramp_detection` | Reframes the trade, removes seasonality from the target, and fits a classifier under walk-forward validation. |
| `04_decision_engine` | Turns the forecast into a position — entry rule, direction, size, risk attribution. |
| `05_backtest` | Stress-tests the result rather than reporting it: edge decay, concentration, bootstrapped drawdown. |
| `06_visualization` | Eight charts, each tied to a decision. |

**Workflow**

```
lakehouse (prices, generation, load)
        ↓
clean          dedupe overlapping writes, reconcile drifted column names,
               normalise to a complete 15-minute grid in local time
        ↓
features       time-of-day window + residual load ramp rate
        ↓
target         daily ramp spread, expressed as a deviation from its own
               30-day trailing norm so the season cannot be inferred
        ↓
model          logistic regression, five expanding walk-forward folds,
               only out-of-sample predictions written to disk
        ↓
decide         entry threshold, direction, position size
        ↓
stress         edge haircut sweep, trade concentration, bootstrap
```

**Points worth knowing**

- The trade is reframed early. A day-ahead auction prices all 24 hours of a delivery day
  in one clearing, so the ramp cannot be traded intraday-style. The strategy becomes a
  forecast made **before gate closure**.
- Every feature is lagged to information published before the decision point. One feature
  that violated this was built deliberately, to measure how much apparent signal a leak
  manufactures.
- Position sizing is quantile-based. Standard deviation is not used anywhere.

---

## Part 2 — Imbalance risk

| notebook | what it does |
|---|---|
| `07_fetch_forecasts` | Downloads day-ahead wind, solar and load forecasts and verifies they are the originally published values, not later revisions. |
| `08_rebap_and_spread` | Loads reBAP, joins it to day-ahead prices, and builds the spread that everything else depends on. |
| `09_prediction` | Attempts to predict the direction of the spread using only pre-deadline information. |
| `10_risk_prediction` | Changes the target to volatility after direction fails. |
| `10b_cost_prediction` | Changes the target again, to cost, after volatility proves to be the wrong quantity. |
| `11_decision_engine` | Calibrates the probabilities, models a portfolio, and builds a hedge-or-accept rule. |
| `12_policy_comparison` | Compares four hedging policies on the shape of the outcome distribution, not on totals. |
| `13_visualization` | Seven charts. |

**Workflow**

```
ENTSO-E forecasts  +  netztransparenz reBAP  +  existing lakehouse
        ↓
join           one 15-minute panel: forecast, actual, day-ahead price, reBAP
               (includes decoding the 02A / 02B clock-change convention)
        ↓
confirm        does forecast error actually move the price?
               tested with deciles before any model is built
        ↓
predict        three targets in sequence, each chosen because the previous
               one failed for a stated reason:
                 direction   → no skill
                 volatility  → works, wrong quantity
                 cost        → the quantity the decision depends on
        ↓
decide         hedge or accept, sized against a measured loss quantile
        ↓
compare        four policies judged on VaR, CVaR and worst case
```

**Points worth knowing**

- The exposure is treated as **imposed rather than chosen**. A trader's position and a
  producer's forecast error give the same expression — `quantity × spread` — but only the
  producer has the exposure whether they want it or not. Since direction proved
  unpredictable, that is the version the evidence supports.
- reBAP is extremely fat-tailed. Every risk measure in this part is a quantile;
  standard deviation would describe a distribution that does not exist.
- Lags are deliberately conservative: two days for measured quantities, four for anything
  derived from reBAP, which settles late.

---

## Methodology, common to both parts

**Walk-forward validation.** Five expanding folds, training data always preceding test
data. A single split was tried first and produced a model that scored 100% and knew
nothing — the split had separated winter from summer.

**Out-of-sample isolation.** Only out-of-sample rows are written to disk, so a later
notebook cannot accidentally evaluate on days the model was fitted to.

**Leakage audits.** Features are checked against a stated benchmark before being trusted.
Anything scoring near a contemporaneous measurement is treated as suspect.

**Calibration before sizing.** A model can rank correctly while its probabilities are
untrue. Ranking is enough to choose what to trade; sizing needs the odds to be honest, so
they are checked separately.

**Diagnostics before conclusions.** Ten separate errors were found across the two parts.
None raised an exception; each would have produced a confident and wrong answer. They are
listed in `FINDINGS.md` and kept in the notebooks rather than tidied away.

---

## Setup

```bash
python -m venv myvenv
myvenv\Scripts\activate          # Windows
pip install -r requirements.txt
jupyter lab
```

Create a `.env` file in the project root:

```
ENTSOE_API_KEY=your-key-here
```

**Data.** The notebooks expect an ENTSO-E lakehouse at `../lakehouse`, partitioned as
`{dataset}/zone=DE_LU/year=YYYY/month=MM/*.parquet`, containing `day_ahead_prices`,
`generation` and `total_load`. reBAP is downloaded manually from netztransparenz.de into
`data/raw/rebap/`. Neither is included in this repository.

**Run order.** Part 1: notebooks 01 → 06. Part 2: `scripts/00_verify_data_sources.py`,
then 07 → 13. Then `14_conclusions`. Each stage writes what the next one reads.

---

## Presentations

Two decks in `presentations/`, one per part, covering the question, the data, the method
and the outcome. Regenerate with:

```bash
python scripts/build_decks.py
```

---

## Disclaimer

Research and educational work. Not investment advice, and not a validated trading
strategy — the conclusions notebook states plainly what was and was not established.
