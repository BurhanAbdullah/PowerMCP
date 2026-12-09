import math
import pytest
from powermcp.coi_frequency import coi_frequency_metrics, ringdown_damping_metrics

def test_coi_frequency_is_inertia_weighted():
    r=coi_frequency_metrics([0,1,2],{"G1":[50,49,50],"G2":[50,48,50]},{"G1":2,"G2":1},nominal_hz=50,event_time_s=0)
    assert r["coi_frequency_hz"]==pytest.approx([50,48.6666667,50])
    assert r["coi_frequency_nadir_hz"]==pytest.approx(48.6666667)
    assert r["total_inertia_mws"]==3

def test_coi_validation():
    with pytest.raises(ValueError,match="identical"):
        coi_frequency_metrics([0,1,2],{"G1":[1,1,1]},{"G2":1},nominal_hz=50,event_time_s=0)
    with pytest.raises(ValueError,match="positive"):
        coi_frequency_metrics([0,1,2],{"G1":[1,1,1]},{"G1":0},nominal_hz=50,event_time_s=0)
    with pytest.raises(TypeError,match="mapping"):
        coi_frequency_metrics([0,1,2],{"G1":[1,1,1]},None,nominal_hz=50,event_time_s=0)

def test_rocof_uses_only_post_event_fraction_of_straddling_interval():
    r=coi_frequency_metrics([0,1,2],{"G1":[50,40,39]},{"G1":1},nominal_hz=50,event_time_s=.5)
    assert r["maximum_absolute_coi_rocof_hz_per_s"]==pytest.approx(10)

def test_ringdown_recovers_synthetic_damping():
    t=[i*.01 for i in range(1200)]; zeta,fn=.08,1.2
    wd=2*math.pi*fn*math.sqrt(1-zeta*zeta)
    y=[math.exp(-zeta*2*math.pi*fn*x)*math.cos(wd*x) for x in t]
    r=ringdown_damping_metrics(t,y,event_time_s=.1)
    assert r["valid"] is True
    assert r["damping_ratio"]==pytest.approx(zeta,abs=.025)
    assert r["damped_frequency_hz"]==pytest.approx(fn*math.sqrt(1-zeta*zeta),abs=.03)

def test_ringdown_insufficient_peaks_has_no_damping_value():
    r=ringdown_damping_metrics([0,1,2,3],[0,1,0,-1],event_time_s=0)
    assert r["valid"] is False
    assert "damping_ratio" not in r
    assert r["reason"]=="insufficient_positive_peaks"
