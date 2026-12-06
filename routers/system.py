import time
import copy
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks

from .schemas import MTRestoreSchema, MTSettingsSchema, MTClearInstancesSchema
from utility import (
    manager,
    logger,
    worker_state,
    vm_license_cache,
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
    Return VM license status and terminals summary.
    """
    days = vm_license_cache.get("days_left", -1)
    running_count = sum(
        1 for u in manager.mt_instances.values() for inst in u.values() if inst.get("running")
    )
    total_count = sum(len(u) for u in manager.mt_instances.values())

    return {
        "vm_dayleft": days,
        "running_terminals": running_count,
        "total_terminals": total_count,
    }


@router.get("/api/status/terminals")
def export_system_status():
    """
    Export sanitized snapshot of all terminal configurations
    ready for VM rebuild without sensitive cleartext passwords.
    """
    return manager.sanitized_instances()


@router.post("/api/backup/restore")
async def restore_backup(payload: MTRestoreSchema):
    """
    Restore terminal instances from backup.
    """
    backup_data = payload.backup

    if not isinstance(backup_data, dict) or not backup_data:
        raise HTTPException(status_code=400, detail="Formato backup non valido o privo di istanze")

    verified_data = {}
    restored_count = 0
    started_count = 0
    errors = []

    try:
        # ciclo di controllo per verificare i dati di accesso
        # se sono validi l'istanza viene salvata e caricata
        for user, instances in backup_data.items():
            if user not in verified_data:
                verified_data[user] = {}

            for instance_uid, instance in instances.items():
                config = copy.deepcopy(instance.get("config", {}))

                # controlli minimi sui dati di accesso
                login = config.get("common", {}).get("login", None)
                password = config.get("common", {}).get("password", None)
                server = config.get("common", {}).get("server", None)

                # istanza valida la carica altrimenti no
                if all((login, server)):
                    instance.setdefault("expert_csvdata", {})
                    verified_data[user][instance_uid] = copy.deepcopy(instance)
                    restored_count += 1

        # carico le istanze
        manager.mt_instances = copy.deepcopy(verified_data)

        # ciclo per creare e avviare le metatrader
        for user, instances in verified_data.items():
            for instance_uid, instance in instances.items():
                config = copy.deepcopy(instance.get("config", {}))

                # controlli minimi sui dati di accesso
                login = config.get("common", {}).get("login", None)
                server = config.get("common", {}).get("server", None)

                # Recreate MT5 folder if missing
                terminal_folder = Path(f"{manager.terminal_dst}/{instance_uid}")

                if not terminal_folder.exists():
                    await manager.create_mt(user, login, broker_name=server)
                    manager.mt_instances[user][instance_uid] = copy.deepcopy(instance)

                manager.mt_instances[user][instance_uid]["path"] = f"{terminal_folder}"

                running = instance.get("running", False)
                if running:
                    await manager.start_mt(user, login)
                    started_count += 1

        manager.save_instances()

    except Exception as e:
        logger.error(f"Errore durante il ripristino del backup: {e}")
        errors.append(str(e))
        raise HTTPException(status_code=500, detail=f"Errore durante il ripristino: {str(e)}")

    return {
        "status": "success",
        "message": f"Ripristinate {restored_count} istanze ({started_count} avviate)",
        "restored_count": restored_count,
        "started_count": started_count,
        "errors": errors
    }


@router.post("/api/instances/clear")
async def clear_instances(payload: MTClearInstancesSchema):
    """
    Remove selected MT5 instances (or all instances when clear_all=True)
    from manager.mt_instances and update instances.json.
    Always stops running MT5 processes first and optionally removes disk folders.
    """
    cleaned_ids = [
        item.strip()
        for item in payload.instance_ids
        if isinstance(item, str) and item.strip()
    ]

    if not payload.clear_all and not cleaned_ids:
        raise HTTPException(
            status_code=400,
            detail="Seleziona almeno un terminale oppure attiva 'Pulisci tutto'."
        )

    try:
        result = await manager.clear_instances(
            instance_ids=cleaned_ids,
            clear_all=payload.clear_all,
            delete_files=payload.delete_files
        )
    except Exception as e:
        logger.error(f"Errore durante la pulizia delle istanze: {e}")
        raise HTTPException(status_code=500, detail=f"Errore durante la pulizia: {str(e)}")

    if not payload.clear_all and result["removed_count"] == 0:
        raise HTTPException(
            status_code=404,
            detail="Nessuno dei terminali selezionati è stato trovato."
        )

    removed_count = result["removed_count"]
    stopped_count = result["stopped_count"]
    deleted_folders = result["deleted_folders_count"]

    if payload.clear_all:
        msg = f"Pulizia completa eseguita: {removed_count} istanze rimosse, instances.json svuotato"
    else:
        label = "istanza rimossa" if removed_count == 1 else "istanze rimosse"
        msg = f"{removed_count} {label} da memoria e instances.json"

    details = []
    if stopped_count > 0:
        details.append(f"{stopped_count} fermate" if stopped_count != 1 else "1 fermata")
    if payload.delete_files:
        details.append(
            f"{deleted_folders} cartelle eliminate"
            if deleted_folders != 1
            else "1 cartella eliminata"
        )
    if details:
        msg += f" ({', '.join(details)})"

    return {
        "status": "success",
        "message": msg,
        **result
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
