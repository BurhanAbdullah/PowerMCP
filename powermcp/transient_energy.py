"""Energy-based transient trajectory metrics."""
from __future__ import annotations
import math
from collections.abc import Mapping
from numbers import Real

def _v(x,name):
    if isinstance(x,bool) or not isinstance(x,Real): raise TypeError(f"{name} must contain real numeric values")
    y=float(x)
    if not math.isfinite(y): raise ValueError(f"{name} must contain finite values")
    return y

def transient_energy_metrics(time_s,rotor_speed_pu,inertia_mws,accelerating_power_mw=None,*,event_time_s):
    """Compute kinetic-energy deviation and event-aligned accelerating work.

    inertia_mws is stored kinetic energy at nominal speed (H times machine MVA
    base), in MW*s. Event values are linearly interpolated between samples.
    """
    if not isinstance(rotor_speed_pu,Mapping) or not rotor_speed_pu: raise ValueError("rotor_speed_pu must be a non-empty mapping")
    if not isinstance(inertia_mws,Mapping): raise TypeError("inertia_mws must be a mapping")
    if set(rotor_speed_pu)!=set(inertia_mws): raise ValueError("speed and inertia mappings must have identical machine IDs")
    ids=list(rotor_speed_pu)
    if any(not isinstance(k,str) or not k.strip() for k in ids): raise ValueError("machine IDs must be non-empty strings")
    ids.sort(); t=tuple(_v(x,"time_s") for x in time_s)
    if len(t)<2 or any(b<=a for a,b in zip(t,t[1:])): raise ValueError("time_s must contain at least two strictly increasing samples")
    event=_v(event_time_s,"event_time_s")
    if not t[0]<=event<=t[-1]: raise ValueError("event_time_s must lie within sampled interval")
    h={k:_v(inertia_mws[k],f"inertia_mws[{k}]") for k in ids}
    if any(x<=0 for x in h.values()): raise ValueError("inertia weights must be positive")
    speed={}
    for k in ids:
        speed[k]=tuple(_v(x,f"rotor_speed_pu[{k}]") for x in rotor_speed_pu[k])
        if len(speed[k])!=len(t) or any(x<=0 for x in speed[k]): raise ValueError(f"speed trace {k!r} must match time_s and be positive")
    start=next((i for i,x in enumerate(t) if x>=event),len(t)-1); left=max(0,start-1)
    f=0.0 if t[start]==event else (event-t[left])/(t[start]-t[left])
    se={k:speed[k][left]+f*(speed[k][start]-speed[k][left]) for k in ids}
    per={}; total=[]
    for k in ids:
        ev=h[k]*(se[k]**2-1); sampled=[h[k]*(x*x-1) for x in speed[k][start:]]
        vals=[ev]+(sampled[1:] if t[start]==event else sampled)
        per[k]={"kinetic_energy_deviation_mws":vals,"maximum_absolute_kinetic_energy_deviation_mws":max(map(abs,vals))}
    total=[math.fsum(h[k]*(speed[k][j]**2-1) for k in ids) for j in range(start,len(t))]
    if t[start]!=event: total.insert(0,math.fsum(h[k]*(se[k]**2-1) for k in ids))
    result={"metric":"transient_energy","unit":"MW_s","event_time_s":event,"machine_count":len(ids),
      "per_machine":per,"system_kinetic_energy_deviation_mws":total,
      "maximum_absolute_system_kinetic_energy_deviation_mws":max(map(abs,total))}
    if accelerating_power_mw is not None:
        if not isinstance(accelerating_power_mw,Mapping): raise TypeError("accelerating_power_mw must be a mapping")
        if set(accelerating_power_mw)!=set(ids): raise ValueError("accelerating_power_mw must contain exactly the speed machine IDs")
        work={}
        for k in ids:
            p=tuple(_v(x,f"accelerating_power_mw[{k}]") for x in accelerating_power_mw[k])
            if len(p)!=len(t): raise ValueError(f"accelerating-power trace {k!r} length must match time_s")
            pe=p[left]+f*(p[start]-p[left]); cumulative=[0.0]; pt=event; pv=pe
            # The first point is the interpolated event value.  When the event
            # lies between samples, integrate from that event point to the
            # first sample at/after it, then continue sample by sample.
            for j in range(start,len(t)):
                if t[j]<=event: continue
                cumulative.append(cumulative[-1]+.5*(pv+p[j])*(t[j]-pt)); pt,pv=t[j],p[j]
            work[k]=cumulative
        result["accelerating_work_mws_by_machine"]=work
        result["work_integration"]="trapezoidal_from_event_with_linear_event_interpolation"
    return result
