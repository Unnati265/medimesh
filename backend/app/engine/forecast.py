from dataclasses import dataclass
from datetime import date, timedelta
import math
from typing import Dict, List, Optional, Tuple
import numpy as np

from app.engine.domain import DailyPoint


PHI = 0.9
ALPHA_GRID = (0.1, 0.2, 0.3, 0.4, 0.5)
BETA_GRID = (0.05, 0.1, 0.2)


@dataclass
class BacktestMetrics:
    model_wape: Optional[float]
    naive_wape: Optional[float]
    actual_sum: float
    model_abs_error: float
    naive_abs_error: float
    eligible: bool


@dataclass
class ForecastResult:
    facility_id: int
    medicine_id: int
    history_dates: List[date]
    history_raw: List[float]
    history_cleaned: List[float]
    forecast_dates: List[date]
    mu_daily: List[float]
    mean_demand: float
    sigma: float
    trend_pct: float
    weekday_weights: List[float]
    alpha: float
    beta: float
    confidence: str  # high | medium | low
    sufficient_data: bool
    backtest: BacktestMetrics


def _clean_outliers(values: np.ndarray) -> np.ndarray:
    if len(values) < 5:
        return values.astype(float).copy()
    med = float(np.median(values))
    mad = float(np.median(np.abs(values - med)))
    if mad <= 0.0:
        return values.astype(float).copy()
    cap = med + 3.0 * 1.4826 * mad
    return np.minimum(values.astype(float), cap)


def _compute_weekday_weights(dates: List[date], values: np.ndarray) -> List[float]:
    if len(values) < 28 or float(np.mean(values)) < 5.0:
        return [1.0] * 7
    recent_dates = dates[-56:]
    recent_vals = values[-56:]
    overall_mean = float(np.mean(recent_vals))
    if overall_mean <= 0.0:
        return [1.0] * 7

    buckets: List[List[float]] = [[] for _ in range(7)]
    for d, v in zip(recent_dates, recent_vals):
        buckets[d.weekday()].append(float(v))

    raw_weights = []
    for b in buckets:
        if b:
            raw_weights.append(float(np.mean(b)) / overall_mean)
        else:
            raw_weights.append(1.0)
    mean_w = sum(raw_weights) / 7.0
    if mean_w <= 0.0:
        return [1.0] * 7
    return [max(0.2, min(2.5, w / mean_w)) for w in raw_weights]


def _fit_damped_holt(
    series: np.ndarray,
    alpha: float,
    beta: float,
) -> Tuple[float, float, np.ndarray]:
    n = len(series)
    init_window = min(7, n)
    l_prev = float(np.mean(series[:init_window]))
    b_prev = 0.0
    one_step_preds = np.zeros(n, dtype=float)
    for t in range(n):
        pred = l_prev + PHI * b_prev
        one_step_preds[t] = pred
        l_curr = alpha * float(series[t]) + (1.0 - alpha) * (l_prev + PHI * b_prev)
        b_curr = beta * (l_curr - l_prev) + (1.0 - beta) * PHI * b_prev
        l_prev = l_curr
        b_prev = b_curr
    return l_prev, b_prev, one_step_preds


def _forecast_holt_horizon(
    dates: List[date],
    cleaned: np.ndarray,
    start_forecast_date: date,
    horizon: int,
) -> Tuple[List[float], float, float, float, List[float], np.ndarray]:
    weights = _compute_weekday_weights(dates, cleaned)
    deseas = np.array([float(v) / weights[d.weekday()] for d, v in zip(dates, cleaned)], dtype=float)

    best_sse = float("inf")
    best_alpha = 0.2
    best_beta = 0.1
    best_l = float(np.mean(deseas))
    best_b = 0.0
    best_preds = deseas.copy()

    eval_len = min(42, len(deseas))
    for alpha in ALPHA_GRID:
        for beta in BETA_GRID:
            l_T, b_T, preds_deseas = _fit_damped_holt(deseas, alpha, beta)
            preds_orig = np.array(
                [max(0.0, preds_deseas[i] * weights[dates[i].weekday()]) for i in range(len(deseas))],
                dtype=float,
            )
            residuals = cleaned[-eval_len:] - preds_orig[-eval_len:]
            sse = float(np.sum(residuals ** 2))
            if sse < best_sse:
                best_sse = sse
                best_alpha = alpha
                best_beta = beta
                best_l = l_T
                best_b = b_T
                best_preds = preds_orig

    mu_daily: List[float] = []
    phi_sum = 0.0
    for h in range(1, horizon + 1):
        phi_sum += PHI ** h
        x_hat = best_l + phi_sum * best_b
        d_target = start_forecast_date + timedelta(days=h - 1)
        d_hat = max(0.0, x_hat * weights[d_target.weekday()])
        mu_daily.append(d_hat)

    res_orig = cleaned[-eval_len:] - best_preds[-eval_len:]
    return mu_daily, best_alpha, best_beta, float(np.std(res_orig)), weights, best_preds


def _build_dense_series(
    points: List[DailyPoint],
    as_of_date: date,
    lookback_days: int = 90,
) -> Tuple[List[date], List[float]]:
    if not points:
        return [], []
    by_date: Dict[date, int] = {p.date: max(0, int(p.qty_dispensed)) for p in points if p.date <= as_of_date}
    if not by_date:
        return [], []
    earliest_avail = min(by_date.keys())
    window_start = max(earliest_avail, as_of_date - timedelta(days=lookback_days - 1))
    num_days = (as_of_date - window_start).days + 1
    dates = [window_start + timedelta(days=i) for i in range(num_days)]
    values = [float(by_date.get(d, 0)) for d in dates]
    return dates, values


def _compute_trend_pct(cleaned: np.ndarray) -> float:
    if len(cleaned) < 28:
        return 0.0
    recent = float(np.mean(cleaned[-14:]))
    prior = float(np.mean(cleaned[-28:-14]))
    if prior <= 1e-9:
        return 0.0 if recent <= 1e-9 else 1.0
    return (recent / prior) - 1.0


def _run_backtest(dates: List[date], raw_values: np.ndarray, min_forecast_days: int) -> BacktestMetrics:
    if len(dates) < max(min_forecast_days + 14, 42) or float(np.sum(raw_values[-14:])) <= 0.0:
        return BacktestMetrics(
            model_wape=None,
            naive_wape=None,
            actual_sum=0.0,
            model_abs_error=0.0,
            naive_abs_error=0.0,
            eligible=False,
        )

    total_actual = 0.0
    model_abs_err = 0.0
    naive_abs_err = 0.0

    for offset in (14, 7):
        split_idx = len(dates) - offset
        train_dates = dates[:split_idx]
        train_raw = raw_values[:split_idx]
        train_clean = _clean_outliers(train_raw)
        test_actual = raw_values[split_idx : split_idx + 7]
        if len(test_actual) < 7:
            continue

        start_fc = train_dates[-1] + timedelta(days=1)
        preds, _, _, _, _, _ = _forecast_holt_horizon(train_dates, train_clean, start_fc, 7)
        naive_mean = float(np.mean(train_raw[-7:]))

        for actual_v, pred_v in zip(test_actual, preds):
            a = float(actual_v)
            total_actual += a
            model_abs_err += abs(a - pred_v)
            naive_abs_err += abs(a - naive_mean)

    if total_actual <= 1e-9:
        return BacktestMetrics(
            model_wape=None,
            naive_wape=None,
            actual_sum=0.0,
            model_abs_error=0.0,
            naive_abs_error=0.0,
            eligible=False,
        )

    return BacktestMetrics(
        model_wape=model_abs_err / total_actual,
        naive_wape=naive_abs_err / total_actual,
        actual_sum=total_actual,
        model_abs_error=model_abs_err,
        naive_abs_error=naive_abs_err,
        eligible=True,
    )


def forecast_series(
    facility_id: int,
    medicine_id: int,
    points: List[DailyPoint],
    as_of_date: date,
    horizon_days: int = 60,
    min_forecast_days: int = 28,
) -> ForecastResult:
    dates, raw_list = _build_dense_series(points, as_of_date, lookback_days=90)
    forecast_dates = [as_of_date + timedelta(days=h) for h in range(1, horizon_days + 1)]

    if not dates or sum(raw_list) <= 0.0:
        mean_val = float(np.mean(raw_list)) if raw_list else 0.0
        return ForecastResult(
            facility_id=facility_id,
            medicine_id=medicine_id,
            history_dates=dates,
            history_raw=raw_list,
            history_cleaned=raw_list,
            forecast_dates=forecast_dates,
            mu_daily=[mean_val] * horizon_days,
            mean_demand=mean_val,
            sigma=max(0.05, 0.1 * mean_val),
            trend_pct=0.0,
            weekday_weights=[1.0] * 7,
            alpha=0.2,
            beta=0.1,
            confidence="low",
            sufficient_data=False,
            backtest=BacktestMetrics(None, None, 0.0, 0.0, 0.0, False),
        )

    raw_arr = np.array(raw_list, dtype=float)
    cleaned_arr = _clean_outliers(raw_arr)
    mean_demand = float(np.mean(cleaned_arr))
    trend_pct = _compute_trend_pct(cleaned_arr)

    if len(dates) < min_forecast_days:
        sigma = max(float(np.std(cleaned_arr)), 0.1 * mean_demand)
        return ForecastResult(
            facility_id=facility_id,
            medicine_id=medicine_id,
            history_dates=dates,
            history_raw=raw_list,
            history_cleaned=cleaned_arr.tolist(),
            forecast_dates=forecast_dates,
            mu_daily=[mean_demand] * horizon_days,
            mean_demand=mean_demand,
            sigma=sigma,
            trend_pct=trend_pct,
            weekday_weights=[1.0] * 7,
            alpha=0.2,
            beta=0.1,
            confidence="low",
            sufficient_data=False,
            backtest=BacktestMetrics(None, None, 0.0, 0.0, 0.0, False),
        )

    mu_daily, best_alpha, best_beta, res_std, weights, _ = _forecast_holt_horizon(
        dates,
        cleaned_arr,
        as_of_date + timedelta(days=1),
        horizon_days,
    )
    sigma = max(res_std, 0.1 * mean_demand)
    nonzero_days = int(np.sum(raw_arr > 0))
    confidence = "high" if (len(dates) >= 60 and nonzero_days >= 20) else "medium"
    backtest = _run_backtest(dates, raw_arr, min_forecast_days)

    return ForecastResult(
        facility_id=facility_id,
        medicine_id=medicine_id,
        history_dates=dates,
        history_raw=raw_list,
        history_cleaned=cleaned_arr.tolist(),
        forecast_dates=forecast_dates,
        mu_daily=mu_daily,
        mean_demand=mean_demand,
        sigma=sigma,
        trend_pct=trend_pct,
        weekday_weights=weights,
        alpha=best_alpha,
        beta=best_beta,
        confidence=confidence,
        sufficient_data=True,
        backtest=backtest,
    )
