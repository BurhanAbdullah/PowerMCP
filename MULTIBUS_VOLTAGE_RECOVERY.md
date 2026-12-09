# Multi-bus voltage recovery

`multibus_voltage_recovery` evaluates explicitly supplied per-unit voltage
traces on a shared, strictly increasing time vector. It reports per-bus
minimum/maximum voltage, sag depth, out-of-band sample count, sampled sustained
recovery time, weakest bus, unrecovered buses, and network-wide counts.

The routine does not infer bus roles, topology, voltage bases, or protection
limits. Limits and event time are caller-supplied. Recovery is a sampled-data
criterion; it is not a continuous-time or ride-through certification. All bus
traces must have equal lengths and represent the same time base.
