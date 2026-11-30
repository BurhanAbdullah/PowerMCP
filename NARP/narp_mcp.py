"""Thin MCP connector for the external NARP reliability-assessment engine.

NARP is intentionally not vendored. Set NARP_REPO to a checkout of the
MIT-licensed upstream reliability-assessment project before running a study.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

logger = logging.getLogger(__name__)
mcp = MCPServer("narp-resource-adequacy")

REQUIRED_INPUT_FILES = (
    "ZZMC.csv", "ZZUD.csv", "ZZLD.csv", "ZZTD.csv", "ZZTC.csv",
    "ZZFC.csv", "ZZOD.csv", "ZZDD.csv", "LEEI",
)
TERMINAL_STATES = {"completed", "failed", "cancelled"}
WORK_ROOT = Path(os.environ.get("POWERMCP_NARP_WORKDIR", Path.home() / ".powermcp" / "narp")).expanduser()
NARP_REPO = Path(os.environ.get("NARP_REPO", "")).expanduser() if os.environ.get("NARP_REPO") else None


def validate_input(test_dir: str) -> dict[str, Any]:
    """Check all card files unconditionally opened by NARP's input reader."""
    root = Path(test_dir).expanduser().resolve()
    if not root.is_dir():
        return {"valid": False, "path": str(root), "error": "Input path is not a directory"}
    missing = [name for name in REQUIRED_INPUT_FILES if not (root / name).is_file()]
    return {"valid": not missing, "path": str(root), "missing": missing}


def parse_output_text(text: str) -> dict[str, Any]:
    """Extract TABLE 12, TABLE 13 and pool-statistics records without dropping rows.

    TABLE 12 and pool-statistics layouts vary between NARP builds. Their original
    rows are retained verbatim. TABLE 13's interleaved PCT SD columns are excluded
    from the reported magnitude indices, following the NARP report column order.
    """
    lines = text.splitlines()
    result: dict[str, Any] = {"table_12": [], "table_13": [], "pool_statistics": []}

    def table_start(number: int) -> int | None:
        pattern = re.compile(rf"^\s*TABLE\s*{number}\b", re.IGNORECASE)
        return next((i for i, line in enumerate(lines) if pattern.search(line)), None)

    start12, start13 = table_start(12), table_start(13)
    if start12 is not None:
        end12 = start13 if start13 is not None and start13 > start12 else len(lines)
        result["table_12"] = [line.rstrip() for line in lines[start12:end12] if line.strip()]

    if start13 is not None:
        # TABLE 13 continues until the next numbered TABLE or end of report.
        end13 = next((i for i in range(start13 + 1, len(lines))
                      if re.match(r"^\s*TABLE\s+\d+\b", lines[i], re.I)), len(lines))
        for line in lines[start13:end13]:
            stripped = line.strip()
            if not re.match(r"^A\d+\b", stripped, re.I):
                continue
            tokens = stripped.split()
            values: list[float] = []
            for token in tokens[1:]:
                try:
                    values.append(float(token.replace(",", "")))
                except ValueError:
                    continue
            # Columns: PEAK, INSTALLED, PCT_RES, HLOLE_MAGN, HLOLE_PCT_SD,
            # EUE_MAGN, EUE_PCT_SD, LOLE_MAGN, LOLE_PCT_SD.
            if len(values) >= 8:
                result["table_13"].append({
                    "area": tokens[0],
                    "peak": values[0],
                    "installed": values[1],
                    "pct_res": values[2],
                    "hlole": values[3],
                    "eue": values[5],
                    "lole": values[7],
                })
            else:
                result["table_13"].append({"area": tokens[0], "raw": stripped})

    # NARP pool-statistics rows begin with AV and are not part of TABLE 12/13.
    result["pool_statistics"] = [
        line.rstrip() for line in lines
        if re.match(r"^\s*AV\b", line, re.IGNORECASE)
    ]
    return result


def _read_metadata(job_dir: Path) -> dict[str, Any]:
    path = job_dir / "metadata.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write_metadata(job: dict[str, Any]) -> None:
    path = Path(job["job_dir"]) / "metadata.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=2), encoding="utf-8")
    tmp.replace(path)


class NarpJobs:
    """Persistent job metadata and cancellable child-process management."""

    def __init__(self, work_root: Path = WORK_ROOT, narp_repo: Path | None = NARP_REPO):
        self.work_root = work_root.expanduser().resolve()
        self.work_root.mkdir(parents=True, exist_ok=True)
        self.narp_repo = narp_repo.expanduser().resolve() if narp_repo else None
        self._lock = threading.RLock()
        self._processes: dict[str, subprocess.Popen] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="narp")
        self._jobs: dict[str, dict[str, Any]] = {}
        for metadata in self.work_root.glob("job_*/metadata.json"):
            job = _read_metadata(metadata.parent)
            if job.get("id"):
                if job.get("status") == "running":
                    job.update(status="interrupted", error="Server restarted while the NARP process was running")
                    _write_metadata(job)
                self._jobs[job["id"]] = job

    def _new_job(self, input_dir: str) -> dict[str, Any]:
        validation = validate_input(input_dir)
        if not validation["valid"]:
            raise ValueError(f"Invalid NARP input; missing required files: {', '.join(validation['missing'])}")
        if self.narp_repo is None or not (self.narp_repo / "reliabilityassessment" / "monte_carlo" / "narpMain.py").is_file():
            raise RuntimeError("NARP engine not configured. Clone the upstream reliability-assessment repository and set NARP_REPO.")
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        job_dir = self.work_root / job_id
        shutil.copytree(Path(input_dir).expanduser().resolve(), job_dir)
        job = {"id": job_id, "status": "pending", "job_dir": str(job_dir),
               "created_at": time.time(), "started_at": None, "finished_at": None,
               "error": None, "returncode": None}
        with self._lock:
            self._jobs[job_id] = job
            _write_metadata(job)
        return job

    def submit(self, input_dir: str) -> dict[str, Any]:
        job = self._new_job(input_dir)
        self._executor.submit(self._run, job["id"])
        return {"job_id": job["id"], "status": "pending", "job_dir": job["job_dir"]}

    def run_sync(self, input_dir: str) -> dict[str, Any]:
        job = self._new_job(input_dir)
        self._run(job["id"])
        return self.status(job["id"])

    def _run(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs[job_id]
            if job["status"] == "cancelled":
                return
            job.update(status="running", started_at=time.time())
            _write_metadata(job)
        job_dir = Path(job["job_dir"])
        log_path = job_dir / "run.log"
        output_path = job_dir / "output_python.txt"
        code = (
            "from reliabilityassessment.monte_carlo.narpMain import narpMain; "
            "import sys; narpMain(sys.argv[1])"
        )
        env = os.environ.copy()
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(self.narp_repo) + (os.pathsep + existing if existing else "")
        try:
            with log_path.open("w", encoding="utf-8") as log:
                proc = subprocess.Popen(
                    [sys.executable, "-u", "-c", code, str(job_dir)],
                    cwd=str(job_dir), env=env, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT,
                )
                with self._lock:
                    self._processes[job_id] = proc
                    # Cancellation may race with Popen creation. Re-check the
                    # persisted state after publishing the process handle.
                    if self._jobs[job_id]["status"] == "cancelled" and proc.poll() is None:
                        proc.terminate()
                returncode = proc.wait()
            with self._lock:
                current = self._jobs[job_id]
                if current["status"] == "cancelled":
                    return
                if returncode != 0:
                    raise RuntimeError(f"NARP exited with code {returncode}; inspect {log_path}")
                if not output_path.is_file() or output_path.stat().st_size == 0:
                    raise RuntimeError("NARP exited successfully but did not produce output_python.txt")
                current.update(status="completed", returncode=returncode, finished_at=time.time())
                _write_metadata(current)
        except Exception as exc:
            with self._lock:
                current = self._jobs[job_id]
                if current["status"] != "cancelled":
                    current.update(status="failed", error=f"{type(exc).__name__}: {exc}",
                                   returncode=getattr(locals().get("proc"), "returncode", None),
                                   finished_at=time.time())
                    _write_metadata(current)
        finally:
            with self._lock:
                self._processes.pop(job_id, None)

    def status(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            if job_id not in self._jobs:
                raise KeyError(job_id)
            return {k: v for k, v in self._jobs[job_id].items() if k != "job_dir"} | {
                "job_dir": self._jobs[job_id]["job_dir"]
            }

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j["created_at"], reverse=True)
            return [self.status(j["id"]) for j in jobs[:limit]]

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job["status"] in TERMINAL_STATES:
                return False
            proc = self._processes.get(job_id)
            job.update(status="cancelled", finished_at=time.time())
            _write_metadata(job)
            if proc is not None and proc.poll() is None:
                proc.terminate()
                return True
            return True

    def output(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            if job_id not in self._jobs:
                raise KeyError(job_id)
            job_dir = Path(self._jobs[job_id]["job_dir"])
            status = self._jobs[job_id]["status"]
        path = job_dir / "output_python.txt"
        if not path.is_file():
            return {"job_id": job_id, "status": status, "available": False}
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"job_id": job_id, "status": status, "available": True,
                "output": text, "summary": parse_output_text(text)}


_jobs: NarpJobs | None = None


def _get_jobs() -> NarpJobs:
    global _jobs
    if _jobs is None:
        _jobs = NarpJobs()
    return _jobs


def _guard(fn):
    try:
        return {"success": True, "result": fn()}
    except (ValueError, RuntimeError, KeyError) as exc:
        return {"success": False, "error": str(exc)}
    except Exception as exc:  # keep MCP error envelope consistent
        logger.exception("NARP connector operation failed")
        return {"success": False, "error": f"{type(exc).__name__}: {exc}"}


@mcp.tool()
def narp_validate_input(input_dir: str) -> dict:
    """Validate the complete set of input cards read by the NARP pipeline."""
    return _guard(lambda: validate_input(input_dir))


@mcp.tool()
def narp_submit(input_dir: str) -> dict:
    """Submit a sequential Monte Carlo resource-adequacy run asynchronously."""
    return _guard(lambda: _get_jobs().submit(input_dir))


@mcp.tool()
def narp_run(input_dir: str) -> dict:
    """Run NARP synchronously and return the terminal job status."""
    return _guard(lambda: _get_jobs().run_sync(input_dir))


@mcp.tool()
def narp_job_status(job_id: str) -> dict:
    """Retrieve persisted status for a NARP job, including after server restart."""
    return _guard(lambda: _get_jobs().status(job_id))


@mcp.tool()
def narp_list_jobs(limit: int = 50) -> dict:
    """List recent NARP jobs (limit 1–500)."""
    return _guard(lambda: _get_jobs().list(limit))


@mcp.tool()
def narp_cancel(job_id: str) -> dict:
    """Cancel a pending/running NARP job and terminate its child process."""
    return _guard(lambda: {"cancelled": _get_jobs().cancel(job_id)})


@mcp.tool()
def narp_get_results(job_id: str) -> dict:
    """Return raw NARP output plus structured TABLE 12/13 and pool-statistics rows."""
    return _guard(lambda: _get_jobs().output(job_id))


if __name__ == "__main__":
    mcp.run(transport="stdio")
