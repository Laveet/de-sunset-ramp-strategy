# Key findings — running notes for the final deck

## Project 1: Day-ahead sunset ramp (branch `master`, tag `v1.0-day-ahead`)

**Data problems found and fixed**
- Schema drift: `load_mw` / `total_load_mw` / `total_load` were the same measurement from
  different ETL generations. Using the obvious name gave **19% coverage**, no error raised.
- 5,088 duplicate timestamps out of 7,957 price rows. **337 had conflicting values**
  (e.g. €74.17 vs €131.94 same interval) — still unresolved.
- Hourly → 15-min MTU transition mid-dataset. A fixed completeness filter would have
  silently deleted every pre-2025 day.
- 12–16 missing intervals; `diff(4)` across a gap silently overstates ramp rates.

**Modelling**
- v1: **100% test accuracy, worthless** — chronological split separated winter from summer,
  test set was one class, confusion matrix `[[91]]`.
- Fix: predict the *anomaly* (spread minus 30-day trailing median), not the level.
- Walk-forward, 5 folds: **AUC 0.746** pooled OOS (folds 0.606–0.785),
  **Brier 0.1975** vs 0.2308 base rate.
- Probability buckets monotonic: mean anomaly **−23.8 → +66.7**, win rate **24% → 86%**,
  stop-hit rate **72% → 14%**.
- Sunrise window **dropped**: correct sign only 43.1%, mean +4.88 (hypothesis said negative).

**Risk finding**
- The €4 stop loss **cannot execute** in a day-ahead auction — one clearing, no exit venue.
- Stop-based sizing claims 2% risk, delivers up to **−6.9%** on the observed worst day.
- Tail-based sizing (95% VaR, −€23.63/MWh) → 846 MWh, worst day **−2.9%**.
- Risk-budget breaches: **14.3%** (stop-based) vs **6.3%** (tail-based).

**Honesty**
- Headline +241% is **not** a profit estimate. Baseline is a 30-day median, not the market's
  expectation, so measured "surprise" is inflated.
- Drift decomposition: **€4.13 drift vs €41.13 selection premium** — 9% artefact, 91% model.

---

## Project 2: Imbalance risk (branch `feature/imbalance-risk`)

**Data**
- reBAP from netztransparenz: **90,044 intervals, 2024-01-01 → 2026-07-26, zero gaps,
  zero duplicates**.
- DST repeated hour encoded `02A`/`02B` — breaks standard parsers, decoded via `Zeitzone`.
- ENTSO-E day-ahead forecasts verified **genuine, not revised**: MAE 629 MW (~2% of capacity).

**reBAP distribution — why this is a risk project**
- median **92.99**, mean 91.53, std 207.95
- min **−6,642.76**, max **14,999.99** (regulatory cap)
- **excess kurtosis 1,471** (normal = 0, equities ≈ 5–10), skew 25.16
- 14.8% negative; 0.72% of intervals exceed ±500
- Volatility regime shift: 2024 std **282.7** → 2025 std **139.3**
- ⇒ standard deviation is meaningless; all risk measures must be quantile-based

**Imbalance spread (reBAP − day-ahead)**
- median **−1.41**, mean +4.24 — essentially symmetric, **no structural drift**
- 49.2% positive / 50.8% negative
- p5 **−112.90**, p95 **+113.91**, p0.1 −567.94, p99.9 +1,639.62

**Mechanism confirmed — decile table (perfectly monotonic)**

| decile | median error (MW) | median spread | % positive |
|---|---|---|---|
| 0 | −5,765 | **−26.86** | 32% |
| 3 | −1,329 | −8.25 | 45% |
| 5 | +242 | +1.81 | 51% |
| 7 | +1,995 | +9.06 | 55% |
| 9 | +5,798 | **+36.80** | 69% |

- €64/MWh swing across deciles; no reversals
- Spearman: `err_renewable` **−0.264**, `err_residual` **+0.233**, `err_solar` −0.187,
  `err_load` +0.094 — all signs match the physics
- **Renewable error beats residual load error** — demand error is mostly noise

**The central risk insight**
- Conditioning improves the median but **does not remove the tail**:
  worst-5%-short → median **+43.8**, but p05 **−101.5**, worst **−6,519.7**
- Worst 1% has *lower mean* (34.7) than worst 5% (51.3) despite higher median —
  extremes bring bigger surprises in **both** directions
- At 96 intervals/day, "1-in-20" happens ~**5 times per day**, "1-in-100" ~**once per day**.
  These are not rare events.

> **Headline for the deck:** predicting direction well does not protect you from magnitude.

**Trading rule**
| Prediction | System | Spread | Action |
|---|---|---|---|
| renewables under-produce | short | positive | BUY day-ahead |
| renewables over-produce | long | negative | SELL day-ahead |
| error near zero | balanced | ≈ 0 | no trade |

### Direction prediction — NEGATIVE RESULT (notebook 09)

Kept in the project rather than hidden. This is a finding, not a failure.

- Leakage audit **clean**: every causal feature scored |spearman| < 0.06, versus the
  contemporaneous error's +0.233. No information from after the deadline.
- Forecast error itself is **slightly** predictable: pooled OOS **R² 0.033**, corr 0.203.
- **Direction is not:** AUC **0.533**, accuracy 52.4% vs 52.1% baseline,
  Brier **0.2495 vs 0.2496** — no better than repeating the base rate.
- **6 of 7** threshold models failed to beat their Brier baseline.
- Apparent €8.66 median separation between confidence groups is a **trap**:
  bucket (0.35, 0.45] has median −7.50 but mean −1.48. Small frequent wins,
  rare enormous losses — negative skew, not edge.
- Top coefficients were all *forecast levels* (`fc_renewable_share` −0.312,
  `fc_wind` +0.258), i.e. a structural relationship every participant can see.
  The lagged-error hypothesis barely registered.

> **Conclusion:** the mechanism is real (notebook 08) but not forecastable in advance
> with these features. Target changed from direction to **risk magnitude**.

### Framing note — trader vs producer

Both descriptions reduce to the **same expression**:

```
trader   : buy Q MWh day-ahead, hold surplus to delivery
           result = Q × (reBAP − DA)

producer : nominate forecast F, actual A settles the difference
           revenue       = F × DA + (A − F) × reBAP
           perfect world = A × DA
           difference    = (A − F) × (reBAP − DA)

both     = quantity × spread
```

The only difference is **who sets the quantity**:

| | quantity |
|---|---|
| trader | **chosen** — needs *direction* prediction → AUC 0.533, does not work |
| producer | **imposed** — needs *risk magnitude* prediction → AUC 0.641, works |

The producer framing is therefore used, not as a stylistic preference but because it is
the version the results support. It is also what Direktvermarktung actually is.
