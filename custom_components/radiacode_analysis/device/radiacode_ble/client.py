import asyncio
import datetime
import hashlib
import logging
import re
import struct
import time
from collections import Counter, deque
from copy import deepcopy
from contextlib import asynccontextmanager
from typing import Optional

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .protocol import (
    CMD,
    Group4Format,
    parse_group4_format,
    VS,
    VSFR,
    DIAGNOSTIC_VSFR_IDS,
    SETTINGS_VSFR_IDS,
    SERVICE_UUID,
    WRITE_CHAR_UUID,
    NOTIFY_CHAR_UUID,
    RadiaCodeData,
    RadiaCodeDiagnostics,
    RadiaCodeSettings,
    Spectrum,
    build_command,
    decode_spectrum,
    detect_spectrum_format,
    parse_spec_format_version,
    parse_response_body,
    parse_vs_response,
    parse_vsfr_batch_response,
    parse_vsfr_read_response,
    parse_write_response,
    decode_data_buf,
    decode_diagnostics,
    decode_settings,
    decode_sfr_file,
    extract_sensor_values,
    decode_serial_number,
    parse_firmware_version,
    parse_firmware_build,
    parse_event_schema,
    describe_record_layout,
    parse_scalar_schemas,
)
from .firmware_profiles import PROFILES, RECORD_CONFIGURATION


class RadiaCodeInitError(Exception):

    def __init__(self, step: str, cause: BaseException) -> None:
        super().__init__(f"RadiaCode init step {step!r} failed: {cause}")
        self.step = step


_LOGGER = logging.getLogger(__name__)

_WRITE_CHUNK = 18

_MAX_RESPONSE_BODY = 0xFFFF

_CMD_TIMEOUT = 10.0

_BULK_CMD_TIMEOUT = 30.0
_BULK_VIRTUAL_STRINGS = frozenset({
    VS.SPECTRUM, VS.SPEC_ACCUM, VS.CONFIGURATION, VS.SFR_FILE,
})

_STALL_TIMEOUT = 2.0

_DISCONNECT_TIMEOUT = 5.0
_TEMPERATURE_INTERVAL = 60.0
_CONFIGURATION_RETRY_INTERVAL = 300.0
_CONFIGURATION_MAX_ATTEMPTS = 3
_COMMAND_HISTORY_LIMIT = 20

_CONNECT_TIMEOUT = 30.0


class RadiaCodeBLEClient:

    def __init__(self, acknowledged_writes: bool = False) -> None:
        self._acknowledged_writes = acknowledged_writes
        self._write_mode_effective: Optional[str] = None
        self._exchange_metadata: dict = {}
        self._response_body_limit: int = _MAX_RESPONSE_BODY
        self._client: Optional[BleakClient] = None
        self._disconnect_generation: int = 0
        self._connection_generation: int = 0
        self._seq: int = 0
        self._base_time: Optional[datetime.datetime] = None

        self._resp_buf: bytearray = bytearray()
        self._resp_header: bytearray = bytearray()
        self._resp_total: int = 0
        self._notify_event: asyncio.Event = asyncio.Event()
        self._response_started: bool = False
        self._response_error: Optional[Exception] = None
        self._last_notification: Optional[float] = None
        self._command_stats: Optional[dict] = None
        self._command_history: deque[dict] = deque(maxlen=_COMMAND_HISTORY_LIMIT)
        self._spectrum_command_history: deque[dict] = deque(maxlen=_COMMAND_HISTORY_LIMIT)
        self._transport_metadata: dict = {}
        self._route_ids: dict[str, int] = {}
        self._next_route_id = 0
        self._initialization_steps: list[dict] = []
        self._last_disconnect_reason: Optional[str] = None

        self._expecting_response: bool = False

        self._disconnected_event: asyncio.Event = asyncio.Event()

        self._cmd_lock: asyncio.Lock = asyncio.Lock()
        self._command_lock_wait_s: float = 0.0

        self._spectrum_format_version: int = 0
        self._spectrum_format_loaded: bool = False
        self._spectrum_format_authoritative: bool = False
        self._spectrum_format_source: Optional[str] = None
        self._firmware_version: Optional[str] = None
        self._firmware_build: Optional[str] = None
        self._serial_number: Optional[str] = None
        self._firmware_profile: Optional[dict] = None
        self._configuration_address: Optional[str] = None
        self._configuration_loaded = False
        self._configuration_next_retry = 0.0
        self._configuration_attempts = 0
        self._group4_format: Optional[Group4Format] = None
        self._event_schema = None
        self._record_layout: list[dict] = []
        self._scalar_schemas: dict = {}
        self._configuration_text: Optional[str] = None
        self._configuration_source: Optional[str] = None
        self._configuration_generation = -1
        self._firmware_check_pending = False

        self._temperature: Optional[float] = None
        self._last_temperature_read: Optional[float] = None
        self._temperature_observed_monotonic: Optional[float] = None
        self._temperature_record_time: Optional[datetime.datetime] = None


    def _reset_exchange_limits(self) -> None:
        self._exchange_metadata = {}
        self._response_body_limit = _MAX_RESPONSE_BODY
        self._write_mode_effective = None

    def _reset_notification_state(self) -> None:
        self._resp_buf = bytearray()
        self._resp_header = bytearray()
        self._resp_total = 0
        self._notify_event.clear()
        self._response_started = False
        self._response_error = None
        self._last_notification = None
        self._expecting_response = False
        self._disconnected_event.clear()

    async def connect(self, ble_device: BLEDevice) -> None:
        generation = self._disconnect_generation
        async with self._command_lock_context():
            self._check_connect_generation(generation)
            try:
                await self._connect_locked(ble_device, generation)
            except BaseException as err:
                await self._retire_current_client(f"connection_init:{type(err).__name__}")
                raise

    def _check_connect_generation(self, generation: int) -> None:
        if generation != self._disconnect_generation:
            raise ConnectionError("BLE connection cancelled by disconnect")

    async def _connect_locked(
        self, ble_device: BLEDevice, generation: int
    ) -> None:
        await self._retire_current_client("reconnect")
        self._check_connect_generation(generation)

        address = ble_device.address.upper()
        if self._configuration_address != address:
            self._serial_number = None
            self._firmware_build = None
            self._firmware_profile = None
            self._configuration_text = None
            self._configuration_source = None
            self._scalar_schemas = {}
            self._configuration_loaded = False
            self._configuration_next_retry = 0.0
            self._configuration_attempts = 0
            self._group4_format = None
            self._event_schema = None
            self._record_layout = []
            self._temperature = None
            self._temperature_observed_monotonic = None
            if self._configuration_address is not None:
                self._spectrum_format_version = 0
                self._spectrum_format_loaded = False
                self._spectrum_format_authoritative = False
                self._spectrum_format_source = None
                self._firmware_version = None
            self._configuration_address = address
        self._seq = 0
        self._reset_notification_state()
        self._connection_generation += 1
        self._firmware_check_pending = True
        self._temperature_record_time = None
        self._initialization_steps = []

        owner = self

        class ConnectionClient(BleakClientWithServiceCache):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                owner._client = self

        self._client = await self._run_init_step(
            "establish_connection", asyncio.wait_for(
                establish_connection(
                    ConnectionClient,
                    ble_device,
                    ble_device.address,
                    disconnected_callback=self._on_ble_disconnect,
                    max_attempts=2,
                ),
                timeout=_CONNECT_TIMEOUT,
            ),
        )
        self._check_connect_generation(generation)
        self._reset_notification_state()

        services = self._client.services
        service_uuids = [s.uuid for s in services]
        if SERVICE_UUID not in service_uuids:
            _LOGGER.warning(
                "RadiaCode service %s not found on %s. Discovered services: %s",
                SERVICE_UUID, ble_device.address, service_uuids,
            )
            raise RadiaCodeInitError(
                "service_discovery",
                RuntimeError(
                    f"RadiaCode GATT service {SERVICE_UUID} not advertised; "
                    f"discovered services: {service_uuids or 'none'}"
                ),
            )

        mtu = getattr(self._client, "mtu_size", None)
        self._transport_metadata = {
            "backend": f"{type(self._client).__module__}.{type(self._client).__name__}",
            "mtu_size": mtu if isinstance(mtu, int) else None,
            "service_count": len(service_uuids),
            "active_connection_source": None,
            "active_connection_source_name": None,
            "connection_route_id": None,
            "connection_source_evidence": "unknown",
        }
        self._capture_connection_route()
        details = getattr(ble_device, "details", None)
        if isinstance(details, dict):
            for key in ("source", "source_name", "scanner_source"):
                value = details.get(key)
                if isinstance(value, str):
                    self._transport_metadata[f"connection_request_{key}"] = value[:120]
        _LOGGER.debug(
            "RadiaCode BLE connected: generation=%d transport=%s",
            self._connection_generation, self._transport_metadata,
        )

        if self._acknowledged_writes:
            get_characteristic = getattr(services, "get_characteristic", None)
            characteristic = (
                get_characteristic(WRITE_CHAR_UUID)
                if callable(get_characteristic) else None
            )
            properties = getattr(characteristic, "properties", None)
            if not properties or "write" not in properties:
                raise RadiaCodeInitError(
                    "write_mode",
                    RuntimeError(
                        "Acknowledged writes are not supported by the RadiaCode "
                        "write characteristic"
                    ),
                )

        client = self._client
        try:
            await self._run_init_step("start_notify", asyncio.wait_for(
                client.start_notify(
                    NOTIFY_CHAR_UUID,
                    lambda sender, data: self._on_client_notify(client, sender, data),
                ),
                timeout=_CMD_TIMEOUT,
            ))
        except Exception as err:
            raise RadiaCodeInitError("start_notify", err) from err
        self._check_connect_generation(generation)

        try:
            await self._run_init_step("set_exchange", self._set_exchange_locked())
        except Exception as err:
            raise RadiaCodeInitError("set_exchange", err) from err

        now = datetime.datetime.now()
        time_payload = struct.pack(
            "<BBBBBBBB",
            now.day, now.month, now.year - 2000, 0,
            now.second, now.minute, now.hour, 0,
        )
        try:
            await self._run_init_step("set_time", self._execute_locked(CMD.SET_TIME, time_payload))
        except Exception as err:
            raise RadiaCodeInitError("set_time", err) from err

        try:
            await self._run_init_step("device_time", self._execute_locked(
                CMD.WR_VIRT_SFR,
                struct.pack("<II", int(VSFR.DEVICE_TIME), 0),
            ))
        except Exception as err:
            raise RadiaCodeInitError("device_time", err) from err

        self._base_time = datetime.datetime.now() + datetime.timedelta(seconds=128)


        try:
            await self._run_init_step("data_buf", self._read_vs_locked(VS.DATA_BUF))
            _LOGGER.debug("Drained stale data_buf after init")
        except Exception as err:
            raise RadiaCodeInitError("data_buf", err) from err

        _LOGGER.debug(
            "RadiaCode connected and initialised (%s)", ble_device.address
        )

    async def _set_exchange_locked(self) -> None:
        self._reset_exchange_limits()
        payload = await self._execute_locked(CMD.SET_EXCHANGE, b"\x01\xff\x12\xff")
        try:
            if len(payload) < 8 or 8 < len(payload) < 12:
                raise ValueError(f"Invalid SET_EXCHANGE payload size: {len(payload)}")
            target_id, tx_size, rx_size = struct.unpack_from("<IHH", payload)
            if tx_size < 4 or rx_size < 4:
                raise ValueError(
                    f"Invalid SET_EXCHANGE transfer limits: TX={tx_size}, RX={rx_size}"
                )
            metadata = {
                "target_id": target_id,
                "detector_tx_size": tx_size,
                "detector_rx_size": rx_size,
                "interface_ready": None,
                "interface_type": None,
            }
            if len(payload) >= 12:
                interface = struct.unpack_from("<I", payload, 8)[0]
                metadata["interface_ready"] = bool(interface & 0xFF)
                metadata["interface_type"] = (interface >> 8) & 0xFF
        except ValueError as err:
            self._record_payload_error(err, payload)
            raise
        self._exchange_metadata = metadata
        self._response_body_limit = tx_size
        _LOGGER.debug("SET_EXCHANGE negotiated transport limits: %s", metadata)

    async def _run_init_step(self, step: str, operation):
        started = asyncio.get_running_loop().time()
        outcome = "success"
        try:
            return await operation
        except BaseException as err:
            outcome = type(err).__name__
            if step == "establish_connection" and isinstance(err, asyncio.TimeoutError):
                elapsed = asyncio.get_running_loop().time() - started
                detail = f": {err}" if str(err) else ""
                raise asyncio.TimeoutError(
                    f"BLE connection establishment timed out after {elapsed:.1f}s "
                    f"(limit {_CONNECT_TIMEOUT:g}s){detail}"
                ) from err
            raise
        finally:
            elapsed = asyncio.get_running_loop().time() - started
            self._initialization_steps.append({
                "step": step, "elapsed_s": round(elapsed, 4), "outcome": outcome,
            })
            _LOGGER.debug("BLE initialization step=%s elapsed=%.3fs outcome=%s", step, elapsed, outcome)

    async def disconnect(self) -> None:
        self._disconnect_generation += 1
        await self._retire_current_client("user_disconnect")

    async def _retire_current_client(self, reason: str = "retired") -> None:
        client = self._client
        self._client = None
        self._expecting_response = False
        self._disconnected_event.set()
        self._notify_event.set()
        self._reset_exchange_limits()

        if client is None:
            return

        self._last_disconnect_reason = reason
        _LOGGER.debug("Retiring BLE connection generation=%d reason=%s", self._connection_generation, reason)

        cleanup = asyncio.create_task(self._disconnect_client(client))
        cancellation = None
        while True:
            try:
                await asyncio.shield(cleanup)
                break
            except asyncio.CancelledError as err:
                if cleanup.cancelled():
                    raise
                cancellation = err
        if cancellation is not None:
            raise cancellation

    async def _disconnect_client(self, client: BleakClient) -> None:
        try:
            await asyncio.wait_for(client.disconnect(), timeout=_DISCONNECT_TIMEOUT)
        except asyncio.TimeoutError:
            _LOGGER.debug("Disconnect timed out — client retired")
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Ignored error during disconnect: %s", err)

    @property
    def is_connected(self) -> bool:
        return (
            self._client is not None
            and self._client.is_connected
            and not self._disconnected_event.is_set()
        )

    @property
    def spectrum_format_version(self) -> Optional[int]:
        return self._spectrum_format_version if self._spectrum_format_loaded else None

    @property
    def spectrum_format_source(self) -> Optional[str]:
        return self._spectrum_format_source

    @property
    def connection_route(self) -> dict:
        if not self.is_connected:
            return {
                "active_connection_source": None,
                "active_connection_source_name": None,
                "connection_route_id": None,
                "connection_source_evidence": "disconnected",
            }
        return {key: self._transport_metadata.get(key) for key in (
            "active_connection_source", "active_connection_source_name",
            "connection_source_evidence", "connection_route_id",
        )}

    def _capture_connection_route(self) -> None:
        try:
            backend = getattr(self._client, "_backend", None)
            if backend is not None:
                self._transport_metadata["selected_backend"] = (
                    f"{type(backend).__module__}.{type(backend).__name__}"
                )
            scanner = getattr(self._client, "_connected_scanner", None)
            source = getattr(scanner, "source", None)
            name = getattr(scanner, "name", None)
            evidence = "ha_connected_scanner"
            if not isinstance(source, str) or not source:
                if backend is None or not type(backend).__module__.startswith("bleak_esphome."):
                    return
                source = getattr(backend, "_source", None)
                name = getattr(backend, "_source_name", None)
                evidence = "esphome_connected_backend"
            if isinstance(source, str) and source:
                if source not in self._route_ids:
                    if len(self._route_ids) >= 8:
                        self._route_ids.pop(next(iter(self._route_ids)))
                    self._next_route_id += 1
                    self._route_ids[source] = self._next_route_id
                self._transport_metadata.update({
                    "active_connection_source": source[:120],
                    "active_connection_source_name": name[:120] if isinstance(name, str) else None,
                    "connection_source_evidence": evidence,
                    "connection_route_id": self._route_ids[source],
                })
        except Exception:  # noqa: BLE001 - optional backend metadata only
            _LOGGER.debug("Connected route metadata unavailable", exc_info=True)

    @property
    def transport_diagnostics(self) -> dict:
        return {
            "connection_generation": self._connection_generation,
            "transport": {
                **self._transport_metadata,
                "write_mode_requested": (
                    "with_response" if self._acknowledged_writes else "without_response"
                ),
                "write_mode_effective": self._write_mode_effective,
                "exchange": dict(self._exchange_metadata),
                "response_body_limit": self._response_body_limit,
            },
            "last_disconnect_reason": self._last_disconnect_reason,
            "initialization_steps": [dict(step) for step in self._initialization_steps],
            "recent_commands": deepcopy(list(self._command_history)),
            "recent_spectrum_commands": deepcopy(list(self._spectrum_command_history)),
            "spectrum_format_source": self._spectrum_format_source,
            "configuration": {
                "loaded": self._configuration_loaded,
                "automatic_attempts": self._configuration_attempts,
                "automatic_attempt_limit": _CONFIGURATION_MAX_ATTEMPTS,
                "automatic_paused": self.configuration_automatic_paused,
                "firmware_check_pending": self._firmware_check_pending,
                "schema_usable": self._record_schema_usable,
                "event_schema": self._event_schema is not None,
                "record_layout": self._record_layout,
                "source": self._configuration_source,
                "scalar_groups": {str(gid): schema is not None for gid, schema in self._scalar_schemas.items()},
                "firmware_version": self._firmware_version,
                "firmware_build": self._firmware_build,
                "firmware_profile": self._firmware_profile,
                "group4_schema": (
                    self._group4_format.value if self._group4_format is not None else None
                ),
                "retry_in_seconds": (
                    max(0.0, round(self._configuration_next_retry - time.monotonic(), 3))
                    if not self._configuration_loaded and not self.configuration_automatic_paused
                    else None
                ),
            },
        }

    def _on_ble_disconnect(self, client: BleakClient) -> None:
        if client is not self._client:
            return
        self._last_disconnect_reason = "remote_disconnect"
        self._reset_exchange_limits()
        _LOGGER.debug("BLE disconnect callback generation=%d", self._connection_generation)
        self._disconnected_event.set()
        self._notify_event.set()


    @property
    def _record_schema_usable(self) -> bool:
        return (
            not self._firmware_check_pending
            or (
                self._configuration_generation == self._connection_generation
                and self._configuration_source != "firmware_profile"
            )
        )

    @property
    def temperature_observed_monotonic(self) -> Optional[float]:
        return self._temperature_observed_monotonic

    async def get_data(self) -> RadiaCodeData:
        raw = await self._read_vs(VS.DATA_BUF)
        status = {}
        records = decode_data_buf(
            raw, self._base_time, diagnostics=status,
            group4_format=self._group4_format if self._record_schema_usable else None,
            event_schema=self._event_schema if self._record_schema_usable else None,
            event_schema_required=self._configuration_loaded or self._firmware_check_pending,
            scalar_schemas=(
                self._scalar_schemas if self._record_schema_usable
                else dict.fromkeys(self._scalar_schemas)
            ),
        )
        buf_data = extract_sensor_values(records)
        buf_data.data_buf_status.update(status)
        now = asyncio.get_running_loop().time()
        if (
            buf_data.temperature is not None and buf_data.temperature_time is not None
            and (self._temperature_record_time is None or buf_data.temperature_time > self._temperature_record_time)
        ):
            self._temperature = buf_data.temperature
            self._last_temperature_read = now
            self._temperature_observed_monotonic = now
            self._temperature_record_time = buf_data.temperature_time
        result = buf_data
        measurement_lag = (
            (datetime.datetime.now() - result.measurement_time).total_seconds()
            if result.measurement_time is not None else None
        )
        _LOGGER.debug(
            "DATA_BUF records=%d types=%s measurement_time=%s type=%s "
            "flags=%s lag_s=%s bytes=%d",
            len(records), dict(Counter(type(record).__name__ for record in records)),
            result.measurement_time.isoformat() if result.measurement_time else None,
            result.measurement_type, result.measurement_flags,
            round(measurement_lag, 3) if measurement_lag is not None else None,
            len(raw),
        )

        _LOGGER.debug(
            "get_data → dose_rate=%s µSv/h  count_rate=%.1f CPS  "
            "dose=%s µSv  battery=%s%%  temp=%s°C",
            f"{result.dose_rate:.6e}" if result.dose_rate is not None else "None",
            result.count_rate or 0,
            f"{result.accumulated_dose:.4f}" if result.accumulated_dose is not None else "None",
            f"{result.battery:.0f}" if result.battery is not None else "—",
            f"{result.temperature:.1f}" if result.temperature is not None else "—",
        )
        return result

    async def get_temperature(self) -> Optional[float]:
        now = asyncio.get_running_loop().time()
        if (
            self._last_temperature_read is not None
            and now - self._last_temperature_read < _TEMPERATURE_INTERVAL
        ):
            return self._temperature
        self._last_temperature_read = now
        values = await self._read_vsfr_batch([VSFR.TEMP_degC])
        if values[0] is not None:
            self._temperature = values[0]
            self._temperature_observed_monotonic = now
        return self._temperature

    async def get_accumulated_dose(self) -> float:
        return float(await self._read_vsfr(VSFR.DS_uR)) / 100.0

    async def get_serial_number(self) -> str:
        raw = await self._read_vs(VS.SERIAL_NUMBER)
        self._serial_number = decode_serial_number(raw)
        return self._serial_number

    @property
    def firmware_build(self) -> Optional[str]:
        return self._firmware_build

    async def get_firmware_version(self) -> str:
        payload = await self._execute(CMD.GET_VERSION)
        firmware = parse_firmware_version(payload)
        build = parse_firmware_build(payload)
        if firmware != "unknown" and self._firmware_version is not None and (
            firmware != self._firmware_version or build != self._firmware_build
        ):
            _LOGGER.debug("Firmware version/build changed; invalidating protocol metadata")
            self._configuration_loaded = False
            self._configuration_text = None
            self._configuration_source = None
            self._firmware_profile = None
            self._scalar_schemas = {}
            self._configuration_next_retry = 0.0
            self._configuration_attempts = 0
            self._configuration_generation = -1
            self._group4_format = None
            self._event_schema = None
            self._record_layout = []
            self._spectrum_format_loaded = False
            self._spectrum_format_authoritative = False
            self._spectrum_format_source = None
            self._temperature = None
            self._temperature_observed_monotonic = None
            self._temperature_record_time = None
            self._last_temperature_read = None
        if firmware != "unknown":
            self._firmware_version = firmware
            self._firmware_build = build
            self._firmware_check_pending = False
            self._apply_firmware_profile()
        else:
            self._firmware_check_pending = True
        return firmware

    def _apply_firmware_profile(self) -> None:
        if self._configuration_loaded or self._firmware_check_pending:
            return
        serial = re.fullmatch(r"(RC-1\d\d[A-Z]?)-\d{1,16}", self._serial_number or "")
        if serial is None:
            return
        profile = next((p for p in PROFILES if (
            p.model, p.version, p.build
        ) == (serial[1], self._firmware_version, self._firmware_build)), None)
        if profile is None:
            return
        schemas = parse_scalar_schemas(RECORD_CONFIGURATION)
        if (
            hashlib.sha256(RECORD_CONFIGURATION.encode("utf-8")).hexdigest() != profile.layout_sha256
            or not all(schemas.get(gid) is not None for gid in (0, 1, 2, 3, 5))
            or parse_group4_format(RECORD_CONFIGURATION) is None
            or parse_event_schema(RECORD_CONFIGURATION) is None
        ):
            return
        self._cache_record_configuration(RECORD_CONFIGURATION)
        self._configuration_source = "firmware_profile"
        self._firmware_profile = {
            "name": profile.name,
            "container_sha256": profile.container_sha256,
            "layout_sha256": profile.layout_sha256,
        }

    async def get_settings(self) -> RadiaCodeSettings:
        values = await self._read_vsfr_batch(SETTINGS_VSFR_IDS)
        return decode_settings(values)

    async def get_configuration(self) -> str:
        async with self._command_lock_context():
            raw = await self._read_vs_locked(VS.CONFIGURATION)
            config = raw.decode("cp1251", errors="replace")
            self._cache_record_configuration(config)
            return config

    @property
    def configuration_automatic_paused(self) -> bool:
        return (
            not self._configuration_loaded
            and self._configuration_attempts >= _CONFIGURATION_MAX_ATTEMPTS
        )

    @property
    def configuration_retry_due(self) -> bool:
        return (
            not self._configuration_loaded
            and not self.configuration_automatic_paused
            and time.monotonic() >= self._configuration_next_retry
        )

    def _cache_record_configuration(self, config: str) -> None:
        self._scalar_schemas = parse_scalar_schemas(config)
        self._configuration_text = config if len(config) <= 65536 else None
        self._configuration_source = "device"
        self._firmware_profile = None
        self._group4_format = parse_group4_format(config)
        self._event_schema = parse_event_schema(config)
        self._record_layout = describe_record_layout(config)
        self._configuration_generation = self._connection_generation
        self._configuration_loaded = True
        self._configuration_next_retry = 0.0
        self._configuration_attempts = 0

    def configuration_snapshot(self, serial: str) -> Optional[dict]:
        if (
            not isinstance(serial, str) or not re.fullmatch(r"RC-1\d\d[A-Z]?-\d{1,16}", serial)
            or not self._configuration_text or not self._configuration_loaded
            or self._firmware_check_pending or not self._firmware_version
            or not self._configuration_address
            or self._configuration_source == "firmware_profile"
            or not all(self._scalar_schemas.get(gid) is not None for gid in (0, 3))
            or any(schema is None for schema in self._scalar_schemas.values())
        ):
            return None
        return {
            "parser_version": 2, "address": self._configuration_address,
            "serial": serial, "firmware": self._firmware_version,
            "firmware_build": self._firmware_build,
            "configuration": self._configuration_text,
            "sha256": hashlib.sha256(self._configuration_text.encode("utf-8")).hexdigest(),
        }

    def restore_configuration_snapshot(self, snapshot: dict, serial: str) -> bool:
        if (
            not isinstance(snapshot, dict) or self._firmware_check_pending
            or not self._firmware_version or self._firmware_version == "unknown"
            or not self._configuration_address
        ):
            return False
        config = snapshot.get("configuration")
        if not isinstance(config, str) or not 0 < len(config) <= 65536:
            return False
        try:
            digest = hashlib.sha256(config.encode("utf-8")).hexdigest()
        except UnicodeError:
            return False
        if (
            type(snapshot.get("parser_version")) is not int or snapshot["parser_version"] != 2
            or snapshot.get("address") != self._configuration_address
            or snapshot.get("serial") != serial
            or snapshot.get("firmware") != self._firmware_version
            or "firmware_build" not in snapshot
            or snapshot["firmware_build"] != self._firmware_build
            or not isinstance(serial, str) or not re.fullmatch(r"RC-1\d\d[A-Z]?-\d{1,16}", serial)
            or snapshot.get("sha256") != digest
        ):
            return False
        schemas = parse_scalar_schemas(config)
        if not all(schemas.get(gid) is not None for gid in (0, 3)) or any(s is None for s in schemas.values()):
            return False
        self._cache_record_configuration(config)
        self._configuration_source = "storage"
        try:
            self._apply_spectrum_configuration(config.encode("cp1251"))
        except (ValueError, UnicodeError):
            self._spectrum_format_authoritative = False
        return True

    async def refresh_record_configuration(self) -> None:
        async with self._command_lock_context():
            if self.configuration_retry_due:
                await self._refresh_record_configuration_locked()

    async def _refresh_record_configuration_locked(self) -> None:
        self._configuration_next_retry = time.monotonic() + _CONFIGURATION_RETRY_INTERVAL
        self._configuration_attempts += 1
        try:
            raw = await self._read_vs_locked(VS.CONFIGURATION)
        except (Exception, asyncio.CancelledError):
            if self.configuration_automatic_paused:
                _LOGGER.warning(
                    "Automatic configuration discovery paused after %s unsuccessful "
                    "attempts; radiation polling continues. Reload the integration "
                    "to retry after checking the Bluetooth connection",
                    self._configuration_attempts,
                )
            raise
        config = raw.decode("cp1251", errors="replace")
        self._cache_record_configuration(config)
        if not self._spectrum_format_loaded or any(
            line.partition("=")[0].strip() == "SpecFormatVersion"
            for line in config.splitlines()
        ):
            try:
                self._apply_spectrum_configuration(raw)
            except ValueError:
                _LOGGER.debug("Configuration has an unsupported spectrum declaration")

    async def refresh_spectrum_format(self) -> None:
        async with self._command_lock_context():
            await self._refresh_spectrum_format_locked()

    async def _refresh_spectrum_format_locked(self) -> None:
        raw = await self._read_vs_locked(VS.CONFIGURATION)
        self._cache_record_configuration(raw.decode("cp1251", errors="replace"))
        self._apply_spectrum_configuration(raw)

    def _apply_spectrum_configuration(self, raw: bytes) -> None:
        config = raw.decode("cp1251", errors="replace")
        declared_values = [
            value.strip()
            for line in config.splitlines()
            for key, separator, value in [line.partition("=")]
            if separator and key.strip() == "SpecFormatVersion"
        ]
        version = parse_spec_format_version(config)
        try:
            if declared_values:
                versions = [int(value) for value in declared_values]
                if any(value not in (0, 1) for value in versions) or len(set(versions)) != 1:
                    raise ValueError("Unsupported or conflicting declared spectrum format")
                version = versions[0]
        except ValueError as err:
            error = ValueError("Invalid RadiaCode SpecFormatVersion declaration")
            self._record_payload_error(error, raw)
            raise error from err
        self._spectrum_format_version = version
        self._spectrum_format_loaded = True
        self._spectrum_format_authoritative = bool(declared_values)
        self._spectrum_format_source = (
            "configuration" if declared_values else "configuration_default"
        )
        _LOGGER.debug(
            "Spectrum format version: %d", self._spectrum_format_version
        )

    async def get_spectrum(self, accumulated: bool = False) -> Spectrum:
        async with self._command_lock_context():
            vs_id = VS.SPEC_ACCUM if accumulated else VS.SPECTRUM
            raw = await self._read_vs_locked(vs_id)
            try:
                version, spectrum = detect_spectrum_format(raw)
            except ValueError as err:
                if not (
                    str(err).startswith("Ambiguous spectrum encoding")
                    and self._spectrum_format_authoritative
                ):
                    self._record_payload_error(err, raw)
                    raise
                version = self._spectrum_format_version
                spectrum = decode_spectrum(raw, version)
            if spectrum.truncated or len(spectrum.counts) != 1024:
                raise ValueError(
                    "Incomplete RadiaCode spectrum: "
                    f"received {len(spectrum.counts)} of 1024 channels"
                )
            if self._spectrum_format_loaded and version != self._spectrum_format_version:
                self._spectrum_format_authoritative = False
                _LOGGER.debug("Complete spectrum encoding changed %d -> %d", self._spectrum_format_version, version)
            self._spectrum_format_version = version
            self._spectrum_format_loaded = True
            if not self._spectrum_format_authoritative:
                self._spectrum_format_source = "complete_payload"
            _LOGGER.debug("Spectrum target=%s format=%d bytes=%d channels=%d duration=%ds", vs_id.name, version, len(raw), len(spectrum.counts), spectrum.duration_s)
            return spectrum

    async def reset_spectrum(self) -> bool:
        payload = await self._execute(
            CMD.WR_VIRT_STRING, struct.pack("<II", int(VS.SPECTRUM), 0)
        )
        return parse_write_response(payload)

    async def get_sfr_file(self) -> str:
        raw = await self._read_vs(VS.SFR_FILE)
        return decode_sfr_file(raw)

    async def get_diagnostics(self) -> RadiaCodeDiagnostics:
        values = await self._read_vsfr_batch(DIAGNOSTIC_VSFR_IDS)
        return decode_diagnostics(values)

    async def write_vsfr(self, vsfr_id: int, value: int) -> bool:
        args = struct.pack("<II", vsfr_id, value)
        payload = await self._execute(CMD.WR_VIRT_SFR, args)
        return parse_write_response(payload)


    def _on_client_notify(
        self, client: BleakClient, sender: object, data: bytearray
    ) -> None:
        if client is self._client:
            self._on_notify(sender, data)

    def _on_notify(self, _sender: object, data: bytearray) -> None:
        if not self._expecting_response or self._response_error is not None:
            return
        if self._response_started and self._resp_total == 0:
            return

        now = asyncio.get_running_loop().time()
        stats = self._command_stats
        if stats is not None:
            stats["notification_count"] += 1
            sizes = stats["notification_sizes"]
            size_key = str(len(data))
            if size_key not in sizes and len(sizes) >= 32:
                size_key = "other"
            sizes[size_key] = sizes.get(size_key, 0) + 1
        if not data:
            return
        if stats is not None:
            stats["last_notification_bytes"] = len(data)
            if stats["first_byte_s"] is None:
                stats["first_byte_s"] = round(now - stats["_started"], 4)
            if self._last_notification is not None:
                stats["max_notification_gap_s"] = max(
                    stats["max_notification_gap_s"], now - self._last_notification,
                )

        if not self._response_started:
            needed = 4 - len(self._resp_header)
            self._resp_header.extend(data[:needed])
            data = data[needed:]
            if len(self._resp_header) == 4:
                (body_len,) = struct.unpack_from("<i", self._resp_header)
                if stats is not None:
                    stats["declared_body_bytes"] = body_len
                if body_len < 4:
                    self._response_error = ValueError(
                        f"Invalid BLE response body length: {body_len}"
                    )
                elif body_len > self._response_body_limit:
                    self._response_error = ValueError(
                        f"BLE response body length {body_len} exceeds limit "
                        f"{self._response_body_limit}"
                    )
                else:
                    self._response_started = True
                    self._resp_total = body_len

        if self._response_started and self._response_error is None:
            if len(data) > self._resp_total:
                self._response_error = ValueError(
                    f"BLE response overflow by {len(data) - self._resp_total} bytes"
                )
            else:
                self._resp_buf.extend(data)
                self._resp_total -= len(data)
        self._last_notification = now
        self._notify_event.set()


    @asynccontextmanager
    async def _command_lock_context(self):
        started = asyncio.get_running_loop().time()
        async with self._cmd_lock:
            self._command_lock_wait_s = asyncio.get_running_loop().time() - started
            try:
                yield
            finally:
                self._command_lock_wait_s = 0.0

    async def _execute(self, cmd: int, args: bytes = b"") -> bytes:
        async with self._command_lock_context():
            return await self._execute_locked(cmd, args)

    async def _execute_locked(self, cmd: int, args: bytes = b"") -> bytes:
        client = self._client
        if client is None or not self.is_connected:
            raise ConnectionError(
                f"Not connected — cannot send command {cmd:#06x}"
            )

        seq = self._seq
        self._seq = (self._seq + 1) % 32
        packet = build_command(cmd, seq, args)
        self._resp_buf = bytearray()
        self._resp_header = bytearray()
        self._resp_total = 0
        self._response_started = False
        self._response_error = None
        self._last_notification = None
        self._notify_event.clear()
        self._expecting_response = True
        started = asyncio.get_running_loop().time()
        target = None
        target_id = None
        if cmd in (CMD.RD_VIRT_STRING, CMD.WR_VIRT_STRING) and len(args) >= 4:
            target_id = struct.unpack_from("<I", args)[0]
            try:
                target = VS(target_id).name
            except ValueError:
                target = f"0x{target_id:08x}"
        try:
            command_name = CMD(cmd).name
        except ValueError:
            command_name = f"0x{cmd:04x}"
        stats = {
            "command": f"0x{cmd:04x}", "command_name": command_name,
            "virtual_string": target, "sequence": seq,
            "connection_generation": self._connection_generation,
            **self.connection_route,
            "lock_wait_s": round(self._command_lock_wait_s, 4),
            "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "request_bytes": len(packet), "completed_write_chunks": 0,
            "write_mode_requested": (
                "with_response" if self._acknowledged_writes else "without_response"
            ),
            "write_mode_effective": None,
            "response_body_limit": self._response_body_limit,
            "notification_count": 0, "notification_sizes": {},
            "last_notification_bytes": None,
            "declared_body_bytes": None, "received_body_bytes": 0,
            "missing_body_bytes": None, "first_byte_s": None,
            "max_notification_gap_s": 0.0, "deadline_s": _CMD_TIMEOUT,
            "outcome": "success",
            "error_category": None, "_started": started,
        }
        self._command_lock_wait_s = 0.0
        self._command_stats = stats
        phase = "write"
        ended = None
        bulk_deadline_extended = False
        bulk_transfer = (
            cmd == CMD.RD_VIRT_STRING and target_id in _BULK_VIRTUAL_STRINGS
        )

        try:
            async with asyncio.timeout(_CMD_TIMEOUT) as command_timeout:
                for offset in range(0, len(packet), _WRITE_CHUNK):
                    if self._disconnected_event.is_set() or self._client is not client:
                        raise ConnectionError(
                            f"BLE disconnected during command {cmd:#06x} (seq={seq})"
                        )
                    self._write_mode_effective = stats["write_mode_requested"]
                    stats["write_mode_effective"] = self._write_mode_effective
                    await client.write_gatt_char(
                        WRITE_CHAR_UUID,
                        packet[offset: offset + _WRITE_CHUNK],
                        response=self._acknowledged_writes,
                    )
                    stats["completed_write_chunks"] += 1

                phase = "response"
                while True:
                    if self._disconnected_event.is_set() or self._client is not client:
                        raise ConnectionError(
                            f"BLE connection lost during command {cmd:#06x} (seq={seq})"
                        )
                    if self._response_error is not None:
                        raise self._response_error
                    if (
                        bulk_transfer and self._response_started
                        and not bulk_deadline_extended
                    ):
                        command_timeout.reschedule(started + _BULK_CMD_TIMEOUT)
                        stats["deadline_s"] = _BULK_CMD_TIMEOUT
                        bulk_deadline_extended = True
                    if self._response_started and self._resp_total == 0:
                        phase = "validate_echo"
                        return parse_response_body(bytes(self._resp_buf), cmd, seq)

                    self._notify_event.clear()
                    if self._last_notification is None:
                        await self._notify_event.wait()
                    else:
                        stall_remaining = (
                            self._last_notification + _STALL_TIMEOUT
                            - asyncio.get_running_loop().time()
                        )
                        if stall_remaining > 0:
                            try:
                                await asyncio.wait_for(
                                    self._notify_event.wait(), timeout=stall_remaining
                                )
                                continue
                            except asyncio.TimeoutError:
                                pass
                        detail = (
                            f"received {len(self._resp_header)} of 4 length-header bytes"
                            if not self._response_started else
                            f"received {len(self._resp_buf)} bytes, missing {self._resp_total}"
                        )
                        raise TimeoutError(
                            f"Incomplete response to RadiaCode command {cmd:#06x} "
                            f"(seq={seq}): {detail}"
                        )
        except BaseException as err:
            ended = asyncio.get_running_loop().time()
            if isinstance(err, asyncio.CancelledError):
                category = "cancelled"
            elif isinstance(err, TimeoutError):
                category = (
                    "write_timeout" if phase == "write" else
                    "incomplete_response" if self._response_started or self._resp_header else "no_response"
                )
            elif isinstance(err, ConnectionError):
                category = "connection_lost"
            elif isinstance(err, ValueError):
                category = "invalid_echo" if phase == "validate_echo" else "invalid_frame"
            else:
                category = "write_error" if phase == "write" else "transport_error"
            stats["outcome"] = "error"
            stats["error_category"] = category
            stats["error_type"] = type(err).__name__
            if isinstance(err, ValueError) and _LOGGER.isEnabledFor(logging.DEBUG):
                _LOGGER.debug("BLE protocol failure cmd=%#06x seq=%d body_prefix=%s error=%s", cmd, seq, self._safe_response_preview(self._resp_buf, stats), err)
            if self._client is client:
                await self._retire_current_client(f"command:{category}")
            if isinstance(err, TimeoutError) and not str(err):
                detail = (
                    f"received {len(self._resp_header)} of 4 length-header bytes"
                    if self._resp_header and not self._response_started else
                    f"received {len(self._resp_buf)} bytes, missing {self._resp_total}"
                )
                raise TimeoutError(
                    f"Timed out during RadiaCode command {cmd:#06x} "
                    f"(seq={seq}): {detail}"
                ) from err
            raise
        finally:
            self._expecting_response = False
            ended = ended if ended is not None else asyncio.get_running_loop().time()
            stats.pop("_started")
            stats["elapsed_s"] = round(ended - started, 4)
            stats["received_header_bytes"] = len(self._resp_header)
            stats["missing_header_bytes"] = 4 - len(self._resp_header)
            stats["received_body_bytes"] = len(self._resp_buf)
            stats["missing_body_bytes"] = self._resp_total if self._response_started else None
            stats["max_notification_gap_s"] = round(stats["max_notification_gap_s"], 4)
            stats["last_notification_gap_s"] = (
                round(ended - self._last_notification, 4)
                if self._last_notification is not None else None
            )
            self._command_history.append(stats)
            if target in ("SPECTRUM", "SPEC_ACCUM"):
                self._spectrum_command_history.append(stats)
            self._command_stats = None
            _LOGGER.debug("BLE command summary %s", stats)

    async def _read_vs(self, vs_id: int) -> bytes:
        async with self._command_lock_context():
            return await self._read_vs_locked(vs_id)

    async def _read_vs_locked(self, vs_id: int) -> bytes:
        payload = await self._execute_locked(
            CMD.RD_VIRT_STRING, struct.pack("<I", int(vs_id))
        )
        try:
            return parse_vs_response(payload)
        except ValueError as err:
            self._record_payload_error(err, payload)
            raise

    def _record_payload_error(self, error: ValueError, payload: bytes) -> None:
        if self._command_history:
            self._command_history[-1].update({
                "outcome": "error", "error_category": "invalid_payload",
                "error_type": type(error).__name__,
            })
        if _LOGGER.isEnabledFor(logging.DEBUG):
            stats = self._command_history[-1] if self._command_history else {}
            _LOGGER.debug("BLE payload failure bytes=%d prefix=%s error=%s", len(payload), self._safe_response_preview(payload, stats), error)

    @staticmethod
    def _safe_response_preview(payload: bytes | bytearray, stats: dict) -> str:
        if (
            stats.get("virtual_string") in {"SERIAL_NUMBER", "CONFIGURATION", "SFR_FILE"}
            or stats.get("command_name") == "GET_SERIAL"
            or not stats
        ):
            return "<suppressed>"
        return bytes(payload[:32]).hex()

    async def _read_vsfr_batch(self, vsfr_ids: list[int]) -> list[int | float | None]:
        args = struct.pack("<I", len(vsfr_ids))
        for vid in vsfr_ids:
            args += struct.pack("<I", int(vid))
        payload = await self._execute(CMD.RD_VIRT_SFR_BATCH, args)
        return parse_vsfr_batch_response(payload, vsfr_ids)

    async def _read_vsfr(self, vsfr_id: int) -> int | float:
        payload = await self._execute(
            CMD.RD_VIRT_SFR, struct.pack("<I", int(vsfr_id))
        )
        try:
            return parse_vsfr_read_response(payload, vsfr_id)
        except ValueError as err:
            self._record_payload_error(err, payload)
            raise
