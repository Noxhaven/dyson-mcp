from dyson_mcp.temperature import (
    celsius_to_kelvin,
    hmax_to_kelvin,
    kelvin_to_celsius,
    kelvin_to_hmax,
)


def test_celsius_kelvin_roundtrip():
    assert round(kelvin_to_celsius(celsius_to_kelvin(22)), 2) == 22.0


def test_hmax_encoding():
    from pytest import approx

    k = celsius_to_kelvin(22)
    assert hmax_to_kelvin(kelvin_to_hmax(k)) == approx(k, rel=1e-3)