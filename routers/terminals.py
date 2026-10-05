import json
import copy
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from schemas import MTCreateSchema, MTUpdateConfigSchema, MTRenameSchema
from state import (
    manager,
    find_terminal,
    save_instances_to_disk,
    sanitize_config,
    logger,
    CONFIG_TEMPLATE_FILE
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
        manager.user = user
        manager.account = account_id

        broker = data.server_name.strip() if data.server_name else None
        await manager.create_mt(broker_name=broker)

        if data.config:
            cfg = copy.deepcopy(data.config)
            if "common" in cfg:
                if not cfg["common"].get("login"):
                    cfg["common"]["login"] = account_id
                if data.server_name and not cfg["common"].get("server"):
                    cfg["common"]["server"] = data.server_name
                if data.password and not cfg["common"].get("password"):
                    cfg["common"]["password"] = data.password
                if data.servers_dat and not cfg["common"].get("servers_dat"):
                    cfg["common"]["servers_dat"] = data.servers_dat
            manager.set_config(cfg)
        elif data.password or data.server_name:
            cfg = {
                "common": {
                    "login": account_id,
                    "password": data.password or "",
                    "server": data.server_name or "",
                    "servers_dat": data.servers_dat or ""
                }
            }
            manager.set_config(cfg)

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
        manager.user = user
        manager.account = acc_id

        # Check if terminal directory and executable exist on disk
        term_dir = Path(f"{manager.terminal_dst}/{uid}")
        exe_file = term_dir / "terminal64.exe"
        if not term_dir.exists() or not exe_file.exists():
            logger.info(f"Cartella terminale {uid} non trovata su disco, ricreazione automatica...")
            broker = inst.get("config", {}).get("common", {}).get("server") or inst.get("server")
            existing_config = copy.deepcopy(inst.get("config", {}))
            await manager.create_mt(broker_name=broker)
            if existing_config:
                manager.set_config(existing_config)

        res = await manager.start_mt()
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
        manager.user = user
        manager.account = acc_id
        if not inst.get("pid") and not inst.get("process"):
            inst["running"] = False
            inst["pid"] = None
            save_instances_to_disk()
            return {"status": "success", "message": f"Terminale {uid} già fermo"}

        await manager.stop_mt()
        save_instances_to_disk()
        return {"status": "success", "message": f"Terminale {uid} fermato"}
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
        manager.user = user
        manager.account = acc_id
        await manager.delete_mt()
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
    return sanitize_config(config)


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

        manager.user = user
        manager.account = acc_id
        manager.set_config(new_config)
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


@router.post("/terminals/{terminal_id}/test-trade")
def place_test_trade(terminal_id: str, symbol: str = "EURUSD", volume: float = 0.01, action: str = "BUY"):
    """Execute a test trade on the running MT5 terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    term_path = f"{manager.terminal_dst}/{uid}/terminal64.exe"
    # pyrefly: ignore [missing-import]
    import MetaTrader5 as mt5
    try:
        if not mt5.initialize(path=term_path, portable=True, timeout=5000):
            raise HTTPException(status_code=500, detail=f"Inizializzazione MT5 fallita: {mt5.last_error()}")

        sym_info = mt5.symbol_info(symbol)
        if not sym_info:
            raise HTTPException(status_code=400, detail=f"Simbolo '{symbol}' non trovato in MT5")

        if not sym_info.visible:
            mt5.symbol_select(symbol, True)

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            raise HTTPException(status_code=500, detail=f"Impossibile ottenere tick per '{symbol}'")

        is_buy = action.upper() == "BUY"
        order_type = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
        price = tick.ask if is_buy else tick.bid

        # Determine filling mode
        fm = sym_info.filling_mode
        if fm & 1:
            filling = mt5.ORDER_FILLING_FOK
        elif fm & 2:
            filling = mt5.ORDER_FILLING_IOC
        else:
            filling = mt5.ORDER_FILLING_RETURN

        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": price,
            "deviation": 20,
            "magic": 999111,
            "comment": "Demo trade test",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling
        }

        res = mt5.order_send(req)
        retcode = getattr(res, "retcode", -1)
        deal = getattr(res, "deal", None)
        order = getattr(res, "order", None)
        comment = getattr(res, "comment", "")

        acc_info = mt5.account_info()
        balance = getattr(acc_info, "balance", None)
        equity = getattr(acc_info, "equity", None)
        margin = getattr(acc_info, "margin", None)
        profit = getattr(acc_info, "profit", None)

        mt5.shutdown()

        # Update manager state immediately
        if balance is not None:
            inst["balance"] = balance
            inst["equity"] = equity
            inst["margin"] = margin
            inst["profit"] = profit
            save_instances_to_disk()

        return {
            "status": "success" if retcode in (mt5.TRADE_RETCODE_DONE, 0, 10009) else "error",
            "retcode": retcode,
            "deal": deal,
            "order": order,
            "comment": comment,
            "account": {
                "balance": balance,
                "equity": equity,
                "profit": profit,
                "margin": margin
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        try:
            mt5.shutdown()
        except Exception:
            pass
        logger.error(f"Errore esecuzione test trade su {uid}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
