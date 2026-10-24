import json
import copy
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from schemas import MTCreateSchema, MTUpdateConfigSchema, MTRenameSchema
from state import (
    manager,
    logger,
    CONFIG_TEMPLATE_FILE,

)

router = APIRouter(prefix="/api", tags=["Terminals"])

@router.get("/terminals")
def list_terminals():
    """List all managed MT5 instances with their current status."""
    terminals = []
    for user, accounts in manager.mt_instances.items():
        for unique_id, inst in accounts.items():
            cfg = inst.get("config", {})
            common = cfg.get("common", {})
            terminals.append({
                "id": unique_id,
                "name": inst.get("name") or f"{user}_{unique_id.split('.')[-1]}",
                "user": user,
                "account_id": common.get("login") or unique_id.split(".")[-1],
                "server": common.get("server", "") or "Standard",
                "login": common.get("login", "") or unique_id.split(".")[-1],
                "servers_dat_present": bool(common.get("servers_dat")),
                "status": "Running" if inst.get("running") else "Stopped",
                "running": bool(inst.get("running")),
                "pid": inst.get("pid"),
                "balance": inst.get("balance", "-"),
                "profit": inst.get("profit", "-"),
                "equity": inst.get("equity", "-"),
                "margin": inst.get("margin", "-")
            })

    return JSONResponse(
        content=terminals,
        headers={"Cache-Control": "no-cache, no-store, must-revalidate, max-age=0"}
    )


@router.post("/terminals")
async def create_terminal(data: MTCreateSchema):
    """Create a new MT5 terminal instance folder with portable setup and config."""
    try:
        user = data.user.strip()
        account_id = data.account_id

        broker = data.server_name.strip() if data.server_name else None
        await manager.create_mt(user, account_id, broker_name=broker)

        if data.config:
            cfg = copy.deepcopy(data.config)
        else:
            if CONFIG_TEMPLATE_FILE.exists():
                try:
                    with open(CONFIG_TEMPLATE_FILE, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                except Exception:
                    cfg = {}
            else:
                cfg = {}

        if "common" not in cfg:
            cfg["common"] = {}
        if not cfg["common"].get("login"):
            cfg["common"]["login"] = account_id
        if data.server_name:
            cfg["common"]["server"] = data.server_name
        if data.password:
            cfg["common"]["password"] = data.password
        if data.servers_dat:
            cfg["common"]["servers_dat"] = data.servers_dat

        if "expert" not in cfg:
            cfg["expert"] = {
                "allow_live_trading": "1",
                "allow_dll": "0",
                "enabled": "1"
            }
        if "profile" not in cfg:
            cfg["profile"] = {"charts": []}

        manager.set_config(user, account_id, cfg)

        unique_id = f"{user}.{account_id}"
        term_name = data.name.strip() if data.name and data.name.strip() else f"{user}_{account_id}"
        if user in manager.mt_instances and unique_id in manager.mt_instances[user]:
            manager.mt_instances[user][unique_id]["name"] = term_name

        save_instances_to_disk()

        return {
            "status": "success",
            "message": f"Terminale {unique_id} creato con successo",
            "data": {
                "id": unique_id,
                "name": term_name
            }
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Errore creazione terminale: {e}")
        raise HTTPException(status_code=500, detail=f"Errore durante la creazione: {str(e)}")

@router.post("/terminals/{terminal_id}/start")
async def start_terminal(terminal_id: str):
    """Start the specified MT5 terminal in portable mode."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    try:
        # Check if terminal directory and executable exist on disk
        term_dir = Path(f"{manager.terminal_dst}/{uid}")
        exe_file = term_dir / "terminal64.exe"
        if not term_dir.exists() or not exe_file.exists():
            logger.info(f"Cartella terminale {uid} non trovata su disco, ricreazione automatica...")
            broker = inst.get("config", {}).get("common", {}).get("server") or inst.get("server")
            existing_config = copy.deepcopy(inst.get("config", {}))
            await manager.create_mt(user, acc_id, broker_name=broker)
            if existing_config:
                manager.set_config(user, acc_id, existing_config)

        res = await manager.start_mt(user, acc_id)
        save_instances_to_disk()
        if res == 0:
            return {"status": "success", "message": f"Terminale {uid} avviato!"}
        else:
            raise HTTPException(status_code=500, detail=f"Errore durante l'avvio del terminale {uid} (codice {res})")
    except Exception as e:
        logger.error(f"Errore avvio terminale {terminal_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Errore durante l'avvio: {str(e)}")


@router.post("/terminals/{terminal_id}/stop")
async def stop_terminal(terminal_id: str):
    """Stop the specified MT5 terminal process."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    try:
        if not inst.get("pid") and not inst.get("process"):
            inst["running"] = False
            inst["pid"] = None
        else:
            await manager.stop_mt(user, acc_id)


        return {"status": "success", "message": f"Terminale {uid} fermato e dati CSV aggiornati"}
    except Exception as e:
        logger.error(f"Errore arresto terminale {terminal_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Errore durante l'arresto: {str(e)}")


@router.delete("/terminals/{terminal_id}")
async def delete_terminal(terminal_id: str):
    """Delete the terminal folder and remove it from manager state."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    try:
        await manager.delete_mt(user, acc_id)
        save_instances_to_disk()
        return {"status": "success", "message": f"Terminale {uid} eliminato"}
    except Exception as e:
        logger.error(f"Errore eliminazione terminale {terminal_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Errore durante l'eliminazione: {str(e)}")


@router.get("/terminals/{terminal_id}/config")
def get_terminal_config(terminal_id: str):
    """
    Retrieve stored configuration for a terminal with sensitive password masked.
    """
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    config = inst.get("config", {})
    return config


@router.put("/terminals/{terminal_id}/config")
def update_terminal_config(terminal_id: str, payload: MTUpdateConfigSchema):
    """
    Update stored configuration. Preserves existing password if empty in payload.
    """
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    try:
        new_config = copy.deepcopy(payload.config)
        old_config = inst.get("config", {})
        old_password = old_config.get("common", {}).get("password", "")

        # If payload password is empty/missing, retain existing password
        if "common" in new_config and isinstance(new_config["common"], dict):
            new_pwd = new_config["common"].get("password", "")
            if not new_pwd:
                new_config["common"]["password"] = old_password

        manager.set_config(user, acc_id, new_config)
        save_instances_to_disk()
        return {"status": "success", "message": "Configurazione aggiornata con successo!"}
    except Exception as e:
        logger.error(f"Errore salvataggio config {terminal_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/terminals/{terminal_id}/name")
def rename_terminal(terminal_id: str, payload: MTRenameSchema):
    """Update custom display name of an MT5 terminal instance."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    new_name = payload.name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="Il nome non può essere vuoto")

    inst["name"] = new_name
    save_instances_to_disk()
    return {
        "status": "success",
        "message": f"Nome aggiornato a '{new_name}'",
        "data": {
            "id": uid,
            "name": new_name
        }
    }


@router.get("/config-template")
def get_config_template():
    """Return default config template to pre-populate the UI create form."""
    if CONFIG_TEMPLATE_FILE.exists():
        try:
            with open(CONFIG_TEMPLATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Errore lettura {CONFIG_TEMPLATE_FILE}: {e}")

    # Fallback template
    return {
        "common": {"login": "", "password": "", "server": "", "servers_dat": ""},
        "expert": {"allow_live_trading": "1", "allow_dll": "0", "enabled": "1"},
        "profile": {"charts": []}
    }


template = {
    "common" : {
        "login" : "67209391",
        "password" : "MT5-manager",
        "server" : "RoboForex-ECN",
        "servers_dat": ""
    },
    "expert" : {
        "allow_live_trading" : "1",
        "allow_dll" : "0",
        "enabled" : "1"
    },
    "profile" : {
        "charts" : [
            {
                "symbol" : "EURUSD",
                "time_frame" : "D1",
                "expert_name" : "startup",
                "expert_path" : "Experts\\startup.ex5",
                "expert_mode" : 1
            }   
        ]
    }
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