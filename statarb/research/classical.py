"""Causal classical estimators, expressed in trading-session units."""
from dataclasses import dataclass
import numpy as np
from statsmodels.tsa.stattools import adfuller


@dataclass(frozen=True)
class OU:
    equilibrium: float
    speed: float
    diffusion: float
    half_life: float
    persistence: float


def estimate_ou(spread):
    """Map a fitted AR(1) to the exact discretization of an OU process."""
    values = np.asarray(spread, dtype=float)
    if len(values) < 20 or not np.isfinite(values).all():
        raise ValueError("OU needs at least 20 finite observations")
    if values[:-1].std() < 1e-12:
        raise ValueError("OU needs varying observations")
    phi, intercept = np.polyfit(values[:-1], values[1:], 1)
    if not 0 < phi < 1:
        raise ValueError("OU requires persistence strictly between zero and one")
    errors = values[1:] - intercept - phi * values[:-1]
    speed = -np.log(phi)
    diffusion = np.sqrt(errors.var(ddof=2) * 2 * speed / (1 - phi**2))
    return OU(intercept / (1 - phi), speed, diffusion, np.log(2) / speed, phi)


def adf_diagnostic(values):
    values = np.asarray(values, dtype=float)
    if len(values) < 20 or not np.isfinite(values).all() or values.std() < 1e-12:
        return {"p_value": None, "statistic": None, "reason": "invalid_or_constant_series"}
    statistic, pvalue, lag, count, _, _ = adfuller(
        values, regression="c", maxlag=3, autolag="AIC"
    )
    return {"p_value": float(pvalue), "statistic": float(statistic),
            "lag": int(lag), "observations": int(count), "reason": "ok"}


def distance_score(x, y):
    """Mean squared difference of paths normalized to one at formation start."""
    x, y = np.asarray(x), np.asarray(y)
    if x.shape != y.shape or len(x) < 2 or not np.isfinite([x, y]).all():
        raise ValueError("distance requires aligned finite price paths")
    if (x <= 0).any() or (y <= 0).any():
        raise ValueError("distance requires positive prices")
    return float(np.mean((x / x[0] - y / y[0])**2))


def rolling_score(x_history, y_history, x_now, y_now):
    """Fit on completed earlier closes, then score the current observation."""
    x, y = np.asarray(x_history), np.asarray(y_history)
    if len(x) < 20 or x.shape != y.shape or not np.isfinite([x, y]).all():
        raise ValueError("rolling regression needs aligned finite training data")
    if x.std() < 1e-12:
        raise ValueError("constant regression predictor")
    beta, intercept = np.polyfit(x, y, 1)
    residual = y - intercept - beta*x
    scale = residual.std(ddof=1)
    if scale < 1e-12 or not .1 <= beta <= 10:
        raise ValueError("invalid rolling hedge or residual variance")
    return float((y_now-intercept-beta*x_now-residual.mean())/scale), float(beta)
