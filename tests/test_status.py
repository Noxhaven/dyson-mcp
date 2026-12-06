from dyson_mcp.status import air_quality_summary, map_status


class FakeDevice:
    is_on = True
    auto_mode = False
    speed = 4
    night_mode = False
    oscillation = True
    temperature = 296.0
    humidity = 45
    particulate_matter_2_5 = 8
    particulate_matter_10 = 12
    volatile_organic_compounds = 2.5
    nitrogen_dioxide = 1.0
    hepa_filter_life = 88
    carbon_filter_life = 90
    heat_target = 295.2
    heat_mode_is_on = True
    heat_status_is_on = False
    oscillation_angle_low = 45
    oscillation_angle_high = 180


def test_air_quality_summary():
    assert air_quality_summary(8) == "good"
    assert air_quality_summary(20) == "moderate"


def test_map_status_fake():
    data = map_status(FakeDevice(), name="Living Room")
    assert data["device"] == "Living Room"
    assert data["power"] is True
    assert data["fan_speed"] == 4
    assert data["target_temp_c"] == 22.1
    assert data["environment"]["pm2_5"] == 8
    assert data["environment"]["air_quality_summary"] == "good"
    assert data["filters"]["hepa_life_pct"] == 88