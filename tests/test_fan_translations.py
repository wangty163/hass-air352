from __future__ import annotations

import json
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class SplitControlTranslationTests(unittest.TestCase):
    def test_manifest_version_marks_split_control_feature(self):
        manifest = json.loads(
            (REPO_ROOT / "custom_components" / "air352" / "manifest.json").read_text()
        )
        self.assertEqual(manifest["version"], "5.2.0")

    def test_h300_panel_labels(self):
        root = REPO_ROOT / "custom_components" / "air352"
        for relative in ("strings.json", "translations/en.json", "translations/zh-Hans.json"):
            with self.subTest(relative=relative):
                entity = json.loads((root / relative).read_text())["entity"]
                gear = entity["select"]["h300_gear"]
                zh = "zh-Hans" in relative
                self.assertEqual(gear["name"], "档位" if zh else "Level")
                self.assertEqual(gear["state"], {
                    f"gear_{n}": f"{n}档" if zh else f"Level {n}" for n in range(1, 6)
                })
                for key, cn, en in (
                    ("currenttemperature", "室内温度", "Indoor temperature"),
                    ("relativehumidity", "室内湿度", "Indoor humidity"),
                    ("pm25", "室内 PM2.5", "Indoor PM2.5"),
                    ("windvalue", "风量", "Air flow"),
                ):
                    label = entity["sensor"][f"h300_{key}"]["name"]
                    self.assertEqual(label, cn if zh else en)

    def test_all_translation_files_define_mode_and_manual_gear_selects(self):
        cases = {
            "strings.json": {
                "names": ("Work mode", "Manual level"),
                "modes": ["Manual", "Auto", "Sleep", "Skin", "Air drying"],
                "gears": [f"Level {level}" for level in range(1, 7)],
            },
            "translations/en.json": {
                "names": ("Work mode", "Manual level"),
                "modes": ["Manual", "Auto", "Sleep", "Skin", "Air drying"],
                "gears": [f"Level {level}" for level in range(1, 7)],
            },
            "translations/zh-Hans.json": {
                "names": ("运行模式", "手动档位"),
                "modes": ["手动", "自动", "睡眠", "Skin", "风干"],
                "gears": [f"{level}档" for level in range(1, 7)],
            },
        }

        for relative_path, expected in cases.items():
            with self.subTest(path=relative_path):
                data = json.loads(
                    (
                        REPO_ROOT
                        / "custom_components"
                        / "air352"
                        / relative_path
                    ).read_text()
                )
                selects = data["entity"]["select"]
                mode = selects["work_mode"]
                gear = selects["manual_gear"]
                self.assertEqual(
                    (mode["name"], gear["name"]), expected["names"]
                )
                self.assertEqual(
                    [
                        mode["state"][option]
                        for option in (
                            "manual",
                            "auto",
                            "sleep",
                            "skin",
                            "air_drying",
                        )
                    ],
                    expected["modes"],
                )
                self.assertEqual(
                    [gear["state"][f"gear_{level}"] for level in range(1, 7)],
                    expected["gears"],
                )

    def test_h300_entities_have_translations(self):
        cases = {
            "strings.json": {
                "sensor": {
                    "airquality": "Air quality",
                    "surpluswater": "Water level",
                    "humiditythresholdon": "Humidity power-on threshold",
                    "humiditythresholdoff": "Humidity power-off threshold",
                    "totalruntime": "Total run time",
                    "poweronhumidification": "Power-on humidification setting",
                    "linkagestatus": "Linkage status",
                },
                "switch": {
                    "airdryingswitch": "Air drying",
                    "negativegroupswitch": "Ionizer",
                    "humidificationfunction": "Humidification",
                },
                "number": {"target_humidity": "Target humidity"},
                "airquality_state": {
                    "excellent": "Excellent",
                    "medium": "Medium",
                    "poor": "Poor",
                },
            },
            "translations/en.json": {
                "sensor": {
                    "airquality": "Air quality",
                    "surpluswater": "Water level",
                    "humiditythresholdon": "Humidity power-on threshold",
                    "humiditythresholdoff": "Humidity power-off threshold",
                    "totalruntime": "Total run time",
                    "poweronhumidification": "Power-on humidification setting",
                    "linkagestatus": "Linkage status",
                },
                "switch": {
                    "airdryingswitch": "Air drying",
                    "negativegroupswitch": "Ionizer",
                    "humidificationfunction": "Humidification",
                },
                "number": {"target_humidity": "Target humidity"},
                "airquality_state": {
                    "excellent": "Excellent",
                    "medium": "Medium",
                    "poor": "Poor",
                },
            },
            "translations/zh-Hans.json": {
                "sensor": {
                    "airquality": "空气质量",
                    "surpluswater": "水位",
                    "humiditythresholdon": "湿度开机阈值",
                    "humiditythresholdoff": "湿度关机阈值",
                    "totalruntime": "累计运行时间",
                    "poweronhumidification": "开机加湿设置",
                    "linkagestatus": "联动状态",
                },
                "switch": {
                    "airdryingswitch": "风干模式",
                    "negativegroupswitch": "净离子群",
                    "humidificationfunction": "加湿功能",
                },
                "number": {"target_humidity": "目标湿度"},
                "airquality_state": {
                    "excellent": "优",
                    "medium": "中",
                    "poor": "差",
                },
            },
        }
        for relative_path, expected in cases.items():
            with self.subTest(path=relative_path):
                data = json.loads(
                    (
                        REPO_ROOT / "custom_components" / "air352" / relative_path
                    ).read_text()
                )
                entity = data["entity"]
                airquality_state = expected.pop("airquality_state")
                for platform, entries in expected.items():
                    for key, name in entries.items():
                        with self.subTest(platform=platform, key=key):
                            self.assertEqual(entity[platform][key]["name"], name)
                self.assertEqual(
                    entity["sensor"]["airquality"]["state"], airquality_state
                )

    def test_platforms_are_forwarded(self):
        source = (
            REPO_ROOT / "custom_components" / "air352" / "__init__.py"
        ).read_text()
        self.assertIn("Platform.SELECT", source)
        self.assertIn("Platform.NUMBER", source)


if __name__ == "__main__":
    unittest.main()
