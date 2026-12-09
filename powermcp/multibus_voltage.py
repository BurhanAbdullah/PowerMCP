"""Network-wide voltage recovery summaries over explicitly supplied bus traces."""
from __future__ import annotations
import math
from collections.abc import Mapping, Sequence
from numbers import Real


def _num(v, name):
    if isinstance(v, bool) or not isinstance(v, Real):
        raise TypeError(f"{name} must be real numeric")
    x = float(v)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite")
    return x


def multibus_voltage_recovery(
    time_s: Sequence[Real],
    voltage_pu_by_bus: Mapping[str, Sequence[Real]],
    *,
    event_time_s: Real,
    lower_limit_pu: Real,
    upper_limit_pu: Real,
    recovery_duration_s: Real = 0.0,
) -> dict:
    """Return per-bus sag/deviation/recovery and network-wide severity summaries.

    Recovery time is the first sampled instant after the last post-event
    out-of-band sample, provided the remaining record spans the requested
    duration. This is a sampled-data criterion, not a continuous-time guarantee.
    """
    t = tuple(_num(x, "time_s") for x in time_s)
    event, lo, hi, duration = (_num(event_time_s, "event_time_s"),
        _num(lower_limit_pu, "lower_limit_pu"), _num(upper_limit_pu, "upper_limit_pu"),
        _num(recovery_duration_s, "recovery_duration_s"))
    if len(t) < 2 or any(b <= a for a,b in zip(t,t[1:])):
        raise ValueError("time_s must contain at least two strictly increasing samples")
    if not t[0] <= event <= t[-1]:
        raise ValueError("event_time_s must lie within sampled interval")
    if lo >= hi or duration < 0:
        raise ValueError("voltage limits must be ordered and duration non-negative")
    if not isinstance(voltage_pu_by_bus, Mapping) or not voltage_pu_by_bus:
        raise ValueError("voltage_pu_by_bus must be a non-empty mapping")
    start = next(i for i,x in enumerate(t) if x >= event)
    per_bus = {}
    for bus, raw in voltage_pu_by_bus.items():
        if not isinstance(bus, str) or not bus.strip():
            raise ValueError("bus identifiers must be non-empty strings")
        vals = tuple(_num(x, f"voltage[{bus}]") for x in raw)
        if len(vals) != len(t):
            raise ValueError(f"voltage channel {bus!r} length must match time_s")
        post = vals[start:]
        min_i = start + min(range(len(post)), key=post.__getitem__)
        max_i = start + max(range(len(post)), key=post.__getitem__)
        outside = [i for i in range(start,len(t)) if vals[i] < lo or vals[i] > hi]
        candidate = max(start, (max(outside)+1) if outside else start)
        recovered = candidate < len(t) and t[-1]-t[candidate] >= duration
        per_bus[bus] = {
            "minimum_voltage_pu": vals[min_i], "minimum_voltage_time_s": t[min_i],
            "maximum_voltage_pu": vals[max_i], "maximum_voltage_time_s": t[max_i],
            "sag_depth_pu": max(0.0, 1.0-vals[min_i]),
            "out_of_band_sample_count": len(outside),
            "recovered_within_limits": recovered,
            "recovery_time_s": t[candidate] if recovered else None,
        }
    weakest = min(per_bus, key=lambda b: per_bus[b]["minimum_voltage_pu"])
    unrecovered = sorted(b for b,v in per_bus.items() if not v["recovered_within_limits"])
    return {
        "metric": "multibus_voltage_recovery", "unit": "pu",
        "event_time_s": event, "limits_pu": [lo,hi],
        "bus_count": len(per_bus), "per_bus": per_bus,
        "weakest_bus": weakest,
        "network_minimum_voltage_pu": per_bus[weakest]["minimum_voltage_pu"],
        "network_unrecovered_bus_ids": unrecovered,
        "network_recovery_complete": not unrecovered,
        "total_out_of_band_samples": sum(v["out_of_band_sample_count"] for v in per_bus.values()),
    }
