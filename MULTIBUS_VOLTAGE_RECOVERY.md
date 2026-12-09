# Multi-bus voltage recovery

`multibus_voltage_recovery` evaluates explicitly supplied per-unit voltage traces on a shared, strictly increasing time vector. It reports per-bus minimum/maximum voltage, sag depth, out-of-band sample count, estimated out-of-band duration, sampled sustained recovery time, weakest bus, unrecovered buses, and network-wide summaries.

Out-of-band duration is estimated by trapezoidal integration of a sample-wise in/out-of-band indicator over the post-event record. This is an approximation whose accuracy depends on sampling resolution; it does not locate threshold crossings between samples. Recovery time is the first sampled instant after the last post-event out-of-band sample, provided the remaining record spans the requested duration. These sampled-data criteria are not continuous-time guarantees.

The caller supplies voltage limits, event time, and recovery duration; the function does not infer bus roles, topology, voltage bases, or protection limits. All traces must share a time base and equal length.
