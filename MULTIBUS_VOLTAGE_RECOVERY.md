# Multi-bus voltage recovery

`multibus_voltage_recovery` evaluates explicitly supplied per-unit voltage traces on a shared, strictly increasing time vector. It reports per-bus minimum/maximum voltage, sag depth, out-of-band sample count, sampled sustained recovery time, weakest bus, unrecovered buses, and network-wide counts.

Recovery time is the first sampled instant after the last post-event out-of-band sample, provided the remaining record spans the requested duration. This sampled-data criterion is not a continuous-time guarantee. The caller supplies voltage limits, event time, and recovery duration; the function does not infer bus roles, topology, voltage bases, or protection limits. All traces must share a time base and equal length.
