"""Bounded critical-clearing-time search over caller-executed fault simulations."""
from __future__ import annotations
import math
from collections.abc import Callable
from numbers import Real

def estimate_critical_clearing_time(stability_evaluator:Callable[[float],bool],*,lower_clearing_time_s:Real,upper_clearing_time_s:Real,time_tolerance_s:Real=1e-3,max_iterations:int=50)->dict:
    """Bisect a stable/unstable boundary; evaluator must return actual bool values."""
    if not callable(stability_evaluator): raise TypeError("stability_evaluator must be callable")
    def finite(x,name):
        if isinstance(x,bool) or not isinstance(x,Real): raise TypeError(f"{name} must be real numeric")
        y=float(x)
        if not math.isfinite(y): raise ValueError(f"{name} must be finite")
        return y
    def evaluate(x):
        y=stability_evaluator(x)
        if not isinstance(y,bool): raise TypeError("stability_evaluator must return bool for every evaluation")
        return y
    lo=finite(lower_clearing_time_s,"lower_clearing_time_s"); hi=finite(upper_clearing_time_s,"upper_clearing_time_s"); tol=finite(time_tolerance_s,"time_tolerance_s")
    if lo<0 or hi<=lo or tol<=0: raise ValueError("require 0 <= lower < upper and positive time_tolerance_s")
    if isinstance(max_iterations,bool) or not isinstance(max_iterations,int) or max_iterations<1: raise ValueError("max_iterations must be a positive integer")
    ls=evaluate(lo); hs=evaluate(hi)
    if not ls or hs: raise ValueError("bracket must have stable lower and unstable upper endpoints")
    history=[{"clearing_time_s":lo,"stable":True},{"clearing_time_s":hi,"stable":False}]; n=0
    while hi-lo>tol and n<max_iterations:
        mid=lo+(hi-lo)/2; stable=evaluate(mid); history.append({"clearing_time_s":mid,"stable":stable})
        if stable: lo=mid
        else: hi=mid
        n+=1
    return {"metric":"critical_clearing_time","unit":"s","critical_clearing_time_lower_bound_s":lo,
      "critical_clearing_time_upper_bound_s":hi,"estimated_critical_clearing_time_s":lo+(hi-lo)/2,
      "bracket_width_s":hi-lo,"time_tolerance_s":tol,"iterations":n,"simulation_evaluations":n+2,
      "converged":hi-lo<=tol,"evaluation_history":history,
      "assumption":"monotone_stable_to_unstable_boundary_within_bracket"}
