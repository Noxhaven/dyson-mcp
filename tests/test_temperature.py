from dyson_mcp.temperature import celsius_to_kelvin, kelvin_to_celsius


def test_celsius_kelvin_roundtrip():
    assert round(kelvin_to_celsius(celsius_to_kelvin(22)), 2) == 22.0
