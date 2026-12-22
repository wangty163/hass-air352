DOMAIN = "air352"
MANUFACTURER = "352"

APPID_352 = "8d5018f2bc0f11ea8e6388e9fe5ac5b6"
BASE_URL_352 = "https://app.352air.com"

ALI_APP_KEY = "27554844"
ALI_APP_SECRET = "b66d2c9767cd15a7c5a088341055d134"
ALI_DOMAIN = "api.link.aliyun.com"
ALI_OA_DOMAIN = "living-account.cn-shanghai.aliyuncs.com"

DEFAULT_SCAN_INTERVAL = 10
ACTIVE_PROPERTY_REFRESH_INTERVAL = 60
ACTIVE_PROPERTY_REFRESH_SETTLE_SECONDS = 2

CONF_IOT_TOKEN = "iot_token"
CONF_IOT_REFRESH_TOKEN = "iot_refresh_token"
CONF_IOT_TOKEN_EXPIRE = "iot_token_expire"
CONF_USER_AGENT = "user_agent"

DEVICE_TYPE_AIR = "AirPurifier"
DEVICE_TYPE_HUMIDIFIER = "Humidifier"
DEVICE_TYPE_PURIFIER = "WaterPurifier"

Z120_PRODUCT_KEY = "a10n269QEvP"
H300_PRODUCT_KEY = "a1Jref2ui7k"
Z120_REFRESH_PROPERTY = "ResearchAllProperty"
Z120_REFRESH_VALUE = "1"

Z120_SETTINGS_REFRESH_PROPERTY = "SetResearchAll"
Z120_SETTINGS_REFRESH_VALUE = 1
# The Z120 settings panel writes these nine properties as one frame, so every
# write must carry device-reported values for all of them.
Z120_COMPOSITE_SETTING_SWITCHES = (
    "StandbySensorSwitch",
    "SmartModeSwitch",
    "MicrowaveSensor",
)
Z120_COMPOSITE_SETTING_THRESHOLDS = (
    "PM25ThresholdOn",
    "PM25ThresholdOff",
    "HCHOThresholdOn",
    "HCHOThresholdOff",
    "TVOCThresholdOn",
    "TVOCThresholdOff",
)

CATEGORY_KEY_ALIASES = {
    DEVICE_TYPE_AIR.lower(): DEVICE_TYPE_AIR,
    DEVICE_TYPE_HUMIDIFIER.lower(): DEVICE_TYPE_HUMIDIFIER,
    DEVICE_TYPE_PURIFIER.lower(): DEVICE_TYPE_PURIFIER,
}


def normalize_device_category(category_key: str | None) -> str:
    """Normalize API categoryKey values to the integration's canonical names."""
    if not category_key:
        return ""
    category = str(category_key)
    return CATEGORY_KEY_ALIASES.get(category.lower(), category)


def configured_user_agent(entry) -> str:
    """Return the entry's User-Agent; a saved options value, even empty, wins."""
    return entry.options.get(CONF_USER_AGENT, entry.data.get(CONF_USER_AGENT, ""))
