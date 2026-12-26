from __future__ import annotations

import logging
import math
import time
from typing import Any, Optional

from homeassistant.components import bluetooth
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfElectricPotential,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ALARM_STATE_L1,
    ALARM_STATE_L2,
    ALARM_STATE_NONE,
    CONF_ADDRESS,
    CONF_NAME,
    DOMAIN,
    SENSOR_ACCUMULATED_DOSE,
    SENSOR_BATTERY,
    SENSOR_COUNT_RATE,
    SENSOR_DOSE_RATE,
    SENSOR_DOSE_COUNTER,
    SENSOR_HARDNESS,
    SENSOR_MCU_TEMP,
    SENSOR_MCU_VREF,
    SENSOR_RADIATION_ALARM,
    SENSOR_RSSI,
    SENSOR_SIPM_BIAS,
    SENSOR_SPECTRUM,
    SENSOR_TEMPERATURE,
    build_device_info,
)
from .coordinator import RadiaCodeCoordinator
from .radiacode_ble.protocol import RadiaCodeData, Spectrum

_LOGGER = logging.getLogger(__name__)

SENSOR_DESCRIPTIONS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key=SENSOR_DOSE_RATE,
        translation_key="dose_rate",
        native_unit_of_measurement="µSv/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=4,
        icon="mdi:radioactive",
    ),
    SensorEntityDescription(
        key=SENSOR_COUNT_RATE,
        translation_key="count_rate",
        native_unit_of_measurement="cps",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:pulse",
    ),
    SensorEntityDescription(
        key=SENSOR_ACCUMULATED_DOSE,
        translation_key="accumulated_dose",
        native_unit_of_measurement="µSv",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=4,
        icon="mdi:radioactive",
    ),
    SensorEntityDescription(
        key=SENSOR_HARDNESS,
        translation_key="hardness",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:chart-bell-curve",
    ),
    SensorEntityDescription(
        key=SENSOR_BATTERY,
        translation_key="battery",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key=SENSOR_TEMPERATURE,
        translation_key="temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key=SENSOR_DOSE_COUNTER,
        translation_key="dose_counter",
        native_unit_of_measurement="µSv",
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        icon="mdi:counter",
    ),
)


ALTERNATE_UNITS = (
    (SENSOR_COUNT_RATE, 60, SensorEntityDescription(
        key="count_rate_cpm", translation_key="count_rate_cpm",
        native_unit_of_measurement="cpm", state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1, icon="mdi:pulse",
        entity_registry_enabled_default=False,
    )),
    (SENSOR_DOSE_RATE, 100, SensorEntityDescription(
        key="dose_rate_urem_h", translation_key="dose_rate_urem_h",
        native_unit_of_measurement="µrem/h", state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2, icon="mdi:radioactive",
        entity_registry_enabled_default=False,
    )),
    (SENSOR_ACCUMULATED_DOSE, 100, SensorEntityDescription(
        key="accumulated_dose_urem", translation_key="accumulated_dose_urem",
        native_unit_of_measurement="µrem", state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2, icon="mdi:radioactive",
        entity_registry_enabled_default=False,
    )),
)


HEALTH_SENSOR_DESCRIPTIONS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key=SENSOR_SIPM_BIAS,
        translation_key="sipm_bias_mv",
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key=SENSOR_MCU_TEMP,
        translation_key="mcu_temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key=SENSOR_MCU_VREF,
        translation_key="mcu_vref_mv",
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RadiaCodeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list = [
        RadiaCodeSensor(coordinator, entry, description)
        for description in SENSOR_DESCRIPTIONS
    ]
    entities.extend(
        RadiaCodeSensor(coordinator, entry, description, source=source, scale=scale)
        for source, scale, description in ALTERNATE_UNITS
    )
    entities.append(RadiaCodeMonitoringSensor(coordinator, entry))
    entities.extend(
        RadiaCodeHealthSensor(coordinator, entry, description)
        for description in HEALTH_SENSOR_DESCRIPTIONS
    )
    entities.append(RadiaCodeRSSISensor(coordinator, entry))
    entities.append(RadiaCodeRadiationAlarmSensor(coordinator, entry))
    entities.extend(RadiaCodeRadiationAlarmSensor(coordinator, entry, kind)
                    for kind in (SENSOR_COUNT_RATE, SENSOR_ACCUMULATED_DOSE))
    entities.extend(RadiaCodeQualitySensor(coordinator, entry, kind)
                    for kind in (SENSOR_DOSE_RATE, SENSOR_COUNT_RATE))
    entities.append(RadiaCodeTemperatureStatusSensor(coordinator, entry))
    entities.append(RadiaCodeSpectrumSensor(coordinator, entry))
    async_add_entities(entities)


class RadiaCodeSensor(CoordinatorEntity[RadiaCodeCoordinator], SensorEntity):

    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({
        "measurement_age_seconds", "battery_age_seconds", "temperature_age_seconds",
    })

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
        description: SensorEntityDescription,
        *,
        source: str | None = None,
        scale: int = 1,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._source = source or description.key
        self._scale = scale
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-{description.key}"
        self._attr_device_info = build_device_info(
            entry.data[CONF_ADDRESS],
            entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]),
        )

    @property
    def available(self) -> bool:
        if self._source == SENSOR_ACCUMULATED_DOSE:
            return self.coordinator.accumulated_dose_fresh
        return self.coordinator.measurement_available

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self._source == SENSOR_ACCUMULATED_DOSE:
            return self.coordinator.accumulated_dose_status
        attrs = self.coordinator.measurement_attributes
        if self._source in (SENSOR_DOSE_RATE, SENSOR_COUNT_RATE):
            attrs.update(self.coordinator.radiation_quality(self._source))
        elif self._source == SENSOR_BATTERY:
            attrs["battery_age_seconds"] = self.coordinator.battery_age_seconds
        elif self._source == SENSOR_TEMPERATURE:
            status = self.coordinator.detector_temperature_status
            attrs["temperature_age_seconds"] = status["temperature_age_seconds"]
            attrs["temperature_fresh"] = status["status"] is not None
        return attrs

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data is None:
            return None
        data: RadiaCodeData = self.coordinator.data.sensors
        value = getattr(data, self._source, None)
        return value if value is None or self._scale == 1 else value * self._scale


class RadiaCodeMonitoringSensor(CoordinatorEntity[RadiaCodeCoordinator], SensorEntity):

    _attr_has_entity_name = True
    _attr_translation_key = "monitoring_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:bluetooth-connect"
    _attr_options = [
        "disabled", "waiting_for_advertisement", "reconnecting",
        "waiting_for_measurement", "live", "cached", "stale",
    ]
    _unrecorded_attributes = frozenset({
        "last_sample_at", "last_poll_duration", "last_error",
        "active_connection_source", "active_connection_source_name",
    })

    def __init__(self, coordinator: RadiaCodeCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        address = entry.data[CONF_ADDRESS]
        self._attr_unique_id = f"{address}-monitoring_status"
        self._attr_device_info = build_device_info(address, entry.data.get(CONF_NAME, address))

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return self.coordinator.monitoring_status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "ble_connected": self.coordinator.is_ble_connected,
            **self.coordinator.bluetooth_connection_attributes,
            "last_sample_at": self.coordinator.last_sample_at,
            "measurement_available": self.coordinator.measurement_available,
        }


class RadiaCodeHealthSensor(RadiaCodeSensor):

    @property
    def native_value(self) -> Optional[float]:
        if self.coordinator.data is None:
            return None
        return getattr(
            self.coordinator.data.diagnostics,
            self.entity_description.key,
            None,
        )


_RSSI_CACHE_TTL = 15 * 60


class RadiaCodeRSSISensor(CoordinatorEntity[RadiaCodeCoordinator], SensorEntity):

    _attr_has_entity_name = True
    _attr_translation_key = "signal_strength"
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._address: str = entry.data[CONF_ADDRESS]
        self._attr_unique_id = f"{self._address}-{SENSOR_RSSI}"
        self._attr_device_info = build_device_info(
            self._address,
            entry.data.get(CONF_NAME, self._address),
        )
        self._last_rssi: Optional[int] = None
        self._last_seen: float = 0.0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            bluetooth.async_register_callback(
                self.hass,
                self._handle_bluetooth_update,
                bluetooth.BluetoothCallbackMatcher(
                    address=self._address,
                ),
                bluetooth.BluetoothScanningMode.PASSIVE,
            )
        )

    def _handle_bluetooth_update(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        change: bluetooth.BluetoothChange,
    ) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> Optional[int]:
        service_info = bluetooth.async_last_service_info(
            self.hass, self._address, connectable=True
        )
        if service_info is None:
            service_info = bluetooth.async_last_service_info(
                self.hass, self._address, connectable=False
            )
        if service_info is not None:
            self._last_rssi = service_info.rssi
            self._last_seen = time.monotonic()
            return service_info.rssi

        if self._last_rssi is None:
            return None
        if self.coordinator.is_ble_connected:
            return self._last_rssi
        if time.monotonic() - self._last_seen <= _RSSI_CACHE_TTL:
            return self._last_rssi
        return None


_uR_PER_uSv = 100.0


class RadiaCodeQualitySensor(CoordinatorEntity[RadiaCodeCoordinator], SensorEntity):

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["normal", "reduced"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:check-decagram-outline"

    def __init__(self, coordinator, entry, kind: str) -> None:
        super().__init__(coordinator)
        self._kind = kind
        self._attr_translation_key = "dose_rate_quality" if kind == SENSOR_DOSE_RATE else "count_rate_quality"
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-{kind}_quality"
        self._attr_device_info = build_device_info(entry.data[CONF_ADDRESS], entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]))

    @property
    def available(self) -> bool:
        return self.coordinator.measurement_available

    @property
    def native_value(self) -> Optional[str]:
        quality = self.coordinator.radiation_quality(self._kind)["quality"]
        return None if quality == "unknown" else quality

    @property
    def extra_state_attributes(self) -> dict:
        return self.coordinator.radiation_quality(self._kind)


class RadiaCodeTemperatureStatusSensor(CoordinatorEntity[RadiaCodeCoordinator], SensorEntity):

    _attr_has_entity_name = True
    _attr_translation_key = "detector_temperature_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["normal", "low", "high"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:thermometer-alert"
    _unrecorded_attributes = frozenset({"temperature_age_seconds"})

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-detector_temperature_status"
        self._attr_device_info = build_device_info(entry.data[CONF_ADDRESS], entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]))

    @property
    def available(self) -> bool:
        return not self.coordinator.user_disconnected

    @property
    def native_value(self) -> Optional[str]:
        return self.coordinator.detector_temperature_status["status"]

    @property
    def extra_state_attributes(self) -> dict:
        return self.coordinator.detector_temperature_status


ALARM_KINDS = (SENSOR_DOSE_RATE, SENSOR_COUNT_RATE, SENSOR_ACCUMULATED_DOSE)


def alarm_available(coordinator: RadiaCodeCoordinator, kind: str) -> bool:
    if kind == SENSOR_ACCUMULATED_DOSE:
        return coordinator.accumulated_dose_fresh
    return coordinator.measurement_available


def alarm_thresholds(coordinator: RadiaCodeCoordinator, kind: str) -> tuple[Optional[float], Optional[float]]:
    if coordinator.data is None:
        return None, None
    settings = coordinator.data.settings
    prefix, scale = {
        SENSOR_DOSE_RATE: ("dr", _uR_PER_uSv),
        SENSOR_COUNT_RATE: ("cr", 10.0),
        SENSOR_ACCUMULATED_DOSE: ("ds", _uR_PER_uSv),
    }[kind]
    l1 = getattr(settings, f"{prefix}_alarm_level1")
    l2 = getattr(settings, f"{prefix}_alarm_level2")
    return (
        l1 / scale if l1 is not None else None,
        l2 / scale if l2 is not None else None,
    )


def alarm_state(coordinator: RadiaCodeCoordinator, kind: str) -> Optional[str]:
    if coordinator.data is None:
        return None
    value = getattr(coordinator.data.sensors, kind)
    l1, l2 = alarm_thresholds(coordinator, kind)
    if value is None or not math.isfinite(value) or l1 is None or l1 <= 0:
        return None
    if l2 is not None and l2 > 0 and value >= l2:
        return ALARM_STATE_L2
    if value >= l1:
        return ALARM_STATE_L1
    return ALARM_STATE_NONE


class RadiaCodeRadiationAlarmSensor(
    CoordinatorEntity[RadiaCodeCoordinator], SensorEntity
):

    _attr_has_entity_name = True
    _attr_translation_key = "dose_rate_alarm"
    _unrecorded_attributes = frozenset({"measurement_age_seconds"})
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [ALARM_STATE_NONE, ALARM_STATE_L1, ALARM_STATE_L2]

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
        kind: str = SENSOR_DOSE_RATE,
    ) -> None:
        super().__init__(coordinator)
        self._kind = kind
        key, self._attr_translation_key = {
            SENSOR_DOSE_RATE: (SENSOR_RADIATION_ALARM, "dose_rate_alarm"),
            SENSOR_COUNT_RATE: ("count_rate_alarm", "count_rate_alarm"),
            SENSOR_ACCUMULATED_DOSE: ("accumulated_dose_alarm", "accumulated_dose_alarm"),
        }[kind]
        self._attr_unique_id = (
            f"{entry.data[CONF_ADDRESS]}-{key}"
        )
        self._attr_device_info = build_device_info(
            entry.data[CONF_ADDRESS],
            entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]),
        )

    @property
    def available(self) -> bool:
        return alarm_available(self.coordinator, self._kind)

    def _thresholds(self) -> tuple[Optional[float], Optional[float]]:
        return alarm_thresholds(self.coordinator, self._kind)

    @property
    def native_value(self) -> Optional[str]:
        return alarm_state(self.coordinator, self._kind)

    @property
    def icon(self) -> str:
        state = self.native_value
        if state == ALARM_STATE_L2:
            return "mdi:alert-octagram"
        if state == ALARM_STATE_L1:
            return "mdi:alert"
        return "mdi:shield-check"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        l1, l2 = self._thresholds()
        unit = {SENSOR_DOSE_RATE: "usv_h", SENSOR_COUNT_RATE: "cps", SENSOR_ACCUMULATED_DOSE: "usv"}[self._kind]
        attrs: dict[str, Any] = {"source": "calculated", "measurement": self._kind}
        if self._kind == SENSOR_ACCUMULATED_DOSE:
            attrs.update(self.coordinator.accumulated_dose_status)
        if l1 is not None:
            attrs[f"level1_threshold_{unit}"] = l1
        if l2 is not None:
            attrs[f"level2_threshold_{unit}"] = l2
        return attrs


class RadiaCodeSpectrumSensor(
    CoordinatorEntity[RadiaCodeCoordinator], SensorEntity
):

    _attr_has_entity_name = True
    _attr_translation_key = "spectrum"
    _attr_icon = "mdi:chart-histogram"
    _attr_native_unit_of_measurement = "counts"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"channels"})

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-{SENSOR_SPECTRUM}"
        self._attr_device_info = build_device_info(
            entry.data[CONF_ADDRESS],
            entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]),
        )
        self._cached_spectrum: Optional[Spectrum] = None
        self._cached_spectrum_metadata: Optional[dict[str, Any]] = None
        self._attr_native_value: Optional[int] = None
        self._attr_extra_state_attributes: dict[str, Any] = {}
        self._last_available = self.available
        self._refresh_spectrum_cache()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._refresh_spectrum_cache()
        self._last_available = self.available

    def _refresh_spectrum_cache(self) -> bool:
        spectrum = (
            self.coordinator.data.spectrum
            if self.coordinator.data is not None
            else None
        )
        metadata = self.coordinator.spectrum_entity_attributes
        spectrum_changed = spectrum is not self._cached_spectrum
        metadata_changed = metadata != self._cached_spectrum_metadata
        if not spectrum_changed and not metadata_changed:
            return False
        self._cached_spectrum_metadata = dict(metadata)
        if not spectrum_changed:
            self._attr_extra_state_attributes = {
                **self._attr_extra_state_attributes, **metadata,
            }
            return True

        self._cached_spectrum = spectrum
        if spectrum is None:
            self._attr_native_value = None
            self._attr_extra_state_attributes = dict(metadata)
            return True

        channels = list(spectrum.counts)
        self._attr_native_value = sum(channels)
        self._attr_extra_state_attributes = {
            "duration_s": spectrum.duration_s,
            "channel_count": len(channels),
            "calibration_a0": spectrum.a0,
            "calibration_a1": spectrum.a1,
            "calibration_a2": spectrum.a2,
            "truncated": spectrum.truncated,
            "channels": channels,
            **metadata,
        }
        return True

    @callback
    def _handle_coordinator_update(self) -> None:
        spectrum_changed = self._refresh_spectrum_cache()
        available = self.available
        if spectrum_changed or available != self._last_available:
            self._last_available = available
            self.async_write_ha_state()
