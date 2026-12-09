# Energy-based transient metrics

`transient_energy_metrics` computes machine and aggregate kinetic-energy
deviation from nominal speed using explicitly supplied inertia weights and
per-unit rotor-speed trajectories. Optional accelerating-power traces are
integrated with the trapezoidal rule to report cumulative accelerating work.

The caller is responsible for consistent machine MVA bases and inertia units.
The reported kinetic-energy deviation and accelerating work are separate
quantities: losses, damping, network exchange, model conventions, and numerical
integration mean they must not be assumed identical. This is a trajectory
diagnostic, not a transient-stability certificate or an energy-function
stability boundary. No machine grouping, damping model, or critical-energy
threshold is inferred.
