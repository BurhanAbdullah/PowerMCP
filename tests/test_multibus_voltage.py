import pytest
from powermcp.multibus_voltage import multibus_voltage_recovery

def test_multibus_voltage_identifies_weakest_bus_and_recovery():
    r=multibus_voltage_recovery([0,1,2,3],{"BUS1":[1,.8,.95,1],"BUS2":[1,.7,.85,.9]},
      event_time_s=1,lower_limit_pu=.9,upper_limit_pu=1.1,recovery_duration_s=1)
    assert r["weakest_bus"]=="BUS2"
    assert r["network_minimum_voltage_pu"]==pytest.approx(.7)
    assert r["network_recovery_complete"] is False
    assert r["network_unrecovered_bus_ids"]==["BUS2"]
    assert r["per_bus"]["BUS1"]["estimated_out_of_band_duration_s"]==pytest.approx(.5)
    assert r["per_bus"]["BUS2"]["estimated_out_of_band_duration_s"]==pytest.approx(1.5)

def test_multibus_rejects_mismatched_trace_and_bad_time():
    with pytest.raises(ValueError,match="length"):
        multibus_voltage_recovery([0,1],{"B1":[1]},event_time_s=0,lower_limit_pu=.9,upper_limit_pu=1.1)
    with pytest.raises(ValueError,match="strictly increasing"):
        multibus_voltage_recovery([0,0],{"B1":[1,1]},event_time_s=0,lower_limit_pu=.9,upper_limit_pu=1.1)

def test_multibus_rejects_non_mapping_input():
    with pytest.raises(ValueError,match="non-empty mapping"):
        multibus_voltage_recovery([0,1],None,event_time_s=0,lower_limit_pu=.9,upper_limit_pu=1.1)
