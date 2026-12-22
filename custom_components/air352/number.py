from __future__ import annotations

import math
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DEVICE_TYPE_HUMIDIFIER,
    DOMAIN,
    H300_PRODUCT_KEY,
    MANUFACTURER,
    normalize_device_category,
)
from .coordinator import Air352Coordinator
from .entity import async_set_device_properties

TARGET_HUMIDITY_KEY = "targetHumidity"
MIN_TARGET_HUMIDITY = 40
MAX_TARGET_HUMIDITY = 70
TARGET_HUMIDITY_STEP = 1


def _normalize_target_humidity(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
    elif isinstance(value, str):
        try:
            numeric = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    return numeric if math.isfinite(numeric) and numeric > 0 else None


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: Air352Coordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[Air352TargetHumidityNumber] = []
    for device in coordinator.devices:
        if normalize_device_category(device.get("categoryKey")) != DEVICE_TYPE_HUMIDIFIER:
            continue
        iot_id = device["iotId"]
        info = coordinator.device_infos.get(iot_id, {})
        product_key = device.get("productKey") or info.get("productKey")
        if product_key != H300_PRODUCT_KEY:
            continue
        entities.append(Air352TargetHumidityNumber(coordinator, device))
    async_add_entities(entities)


class Air352TargetHumidityNumber(CoordinatorEntity[Air352Coordinator], NumberEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "target_humidity"
    _attr_native_min_value = MIN_TARGET_HUMIDITY
    _attr_native_max_value = MAX_TARGET_HUMIDITY
    _attr_native_step = TARGET_HUMIDITY_STEP
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:water-percent"
    # H300 targetHumidity write range is not confirmed on device yet.
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: Air352Coordinator, device: dict) -> None:
        super().__init__(coordinator)
        self._iot_id = device["iotId"]
        self._attr_unique_id = f"{self._iot_id}_{TARGET_HUMIDITY_KEY}"
        info = coordinator.device_infos.get(self._iot_id, {})
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
            "model": info.get("firmwareVersion", device.get("productModel", "")),
        }

    def _properties(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self._iot_id, {})

    @property
    def native_value(self) -> float | None:
        prop = self._properties().get(TARGET_HUMIDITY_KEY)
        if prop is None:
            return None
        value = prop.get("value") if isinstance(prop, dict) else prop
        return _normalize_target_humidity(value)

    async def async_set_native_value(self, value: float) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"Unsupported target humidity: {value}")
        rounded = int(round(value))
        if (
            abs(value - rounded) > 1e-6
            or not MIN_TARGET_HUMIDITY <= rounded <= MAX_TARGET_HUMIDITY
        ):
            raise ValueError(f"Unsupported target humidity: {value}")
        values = {TARGET_HUMIDITY_KEY: float(rounded)}
        await async_set_device_properties(
            self.coordinator,
            self._iot_id,
            values,
            optimistic_values=values,
        )

    @property
    def available(self) -> bool:
        return super().available and TARGET_HUMIDITY_KEY in self._properties()
