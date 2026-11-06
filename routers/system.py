import time
import copy
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks

from .schemas import MTRestoreSchema, MTSettingsSchema
from utility import (
    manager,
    logger,
    worker_state,
    get_cached_vm_dayleft,
    fleet_settings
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
    }


@router.get("/api/status/export")
def export_system_status():
    """
    Export sanitized snapshot of all terminal configurations
    ready for VM rebuild without sensitive cleartext passwords.
    """
    sanitized_instances = manager.sanitized_instances()

    return {
        "instances": sanitized_instances
    }


@router.post("/api/backup/restore")
async def restore_backup(payload: MTRestoreSchema):
    """
    Restore terminal instances from sanitized backup by injecting user-provided passwords.
    """
    backup_data = payload.backup
    passwords = payload.passwords # la pssword non serve si può togliere sia qui che da schemas
    auto_start = payload.auto_start # autostart non serve va in base alle impostazioni del backup

    """
    POSSIBILE MODIFICA DELLA BACKUP DA METTERE DENTRO UN TRY EXCEPT SE SI VUOLE RESTITUIRE
    L ERRORE AL FRONT END 

    DUE CICLI UNO DI CONTROLLO VALORI DEL JSON PASSATO TRAMITE API 
    E UNO DI AVVIO METATRADER 
    if not isinstance(backup_data, dict) or not backup_data:
        raise HTTPException(status_code=400, detail="Formato backup non valido o privo di istanze")
    
    verified_data = {}
    restored_count = 0
    started_count = 0
    # ciclo di controllo per verificare i dati se accesso 
    # se sono validi l istanza viene salvata e caricata 
    for user, instaces in backup_data.items():

        if not user in verified_data:
            verified_data[user] = {}

        for instance_uid, instance in instances.items():
            config = copy.deepcopy(instance.get("config", {}))

            # controlli minimi sui dati di accesso
            login = config.get("common", {}).get("login", None)
            password = config.get("common", {}).get("password", None)
            server = config.get("common", {}).get("server", None)

            # istanza valida la carica altrimenti no
            if all((login, password, server)):
                verified_data[user] = copy.deepcopy(instance)
                restored_count += 1
        
    # carico le istanze
    manager.mt_instances = copy.deepcopy(verified_data)

    # ciclo per creare e avviare le metatrader
    for user, instaces in backup_data.items():
        for instance_uid, instance in instances.items():
            config = copy.deepcopy(instance.get("config", {}))

            # controlli minimi sui dati di accesso
            login = config.get("common", {}).get("login", None)

            # Recreate MT5 folder if missing
            terminal_folder = Path(f"{manager.terminal_dst}/{user}.{login}")           
            manager.mt_instances[user][instance_uid]["path"] = f"{terminal_folder}"
            
            if not terminal_folder.exists():
                await manager.create_mt(user, login, broker_name=server)

            running = instance.get("running", False)
            if running:
                manager.start_mt(user, login)
                started_count += 1

    """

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
