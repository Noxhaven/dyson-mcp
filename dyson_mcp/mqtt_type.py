from __future__ import annotations

from libdyson.cloud.device_info import (
    CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE,
    DysonDeviceInfo,
    map_product_type_to_device_type,
)
from libdyson.const import (
    DEVICE_TYPE_PURE_COOL,
    DEVICE_TYPE_PURE_HOT_COOL,
    DEVICE_TYPE_PURE_HUMIDIFY_COOL,
)

_VARIANT_BASES = ("438", "527", "358")
_MERGED_TYPES = {
    DEVICE_TYPE_PURE_COOL,
    DEVICE_TYPE_PURE_HOT_COOL,
    DEVICE_TYPE_PURE_HUMIDIFY_COOL,
}


def resolve_mqtt_product_type(info: DysonDeviceInfo) -> str | None:
    """Return the product type string used in MQTT topics (e.g. 527K not merged 527)."""
    product_type = (info.product_type or "").strip()
    variant = (info.variant or "").strip().upper()

    if product_type in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE and product_type not in _MERGED_TYPES:
        return product_type

    if len(product_type) == 4 and product_type[:3] in _VARIANT_BASES:
        if product_type in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
            return product_type

    if product_type in _VARIANT_BASES and variant:
        combined = f"{product_type}{variant}"
        if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
            return combined

    if product_type in _VARIANT_BASES and info.version and len(info.version) >= 4:
        prefix = info.version[:4]
        if prefix.startswith(product_type) and len(prefix) == 4:
            potential = prefix[3].upper()
            if potential in ("E", "K", "M"):
                combined = f"{product_type}{potential}"
                if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
                    return combined

    mapped = map_product_type_to_device_type(
        product_type, info.serial, variant or None, info.name
    )
    if mapped in _MERGED_TYPES and variant:
        combined = f"{mapped}{variant}"
        if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
            return combined
    if mapped in _MERGED_TYPES and info.version and len(info.version) >= 4:
        prefix = info.version[:4]
        if prefix[:3] == mapped and len(prefix) == 4:
            potential = prefix[3].upper()
            if potential in ("E", "K", "M"):
                combined = f"{mapped}{potential}"
                if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
                    return combined
    return mapped


def is_hot_cool_mqtt_type(mqtt_type: str) -> bool:
    base = mqtt_type[:3] if len(mqtt_type) >= 4 and mqtt_type[3] in "EKM" else mqtt_type
    return base == DEVICE_TYPE_PURE_HOT_COOL or mqtt_type in {
        "455",
        "527",
        "527E",
        "527K",
        "527M",
    }