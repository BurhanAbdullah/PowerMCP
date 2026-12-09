# COI frequency and ring-down damping

This extension adds two engine-independent post-processing functions.

- `coi_frequency_metrics` computes the inertia-weighted center-of-inertia
  frequency from explicit generator-frequency channels and positive inertia
  weights on a common MW·s base. It reports COI nadir, zenith, sampled RoCoF,
  and each machine's maximum deviation from COI.
- `ringdown_damping_metrics` estimates damped frequency and damping ratio
  from positive local maxima of a post-event demeaned signal using logarithmic
  decrement.

The ring-down estimator is deliberately conservative: insufficient peaks or
a non-decaying envelope return `valid=false`, not a fabricated damping value.
It assumes a sufficiently isolated, approximately single-mode response and
does not replace eigenvalue analysis, Prony analysis, or validated modal
identification. No filtering, resampling, unit conversion, inertia inference,
or stability thresholds are applied.
