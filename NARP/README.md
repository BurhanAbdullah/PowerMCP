# NARP resource-adequacy connector

PowerMCP exposes a thin MCP adapter for the upstream NARP sequential Monte Carlo
resource-adequacy engine. It does **not** vendor or redistribute NARP source code.

NARP computes resource-adequacy indices including loss-of-load expectation
(LOLE), hourly loss-of-load expectation (HLOLE), and expected unserved energy
(EUE). These metrics support long-term generation and transmission adequacy
assessment.

## Install and configure the engine

1. Clone the upstream MIT-licensed engine:
   `git clone https://github.com/Breakthrough-Energy/reliability-assessment.git`
2. Install its documented Python dependencies in the same environment as PowerMCP.
3. Set `NARP_REPO` to the absolute path of that checkout.
4. Optionally set `POWERMCP_NARP_WORKDIR`; the default is
   `~/.powermcp/narp`.

The connector deliberately does not declare a direct Git dependency: the upstream
project is installed separately and is not included in the PowerMCP wheel.

## Run

```bash
powermcp run narp
```

Tools:
- `narp_validate_input`: checks all nine input artefacts read by NARP,
  including `ZZFC.csv`, `ZZOD.csv`, and `ZZDD.csv`.
- `narp_submit` / `narp_run`: asynchronous / synchronous simulation.
- `narp_job_status` / `narp_list_jobs`: inspect persistent job metadata.
- `narp_cancel`: terminate a running child process or cancel a pending job.
- `narp_get_results`: retrieve the raw report and structured TABLE 12,
  TABLE 13, and pool-statistics records.

A job is marked completed only when the NARP process exits successfully **and**
a non-empty `output_python.txt` report exists. The adapter calls
`narpMain(TEST_DIR)` as a Python function; it does not execute the upstream
module as a script.
