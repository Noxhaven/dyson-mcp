"""Dyson heat targets use Kelvin; hmax is stored as round(kelvin * 10)."""


def celsius_to_kelvin(celsius: float) -> float:
    return celsius + 273.15


def kelvin_to_celsius(kelvin: float) -> float:
    return kelvin - 273.15


def kelvin_to_hmax(kelvin: float) -> str:
    return f"{round(kelvin * 10):04d}"


def hmax_to_kelvin(hmax: str) -> float:
    return int(hmax) / 10.0