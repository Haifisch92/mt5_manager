import asyncio
import time
import os
import sys
import json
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

def vm_dayleft(self) -> int:
    days_remaining = -1

    ps_command = """
            Get-CimInstance SoftwareLicensingProduct | 
            Where-Object { $_.PartialProductKey -and $_.Name -like "*Windows*" } | 
            Select-Object Name, LicenseStatus, GracePeriodRemaining | 
            ConvertTo-Json
            """
    try:
        result = subprocess.run(
                ["powershell", "-Command", ps_command],
                capture_output=True,
                text=True,
                check=False,
            )

        if result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, list):
                data = data[0] if data else {}
            minutes_remaining = data.get("GracePeriodRemaining", 0)
            days_remaining = minutes_remaining // 1440  # 1440 minuti in un giorno
    except Exception as e:
        self._logger.warning(f"Errore recupero vm_dayleft: {e}")
        
    return days_remaining

async def update_worker_loop():
    """
    Background worker that runs periodically (every 10s):
    1. Checks if any running MT5 instance was manually closed by inspecting
       process.returncode and OS kernel PID liveness.
    2. Depending on policy ('auto_restart' vs 'keep_stopped'):
       - 'auto_restart': forces restart via manager.start_mt(user, account_id).
       - 'keep_stopped': sets running=False, process=None, pid=None, parses all
         CSV files in MQL5/Files/ and copies data to mt_instances, then saves state.
    3. If any instances remain actively running, calls manager.update_instances()
       in a worker thread to fetch fresh balance/equity via MT5 API, ensuring dead
       terminals are NEVER inadvertently relaunched by the python MT5 library.
    """
    worker_state["is_running"] = True
    logger.info("Worker di monitoraggio e aggiornamento istanze MT5 avviato.")

    # Initial delay so FastAPI startup completes immediately
    await asyncio.sleep(5)

    while worker_state["is_running"]:
        try:
            active_running_instances = []

            # Step 1: Check process liveness for each managed instance
            for user in list(manager.mt_instances.keys()):
                for unique_id in list(manager.mt_instances[user].keys()):
                    inst = manager.mt_instances[user][unique_id]
                    if not inst.get("running"):
                        continue

                    proc = inst.get("process")
                    pid = inst.get("pid")

                    is_dead = False
                    if proc is not None and proc.returncode is not None:
                        is_dead = True
                    elif pid is not None and not is_pid_alive(pid):
                        is_dead = True
                    elif proc is None and pid is None:
                        is_dead = True

                    if is_dead:
                        acc_id_raw = (
                            inst.get("config", {}).get("common", {}).get("login")
                            or unique_id.split(".")[-1]
                        )
                        try:
                            acc_id = int(acc_id_raw)
                        except ValueError:
                            acc_id = acc_id_raw

                        policy = inst.get("close_policy") or fleet_settings.get(
                            "manual_close_policy", "keep_stopped"
                        )

                        if policy == "auto_restart":
                            logger.info(
                                f"[Worker] Rilevata chiusura manuale per {unique_id}. "
                                f"Eseguo RIAVVIO FORZATO..."
                            )
                            start_res = await manager.start_mt(user, acc_id)
                            if start_res == 0 and inst.get("running"):
                                active_running_instances.append(unique_id)
                        else:
                            logger.info(
                                f"[Worker] Rilevata chiusura manuale per {unique_id}. "
                                f"La MT resta spenta, aggiorno UI e leggo CSV da MQL5/Files..."
                            )
                            inst["running"] = False
                            inst["process"] = None
                            inst["pid"] = None

                    else:
                        active_running_instances.append(unique_id)

            # Step 2: Call update_instances ONLY if there are genuinely running terminals
            if active_running_instances:
                await asyncio.to_thread(manager.update_instances)

            worker_state["run_count"] += 1
            worker_state["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            worker_state["errors_count"] += 1
            worker_state["last_error"] = str(e)
            logger.warning(f"Errore durante monitoraggio nel worker: {e}")

        await asyncio.sleep(10)
