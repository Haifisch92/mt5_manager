import os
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

# Central MTmanager instance
manager = MTmanager(
    terminal_src=os.getenv("MT5_TERMINAL_SRC", "C:/Terminal"),
    terminal_dst=os.getenv("MT5_TERMINAL_DST", "C:/Terminal"),
    expert_path=os.getenv("MT5_EXPERT_PATH", "C:/TerminalExperts"),
    indicator_path=os.getenv("MT5_INDICATOR_PATH", "C:/TerminalIndicators")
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


def get_cached_vm_dayleft() -> int:
    """Return cached vm_dayleft or fetch fresh value if expired (every 300s)."""
    now = time.time()
    if now - vm_license_cache["cached_at"] > 300 or vm_license_cache["days_left"] < 0:
        try:
            days = manager.vm_dayleft()
            vm_license_cache["days_left"] = days
            vm_license_cache["cached_at"] = now
        except Exception as e:
            logger.warning(f"Errore recupero licenza VM: {e}")
            if vm_license_cache["days_left"] < 0:
                vm_license_cache["days_left"] = -1
    return vm_license_cache["days_left"]


def find_terminal(terminal_id: str):
    """
    Find terminal by unique_id (e.g. 'lorenzo.123') or numeric account_id (e.g. 123).
    Returns (user, account_id, unique_id, instance_dict) or (None, None, None, None).
    """
    term_str = str(terminal_id).strip()

    if "." in term_str:
        user, acc_str = term_str.split(".", 1)
        if user in manager.mt_instances and term_str in manager.mt_instances[user]:
            try:
                acc_id = int(acc_str)
            except ValueError:
                acc_id = acc_str
            return user, acc_id, term_str, manager.mt_instances[user][term_str]

    # Search across all users by account_id or unique_id
    for u, instances in manager.mt_instances.items():
        for uid, inst in instances.items():
            if uid == term_str or str(uid.split(".")[-1]) == term_str:
                acc_id = uid.split(".")[-1]
                try:
                    acc_id = int(acc_id)
                except ValueError:
                    pass
                return u, acc_id, uid, inst

    return None, None, None, None


def save_instances_to_disk():
    """Save manager.mt_instances dictionary to instances.json for persistence."""
    try:
        data_to_save = {}
        for user, instances in manager.mt_instances.items():
            for uid, inst in instances.items():
                data_to_save[uid] = {
                    "id": uid,
                    "user": user,
                    "account_id": inst.get("config", {}).get("common", {}).get("login") or uid.split(".")[-1],
                    "name": inst.get("name") or f"{user}_{uid.split('.')[-1]}",
                    "path": inst.get("path"),
                    "server": inst.get("config", {}).get("common", {}).get("server", ""),
                    "login": inst.get("config", {}).get("common", {}).get("login", ""),
                    "status": "Running" if inst.get("running") else "Stopped",
                    "running": bool(inst.get("running")),
                    "pid": inst.get("pid"),
                    "balance": inst.get("balance", "-"),
                    "profit": inst.get("profit", "-"),
                    "equity": inst.get("equity", "-"),
                    "margin": inst.get("margin", "-"),
                    "config": inst.get("config", {}),
                    "servers_dat_present": bool(inst.get("config", {}).get("common", {}).get("servers_dat"))
                }

        if INSTANCES_FILE.exists():
            try:
                import stat
                os.chmod(INSTANCES_FILE, stat.S_IWRITE | stat.S_IREAD)
            except Exception:
                pass

        with open(INSTANCES_FILE, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, indent=4)
        logger.info(f"Salvate {len(data_to_save)} istanze su {INSTANCES_FILE}")
    except Exception as e:
        logger.error(f"Errore salvataggio {INSTANCES_FILE}: {e}")


def load_instances_from_disk():
    """Load instances from instances.json into manager.mt_instances on startup."""
    if not INSTANCES_FILE.exists():
        return

    try:
        with open(INSTANCES_FILE, "r", encoding="utf-8") as f:
            saved_data = json.load(f)

        count = 0
        for uid, inst in saved_data.items():
            user = inst.get("user") or uid.split(".")[0]
            if user not in manager.mt_instances:
                manager.mt_instances[user] = {}

            manager.mt_instances[user][uid] = {
                "name": inst.get("name") or f"{user}_{uid.split('.')[-1]}",
                "path": inst.get("path") or manager.terminal_dst,
                "config": inst.get("config", {}),
                "logs": {},
                "history": {},
                "positions": {},
                "running": inst.get("running", False),
                "process": None,
                "pid": inst.get("pid"),
                "balance": inst.get("balance", "-"),
                "equity": inst.get("equity", "-"),
                "margin": inst.get("margin", "-"),
                "profit": inst.get("profit", "-")
            }
            count += 1
        logger.info(f"Caricate {count} istanze da {INSTANCES_FILE}")
    except Exception as e:
        logger.error(f"Errore caricamento {INSTANCES_FILE}: {e}")


def sanitize_config(config_data: dict) -> dict:
    """Return deep copy of config with common.password removed/empty."""
    if not isinstance(config_data, dict):
        return {}
    clean = copy.deepcopy(config_data)
    if "common" in clean and isinstance(clean["common"], dict):
        clean["common"]["password"] = ""
    return clean


def sanitize_all_instances() -> dict:
    """Return dictionary of all instances with passwords wiped out."""
    sanitized = {}
    for user, instances in manager.mt_instances.items():
        for uid, inst in instances.items():
            inst_copy = copy.deepcopy(inst)
            if "name" not in inst_copy:
                inst_copy["name"] = f"{user}_{uid.split('.')[-1]}"
            if "config" in inst_copy:
                inst_copy["config"] = sanitize_config(inst_copy["config"])
            sanitized[uid] = inst_copy
    return sanitized
