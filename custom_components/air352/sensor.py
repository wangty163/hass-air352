from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    UnitOfTime,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    MANUFACTURER,
    DEVICE_TYPE_AIR,
    DEVICE_TYPE_PURIFIER,
    DEVICE_TYPE_HUMIDIFIER,
    H300_PRODUCT_KEY,
    normalize_device_category,
)
from .coordinator import Air352Coordinator


@dataclass(frozen=True, kw_only=True)
class Air352SensorDescription(SensorEntityDescription):
    category_keys: tuple[str, ...] = ()
    enum_value_map: tuple[tuple[int, str], ...] = ()
    invalid_values: tuple[Any, ...] = ()


# 0xFFFF 是固件在传感器尚未就绪（例如上电预热）时回报的哨兵值，
# 并非真实读数。上报给 HA 会污染历史曲线和统计，应当按"无数据"处理。
INVALID_SENSOR_VALUES: tuple[Any, ...] = (65535, "65535")

AIR_QUALITY_GRADE_MAP = (
    (1, "excellent"),
    (2, "medium"),
    (3, "poor"),
)
FILTER_FAKE_ERROR_MAP = (
    (0, "normal"),
    (1, "illegal"),
)
DEVICE_MODE_MAP = (
    (0, "standard"),
    (1, "super_carbon"),
)


def _enum_option(value: Any, value_map: tuple[tuple[int, str], ...]) -> str | None:
    """Translate integer and integer-string TSL enum values."""
    if isinstance(value, bool):
        normalized = int(value)
    elif isinstance(value, int):
        normalized = value
    elif isinstance(value, str):
        try:
            normalized = int(value.strip())
        except ValueError:
            return None
    else:
        return None
    return dict(value_map).get(normalized)


SENSOR_DESCRIPTIONS: list[Air352SensorDescription] = [
    # ── Air purifier sensors ──
    Air352SensorDescription(
        key="PM25", name="PM2.5",
        native_unit_of_measurement="µg/m³",
        device_class=SensorDeviceClass.PM25, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
        invalid_values=INVALID_SENSOR_VALUES,
    ),
    Air352SensorDescription(
        key="PM10", name="PM10",
        native_unit_of_measurement="µg/m³",
        device_class=SensorDeviceClass.PM10, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
        invalid_values=INVALID_SENSOR_VALUES,
    ),
    Air352SensorDescription(
        key="airQualityGrade", name="Air Quality Grade",
        device_class=SensorDeviceClass.ENUM,
        options=[option for _, option in AIR_QUALITY_GRADE_MAP],
        enum_value_map=AIR_QUALITY_GRADE_MAP,
        icon="mdi:weather-windy",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="AirQuality", name="Air Quality",
        device_class=SensorDeviceClass.ENUM,
        options=[option for _, option in AIR_QUALITY_GRADE_MAP],
        enum_value_map=AIR_QUALITY_GRADE_MAP,
        icon="mdi:weather-windy",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="AAL", name="AAL",
        state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="WindValue", name="Air Flow",
        native_unit_of_measurement="m³/h",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="TVOC", name="TVOC",
        native_unit_of_measurement="µg/m³",
        device_class=SensorDeviceClass.VOLATILE_ORGANIC_COMPOUNDS,
        state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
        invalid_values=INVALID_SENSOR_VALUES,
    ),
    Air352SensorDescription(
        key="HCHO", name="Formaldehyde",
        native_unit_of_measurement="µg/m³",
        state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
        invalid_values=INVALID_SENSOR_VALUES,
    ),
    Air352SensorDescription(
        key="CO2", name="CO2",
        native_unit_of_measurement="ppm",
        device_class=SensorDeviceClass.CO2, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR,),
        invalid_values=INVALID_SENSOR_VALUES,
    ),
    Air352SensorDescription(
        key="CurrentTemperature", name="Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="RelativeHumidity", name="Humidity",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    # ── Filter life sensors (all device types) ──
    Air352SensorDescription(
        key="FilterLifeTimePercent_1", name="Filter 1 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimePercent_2", name="Filter 2 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="FilterLifeTimePercent_3", name="Filter 3 Life",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    *[
        Air352SensorDescription(
            key=f"FilterLifeTimeDays_{index}",
            name=f"Filter {index} Remaining Life",
            native_unit_of_measurement=UnitOfTime.HOURS,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:calendar-clock",
            category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
        )
        for index in range(1, 4)
    ],
    *[
        Air352SensorDescription(
            key=f"FilterLifeTimeTotal_{index}",
            name=f"Filter {index} Total Life",
            native_unit_of_measurement=UnitOfTime.HOURS,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:timer-outline",
            category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
        )
        for index in range(1, 4)
    ],
    *[
        Air352SensorDescription(
            key=f"FilterFakeError_{index}",
            name=f"Filter {index} Authenticity",
            device_class=SensorDeviceClass.ENUM,
            options=[option for _, option in FILTER_FAKE_ERROR_MAP],
            enum_value_map=FILTER_FAKE_ERROR_MAP,
            icon="mdi:shield-check-outline",
            category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
        )
        for index in range(1, 4)
    ],
    Air352SensorDescription(
        key="DeviceMode", name="Device Mode",
        device_class=SensorDeviceClass.ENUM,
        options=[option for _, option in DEVICE_MODE_MAP],
        enum_value_map=DEVICE_MODE_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="HardwareFirmwareVersion", name="Hardware Firmware Version",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:chip",
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="PM25ThresholdOn", name="PM2.5 Power-on Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="PM25ThresholdOff", name="PM2.5 Power-off Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_HUMIDIFIER),
    ),
    Air352SensorDescription(
        key="HCHOThresholdOn", name="Formaldehyde Power-on Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="HCHOThresholdOff", name="Formaldehyde Power-off Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="TVOCThresholdOn", name="TVOC Power-on Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="TVOCThresholdOff", name="TVOC Power-off Threshold",
        native_unit_of_measurement="µg/m³",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    # ── Humidifier sensors ──
    Air352SensorDescription(
        key="surplusWater", name="Water Level",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="HumidityThresholdOn", name="Humidity Power-on Threshold",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="HumidityThresholdOff", name="Humidity Power-off Threshold",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="totalRunTime", name="Total Run Time",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:timer-outline",
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="PoweronHumidification", name="Power-on Humidification Setting",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="LinkageStatus", name="Linkage Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_HUMIDIFIER,),
    ),
    Air352SensorDescription(
        key="SleepModeSetParam", name="Sleep Mode Setting Parameter",
        entity_category=EntityCategory.DIAGNOSTIC,
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    Air352SensorDescription(
        key="voicesettings", name="Voice Setting",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:volume-high",
        category_keys=(DEVICE_TYPE_AIR,),
    ),
    # ── Water purifier sensors ──
    Air352SensorDescription(
        key="FinishedWaterTDS", name="Output TDS",
        native_unit_of_measurement="ppm", state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-check",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="RawWaterTDS", name="Input TDS",
        native_unit_of_measurement="ppm", state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="WaterTemperature", name="Water Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    Air352SensorDescription(
        key="TotalPureWater", name="Total Pure Water",
        native_unit_of_measurement="mL", state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:water-plus",
        category_keys=(DEVICE_TYPE_PURIFIER,),
    ),
    # ── WiFi signal ──
    Air352SensorDescription(
        key="WiFI_RSSI", name="WiFi Signal",
        native_unit_of_measurement="dBm",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH, state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        category_keys=(DEVICE_TYPE_AIR, DEVICE_TYPE_PURIFIER, DEVICE_TYPE_HUMIDIFIER),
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
        for desc in SENSOR_DESCRIPTIONS:
            if category in desc.category_keys and desc.key in props:
                entities.append(Air352Sensor(coordinator, device, desc))
    async_add_entities(entities)


class Air352Sensor(CoordinatorEntity[Air352Coordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: Air352SensorDescription

    def __init__(self, coordinator: Air352Coordinator, device: dict, description: Air352SensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._iot_id = device["iotId"]
        self._attr_unique_id = f"{self._iot_id}_{description.key}"
        self._attr_translation_key = description.key.lower()
        info = coordinator.device_infos.get(self._iot_id, {})
        if (
            (device.get("productKey") or info.get("productKey")) == H300_PRODUCT_KEY
            and description.key in ("CurrentTemperature", "RelativeHumidity", "PM25", "WindValue")
        ):
            self._attr_translation_key = f"h300_{description.key.lower()}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, self._iot_id)},
            "name": device.get("productName", "352 Device"),
            "manufacturer": MANUFACTURER,
            "model": info.get("firmwareVersion", device.get("productModel", "")),
            "sw_version": info.get("firmwareVersion"),
            "hw_version": info.get("mac"),
        }

    @property
    def native_value(self):
        props = self.coordinator.data.get(self._iot_id, {})
        prop = props.get(self.entity_description.key)
        if prop is None:
            return None
        val = prop.get("value") if isinstance(prop, dict) else prop
        if val in self.entity_description.invalid_values:
            return None
        if self.entity_description.enum_value_map:
            return _enum_option(val, self.entity_description.enum_value_map)
        return val

    @property
    def available(self) -> bool:
        return self._iot_id in (self.coordinator.data or {})
