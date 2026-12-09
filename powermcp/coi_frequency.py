"""COI frequency and ring-down metrics for sampled generator trajectories."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from numbers import Real


def _finite(x: Real, name: str) -> float:
    if isinstance(x, bool) or not isinstance(x, Real):
        raise TypeError(f"{name} must contain real numeric values")
    y = float(x)
    if not math.isfinite(y):
        raise ValueError(f"{name} must contain finite values")
    return y


def _time_series(time_s: Sequence[Real], values: Sequence[Real], name: str):
    t = tuple(_finite(x, "time_s") for x in time_s)
    y = tuple(_finite(x, name) for x in values)
    if len(t) < 3 or len(t) != len(y):
        raise ValueError("time_s and values must have equal lengths of at least three")
    if any(b <= a for a, b in zip(t, t[1:])):
        raise ValueError("time_s must be strictly increasing")
    return t, y


def coi_frequency_metrics(
    time_s: Sequence[Real],
    generator_frequency_hz: Mapping[str, Sequence[Real]],
    inertia_mws: Mapping[str, Real],
    *,
    nominal_hz: Real,
    event_time_s: Real,
) -> dict:
    """Compute inertia-weighted COI frequency and generator deviations.

    The supplied inertia weights must use a common power base (MW·s); no
    conversion, missing-machine imputation, or channel-name inference occurs.
    """
    if not isinstance(generator_frequency_hz, Mapping) or not generator_frequency_hz:
        raise ValueError("generator_frequency_hz must be a non-empty mapping")
    if set(generator_frequency_hz) != set(inertia_mws):
        raise ValueError("frequency and inertia mappings must contain identical machine IDs")
    nominal = _finite(nominal_hz, "nominal_hz")
    event = _finite(event_time_s, "event_time_s")
    if nominal <= 0:
        raise ValueError("nominal_hz must be positive")
    if not isinstance(inertia_mws, Mapping):
        raise TypeError("inertia_mws must be a mapping")
    ids = sorted(generator_frequency_hz)
    if any(not isinstance(k, str) or not k.strip() for k in ids):
        raise ValueError("machine IDs must be non-empty strings")
    t = tuple(_finite(x, "time_s") for x in time_s)
    if len(t) < 3 or any(b <= a for a, b in zip(t, t[1:])):
        raise ValueError("time_s must contain at least three strictly increasing samples")
    if event < t[0] or event > t[-1]:
        raise ValueError("event_time_s must lie within the sampled interval")
    weights = {k: _finite(inertia_mws[k], f"inertia_mws[{k!r}]") for k in ids}
    if any(v <= 0 for v in weights.values()):
        raise ValueError("all inertia weights must be positive")
    total = sum(weights.values())
    series = {}
    for k in ids:
        _, vals = _time_series(t, generator_frequency_hz[k], f"frequency[{k}]")
        series[k] = vals
    coi = tuple(sum(weights[k] * series[k][i] for k in ids) / total for i in range(len(t)))
    start = next(i for i, x in enumerate(t) if x >= event)
    post = coi[start:]
    nadir_i = start + min(range(len(post)), key=post.__getitem__)
    zenith_i = start + max(range(len(post)), key=post.__getitem__)
    slopes = [(coi[i] - coi[i-1]) / (t[i] - t[i-1])
              for i in range(1, len(t)) if t[i] > event]
    return {
        "metric": "coi_frequency_response", "unit": "Hz",
        "coi_frequency_hz": list(coi), "coi_frequency_nadir_hz": coi[nadir_i],
        "coi_frequency_nadir_time_s": t[nadir_i],
        "coi_frequency_zenith_hz": coi[zenith_i],
        "coi_frequency_zenith_time_s": t[zenith_i],
        "maximum_absolute_coi_rocof_hz_per_s": max(map(abs, slopes), default=0.0),
        "generator_max_deviation_from_coi_hz": {
            k: max(abs(series[k][i] - coi[i]) for i in range(start, len(t))) for k in ids
        },
        "total_inertia_mws": total, "machine_count": len(ids),
        "event_time_s": event, "nominal_frequency_hz": nominal,
    }


def ringdown_damping_metrics(
    time_s: Sequence[Real],
    signal: Sequence[Real],
    *,
    event_time_s: Real,
    minimum_peak_prominence: Real = 0.0,
) -> dict:
    """Estimate dominant ring-down frequency and damping from same-polarity peaks.

    Uses local maxima of the demeaned post-event signal. The log-decrement
    estimate assumes an approximately single-mode exponentially decaying ring
    down; it is not an eigenvalue/modal-analysis substitute.
    """
    t, y = _time_series(time_s, signal, "signal")
    event = _finite(event_time_s, "event_time_s")
    prominence = _finite(minimum_peak_prominence, "minimum_peak_prominence")
    if prominence < 0:
        raise ValueError("minimum_peak_prominence must be non-negative")
    if event < t[0] or event > t[-1]:
        raise ValueError("event_time_s must lie within the sampled interval")
    start = next(i for i, x in enumerate(t) if x >= event)
    tail_t, tail_y = t[start:], y[start:]
    mean = sum(tail_y) / len(tail_y)
    centered = [v - mean for v in tail_y]
    peaks = [i for i in range(1, len(centered)-1)
             if centered[i] > centered[i-1] and centered[i] >= centered[i+1]
             and centered[i] > prominence]
    if len(peaks) < 2:
        return {"metric": "ringdown_damping", "valid": False,
                "reason": "insufficient_positive_peaks", "peak_count": len(peaks)}
    decrements = []
    periods = []
    for a, b in zip(peaks, peaks[1:]):
        if centered[b] <= 0 or centered[a] <= centered[b]:
            continue
        decrements.append(math.log(centered[a] / centered[b]))
        periods.append(tail_t[b] - tail_t[a])
    if not decrements or not periods:
        return {"metric": "ringdown_damping", "valid": False,
                "reason": "non_decaying_or_ambiguous_envelope", "peak_count": len(peaks)}
    delta = sum(decrements) / len(decrements)
    period = sum(periods) / len(periods)
    omega_d = 2 * math.pi / period
    zeta = delta / math.sqrt((2 * math.pi) ** 2 + delta ** 2)
    omega_n = omega_d / math.sqrt(1 - zeta ** 2)
    return {
        "metric": "ringdown_damping", "valid": True,
        "damped_frequency_hz": 1 / period, "logarithmic_decrement": delta,
        "damping_ratio": zeta, "damped_angular_frequency_rad_per_s": omega_d,
        "estimated_undamped_angular_frequency_rad_per_s": omega_n,
        "peak_count": len(peaks), "estimator": "positive_peak_log_decrement",
    }
