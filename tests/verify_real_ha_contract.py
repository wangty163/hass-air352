from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

from custom_components.air352.const import (
    DEVICE_TYPE_AIR,
    DEVICE_TYPE_HUMIDIFIER,
    DOMAIN,
    H300_PRODUCT_KEY,
)
from custom_components.air352.fan import Z120_PRODUCT_KEY
from custom_components.air352 import fan as fan_platform
from custom_components.air352 import number as number_platform
from custom_components.air352 import select as select_platform
from custom_components.air352 import sensor as sensor_platform
from custom_components.air352 import switch as switch_platform


class RealHomeAssistantContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.coordinator = SimpleNamespace(
            devices=[
                {
                    "iotId": "iot-1",
                    "productKey": Z120_PRODUCT_KEY,
                    "productName": "352 Z120",
                    "categoryKey": DEVICE_TYPE_AIR,
                }
            ],
            device_infos={
                "iot-1": {
                    "productKey": Z120_PRODUCT_KEY,
                    "firmwareVersion": "test-firmware",
                }
            },
            data={
                "iot-1": {
                    "PowerSwitch": {"value": 1},
                    "WorkMode": {"value": 4},
                    "WindSpeed": {"value": 1},
                }
            },
            api=SimpleNamespace(set_device_properties=AsyncMock()),
            async_set_updated_data=Mock(),
        )
        self.hass = SimpleNamespace(data={DOMAIN: {"entry-1": self.coordinator}})
        self.entry = SimpleNamespace(entry_id="entry-1")

    async def _setup(self, platform) -> list:
        entities = []
        await platform.async_setup_entry(
            self.hass,
            self.entry,
            lambda new_entities: entities.extend(new_entities),
        )
        return entities

    async def test_z120_exposes_three_active_control_contracts(self) -> None:
        fans = await self._setup(fan_platform)
        switches = await self._setup(switch_platform)
        selects = await self._setup(select_platform)

        power = next(
            entity
            for entity in switches
            if entity._attr_unique_id == "iot-1_PowerSwitch"
        )
        mode = next(
            entity
            for entity in selects
            if entity._attr_unique_id == "iot-1_WorkMode"
        )
        gear = next(
            entity
            for entity in selects
            if entity._attr_unique_id == "iot-1_WindSpeed"
        )

        self.assertTrue(power.is_on)
        self.assertEqual(mode.current_option, "manual")
        self.assertEqual(gear.current_option, "gear_1")
        self.assertEqual(
            mode.options,
            ["manual", "auto", "sleep", "skin", "air_drying"],
        )
        self.assertEqual(gear.options, [f"gear_{level}" for level in range(1, 7)])
        self.assertEqual(len(fans), 1)
        self.assertFalse(fans[0].entity_registry_enabled_default)

    async def test_split_actions_publish_independent_payloads(self) -> None:
        switches = await self._setup(switch_platform)
        selects = await self._setup(select_platform)
        power = next(
            entity
            for entity in switches
            if entity._attr_unique_id == "iot-1_PowerSwitch"
        )
        mode = next(
            entity
            for entity in selects
            if entity._attr_unique_id == "iot-1_WorkMode"
        )
        gear = next(
            entity
            for entity in selects
            if entity._attr_unique_id == "iot-1_WindSpeed"
        )

        await power.async_turn_off()
        await mode.async_select_option("sleep")
        await gear.async_select_option("gear_3")

        self.assertEqual(
            self.coordinator.api.set_device_properties.await_args_list,
            [
                call("iot-1", {"PowerSwitch": 0}),
                call("iot-1", {"WorkMode": 2}),
                call("iot-1", {"WindSpeed": 3, "WorkMode": 4}),
            ],
        )


class H300RealHomeAssistantContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.coordinator = SimpleNamespace(
            devices=[
                {
                    "iotId": "iot-1",
                    "productKey": H300_PRODUCT_KEY,
                    "productName": "H300加湿净化一体机",
                    "categoryKey": "humidifier",
                }
            ],
            device_infos={
                "iot-1": {
                    "productKey": H300_PRODUCT_KEY,
                    "firmwareVersion": "1.6.8_EMC3080P",
                }
            },
            data={
                "iot-1": {
                    "AirDryingSwitch": {"value": 1},
                    "AirQuality": {"value": 1},
                    "ChildLockSwitch": {"value": 0},
                    "CurrentTemperature": {"value": 22.2},
                    "FilterLifeTimePercent_1": {"value": 98},
                    "FilterLifeTimePercent_2": {"value": 0},
                    "HumidificationFunction": {"value": 1},
                    "HumidityThresholdOff": {"value": 60},
                    "HumidityThresholdOn": {"value": 40},
                    "LinkageStatus": {"value": 0},
                    "NegativegroupSwitch": {"value": 1},
                    "PM25": {"value": 12},
                    "PM25ThresholdOff": {"value": 5},
                    "PM25ThresholdOn": {"value": 35},
                    "PowerSwitch": {"value": 1},
                    "PoweronHumidification": {"value": 39797},
                    "RelativeHumidity": {"value": 59.6},
                    "SmartModeSwitch": {"value": 0},
                    "StandbySensorSwitch": {"value": 1},
                    "WindSpeed": {"value": 1},
                    "WindValue": {"value": 40},
                    "WorkMode": {"value": 1},
                    "illumination": {"value": 1},
                    "surplusWater": {"value": 50},
                    "targetHumidity": {"value": 0.0},
                    "totalRunTime": {"value": 20226},
                }
            },
            api=SimpleNamespace(set_device_properties=AsyncMock()),
            async_set_updated_data=Mock(),
        )
        self.hass = SimpleNamespace(data={DOMAIN: {"entry-1": self.coordinator}})
        self.entry = SimpleNamespace(entry_id="entry-1")

    async def _setup(self, platform) -> list:
        entities = []
        await platform.async_setup_entry(
            self.hass,
            self.entry,
            lambda new_entities: entities.extend(new_entities),
        )
        return entities

    def _by_id(self, entities: list, suffix: str):
        return next(
            entity
            for entity in entities
            if entity._attr_unique_id == f"iot-1_{suffix}"
        )

    async def test_h300_exposes_sensors_switches_selects_and_number(self) -> None:
        sensors = await self._setup(sensor_platform)
        switches = await self._setup(switch_platform)
        selects = await self._setup(select_platform)
        numbers = await self._setup(number_platform)

        self.assertEqual(self._by_id(sensors, "AirQuality").native_value, "excellent")
        self.assertEqual(self._by_id(sensors, "surplusWater").native_value, 50)
        self.assertEqual(self._by_id(sensors, "PM25").native_value, 12)
        self.assertTrue(self._by_id(switches, "AirDryingSwitch").is_on)
        self.assertTrue(self._by_id(switches, "NegativegroupSwitch").is_on)
        self.assertTrue(self._by_id(switches, "HumidificationFunction").is_on)
        self.assertFalse(
            self._by_id(switches, "illumination").entity_registry_enabled_default
        )
        mode = self._by_id(selects, "WorkMode")
        gear = self._by_id(selects, "WindSpeed")
        self.assertEqual(mode.options, ["manual", "auto", "sleep", "skin"])
        self.assertEqual(gear.options, [f"gear_{level}" for level in range(1, 6)])
        self.assertEqual(mode.current_option, "auto")
        self.assertFalse(mode.entity_registry_enabled_default)
        self.assertFalse(gear.entity_registry_enabled_default)
        number = self._by_id(numbers, "targetHumidity")
        self.assertEqual(number.native_min_value, 40)
        self.assertEqual(number.native_max_value, 70)
        self.assertIsNone(number.native_value)
        self.assertFalse(number.entity_registry_enabled_default)

    async def test_h300_actions_publish_expected_payloads(self) -> None:
        switches = await self._setup(switch_platform)
        selects = await self._setup(select_platform)
        numbers = await self._setup(number_platform)
        self.coordinator.data["iot-1"]["PowerSwitch"]["value"] = 0

        await self._by_id(switches, "AirDryingSwitch").async_turn_off()
        await self._by_id(selects, "WorkMode").async_select_option("sleep")
        await self._by_id(selects, "WindSpeed").async_select_option("gear_3")
        await self._by_id(numbers, "targetHumidity").async_set_native_value(55)

        self.assertEqual(
            self.coordinator.api.set_device_properties.await_args_list,
            [
                call("iot-1", {"AirDryingSwitch": 0}),
                call("iot-1", {"WorkMode": 2}),
                call("iot-1", {"WindSpeed": 3, "WorkMode": 4}),
                call("iot-1", {"targetHumidity": 55.0}),
            ],
        )
        self.assertEqual(
            self.coordinator.data["iot-1"]["PowerSwitch"]["value"], 0
        )


if __name__ == "__main__":
    unittest.main()
