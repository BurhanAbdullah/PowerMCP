import pytest
from powermcp.critical_clearing_time import estimate_critical_clearing_time


def test_cct_bisection_finds_known_threshold():
    r=estimate_critical_clearing_time(lambda t:t<=0.237,
        lower_clearing_time_s=.1, upper_clearing_time_s=.5,
        time_tolerance_s=1e-4)
    assert r["converged"] is True
    assert r["estimated_critical_clearing_time_s"] == pytest.approx(.237, abs=1e-4)


def test_cct_requires_stable_unstable_bracket():
    with pytest.raises(ValueError, match="stable lower"):
        estimate_critical_clearing_time(lambda t:True,
            lower_clearing_time_s=.1, upper_clearing_time_s=.5)


def test_cct_validates_tolerance_and_iteration_cap():
    with pytest.raises(ValueError, match="positive time_tolerance"):
        estimate_critical_clearing_time(lambda t: t<1,
            lower_clearing_time_s=.1, upper_clearing_time_s=2,
            time_tolerance_s=0)
    with pytest.raises(ValueError, match="max_iterations"):
        estimate_critical_clearing_time(lambda t: t<1,
            lower_clearing_time_s=.1, upper_clearing_time_s=2,
            max_iterations=0)
