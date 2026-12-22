from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    MANUFACTURER,
    DEVICE_TYPE_AIR,
    DEVICE_TYPE_PURIFIER,
    DEVICE_TYPE_HUMIDIFIER,
    H300_PRODUCT_KEY,
    Z120_COMPOSITE_SETTING_SWITCHES,
    Z120_COMPOSITE_SETTING_THRESHOLDS,
    Z120_PRODUCT_KEY,
    normalize_device_category,
)
from .coordinator import Air352Coordinator
from .entity import async_set_device_properties


def _reported_setting(props: dict[str, Any], key: str) -> int | None:
    """Return a device-reported composite setting, or None if it is unusable."""
    prop = props.get(key)
    raw = prop.get("value") if isinstance(prop, dict) else prop
    if isinstance(raw, str):
        try:
            value = int(raw.strip())
        except ValueError:
            return None
    elif isinstance(raw, int) and not isinstance(raw, bool):
        value = raw
    else:
        return None
    if key in Z120_COMPOSITE_SETTING_SWITCHES:
        return value if value in (0, 1) else None
    return value if 0 <= value <= 0xFFFF else None


def _composite_settings(props: dict[str, Any]) -> dict[str, int]:
    """Return all nine reported settings or refuse to build a partial frame."""
    settings: dict[str, int] = {}
    unusable: list[str] = []
    for key in (*Z120_COMPOSITE_SETTING_SWITCHES, *Z120_COMPOSITE_SETTING_THRESHOLDS):
        value = _reported_setting(props, key)
        if value is None:
            unusable.append(key)
        else:
            settings[key] = value
    if unusable:
        raise HomeAssistantError(
            "352 device did not report valid settings for: " + ", ".join(unusable)
        )
    return settings


@dataclass(frozen=True, kw_only=True)
class Air352SwitchDescription(SwitchEntityDescription):
    category_keys: tuple[str, ...] = ()
    product_keys: tuple[str, ...] = ()


SWITCH_DESCRIPTIONS: list[Air352SwitchDescription] = [
    Air352SwitchDescription(
        key="PowerSwitch", name="Power",
        icon="mdi:power",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SwitchDescription(
        key="ChildLockSwitch", name="Child Lock",
        icon="mdi:lock",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER, DEVICE_TYPE_PURIFIER),
    ),
    Air352SwitchDescription(
        key="ScreenSwitch", name="Screen",
        icon="mdi:monitor",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SwitchDescription(
        key="IonsSwitch", name="Ionizer",
        icon="mdi:atom",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="SmartModeSwitch", name="Smart Mode",
        icon="mdi:brain",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SwitchDescription(
        key="UVLEDSwitch", name="UV LED",
        icon="mdi:lightbulb-on",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="PCISwitch", name="PCI",
        icon="mdi:bacteria",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="StandbySensorSwitch", name="Standby Sensor",
        icon="mdi:motion-sensor",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="MicrowaveSensor", name="Microwave Sensor",
        icon="mdi:radar",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="illumination", name="Illumination",
        icon="mdi:brightness-6",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SwitchDescription(
        key="StandbySensorSwitch", name="Standby Sensor",
        icon="mdi:motion-sensor",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
        product_keys=(H300_PRODUCT_KEY,),
    ),
    Air352SwitchDescription(
        key="illumination", name="Illumination",
        icon="mdi:brightness-6",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
        product_keys=(H300_PRODUCT_KEY,),
        entity_registry_enabled_default=False,
    ),
    Air352SwitchDescription(
        key="AirDryingSwitch", name="Air Drying",
        icon="mdi:weather-windy",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
        product_keys=(H300_PRODUCT_KEY,),
    ),
    Air352SwitchDescription(
        key="NegativegroupSwitch", name="Ionizer",
        icon="mdi:atom",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
        product_keys=(H300_PRODUCT_KEY,),
    ),
    Air352SwitchDescription(
        key="HumidificationFunction", name="Humidification",
        icon="mdi:water-percent",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
        product_keys=(H300_PRODUCT_KEY,),
    ),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: Air352Coordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for device in coordinator.devices:
        category = normalize_device_category(device.get("categoryKey"))
        iot_id = device["iotId"]
        props = coordinator.data.get(iot_id, {}) if coordinator.data else {}
        info = coordinator.device_infos.get(iot_id, {})
        product_key = device.get("productKey") or info.get("productKey")
        for desc in SWITCH_DESCRIPTIONS:
            if category not in desc.category_keys:
                continue
            if desc.product_keys and product_key not in desc.product_keys:
                continue
            if desc.key == "PowerSwitch" and category == DEVICE_TYPE_AIR:
                if product_key == Z120_PRODUCT_KEY:
                    entities.append(Air352Switch(coordinator, device, desc))
                continue
            if desc.key in props:
                entities.append(Air352Switch(coordinator, device, desc))
    async_add_entities(entities)


class Air352Switch(CoordinatorEntity[Air352Coordinator], SwitchEntity):
    _attr_has_entity_name = True
    entity_description: Air352SwitchDescription

    def __init__(self, coordinator: Air352Coordinator, device: dict, description: Air352SwitchDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._iot_id = device["iotId"]
        self._attr_unique_id = f"{self._iot_id}_{description.key}"
        self._attr_translation_key = description.key.lower()
        info = coordinator.device_infos.get(self._iot_id, {})
        self._product_key = device.get("productKey") or info.get("productKey")
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
            "model": info.get("firmwareVersion", device.get("productModel", "")),
        }
    @property
    def is_on(self) -> bool | None:
        props = self.coordinator.data.get(self._iot_id, {})
        prop = props.get(self.entity_description.key)
        if prop is None:
            return None
        val = prop.get("value") if isinstance(prop, dict) else prop
        return bool(val)

    async def _async_build_command_payload(
        self, target: int
    ) -> tuple[dict[str, int], dict[str, int]]:
        key = self.entity_description.key
        if (
            self._product_key != Z120_PRODUCT_KEY
            or key not in Z120_COMPOSITE_SETTING_SWITCHES
        ):
            payload = {key: target}
            return payload, payload

        try:
            props = await self.coordinator.async_query_z120_settings(self._iot_id)
        except Exception as err:
            raise HomeAssistantError("Failed to read 352 device settings") from err
        values = _composite_settings(props)
        values[key] = target
        optimistic_values = {key: target}
        if key == "SmartModeSwitch" and target == 1:
            values["StandbySensorSwitch"] = 1
            optimistic_values["StandbySensorSwitch"] = 1
        return values, optimistic_values

    async def async_turn_on(self, **kwargs: Any) -> None:
        values, optimistic_values = await self._async_build_command_payload(1)
        await async_set_device_properties(
            self.coordinator,
            self._iot_id,
            values,
            optimistic_values=optimistic_values,
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        values, optimistic_values = await self._async_build_command_payload(0)
        await async_set_device_properties(
            self.coordinator,
            self._iot_id,
            values,
            optimistic_values=optimistic_values,
        )

    @property
    def available(self) -> bool:
        props = (self.coordinator.data or {}).get(self._iot_id, {})
        return super().available and self.entity_description.key in props
