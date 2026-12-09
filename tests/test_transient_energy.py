import pytest
from powermcp.transient_energy import transient_energy_metrics

def test_kinetic_energy_and_work():
    r=transient_energy_metrics([0,1,2],{"G1":[1,1.1,1.2]},{"G1":100},{"G1":[0,10,10]},event_time_s=0)
    assert r["system_kinetic_energy_deviation_mws"]==pytest.approx([0,21,44])
    assert r["accelerating_work_mws_by_machine"]["G1"]==pytest.approx([0,5,15])

def test_event_between_samples_starts_work_at_event():
    # The post-event samples are at 1.0 s and 1.5 s. The first
    # trapezoid spans 0.5 s (event to 1.0 s); the second spans 0.5 s.
    r=transient_energy_metrics([0,1,1.5],{"G1":[1,1.1,1.2]},{"G1":100},{"G1":[0,10,10]},event_time_s=.5)
    assert r["accelerating_work_mws_by_machine"]["G1"]==pytest.approx([0,3.75,8.75])
    assert r["system_kinetic_energy_deviation_mws"][0]==pytest.approx(10.25)

def test_event_aligned_work_uses_actual_sample_interval():
    # With the final sample at 2.0 s, the final interval is 1.0 s,
    # so the accumulated work must be 13.75 MW*s, not 8.75 MW*s.
    r=transient_energy_metrics([0,1,2],{"G1":[1,1.1,1.2]},{"G1":100},{"G1":[0,10,10]},event_time_s=.5)
    assert r["accelerating_work_mws_by_machine"]["G1"]==pytest.approx([0,3.75,13.75])

def test_invalid_speed_and_machine_sets():
    with pytest.raises(ValueError,match="positive"):
        transient_energy_metrics([0,1],{"G1":[1,0]},{"G1":10},event_time_s=0)
    with pytest.raises(ValueError,match="identical"):
        transient_energy_metrics([0,1],{"G1":[1,1]},{"G2":10},event_time_s=0)
    with pytest.raises(TypeError,match="mapping"):
        transient_energy_metrics([0,1],{"G1":[1,1]},None,event_time_s=0)
