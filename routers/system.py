import time
import copy
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks

from schemas import MTRestoreSchema, MTSettingsSchema
from state import (
    manager,
    logger,
    worker_state,
    get_cached_vm_dayleft,
    sanitize_all_instances,
    save_instances_to_disk,
    fleet_settings,
    save_settings
)

router = APIRouter(tags=["System & Backup"])


@router.get("/api/settings")
def get_system_settings():
    """Return current system configuration including manual_close_policy."""
    return fleet_settings


@router.post("/api/settings")
def update_system_settings(payload: MTSettingsSchema):
    """
    Update system configuration.
    Valid manual_close_policy values: 'keep_stopped', 'auto_restart'.
    """
    policy = payload.manual_close_policy.strip()
    if policy not in ("keep_stopped", "auto_restart"):
        raise HTTPException(
            status_code=400,
            detail="Valore policy non valido. Usare 'keep_stopped' oppure 'auto_restart'"
        )
    fleet_settings["manual_close_policy"] = policy
    save_settings()
    logger.info(f"Policy chiusura manuale aggiornata a: {policy}")
    return {
        "status": "success",
        "message": f"Policy chiusura manuale aggiornata a '{policy}'",
        "settings": fleet_settings
    }



@router.get("/api/status")
def get_system_status():
    """
    Return VM license status, terminals summary and sanitized instances list.
    """
    days = get_cached_vm_dayleft()
    running_count = sum(
        1 for u in manager.mt_instances.values() for inst in u.values() if inst.get("running")
    )
    total_count = sum(len(u) for u in manager.mt_instances.values())

    return {
        "vm_dayleft": days,
        "running_terminals": running_count,
        "total_terminals": total_count,
        "terminals": sanitize_all_instances()
    }


@router.get("/api/status/export")
def export_system_status():
    """
    Export sanitized snapshot of all terminal configurations
    ready for VM rebuild without sensitive cleartext passwords.
    """
    days = get_cached_vm_dayleft()
    sanitized_instances = sanitize_all_instances()

    return {
        "version": "2.0",
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "vm_dayleft": days,
        "total_instances": len(sanitized_instances),
        "instances": sanitized_instances
    }


@router.post("/api/backup/restore")
async def restore_backup(payload: MTRestoreSchema):
    """
    Restore terminal instances from sanitized backup by injecting user-provided passwords.
    """
    backup_data = payload.backup
    passwords = payload.passwords
    auto_start = payload.auto_start

    instances_map = backup_data.get("instances") or backup_data
    if not isinstance(instances_map, dict) or not instances_map:
        raise HTTPException(status_code=400, detail="Formato backup non valido o privo di istanze")

    restored_count = 0
    started_count = 0
    restored_keys = []
    errors = []

    for key, inst_data in instances_map.items():
        try:
            user = inst_data.get("user") or key.split(".")[0]
            config = copy.deepcopy(inst_data.get("config", {}))

            login = config.get("common", {}).get("login") or inst_data.get("account_id") or key.split(".")[-1]
            try:
                login = int(login)
            except ValueError:
                pass

            # Inject the newly provided password
            pwd = passwords.get(key, "")
            if "common" not in config:
                config["common"] = {}
            config["common"]["login"] = login
            config["common"]["password"] = pwd

            server = config.get("common", {}).get("server") or inst_data.get("server")

            # Recreate MT5 folder if missing
            terminal_folder = Path(f"{manager.terminal_dst}/{user}.{login}")
            if not terminal_folder.exists():
                await manager.create_mt(user, login, broker_name=server)

            manager.set_config(user, login, config)
            restored_count += 1
            if auto_start:
                try:
                    await manager.start_mt(user, login)
                    started_count += 1
                except Exception as e:
                    logger.warning(f"Avviso avvio terminale {key} dopo ripristino: {e}")

        except Exception as e:
            logger.error(f"Errore durante il ripristino dell'istanza {key}: {e}")
            errors.append(f"{key}: {str(e)}")

    save_instances_to_disk()

    return {
        "status": "success",
        "message": f"Ripristinate {restored_count} istanze ({started_count} avviate)",
        "restored_count": restored_count,
        "started_count": started_count,
        "errors": errors
    }


@router.post("/api/worker/update")
async def trigger_worker_update(background_tasks: BackgroundTasks):
    """Manually trigger manager.update_instances in background."""
    background_tasks.add_task(asyncio.to_thread, manager.update_instances)
    return {"status": "success", "message": "Aggiornamento istanze avviato in background"}


@router.get("/api/worker/status")
def get_worker_status():
    """Return background worker health and execution statistics."""
    return worker_state
