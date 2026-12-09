"""Bounded critical-clearing-time search over caller-executed fault simulations."""
from __future__ import annotations
import math
from collections.abc import Callable
from numbers import Real


def estimate_critical_clearing_time(
    stability_evaluator: Callable[[float], bool],
    *,
    lower_clearing_time_s: Real,
    upper_clearing_time_s: Real,
    time_tolerance_s: Real = 1e-3,
    max_iterations: int = 50,
) -> dict:
    """Bisect a stable/unstable clearing-time boundary.

    The evaluator must run the actual fault case and return True only when the
    caller's explicit stability criterion is satisfied. The lower endpoint must
    be stable and upper endpoint unstable. The algorithm assumes a monotone
    stable-to-unstable boundary over the bracket and never runs a simulator itself.
    """
    if not callable(stability_evaluator):
        raise TypeError("stability_evaluator must be callable")
    def finite(x, name):
        if isinstance(x,bool) or not isinstance(x,Real):
            raise TypeError(f"{name} must be real numeric")
        y=float(x)
        if not math.isfinite(y):
            raise ValueError(f"{name} must be finite")
        return y
    lo=finite(lower_clearing_time_s,"lower_clearing_time_s")
    hi=finite(upper_clearing_time_s,"upper_clearing_time_s")
    tol=finite(time_tolerance_s,"time_tolerance_s")
    if lo<0 or hi<=lo or tol<=0:
        raise ValueError("require 0 <= lower < upper and positive time_tolerance_s")
    if isinstance(max_iterations,bool) or not isinstance(max_iterations,int) or max_iterations<1:
        raise ValueError("max_iterations must be a positive integer")
    lo_stable=bool(stability_evaluator(lo))
    hi_stable=bool(stability_evaluator(hi))
    evaluations=2
    if not lo_stable or hi_stable:
        raise ValueError("bracket must have stable lower and unstable upper endpoints")
    history=[{"clearing_time_s":lo,"stable":True},
             {"clearing_time_s":hi,"stable":False}]
    iterations=0
    while hi-lo>tol and iterations<max_iterations:
        mid=(lo+hi)/2
        stable=bool(stability_evaluator(mid))
        evaluations+=1
        history.append({"clearing_time_s":mid,"stable":stable})
        if stable:
            lo=mid
        else:
            hi=mid
        iterations+=1
    return {
        "metric":"critical_clearing_time", "unit":"s",
        "critical_clearing_time_lower_bound_s":lo,
        "critical_clearing_time_upper_bound_s":hi,
        "estimated_critical_clearing_time_s":(lo+hi)/2,
        "bracket_width_s":hi-lo, "time_tolerance_s":tol,
        "iterations":iterations,"simulation_evaluations":evaluations,
        "converged":hi-lo<=tol,"evaluation_history":history,
        "assumption":"monotone_stable_to_unstable_boundary_within_bracket",
    }
