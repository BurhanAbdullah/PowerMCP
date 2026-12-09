# Energy-based transient metrics

`transient_energy_metrics` computes machine and aggregate kinetic-energy deviation from nominal speed using explicit inertia weights and per-unit rotor-speed trajectories. The inertia input is stored kinetic energy at nominal speed (H_i multiplied by machine MVA base), in MW·s. Optional accelerating-power traces are integrated using the trapezoidal rule from the specified event time; if the event lies between samples, power and rotor speed are linearly interpolated to the event before integration/evaluation.

Kinetic-energy deviation and accelerating work are reported separately. Losses, damping, network exchange, model conventions, and numerical integration mean they must not be assumed identical. This is a trajectory diagnostic, not a transient-stability certificate or energy-function stability boundary. The caller is responsible for consistent machine bases, units, channel alignment, and the physical interpretation of accelerating power.
