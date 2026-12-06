from libdyson.cloud.device_info import DysonDeviceInfo

from dyson_mcp.mqtt_type import is_hot_cool_mqtt_type, resolve_mqtt_product_type


def _info(**overrides):
    base = dict(
        active=True,
        serial="ABC-123",
        name="Living Room",
        version="527KPF.01.02.003.0001",
        credential="secret",
        auto_update=False,
        new_version_available=False,
        product_type="527",
        variant="K",
    )
    base.update(overrides)
    return DysonDeviceInfo(**base)


def test_resolve_527k_from_variant():
    assert resolve_mqtt_product_type(_info()) == "527K"


def test_resolve_527k_from_firmware_when_variant_missing():
    assert (
        resolve_mqtt_product_type(_info(variant=None))
        == "527K"
    )


def test_resolve_527_merged_not_used_for_mqtt():
    """Merged libdyson class code 527 must become 527K when variant present."""
    mqtt = resolve_mqtt_product_type(_info(product_type="527", variant="K"))
    assert mqtt != "527"
    assert mqtt == "527K"


def test_is_hot_cool_mqtt_type():
    assert is_hot_cool_mqtt_type("527K")
    assert is_hot_cool_mqtt_type("527")
    assert not is_hot_cool_mqtt_type("438")