import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_USERNAME,
    CONF_PASSWORD,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.core import HomeAssistant

from .api import Air352ApiClient, create_client_session
from .const import DOMAIN, configured_user_agent
from .coordinator import Air352Coordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.FAN,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # The config flow and runtime must use the same client transport.
    # Keep this session entry-local, with default TLS verification and no
    # redirects in the API client.
    session = create_client_session()
    coordinator = None
    try:
        username = entry.data[CONF_USERNAME]
        api = Air352ApiClient(
            session,
            username,
            entry.data[CONF_PASSWORD],
            user_agent=configured_user_agent(entry),
        )
        coordinator = Air352Coordinator(hass, api, username)
        await coordinator.async_config_entry_first_refresh()
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
        await coordinator.async_start_push()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        try:
            if coordinator is not None:
                await coordinator.async_shutdown()
        finally:
            hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
            await session.close()
        raise

    async def close_on_stop(_event) -> None:
        await session.close()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, close_on_stop)
    )
    entry.async_on_unload(session.close)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
