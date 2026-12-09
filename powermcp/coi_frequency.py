"""COI frequency and ring-down metrics."""
from __future__ import annotations
import math
from collections.abc import Mapping, Sequence
from numbers import Real

def _finite(x, name):
    if isinstance(x, bool) or not isinstance(x, Real): raise TypeError(f"{name} must be real numeric")
    y=float(x)
    if not math.isfinite(y): raise ValueError(f"{name} must be finite")
    return y

def _time_series(t, values, name):
    tt=tuple(_finite(x,"time_s") for x in t); yy=tuple(_finite(x,name) for x in values)
    if len(tt)<3 or len(tt)!=len(yy): raise ValueError("time_s and values must have equal lengths of at least three")
    if any(b<=a for a,b in zip(tt,tt[1:])): raise ValueError("time_s must be strictly increasing")
    return tt,yy

def coi_frequency_metrics(time_s, generator_frequency_hz, inertia_mws, *, nominal_hz, event_time_s):
    if not isinstance(generator_frequency_hz,Mapping) or not generator_frequency_hz: raise ValueError("generator_frequency_hz must be a non-empty mapping")
    if not isinstance(inertia_mws,Mapping): raise TypeError("inertia_mws must be a mapping")
    if set(generator_frequency_hz)!=set(inertia_mws): raise ValueError("frequency and inertia mappings must contain identical machine IDs")
    ids=list(generator_frequency_hz)
    if any(not isinstance(k,str) or not k.strip() for k in ids): raise ValueError("machine IDs must be non-empty strings")
    ids.sort(); nominal=_finite(nominal_hz,"nominal_hz"); event=_finite(event_time_s,"event_time_s")
    if nominal<=0: raise ValueError("nominal_hz must be positive")
    t=tuple(_finite(x,"time_s") for x in time_s)
    if len(t)<3 or any(b<=a for a,b in zip(t,t[1:])): raise ValueError("time_s must contain at least three strictly increasing samples")
    if event<t[0] or event>t[-1]: raise ValueError("event_time_s must lie within the sampled interval")
    w={k:_finite(inertia_mws[k],f"inertia_mws[{k!r}]") for k in ids}
    if any(x<=0 for x in w.values()): raise ValueError("all inertia weights must be positive")
    total=math.fsum(w.values()); series={k:_time_series(t,generator_frequency_hz[k],f"frequency[{k}]")[1] for k in ids}
    coi=tuple(math.fsum(w[k]*series[k][i] for k in ids)/total for i in range(len(t)))
    start=next(i for i,x in enumerate(t) if x>=event); post=coi[start:]
    slopes=[]
    for i in range(1,len(t)):
        if t[i]<=event: continue
        left=max(t[i-1],event)
        lv=coi[i-1] if left==t[i-1] else coi[i-1]+(event-t[i-1])/(t[i]-t[i-1])*(coi[i]-coi[i-1])
        slopes.append((coi[i]-lv)/(t[i]-left))
    ni=start+min(range(len(post)),key=post.__getitem__); zi=start+max(range(len(post)),key=post.__getitem__)
    return {"metric":"coi_frequency_response","unit":"Hz","coi_frequency_hz":list(coi),
      "coi_frequency_nadir_hz":coi[ni],"coi_frequency_nadir_time_s":t[ni],
      "coi_frequency_zenith_hz":coi[zi],"coi_frequency_zenith_time_s":t[zi],
      "maximum_absolute_coi_rocof_hz_per_s":max(map(abs,slopes),default=0.0),
      "generator_max_deviation_from_coi_hz":{k:max(abs(series[k][i]-coi[i]) for i in range(start,len(t))) for k in ids},
      "total_inertia_mws":total,"machine_count":len(ids),"event_time_s":event,"nominal_frequency_hz":nominal}

def ringdown_damping_metrics(time_s, signal, *, event_time_s, minimum_peak_prominence=0.0):
    """Log-decrement estimator; threshold is absolute demeaned amplitude, not true prominence."""
    t,y=_time_series(time_s,signal,"signal"); event=_finite(event_time_s,"event_time_s")
    threshold=_finite(minimum_peak_prominence,"minimum_peak_prominence")
    if threshold<0: raise ValueError("minimum_peak_prominence must be non-negative")
    if event<t[0] or event>t[-1]: raise ValueError("event_time_s must lie within the sampled interval")
    start=next(i for i,x in enumerate(t) if x>=event); tt=t[start:]; tail=y[start:]
    mean=math.fsum(tail)/len(tail); c=[v-mean for v in tail]
    peaks=[i for i in range(1,len(c)-1) if c[i]>c[i-1] and c[i]>=c[i+1] and c[i]>threshold]
    if len(peaks)<2: return {"metric":"ringdown_damping","valid":False,"reason":"insufficient_positive_peaks","peak_count":len(peaks)}
    # Fit log peak amplitude against elapsed time.  Using all detected peaks
    # avoids the bias from averaging adjacent logarithmic decrements when the
    # sampled peak locations and the fitted DC offset vary slightly.
    peak_times=[tt[i] for i in peaks]
    peak_values=[c[i] for i in peaks]
    mean_t=math.fsum(peak_times)/len(peak_times)
    mean_log=math.fsum(math.log(v) for v in peak_values)/len(peak_values)
    denom=math.fsum((x-mean_t)**2 for x in peak_times)
    if denom<=0:
        return {"metric":"ringdown_damping","valid":False,"reason":"insufficient_peak_time_spread","peak_count":len(peaks)}
    slope=math.fsum((x-mean_t)*(math.log(v)-mean_log) for x,v in zip(peak_times,peak_values))/denom
    if slope>=0:
        return {"metric":"ringdown_damping","valid":False,"reason":"non_decaying_or_ambiguous_envelope","peak_count":len(peaks)}
    delta=-slope*math.fsum((b-a) for a,b in zip(peak_times,peak_times[1:]))/(len(peak_times)-1)
    period=math.fsum(b-a for a,b in zip(peak_times,peak_times[1:]))/(len(peak_times)-1)
    wd=2*math.pi/period; zeta=delta/math.sqrt((2*math.pi)**2+delta**2); wn=wd/math.sqrt(1-zeta**2)
    return {"metric":"ringdown_damping","valid":True,"damped_frequency_hz":1/period,"logarithmic_decrement":delta,
      "damping_ratio":zeta,"damped_angular_frequency_rad_per_s":wd,"estimated_undamped_angular_frequency_rad_per_s":wn,
      "peak_count":len(peaks),"estimator":"positive_peak_log_decrement"}
