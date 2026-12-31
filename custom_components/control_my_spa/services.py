"""Služby pro Control My Spa integraci."""
import logging
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.util import dt as dt_util
from homeassistant.helpers import config_validation as cv, entity_registry as er, translation
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.components import persistent_notification

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_services(hass: HomeAssistant) -> None:
    """Nastavení služeb pro Control My Spa."""
    
    async def handle_update_time(call: ServiceCall) -> None:
        """Obsluha služby pro aktualizaci času."""
        
        # Získání všech instancí integrace
        for entry_id, entry_data in hass.data[DOMAIN].items():
            client = entry_data.get("client")
            shared_data = entry_data.get("data")
            
            if client and shared_data and shared_data.data:
                try:
                    # Získání aktuálního času ze spa před aktualizací
                    current_spa_time = shared_data.data.get("time", "Není k dispozici")
                    
                    # Aktualizace času — pásmo z nastavení HA, ne systémové UTC kontejneru
                    now = dt_util.now()
                    date_str = now.strftime("%Y-%m-%d")  # Formát YYYY-MM-DD
                    time_str = now.strftime("%H:%M")     # Formát HH:MM (24h)
                    
                    # Volání metody setTime s aktuálním časem
                    await client.setTime(date_str, time_str, True)  # True pro 24h formát
                    _LOGGER.info("Time successfully updated from %s to %s %s", current_spa_time, date_str, time_str)
                    
                    # Načtení překladů
                    translations = await translation.async_get_translations(
                        hass,
                        hass.config.language,
                        "notification"
                    )
                    
                    # Získání překladů pro notifikaci
                    title = translations.get(
                        f"component.{DOMAIN}.notification.time_update.title",
                        "Aktualizace času vířivky !!!"
                    )
                    message = translations.get(
                        f"component.{DOMAIN}.notification.time_update.message",
                        "Čas vířivky byl úspěšně aktualizován z {old_time} na {new_time} !!!"
                    ).format(old_time=current_spa_time, new_time=time_str)
                    
                    # Vytvoření notifikace o úspěšné aktualizaci
                    persistent_notification.async_create(
                        hass,
                        message,
                        title=title,
                        notification_id="control_my_spa_time_update"
                    )
                    
                    # Pro debug
                    _LOGGER.debug("Available translations: %s", translations)
                    
                except Exception as e:
                    _LOGGER.error("Error updating time: %s", str(e))
                    raise HomeAssistantError(f"Chyba při aktualizaci času: {str(e)}")

    # Registrace služby
    hass.services.async_register(
        DOMAIN,
        "update_time",
        handle_update_time,
        schema=vol.Schema({})
    )

    async def handle_refresh(call: ServiceCall) -> None:
        """Read the spa dashboard now instead of waiting for the next poll."""
        # hass.data[DOMAIN] also holds helper objects (e.g. "_suffix_lock")
        entries = {
            entry_id: entry_data
            for entry_id, entry_data in hass.data.get(DOMAIN, {}).items()
            if isinstance(entry_data, dict)
        }
        entity_ids = call.data.get("entity_id")
        if entity_ids:
            registry = er.async_get(hass)
            entry_ids = set()
            for entity_id in entity_ids:
                entity = registry.async_get(entity_id)
                if entity and entity.config_entry_id in entries:
                    entry_ids.add(entity.config_entry_id)
            if not entry_ids:
                raise ServiceValidationError(
                    f"No ControlMySpa spa found for {', '.join(entity_ids)}"
                )
        else:
            entry_ids = set(entries)

        for entry_id in entry_ids:
            shared_data = entries[entry_id].get("data")
            if shared_data is not None:
                await shared_data.async_refresh_now()

    hass.services.async_register(
        DOMAIN,
        "refresh",
        handle_refresh,
        schema=vol.Schema({vol.Optional("entity_id"): cv.entity_ids}),
    )

async def async_unload_services(hass: HomeAssistant) -> None:
    """Odebrání služeb při odstranění integrace."""
    hass.services.async_remove(DOMAIN, "update_time")
    hass.services.async_remove(DOMAIN, "refresh") 