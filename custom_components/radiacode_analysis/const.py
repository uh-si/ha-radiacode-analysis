from __future__ import annotations

DOMAIN = "radiacode_analysis"
NAME = "Radiacode Analysis"
NAME_DE = "Radiacode Analyse"
VERSION = "2.1.1"

CONF_ADDRESS = "address"
CONF_NAME = "name"
CONF_SOURCE_ENTRY = "source_entry_id"
CONF_SPECTRUM_ENTITY = "spectrum_entity"
CONF_LIVE_WINDOW = "live_window_min"
CONF_INTERVAL = "analysis_interval_min"
CONF_RETENTION = "retention_days"
CONF_RAIN = "rain_entity"
CONF_IMPORT_FOLDER = "import_folder"
CONF_SNOW = "snow_entity"
CONF_BFS = "bfs_compare"
CONF_BFS_STATION = "bfs_station"

DEFAULT_LIVE_WINDOW = 30
DEFAULT_INTERVAL = 10
DEFAULT_RETENTION = 90

DATA_DIR = "radiacode_analysis"
STORE_VERSION = 1
MAX_IMPORT_BYTES = 50 * 1024 * 1024

SIGNAL_UPDATE = f"{DOMAIN}_update_{{}}"

STATIC_URL = "/radiacode_analysis_static"
CARD_FILE = "radiacode-analyse-card.js"

ALARM_KEYS = ("radiation_alarm", "count_rate_alarm", "accumulated_dose_alarm")
OLD_DOMAIN = "radiacode"
IMPORT_SUFFIXES = (".xml", ".csv", ".rcspg", ".rctrk", ".gpx", ".json", ".zip")
REPORT_DIR = "radiacode_analysis/reports"
KINDS = ("food", "material", "other")
USAGES = ("bulk", "surface")
