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


def is_pid_alive(pid: int | None) -> bool:
    """Check if process with given PID is still active in OS kernel."""
    if not pid:
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.windll.kernel32
            # 0x1000 = PROCESS_QUERY_LIMITED_INFORMATION
            handle = kernel32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return False
            exit_code = wintypes.DWORD()
            res = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            kernel32.CloseHandle(handle)
            # 259 = STILL_ACTIVE
            return bool(res and exit_code.value == 259)
        except Exception:
            return False
    else:
        try:
            os.kill(int(pid), 0)
            return True
        except (OSError, ValueError):
            return False

#fatta implementazione automatica in start e stop mt
#cmq richiamabile con manager.getcsv_expertdata()
def read_terminal_csv_files(terminal_dst: str, unique_id: str) -> dict:
    """
    Read all CSV files from {terminal_dst}/{unique_id}/MQL5/Files/.
    Returns a dictionary of parsed files and extracted financial metrics.
    """
    files_dir = Path(terminal_dst) / unique_id / "MQL5" / "Files"
    if not files_dir.exists():
        return {}

    import csv

    parsed_files = {}
    extracted_metrics = {}

    candidates = list(files_dir.glob("*.csv")) + [
        f for f in files_dir.glob("*.txt") if f.name.lower() != "config.ini"
    ]

    for file_path in sorted(candidates):
        content = None
        for enc in ("utf-8", "utf-16", "cp1252", "latin-1"):
            try:
                content = file_path.read_text(encoding=enc).strip()
                break
            except Exception:
                continue

        if not content:
            continue

        try:
            lines = [l.strip() for l in content.splitlines() if l.strip()]
            if not lines:
                continue

            file_result = {}
            is_key_val = True
            for l in lines:
                if "=" in l:
                    parts = l.split("=", 1)
                    k, v = parts[0].strip().lower(), parts[1].strip()
                    file_result[k] = v
                elif "," in l and len(l.split(",")) == 2:
                    parts = l.split(",", 1)
                    k, v = parts[0].strip().lower(), parts[1].strip()
                    file_result[k] = v
                else:
                    is_key_val = False
                    break

            if is_key_val and file_result:
                parsed_files[file_path.name] = file_result
                for metric in ("balance", "equity", "margin", "profit"):
                    if metric in file_result:
                        extracted_metrics[metric] = file_result[metric]
            else:
                reader = csv.DictReader(lines)
                rows = list(reader)
                if rows:
                    parsed_files[file_path.name] = rows
                    first_row = {k.lower(): v for k, v in rows[0].items() if k}
                    for metric in ("balance", "equity", "margin", "profit"):
                        if metric in first_row:
                            extracted_metrics[metric] = first_row[metric]
                else:
                    parsed_files[file_path.name] = lines

        except Exception as e:
            logger.warning(f"Errore parsing file CSV {file_path}: {e}")
            parsed_files[file_path.name] = {"raw": content}

    result = {"files": parsed_files}
    result.update(extracted_metrics)
    return result

#fatta implementazione automatica in start e stop mt
#cmq richiamabile con manager.createcsv_expertdata()
def update_instance_from_csv(user: str, unique_id: str) -> dict:
    """
    Read all CSV files from {terminal_dst}/{unique_id}/MQL5/Files/
    and copy the content and financial metrics into manager.mt_instances[user][unique_id].
    """
    if user not in manager.mt_instances or unique_id not in manager.mt_instances[user]:
        return {}
    inst = manager.mt_instances[user][unique_id]
    csv_info = read_terminal_csv_files(manager.terminal_dst, unique_id)
    if csv_info:
        inst["csv_data"] = csv_info.get("files", {})
        for metric in ("balance", "equity", "margin", "profit"):
            if metric in csv_info and csv_info[metric]:
                inst[metric] = csv_info[metric]
    return csv_info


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

# sostituita in mtcontext manager.save_instances()
def save_instances_to_disk():
    """Save manager.mt_instances dictionary to instances.json for persistence."""
    try:
        data_to_save = {}
        for user, instances in manager.mt_instances.items():
            for uid, inst in instances.items():
                data_to_save[uid] = {
                    "user": user,
                    "name": inst.get("name") or f"{user}_{uid.split('.')[-1]}",
                    "running": bool(inst.get("running")),
                    "pid": inst.get("pid"),
                    "balance": inst.get("balance", "-"),
                    "profit": inst.get("profit", "-"),
                    "equity": inst.get("equity", "-"),
                    "margin": inst.get("margin", "-"),
                    "config": inst.get("config", {}),
                    "csv_data": inst.get("csv_data", {})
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

#sostituita in mtcontext manager.load_instamces(mt_instances)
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

            cfg = inst.get("config", {})
            if cfg and "common" in cfg:
                if "expert" not in cfg:
                    cfg["expert"] = {
                        "allow_live_trading": "1",
                        "allow_dll": "0",
                        "enabled": "1"
                    }
                if "profile" not in cfg:
                    cfg["profile"] = {"charts": []}

            manager.mt_instances[user][uid] = {
                "name": inst.get("name") or f"{user}_{uid.split('.')[-1]}",
                "path": inst.get("path") or manager.terminal_dst,
                "config": cfg,
                "csv_data": inst.get("csv_data", {}),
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
            if not inst.get("running", False):
                update_instance_from_csv(user, uid)
            count += 1
        logger.info(f"Caricate {count} istanze da {INSTANCES_FILE}")
    except Exception as e:
        logger.error(f"Errore caricamento {INSTANCES_FILE}: {e}")

#questa serve ???
def sanitize_config(config_data: dict) -> dict:
    """Return deep copy of config with common.password removed/empty."""
    if not isinstance(config_data, dict):
        return {}
    clean = copy.deepcopy(config_data)
    if "common" in clean and isinstance(clean["common"], dict):
        clean["common"]["password"] = ""
    return clean

#sostituita in mtcontext manager.sanitized_instances()
def sanitize_all_instances() -> dict:
    """Return dictionary of all instances with passwords wiped out and without unpickleable objects."""
    sanitized = {}
    for user, instances in list(manager.mt_instances.items()):
        if not isinstance(instances, dict):
            continue
        for uid, inst in list(instances.items()):
            sanitized[uid] = {
                "id": uid,
                "user": user,
                "account_id": inst.get("config", {}).get("common", {}).get("login") or uid.split(".")[-1],
                "name": inst.get("name") or f"{user}_{uid.split('.')[-1]}",
                "server": inst.get("config", {}).get("common", {}).get("server", ""),
                "running": bool(inst.get("running")),
                "status": "Running" if inst.get("running") else "Stopped",
                "pid": inst.get("pid"),
                "balance": inst.get("balance", "-"),
                "profit": inst.get("profit", "-"),
                "equity": inst.get("equity", "-"),
                "margin": inst.get("margin", "-"),
                "config": sanitize_config(inst.get("config", {})),
                "csv_data": inst.get("csv_data", {})
            }
    return sanitized

