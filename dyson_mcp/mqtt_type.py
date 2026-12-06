from __future__ import annotations

from libdyson.cloud.device_info import (
    CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE,
    DysonDeviceInfo,
    map_product_type_to_device_type,
)
from libdyson.const import (
    DEVICE_TYPE_PURE_COOL,
    DEVICE_TYPE_PURE_HOT_COOL,
    DEVICE_TYPE_PURE_HOT_COOL_LINK,
    DEVICE_TYPE_PURE_HUMIDIFY_COOL,
    DEVICE_TYPE_PURIFIER_HOT_COOL_E,
    DEVICE_TYPE_PURIFIER_HOT_COOL_K,
    DEVICE_TYPE_PURIFIER_HOT_COOL_M,
)

_MERGED_TYPES = frozenset(
    {
        DEVICE_TYPE_PURE_COOL,
        DEVICE_TYPE_PURE_HOT_COOL,
        DEVICE_TYPE_PURE_HUMIDIFY_COOL,
    }
)
_VARIANT_SUFFIXES = ("E", "K", "M")

HOT_COOL_MQTT_TYPES = frozenset(
    {
        DEVICE_TYPE_PURE_HOT_COOL_LINK,
        DEVICE_TYPE_PURE_HOT_COOL,
        DEVICE_TYPE_PURIFIER_HOT_COOL_E,
        DEVICE_TYPE_PURIFIER_HOT_COOL_K,
        DEVICE_TYPE_PURIFIER_HOT_COOL_M,
    }
)


def _resolve_variant(base: str, variant: str, version: str | None) -> str | None:
    if base not in _MERGED_TYPES:
        return None
    if variant:
        combined = f"{base}{variant}"
        if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
            return combined
    if version and len(version) >= 4 and version.startswith(base):
        suffix = version[3].upper()
        if suffix in _VARIANT_SUFFIXES:
            combined = f"{base}{suffix}"
            if combined in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE:
                return combined
    return None


def resolve_mqtt_product_type(info: DysonDeviceInfo) -> str | None:
    """Return the product type string used in MQTT topics (e.g. 527K not merged 527)."""
    product_type = (info.product_type or "").strip()
    variant = (info.variant or "").strip().upper()

    if product_type in CLOUD_PRODUCT_TYPE_TO_DEVICE_TYPE and product_type not in _MERGED_TYPES:
        return product_type

    resolved = _resolve_variant(product_type, variant, info.version)
    if resolved is not None:
        return resolved

    mapped = map_product_type_to_device_type(
        product_type, info.serial, variant or None, info.name
    )
    if mapped:
        resolved = _resolve_variant(mapped, variant, info.version)
        if resolved is not None:
            return resolved
    return mapped


def is_hot_cool_mqtt_type(mqtt_type: str) -> bool:
    return mqtt_type in HOT_COOL_MQTT_TYPES
