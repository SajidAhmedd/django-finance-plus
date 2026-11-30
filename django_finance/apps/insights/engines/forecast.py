"""
F4 - Next-month spending forecast.

Uses Holt's linear exponential smoothing (double exponential smoothing), which tracks both a
*level* and a *trend* in the monthly totals:

    level_t = alpha * y_t + (1 - alpha) * (level_{t-1} + trend_{t-1})
    trend_t = beta * (level_t - level_{t-1}) + (1 - beta) * trend_{t-1}
    forecast_{t+1} = level_t + trend_t

``alpha`` and ``beta`` are chosen by a small grid search that minimises one-step-ahead
squared error on the user's own history, so the model adapts to each user. A prediction
interval is estimated from the in-sample residuals (approximately 80%: +/- 1.28 sigma).
With fewer than 3 months of history the engine falls back to the simple average.

``backtest`` performs a rolling-origin evaluation and reports MAE for Holt's method and for the
naive "same as last month" baseline, which is used in the report (Task 8) to show measurable
improvement.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from statistics import mean, pstdev

from . import TxnRecord

ALPHAS = [0.1, 0.2, 0.3, 0.5, 0.7, 0.9]
BETAS = [0.0, 0.05, 0.1, 0.2]  # beta = 0 reduces to simple exponential smoothing
PARTIAL_MONTH_DAY = 7  # history starting after this day of the month is a partial month


@dataclass
class Forecast:
    month: str
    predicted: float
    lower: float
    upper: float
    method: str
    history: list[tuple[str, float]]


def monthly_totals(transactions: list[TxnRecord], category: str | None = None, until: date | None = None):
    totals: dict[str, float] = defaultdict(float)
    for t in transactions:
        if not t.is_spending or (category and t.category != category):
            continue
        if until and t.date >= until:
            continue
        totals[t.date.strftime("%Y-%m")] += float(t.amount)
    if not totals:
        return []
    # A history that starts mid-month gives a misleadingly small first total, which Holt's
    # method would read as a huge upward trend. Drop that partial month when we can afford to.
    keys = sorted(totals)
    first_day = min(t.date for t in transactions if t.is_spending and (not category or t.category == category))
    if len(keys) > 3 and first_day.day > PARTIAL_MONTH_DAY:
        totals.pop(keys[0])
        keys = keys[1:]
    # fill missing months with 0 so the series is continuous
    y, m = map(int, keys[0].split("-"))
    end = keys[-1]
    out = []
    while True:
        k = f"{y:04d}-{m:02d}"
        out.append((k, round(totals.get(k, 0.0), 2)))
        if k == end:
            break
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def _holt(series: list[float], alpha: float, beta: float):
    # Initial trend = average change over the first (up to) 3 steps, which is far less
    # sensitive to one noisy month than series[1] - series[0].
    k = min(3, len(series) - 1)
    level, trend = series[0], (series[k] - series[0]) / k
    errors = []
    for y in series[1:]:
        pred = level + trend
        errors.append(y - pred)
        prev = level
        level = alpha * y + (1 - alpha) * (level + trend)
        trend = beta * (level - prev) + (1 - beta) * trend
    return level + trend, errors


def holt_forecast(series: list[float]):
    best = None
    for a in ALPHAS:
        for b in BETAS:
            pred, errs = _holt(series, a, b)
            sse = sum(e * e for e in errs)
            if best is None or sse < best[0]:
                best = (sse, pred, errs)
    return max(0.0, best[1]), best[2]


def _next_month(key: str) -> str:
    y, m = map(int, key.split("-"))
    return f"{y + (m == 12):04d}-{(m % 12) + 1:02d}"


def forecast_next_month(transactions, category=None, until=None) -> Forecast | None:
    hist = monthly_totals(transactions, category, until)
    if not hist:
        return None
    values = [v for _, v in hist]
    nxt = _next_month(hist[-1][0])
    if len(values) < 3:
        avg = mean(values)
        return Forecast(nxt, round(avg, 2), round(avg * 0.8, 2), round(avg * 1.2, 2), "average", hist)
    pred, errs = holt_forecast(values)
    sigma = pstdev(errs) if len(errs) > 1 else 0.0
    return Forecast(
        nxt, round(pred, 2), round(max(0.0, pred - 1.28 * sigma), 2), round(pred + 1.28 * sigma, 2), "holt", hist
    )


def backtest(series: list[float], min_train: int = 3) -> dict:
    """Rolling-origin one-step-ahead evaluation: Holt vs naive baseline."""
    holt_err, naive_err = [], []
    for i in range(min_train, len(series)):
        train, actual = series[:i], series[i]
        pred, _ = holt_forecast(train)
        holt_err.append(abs(actual - pred))
        naive_err.append(abs(actual - train[-1]))
    if not holt_err:
        return {"n": 0}
    return {
        "n": len(holt_err),
        "holt_mae": round(mean(holt_err), 2),
        "naive_mae": round(mean(naive_err), 2),
        "improvement_pct": round(100 * (1 - mean(holt_err) / mean(naive_err)), 1) if mean(naive_err) else 0.0,
    }
