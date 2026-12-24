from __future__ import annotations

from copy import deepcopy
import unittest
from unittest.mock import AsyncMock

from control_test_support import (
    FakeCoordinator,
    H300_PRODUCT_KEY,
    HomeAssistantError,
    entity_by_unique_id,
    load_platform_module,
    setup_entities,
)


# Snapshot shape reported by a 352 H300 unit (sensitive fields such as
# FilterSN are replaced with placeholders here).
H300_PROPERTIES = {
    "AirDryingSwitch": {"value": 1},
    "AirQuality": {"value": 1},
    "ChildLockSwitch": {"value": 0},
    "CurrentTemperature": {"value": 22.2},
    "DeviceMode": {"value": 0},
    "FilterFakeError_1": {"value": 0},
    "FilterFakeError_2": {"value": 0},
    "FilterLifeTimeDays_1": {"value": 2548},
    "FilterLifeTimeDays_2": {"value": 0},
    "FilterLifeTimePercent_1": {"value": 98},
    "FilterLifeTimePercent_2": {"value": 0},
    "FilterLifeTimeTotal_1": {"value": 2600},
    "FilterLifeTimeTotal_2": {"value": 2400},
    "FilterSN_1": {"value": "placeholder"},
    "FilterSN_2": {"value": "placeholder"},
    "HardwareFirmwareVersion": {"value": "1.24_H300_1.0_H300"},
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


def h300_coordinator(properties: dict | None = None) -> FakeCoordinator:
    return FakeCoordinator(
        deepcopy(H300_PROPERTIES if properties is None else properties),
        product_key=H300_PRODUCT_KEY,
        category_key="humidifier",
    )


class H300SensorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.module = load_platform_module("sensor")
        self.coordinator = h300_coordinator()
        self.entities = await setup_entities(self.module, self.coordinator)

    def _entity(self, key: str):
        return entity_by_unique_id(self.entities, f"iot-1_{key}")

    def test_exposes_h300_sensors_and_hides_air_only_sensors(self) -> None:
        exposed = {entity._attr_unique_id for entity in self.entities}
        expected = {
            "PM25",
            "AirQuality",
            "WindValue",
            "CurrentTemperature",
            "RelativeHumidity",
            "FilterLifeTimePercent_1",
            "FilterLifeTimePercent_2",
            "FilterLifeTimeDays_1",
            "FilterLifeTimeDays_2",
            "FilterLifeTimeTotal_1",
            "FilterLifeTimeTotal_2",
            "FilterFakeError_1",
            "FilterFakeError_2",
            "DeviceMode",
            "HardwareFirmwareVersion",
            "PM25ThresholdOn",
            "PM25ThresholdOff",
            "surplusWater",
            "HumidityThresholdOn",
            "HumidityThresholdOff",
            "totalRunTime",
            "PoweronHumidification",
            "LinkageStatus",
        }
        self.assertEqual(
            exposed, {f"iot-1_{key}" for key in expected}
        )

    def test_air_quality_enum_maps_and_rejects_unknown_values(self) -> None:
        entity = self._entity("AirQuality")
        for raw, expected in ((1, "excellent"), (2, "medium"), (3, "poor")):
            with self.subTest(raw=raw):
                self.coordinator.data["iot-1"]["AirQuality"]["value"] = raw
                self.assertEqual(entity.native_value, expected)
        self.coordinator.data["iot-1"]["AirQuality"]["value"] = 99
        self.assertIsNone(entity.native_value)

    def test_h300_indoor_measurements_use_model_labels(self) -> None:
        for key in ("CurrentTemperature", "RelativeHumidity", "PM25", "WindValue"):
            with self.subTest(key=key):
                self.assertEqual(
                    self._entity(key)._attr_translation_key, f"h300_{key.lower()}"
                )

    def test_h300_measurements_and_diagnostics(self) -> None:
        self.assertEqual(self._entity("surplusWater").native_value, 50)
        self.assertEqual(self._entity("HumidityThresholdOn").native_value, 40)
        self.assertEqual(self._entity("HumidityThresholdOff").native_value, 60)
        self.assertEqual(self._entity("totalRunTime").native_value, 20226)
        self.assertEqual(
            self._entity("PoweronHumidification").native_value, 39797
        )
        self.assertEqual(self._entity("LinkageStatus").native_value, 0)
        self.assertEqual(
            self._entity("HardwareFirmwareVersion").native_value,
            "1.24_H300_1.0_H300",
        )

    def test_hidden_diagnostics_are_disabled_by_default(self) -> None:
        for key in ("PoweronHumidification", "LinkageStatus"):
            with self.subTest(key=key):
                self.assertFalse(
                    self._entity(key).entity_description.entity_registry_enabled_default
                )

    def test_filter_sn_is_never_exposed(self) -> None:
        exposed = {entity._attr_unique_id for entity in self.entities}
        self.assertNotIn("iot-1_FilterSN_1", exposed)
        self.assertNotIn("iot-1_FilterSN_2", exposed)


class H300SwitchTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.module = load_platform_module("switch")
        self.coordinator = h300_coordinator()
        self.coordinator.async_query_z120_settings = AsyncMock()
        self.entities = await setup_entities(self.module, self.coordinator)

    def _entity(self, key: str):
        return entity_by_unique_id(self.entities, f"iot-1_{key}")

    def test_exposes_only_h300_switches(self) -> None:
        exposed = {entity._attr_unique_id for entity in self.entities}
        expected = {
            "PowerSwitch",
            "ChildLockSwitch",
            "SmartModeSwitch",
            "StandbySensorSwitch",
            "illumination",
            "AirDryingSwitch",
            "NegativegroupSwitch",
            "HumidificationFunction",
        }
        self.assertEqual(exposed, {f"iot-1_{key}" for key in expected})
        self.assertEqual(
            self._entity("NegativegroupSwitch")._attr_translation_key,
            "negativegroupswitch",
        )
        self.assertFalse(self._entity("illumination").entity_registry_enabled_default)
        for key in ("AirDryingSwitch", "NegativegroupSwitch", "HumidificationFunction"):
            with self.subTest(key=key):
                self.assertTrue(
                    self._entity(key).entity_registry_enabled_default
                )

    async def test_non_h300_humidifier_does_not_get_h300_switches(self) -> None:
        coordinator = FakeCoordinator(
            deepcopy(H300_PROPERTIES),
            product_key="other-humidifier",
            category_key="humidifier",
        )
        entities = await setup_entities(self.module, coordinator)
        exposed = {entity._attr_unique_id for entity in entities}
        self.assertEqual(
            exposed,
            {
                "iot-1_PowerSwitch",
                "iot-1_ChildLockSwitch",
                "iot-1_SmartModeSwitch",
            },
        )

    async def test_h300_switches_write_single_properties_without_z120_frames(
        self,
    ) -> None:
        for key, initial in (
            ("AirDryingSwitch", True),
            ("NegativegroupSwitch", True),
            ("HumidificationFunction", True),
            ("illumination", True),
            ("StandbySensorSwitch", True),
        ):
            with self.subTest(key=key):
                self.coordinator.api.set_device_properties.reset_mock()
                self.coordinator.data["iot-1"][key]["value"] = int(initial)
                entity = self._entity(key)

                await entity.async_turn_off()

                self.coordinator.async_query_z120_settings.assert_not_awaited()
                self.coordinator.api.set_device_properties.assert_awaited_once_with(
                    "iot-1", {key: 0}
                )
                self.assertFalse(entity.is_on)

                await entity.async_turn_on()

                self.coordinator.api.set_device_properties.assert_awaited_with(
                    "iot-1", {key: 1}
                )
                self.assertTrue(entity.is_on)

    async def test_h300_smart_mode_does_not_send_composite_frame(self) -> None:
        entity = self._entity("SmartModeSwitch")

        await entity.async_turn_on()

        self.coordinator.async_query_z120_settings.assert_not_awaited()
        self.coordinator.api.set_device_properties.assert_awaited_once_with(
            "iot-1", {"SmartModeSwitch": 1}
        )
        self.assertTrue(entity.is_on)

    async def test_h300_cloud_failure_keeps_previous_state(self) -> None:
        entity = self._entity("AirDryingSwitch")
        self.coordinator.api.set_device_properties.side_effect = RuntimeError(
            "cloud error"
        )

        with self.assertRaisesRegex(HomeAssistantError, "Failed to update"):
            await entity.async_turn_off()

        self.assertTrue(entity.is_on)
        self.coordinator.async_set_updated_data.assert_not_called()


MODE_OPTIONS = ["manual", "auto", "sleep", "skin"]
GEAR_OPTIONS = [f"gear_{level}" for level in range(1, 6)]


class H300SelectTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.module = load_platform_module("select")

    async def test_h300_creates_mode_and_five_gear_selects(self) -> None:
        coordinator = h300_coordinator()
        entities = await setup_entities(self.module, coordinator)
        mode = entity_by_unique_id(entities, "iot-1_WorkMode")
        gear = entity_by_unique_id(entities, "iot-1_WindSpeed")

        self.assertEqual(mode.options, MODE_OPTIONS)
        self.assertEqual(gear.options, GEAR_OPTIONS)
        self.assertEqual(mode.current_option, "auto")
        self.assertEqual(gear.current_option, "gear_1")
        self.assertFalse(mode.entity_registry_enabled_default)
        self.assertFalse(gear.entity_registry_enabled_default)

        coordinator.data["iot-1"]["WorkMode"]["value"] = 4
        coordinator.data["iot-1"]["WindSpeed"]["value"] = 3
        self.assertEqual(mode.current_option, "manual")
        self.assertEqual(gear.current_option, "gear_3")

    async def test_auto_displays_reported_level_without_changing_mode(self) -> None:
        for mode, speed, expected in (
            (1, 1, "gear_1"), ("1", "5", "gear_5"), (1, 0, None),
            (1, 6, None), (1, None, None), (1, True, None), (True, 1, None),
            (1, "invalid", None), (1, 2.5, None), (2, 1, None), (3, 1, None),
            (4, 3, "gear_3"), (None, 1, None),
        ):
            with self.subTest(mode=mode, speed=speed):
                props = {"WorkMode": {"value": mode}, "WindValue": {"value": 40}}
                if speed is not None:
                    props["WindSpeed"] = {"value": speed}
                coordinator = h300_coordinator(props)
                entities = await setup_entities(self.module, coordinator)
                gear = next(e for e in entities if e._attr_translation_key == "h300_gear")
                self.assertEqual(gear.current_option, expected)
                coordinator.api.set_device_properties.assert_not_awaited()

    async def test_h300_mode_selection_writes_h300_workmode_values(self) -> None:
        coordinator = h300_coordinator()
        entities = await setup_entities(self.module, coordinator)
        mode = entity_by_unique_id(entities, "iot-1_WorkMode")
        coordinator.data["iot-1"]["PowerSwitch"]["value"] = 0

        for option, raw_value in (
            ("auto", 1),
            ("sleep", 2),
            ("skin", 3),
            ("manual", 4),
        ):
            with self.subTest(option=option):
                coordinator.api.set_device_properties.reset_mock()
                await mode.async_select_option(option)
                coordinator.api.set_device_properties.assert_awaited_once_with(
                    "iot-1", {"WorkMode": raw_value}
                )
                self.assertEqual(mode.current_option, option)
                self.assertEqual(
                    coordinator.data["iot-1"]["PowerSwitch"]["value"], 0
                )

    async def test_h300_gear_selection_uses_five_gear_limit(self) -> None:
        coordinator = h300_coordinator()
        coordinator.data["iot-1"]["PowerSwitch"]["value"] = 0
        entities = await setup_entities(self.module, coordinator)
        gear = entity_by_unique_id(entities, "iot-1_WindSpeed")

        await gear.async_select_option("gear_5")

        coordinator.api.set_device_properties.assert_awaited_once_with(
            "iot-1", {"WindSpeed": 5, "WorkMode": 4}
        )
        self.assertEqual(coordinator.data["iot-1"]["WindSpeed"]["value"], 5)
        self.assertEqual(coordinator.data["iot-1"]["WorkMode"]["value"], 4)
        self.assertEqual(coordinator.data["iot-1"]["PowerSwitch"]["value"], 0)
        self.assertEqual(gear.current_option, "gear_5")

        for invalid in ("gear_6", "gear_0", "auto"):
            with self.subTest(invalid=invalid):
                coordinator.api.set_device_properties.reset_mock()
                with self.assertRaisesRegex(ValueError, "Unsupported manual gear"):
                    await gear.async_select_option(invalid)
                coordinator.api.set_device_properties.assert_not_awaited()

    async def test_h300_rejects_air_drying_work_mode(self) -> None:
        coordinator = h300_coordinator()
        entities = await setup_entities(self.module, coordinator)
        mode = entity_by_unique_id(entities, "iot-1_WorkMode")

        with self.assertRaisesRegex(ValueError, "Unsupported work mode"):
            await mode.async_select_option("air_drying")

        coordinator.api.set_device_properties.assert_not_awaited()

    async def test_h300_lowercase_windspeed_is_used(self) -> None:
        properties = deepcopy(H300_PROPERTIES)
        properties.pop("WindSpeed")
        properties["windspeed"] = {"value": 2}
        properties["WorkMode"]["value"] = 4
        coordinator = h300_coordinator(properties)
        entities = await setup_entities(self.module, coordinator)
        gear = entity_by_unique_id(entities, "iot-1_WindSpeed")

        self.assertEqual(gear.current_option, "gear_2")
        await gear.async_select_option("gear_4")
        coordinator.api.set_device_properties.assert_awaited_once_with(
            "iot-1", {"windspeed": 4, "WorkMode": 4}
        )

    async def test_h300_empty_first_snapshot_registers_and_recovers(self) -> None:
        coordinator = h300_coordinator({})
        entities = await setup_entities(self.module, coordinator)
        mode = entity_by_unique_id(entities, "iot-1_WorkMode")
        gear = entity_by_unique_id(entities, "iot-1_WindSpeed")

        self.assertFalse(mode.available)
        self.assertFalse(gear.available)

        coordinator.data["iot-1"].update(
            {"WorkMode": {"value": 1}, "WindSpeed": {"value": 2}}
        )
        self.assertEqual(mode.current_option, "auto")
        self.assertEqual(gear.current_option, "gear_2")

    async def test_non_h300_humidifier_does_not_get_selects(self) -> None:
        coordinator = FakeCoordinator(
            deepcopy(H300_PROPERTIES),
            product_key="other-humidifier",
            category_key="humidifier",
        )
        self.assertEqual(
            await setup_entities(self.module, coordinator), []
        )


class H300TargetHumidityNumberTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.module = load_platform_module("number")
        self.coordinator = h300_coordinator()
        self.entities = await setup_entities(self.module, self.coordinator)
        self.entity = entity_by_unique_id(
            self.entities, "iot-1_targetHumidity"
        )

    def test_number_metadata(self) -> None:
        self.assertEqual(self.entity.native_min_value, 40)
        self.assertEqual(self.entity.native_max_value, 70)
        self.assertEqual(self.entity.native_step, 1)
        self.assertEqual(self.entity.native_unit_of_measurement, "%")
        self.assertEqual(self.entity.mode, "SLIDER")
        self.assertEqual(self.entity._attr_translation_key, "target_humidity")
        self.assertFalse(self.entity.entity_registry_enabled_default)

    def test_zero_and_missing_values_read_as_unknown(self) -> None:
        self.assertIsNone(self.entity.native_value)
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = 0
        self.assertIsNone(self.entity.native_value)
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = -1
        self.assertIsNone(self.entity.native_value)
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = " 55 "
        self.assertEqual(self.entity.native_value, 55.0)
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = True
        self.assertIsNone(self.entity.native_value)
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = "bad"
        self.assertIsNone(self.entity.native_value)

    async def test_setting_target_humidity_writes_float_and_updates_locally(
        self,
    ) -> None:
        await self.entity.async_set_native_value(55)

        self.coordinator.api.set_device_properties.assert_awaited_once_with(
            "iot-1", {"targetHumidity": 55.0}
        )
        self.assertEqual(
            self.coordinator.data["iot-1"]["targetHumidity"]["value"], 55.0
        )
        self.assertEqual(self.entity.native_value, 55.0)
        self.coordinator.async_set_updated_data.assert_called_once_with(
            self.coordinator.data
        )

    async def test_bounds_are_inclusive(self) -> None:
        for value in (40, 70):
            with self.subTest(value=value):
                self.coordinator.api.set_device_properties.reset_mock()
                await self.entity.async_set_native_value(value)
                self.coordinator.api.set_device_properties.assert_awaited_once_with(
                    "iot-1", {"targetHumidity": float(value)}
                )

    async def test_out_of_range_or_fractional_values_are_rejected(self) -> None:
        for value in (39, 71, 55.5, float("nan")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(
                    ValueError, "Unsupported target humidity"
                ):
                    await self.entity.async_set_native_value(value)
                self.coordinator.api.set_device_properties.assert_not_awaited()

    async def test_cloud_failure_keeps_previous_target(self) -> None:
        self.coordinator.data["iot-1"]["targetHumidity"]["value"] = 50.0
        self.coordinator.api.set_device_properties.side_effect = RuntimeError(
            "cloud error"
        )

        with self.assertRaisesRegex(HomeAssistantError, "Failed to update"):
            await self.entity.async_set_native_value(60)

        self.assertEqual(self.entity.native_value, 50.0)
        self.coordinator.async_set_updated_data.assert_not_called()

    async def test_empty_snapshot_registers_but_is_unavailable(self) -> None:
        coordinator = h300_coordinator({})
        entities = await setup_entities(self.module, coordinator)
        entity = entity_by_unique_id(entities, "iot-1_targetHumidity")

        self.assertFalse(entity.available)
        self.assertIsNone(entity.native_value)

        coordinator.data["iot-1"]["targetHumidity"] = {"value": 55.0}
        self.assertTrue(entity.available)
        self.assertEqual(entity.native_value, 55.0)

    async def test_non_h300_humidifier_does_not_get_target_humidity(self) -> None:
        coordinator = FakeCoordinator(
            deepcopy(H300_PROPERTIES),
            product_key="other-humidifier",
            category_key="humidifier",
        )
        self.assertEqual(
            await setup_entities(self.module, coordinator), []
        )


if __name__ == "__main__":
    unittest.main()
