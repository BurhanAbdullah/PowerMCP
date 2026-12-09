import pytest
from powermcp.transient_energy import transient_energy_metrics


def test_kinetic_energy_deviation_and_accelerating_work():
    r=transient_energy_metrics([0,1,2], {"G1":[1,1.1,1.2]}, {"G1":100},
                               {"G1":[0,10,10]}, event_time_s=0)
    assert r["system_kinetic_energy_deviation_mws"] == pytest.approx([0,21,44])
    assert r["accelerating_work_mws_by_machine"]["G1"] == pytest.approx([0,5,15])


def test_energy_rejects_nonpositive_speed_and_inconsistent_machines():
    with pytest.raises(ValueError, match="positive"):
        transient_energy_metrics([0,1], {"G1":[1,0]}, {"G1":10}, event_time_s=0)
    with pytest.raises(ValueError, match="identical"):
        transient_energy_metrics([0,1], {"G1":[1,1]}, {"G2":10}, event_time_s=0)
