# Critical clearing time estimation

`estimate_critical_clearing_time` performs bounded bisection around a caller-supplied stable/unstable clearing-time bracket. The callback must return a Python boolean for every evaluation. The lower endpoint must be stable and the upper endpoint unstable.

The callback is responsible for executing a complete fault simulation and applying an explicit, documented stability criterion. This utility does not launch PowerFactory, PSS/E, PSCAD, or another engine, and does not define a universal rotor-angle, voltage, or frequency pass/fail criterion. It assumes a monotone stable-to-unstable boundary within the supplied bracket. The returned interval and evaluation history preserve numerical uncertainty; the midpoint must not be reported as more precise than the bracket or simulation time resolution.
