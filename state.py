import os
import sys
import json
import time
import copy
import logging
from pathlib import Path
from manager import MTmanager

# Setup logger for FastAPI layer
logger = logging.getLogger("MT5FastAPI")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

BASE_DIR = Path(__file__).resolve().parent
INSTANCES_FILE = BASE_DIR / "instances.json"
CONFIG_TEMPLATE_FILE = BASE_DIR / "config.json"
SETTINGS_FILE = BASE_DIR / "settings.json"

# Fleet Settings (e.g. manual_close_policy: 'keep_stopped' vs 'auto_restart')
fleet_settings = {
    "manual_close_policy": "keep_stopped"
}


def load_settings():
    """Load settings from settings.json if present."""
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    fleet_settings.update(data)
        except Exception as e:
            logger.warning(f"Errore lettura {SETTINGS_FILE}: {e}")


def save_settings():
    """Persist fleet settings to settings.json."""
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(fleet_settings, f, indent=4)
    except Exception as e:
        logger.error(f"Errore salvataggio {SETTINGS_FILE}: {e}")


load_settings()




# Central MTmanager instance
manager = MTmanager(
    terminal_src=os.getenv("MT5_TERMINAL_SRC", "C:/Terminal"),
    terminal_dst=os.getenv("MT5_TERMINAL_DST", "C:/Terminal"),
    files_path=os.getenv("MT5_FILES_PATH", "C:/TerminalFiles")
)


# Background Worker State
worker_state = {
    "is_running": False,
    "last_run": None,
    "run_count": 0,
    "errors_count": 0,
    "last_error": None
}

# VM Day Left Cache (PowerShell query takes ~12s, so we cache it for 5 minutes)
vm_license_cache = {
    "cached_at": 0.0,
    "days_left": -1
}











