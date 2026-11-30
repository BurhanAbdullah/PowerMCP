from __future__ import annotations

import json
from pathlib import Path

from NARP.narp_mcp import NarpJobs, parse_output_text, validate_input


REQUIRED = ("ZZMC.csv", "ZZUD.csv", "ZZLD.csv", "ZZTD.csv", "ZZTC.csv",
            "ZZFC.csv", "ZZOD.csv", "ZZDD.csv", "LEEI")


def _case(root: Path) -> Path:
    root.mkdir()
    for name in REQUIRED:
        (root / name).write_text("fixture\n", encoding="utf-8")
    return root


def _fake_engine(root: Path, *, write_output: bool) -> Path:
    package = root / "reliabilityassessment" / "monte_carlo"
    package.mkdir(parents=True)
    (root / "reliabilityassessment" / "__init__.py").write_text("")
    (package / "__init__.py").write_text("")
    body = (
        "from pathlib import Path\n"
        "def narpMain(test_dir):\n"
        + ("    Path('output_python.txt').write_text('TABLE 12\\n1 AV 2 3\\nTABLE 13\\nA1 100 120 5 1.1 0.1 2.2 0.2 3.3 0.3\\nAV POOL 4\\n')\n"
           if write_output else "    pass\n")
    )
    (package / "narpMain.py").write_text(body, encoding="utf-8")
    return root


def test_validate_input_checks_all_narp_cards(tmp_path):
    case = _case(tmp_path / "case")
    assert validate_input(str(case)) == {
        "valid": True, "path": str(case.resolve()), "missing": []
    }
    (case / "ZZFC.csv").unlink()
    result = validate_input(str(case))
    assert result["valid"] is False
    assert result["missing"] == ["ZZFC.csv"]


def test_validate_input_rejects_non_directory(tmp_path):
    file_path = tmp_path / "not-a-directory"
    file_path.write_text("x")
    assert validate_input(str(file_path))["valid"] is False


def test_parser_retains_table12_all_rows_and_pool_statistics():
    report = """TABLE 12
1 AV 1.0 2.0 3.0
2 AV 4.0 5.0 6.0
TABLE 13
A1 100 120 5 1.1 0.1 2.2 0.2 3.3 0.3
A2 200 220 6 4.4 0.4 5.5 0.5 6.6 0.6
AV POOL 99.0
"""
    parsed = parse_output_text(report)
    assert len(parsed["table_12"]) == 3
    assert [row["area"] for row in parsed["table_13"]] == ["A1", "A2"]
    assert parsed["table_13"][0] == {
        "area": "A1", "peak": 100.0, "installed": 120.0, "pct_res": 5.0,
        "hlole": 1.1, "eue": 2.2, "lole": 3.3,
    }
    assert parsed["pool_statistics"] == ["AV POOL 99.0"]


def test_job_manager_invokes_narp_function_and_requires_output(tmp_path):
    case = _case(tmp_path / "case")
    engine = _fake_engine(tmp_path / "engine", write_output=True)
    manager = NarpJobs(tmp_path / "jobs", engine)
    result = manager.run_sync(str(case))
    assert result["status"] == "completed"
    output = manager.output(result["id"])
    assert output["available"] is True
    assert output["summary"]["table_13"][0]["hlole"] == 1.1


def test_zero_exit_without_report_is_not_success(tmp_path):
    case = _case(tmp_path / "case")
    engine = _fake_engine(tmp_path / "engine", write_output=False)
    manager = NarpJobs(tmp_path / "jobs", engine)
    result = manager.run_sync(str(case))
    assert result["status"] == "failed"
    assert "did not produce output_python.txt" in result["error"]


def test_job_metadata_is_rehydrated_after_restart(tmp_path):
    case = _case(tmp_path / "case")
    engine = _fake_engine(tmp_path / "engine", write_output=False)
    manager = NarpJobs(tmp_path / "jobs", engine)
    job = manager._new_job(str(case))
    persisted = json.loads((Path(job["job_dir"]) / "metadata.json").read_text())
    assert persisted["id"] == job["id"]
    restarted = NarpJobs(tmp_path / "jobs", engine)
    assert restarted.status(job["id"])["status"] == "pending"
