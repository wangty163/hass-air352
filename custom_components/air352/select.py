from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DEVICE_TYPE_AIR,
    DEVICE_TYPE_HUMIDIFIER,
    DOMAIN,
    H300_PRODUCT_KEY,
    MANUFACTURER,
    Z120_PRODUCT_KEY,
    normalize_device_category,
)
from .coordinator import Air352Coordinator
from .entity import async_set_device_properties
from .fan import (
    PRESET_MODE_AIR_DRYING,
    PRESET_MODE_AUTO,
    PRESET_MODE_GEAR_PREFIX,
    PRESET_MODE_MANUAL,
    PRESET_MODE_SKIN,
    PRESET_MODE_SLEEP,
    SPEED_RANGE,
    Z120_WORKMODE_MAP,
    normalize_workmode_value,
)

MODE_OPTIONS = [
    PRESET_MODE_MANUAL,
    PRESET_MODE_AUTO,
    PRESET_MODE_SLEEP,
    PRESET_MODE_SKIN,
    PRESET_MODE_AIR_DRYING,
]
MODE_BY_VALUE = {value: option for option, value in Z120_WORKMODE_MAP.items()}
GEAR_OPTIONS = [
    f"{PRESET_MODE_GEAR_PREFIX}{level}"
    for level in range(SPEED_RANGE[0], SPEED_RANGE[1] + 1)
]

H300_WORKMODE_MAP = {
    PRESET_MODE_AUTO: 1,
    PRESET_MODE_SLEEP: 2,
    PRESET_MODE_SKIN: 3,
    PRESET_MODE_MANUAL: 4,
}
H300_SPEED_RANGE = (1, 5)
H300_MODE_OPTIONS = [
    PRESET_MODE_MANUAL,
    PRESET_MODE_AUTO,
    PRESET_MODE_SLEEP,
    PRESET_MODE_SKIN,
]
H300_MODE_BY_VALUE = {
    value: option for option, value in H300_WORKMODE_MAP.items()
}
H300_GEAR_OPTIONS = [
    f"{PRESET_MODE_GEAR_PREFIX}{level}"
    for level in range(H300_SPEED_RANGE[0], H300_SPEED_RANGE[1] + 1)
]


@dataclass(frozen=True)
class _SelectProfile:
    workmode_map: Mapping[str, int]
    mode_options: list[str]
    mode_by_value: Mapping[int, str]
    speed_range: tuple[int, int]
    gear_options: list[str]
    optimistic_power_on: bool
    entity_registry_enabled_default: bool


Z120_PROFILE = _SelectProfile(
    workmode_map=Z120_WORKMODE_MAP,
    mode_options=MODE_OPTIONS,
    mode_by_value=MODE_BY_VALUE,
    speed_range=SPEED_RANGE,
    gear_options=GEAR_OPTIONS,
    optimistic_power_on=True,
    entity_registry_enabled_default=True,
)
H300_PROFILE = _SelectProfile(
    workmode_map=H300_WORKMODE_MAP,
    mode_options=H300_MODE_OPTIONS,
    mode_by_value=H300_MODE_BY_VALUE,
    speed_range=H300_SPEED_RANGE,
    gear_options=H300_GEAR_OPTIONS,
    optimistic_power_on=False,
    entity_registry_enabled_default=False,
)


def _gear_level_for_preset(
    preset_mode: str, speed_range: tuple[int, int]
) -> int | None:
    if not isinstance(preset_mode, str) or not preset_mode.startswith(
        PRESET_MODE_GEAR_PREFIX
    ):
        return None
    try:
        level = int(preset_mode[len(PRESET_MODE_GEAR_PREFIX) :])
    except ValueError:
        return None
    return level if speed_range[0] <= level <= speed_range[1] else None


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: Air352Coordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[Air352Select] = []

    for device in coordinator.devices:
        iot_id = device["iotId"]
        info = coordinator.device_infos.get(iot_id, {})
        product_key = device.get("productKey") or info.get("productKey")
        category = normalize_device_category(device.get("categoryKey"))
        profile = None
        if category == DEVICE_TYPE_AIR and product_key == Z120_PRODUCT_KEY:
            profile = Z120_PROFILE
        elif (
            category == DEVICE_TYPE_HUMIDIFIER
            and product_key == H300_PRODUCT_KEY
        ):
            profile = H300_PROFILE
        if profile is None:
            continue

        # Register the known controls even if the first property poll failed.
        # Availability and state recover automatically on the next coordinator poll.
        entities.extend(
            (
                Air352WorkModeSelect(coordinator, device, profile),
                Air352ManualGearSelect(coordinator, device, profile),
            )
        )

    async_add_entities(entities)


class Air352Select(CoordinatorEntity[Air352Coordinator], SelectEntity):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: Air352Coordinator,
        device: dict[str, Any],
        *,
        unique_id_suffix: str,
        profile: _SelectProfile,
    ) -> None:
        super().__init__(coordinator)
        self._iot_id = device["iotId"]
        self._profile = profile
        self._attr_entity_registry_enabled_default = (
            profile.entity_registry_enabled_default
        )
        self._attr_unique_id = f"{self._iot_id}_{unique_id_suffix}"
        info = coordinator.device_infos.get(self._iot_id, {})
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
            "model": info.get("firmwareVersion", device.get("productModel", "")),
        }

    def _properties(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self._iot_id, {})

    def _property_value(self, key: str) -> Any:
        prop = self._properties().get(key)
        if prop is None:
            return None
        return prop.get("value") if isinstance(prop, dict) else prop

    def _speed_key(self) -> str | None:
        props = self._properties()
        if "WindSpeed" in props:
            return "WindSpeed"
        if "windspeed" in props:
            return "windspeed"
        return None


class Air352WorkModeSelect(Air352Select):
    _attr_translation_key = "work_mode"
    _attr_icon = "mdi:air-purifier"

    def __init__(
        self,
        coordinator: Air352Coordinator,
        device: dict[str, Any],
        profile: _SelectProfile = Z120_PROFILE,
    ) -> None:
        super().__init__(
            coordinator,
            device,
            unique_id_suffix="WorkMode",
            profile=profile,
        )
        self._attr_options = list(profile.mode_options)

    @property
    def current_option(self) -> str | None:
        value = normalize_workmode_value(self._property_value("WorkMode"))
        return self._profile.mode_by_value.get(value)

    async def async_select_option(self, option: str) -> None:
        if option not in self._profile.workmode_map:
            raise ValueError(f"Unsupported work mode: {option}")
        values = {"WorkMode": self._profile.workmode_map[option]}
        optimistic_values = dict(values)
        if self._profile.optimistic_power_on:
            optimistic_values["PowerSwitch"] = 1
        await async_set_device_properties(
            self.coordinator,
            self._iot_id,
            values,
            optimistic_values=optimistic_values,
        )

    @property
    def available(self) -> bool:
        return super().available and "WorkMode" in self._properties()


class Air352ManualGearSelect(Air352Select):
    _attr_translation_key = "manual_gear"
    _attr_icon = "mdi:fan-speed-2"

    def __init__(
        self,
        coordinator: Air352Coordinator,
        device: dict[str, Any],
        profile: _SelectProfile = Z120_PROFILE,
    ) -> None:
        super().__init__(
            coordinator,
            device,
            unique_id_suffix="WindSpeed",
            profile=profile,
        )
        self._attr_options = list(profile.gear_options)
        if profile is H300_PROFILE:
            self._attr_translation_key = "h300_gear"

    @property
    def current_option(self) -> str | None:
        raw_mode = self._property_value("WorkMode")
        work_mode = normalize_workmode_value(raw_mode)
        # A reported H300 level may be visible in Auto. Never infer it from airflow.
        show_auto = (
            self._profile is H300_PROFILE
            and not isinstance(raw_mode, bool)
            and work_mode == H300_WORKMODE_MAP[PRESET_MODE_AUTO]
        )
        if not show_auto and work_mode != self._profile.workmode_map[PRESET_MODE_MANUAL]:
            return None
        speed_key = self._speed_key()
        if speed_key is None:
            return None
        raw_speed = self._property_value(speed_key)
        if show_auto and isinstance(raw_speed, bool):
            return None
        speed = normalize_workmode_value(raw_speed)
        low, high = self._profile.speed_range
        if speed is None or not low <= speed <= high:
            return None
        return f"{PRESET_MODE_GEAR_PREFIX}{speed}"

    async def async_select_option(self, option: str) -> None:
        level = _gear_level_for_preset(option, self._profile.speed_range)
        if level is None:
            raise ValueError(f"Unsupported manual gear: {option}")
        speed_key = self._speed_key() or "WindSpeed"
        values = {
            speed_key: level,
            "WorkMode": self._profile.workmode_map[PRESET_MODE_MANUAL],
        }
        optimistic_values = dict(values)
        if self._profile.optimistic_power_on:
            optimistic_values["PowerSwitch"] = 1
        await async_set_device_properties(
            self.coordinator,
            self._iot_id,
            values,
            optimistic_values=optimistic_values,
        )

    @property
    def available(self) -> bool:
        return super().available and self._speed_key() is not None
