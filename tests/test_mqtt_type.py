import pytest
from libdyson import get_device
from libdyson.cloud.device_info import DysonDeviceInfo
from libdyson.dyson_device import DysonFanDevice

from dyson_mcp.mqtt_type import (
    HOT_COOL_MQTT_TYPES,
    is_hot_cool_mqtt_type,
    resolve_mqtt_product_type,
)


def _info(**overrides):
    base = {
        "active": True,
        "serial": "ABC-123",
        "name": "Living Room",
        "version": "527KPF.01.02.003.0001",
        "credential": "secret",
        "auto_update": False,
        "new_version_available": False,
        "product_type": "527",
        "variant": "K",
    }
    base.update(overrides)
    return DysonDeviceInfo(**base)


def test_resolve_527k_from_variant():
    assert resolve_mqtt_product_type(_info()) == "527K"
    assert resolve_mqtt_product_type(_info(variant="k")) == "527K"


def test_resolve_527k_from_firmware_when_variant_missing():
    assert resolve_mqtt_product_type(_info(variant=None)) == "527K"


def test_resolve_direct_four_char_product_type():
    assert resolve_mqtt_product_type(_info(product_type="527E", variant=None)) == "527E"


def test_resolve_527_merged_not_used_for_mqtt():
    """Merged libdyson class code 527 must become 527K when variant present."""
    mqtt = resolve_mqtt_product_type(_info(product_type="527", variant="K"))
    assert mqtt != "527"
    assert mqtt == "527K"


@pytest.mark.parametrize("mqtt_type", sorted(HOT_COOL_MQTT_TYPES))
def test_hot_cool_mqtt_types_are_accepted_and_supported_by_libdyson(mqtt_type):
    assert is_hot_cool_mqtt_type(mqtt_type)
    device = get_device("TEST-SERIAL", "secret", mqtt_type)
    assert isinstance(device, DysonFanDevice)


@pytest.mark.parametrize(
    "bad_type",
    ["", "438", "438K", "358K", "527X", "527K_EXTRA", "527EXTRA"],
)
def test_is_hot_cool_mqtt_type_rejects_non_hot_cool_and_malformed(bad_type):
    assert not is_hot_cool_mqtt_type(bad_type)
