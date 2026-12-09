# COI frequency and ring-down damping

This extension provides two engine-independent post-processing functions.

- `coi_frequency_metrics` computes inertia-weighted center-of-inertia frequency from explicit generator-frequency channels. The supplied weights are stored kinetic energy at nominal speed, H_i multiplied by machine MVA base, in MW·s on a consistent base. It reports sampled COI nadir/zenith, event-aligned piecewise-linear RoCoF, and each machine's maximum sampled deviation from COI.
- `ringdown_damping_metrics` estimates damped frequency and damping ratio from positive local maxima of the demeaned post-event signal using logarithmic decrement.

The ring-down threshold argument retains its historical name for compatibility but is an absolute demeaned peak-amplitude threshold, not a true peak-prominence calculation. The estimator assumes an approximately isolated single-mode exponentially decaying response. Insufficient peaks or a non-decaying adjacent-peak envelope return valid=false. This is not a substitute for eigenvalue analysis, Prony analysis, or validated modal identification. No filtering, resampling, unit conversion, inertia inference, or stability threshold is applied.
