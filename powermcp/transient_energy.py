"""Energy-based transient trajectory metrics using explicit machine data."""
from __future__ import annotations
import math
from collections.abc import Mapping, Sequence
from numbers import Real


def _v(x, name):
    if isinstance(x, bool) or not isinstance(x, Real):
        raise TypeError(f"{name} must contain real numeric values")
    y=float(x)
    if not math.isfinite(y):
        raise ValueError(f"{name} must contain finite values")
    return y


def transient_energy_metrics(
    time_s: Sequence[Real],
    rotor_speed_pu: Mapping[str, Sequence[Real]],
    inertia_mws: Mapping[str, Real],
    accelerating_power_mw: Mapping[str, Sequence[Real]] | None = None,
    *,
    event_time_s: Real,
) -> dict:
    """Compute kinetic-energy deviation and optional cumulative accelerating work.

    For machine i, ΔKE_i = H_i (ω_i² - 1) on a consistent machine MVA base,
    expressed as MW·s when H_i is in MW·s. If accelerating power is supplied,
    its trapezoidal integral from the event is reported separately; it is not
    silently equated to the kinetic-energy change.
    """
    if not isinstance(rotor_speed_pu, Mapping) or not rotor_speed_pu:
        raise ValueError("rotor_speed_pu must be a non-empty mapping")
    if set(rotor_speed_pu) != set(inertia_mws):
        raise ValueError("speed and inertia mappings must have identical machine IDs")
    ids=sorted(rotor_speed_pu)
    t=tuple(_v(x,"time_s") for x in time_s)
    if len(t)<2 or any(b<=a for a,b in zip(t,t[1:])):
        raise ValueError("time_s must contain at least two strictly increasing samples")
    event=_v(event_time_s,"event_time_s")
    if not t[0]<=event<=t[-1]:
        raise ValueError("event_time_s must lie within sampled interval")
    h={k:_v(inertia_mws[k],f"inertia_mws[{k}]") for k in ids}
    if any(x<=0 for x in h.values()):
        raise ValueError("inertia weights must be positive")
    speed={}
    for k in ids:
        speed[k]=tuple(_v(x,f"rotor_speed_pu[{k}]") for x in rotor_speed_pu[k])
        if len(speed[k])!=len(t) or any(x<=0 for x in speed[k]):
            raise ValueError(f"speed trace {k!r} must match time_s and be positive")
    start=next(i for i,x in enumerate(t) if x>=event)
    per={}
    for k in ids:
        ke=[h[k]*(w*w-1.0) for w in speed[k]]
        per[k]={"kinetic_energy_deviation_mws":ke[start:],
                "maximum_absolute_kinetic_energy_deviation_mws":max(map(abs,ke[start:]))}
    total=[sum(h[k]*(speed[k][i]**2-1.0) for k in ids) for i in range(start,len(t))]
    result={"metric":"transient_energy", "unit":"MW_s",
            "event_time_s":event,"machine_count":len(ids),
            "per_machine":per,"system_kinetic_energy_deviation_mws":total,
            "maximum_absolute_system_kinetic_energy_deviation_mws":max(map(abs,total))}
    if accelerating_power_mw is not None:
        if not isinstance(accelerating_power_mw,Mapping) or set(accelerating_power_mw)!=set(ids):
            raise ValueError("accelerating_power_mw must contain exactly the speed machine IDs")
        work={}
        for k in ids:
            p=tuple(_v(x,f"accelerating_power_mw[{k}]") for x in accelerating_power_mw[k])
            if len(p)!=len(t):
                raise ValueError(f"accelerating-power trace {k!r} length must match time_s")
            cumulative=[0.0]
            for j in range(start+1,len(t)):
                cumulative.append(cumulative[-1]+0.5*(p[j-1]+p[j])*(t[j]-t[j-1]))
            work[k]=cumulative
        result["accelerating_work_mws_by_machine"]=work
        result["work_integration"]="trapezoidal_from_first_sample_at_or_after_event"
    return result
