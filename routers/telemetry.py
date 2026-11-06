import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException

from utility import manager,  logger, find_terminal

router = APIRouter(prefix="/api/terminals", tags=["Telemetry"])


@router.get("/{terminal_id}/history")
async def get_terminal_history(terminal_id: str):
    """Retrieve deal/trade history for the terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    cfg = inst.get("config", {}).get("common", {})
    login = cfg.get("login")
    password = cfg.get("password")
    server = cfg.get("server")

    # If running and credentials present, try live fetch
    if inst.get("running") and login and password and server:
        try:
            term_path = f"{manager.terminal_dst}/{uid}/terminal64.exe"
            live_history = await asyncio.to_thread(manager.mt_history, login, password, server, path=term_path)
            if live_history:
                inst["history"] = live_history
                return live_history
        except Exception as e:
            logger.warning(f"Impossibile leggere storico live per {uid}: {e}")

    hist = inst.get("history")
    if isinstance(hist, dict) and "history" in hist:
        return hist
    return {"history": hist if isinstance(hist, dict) else {}}


@router.get("/{terminal_id}/positions")
async def get_terminal_positions(terminal_id: str):
    """Retrieve open positions and pending orders for the terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    cfg = inst.get("config", {}).get("common", {})
    login = cfg.get("login")
    password = cfg.get("password")
    server = cfg.get("server")

    if inst.get("running") and login and password and server:
        try:
            term_path = f"{manager.terminal_dst}/{uid}/terminal64.exe"
            live_pos = await asyncio.to_thread(manager.mt_positions, login, password, server, path=term_path)
            if live_pos:
                inst["positions"] = live_pos
                return live_pos
        except Exception as e:
            logger.warning(f"Impossibile leggere posizioni live per {uid}: {e}")

    pos = inst.get("positions")
    if isinstance(pos, dict) and "positions" in pos and "orders" in pos:
        return pos
    return {
        "positions": pos.get("positions", {}) if isinstance(pos, dict) else {},
        "orders": pos.get("orders", {}) if isinstance(pos, dict) else {}
    }


@router.get("/{terminal_id}/charts")
def get_terminal_charts(terminal_id: str):
    """Retrieve configured charts, attached experts and indicators for the terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    # Return configured charts summary
    charts = inst.get("config", {}).get("profile", {}).get("charts", [])
    chart_info = [
        {
            "symbol": c.get("symbol", "N/D"),
            "time_frame": c.get("time_frame", "D1"),
            "expert_name": c.get("expert_name", ""),
            "indicator_name": c.get("indicator_name", "")
        }
        for c in charts
    ]
    return {
        "terminal_id": uid,
        "configured_charts": chart_info
    }


@router.get("/{terminal_id}/logs")
async def get_terminal_logs(terminal_id: str):
    """Retrieve terminal and MQL5 logs for the terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    cfg = inst.get("config", {}).get("common", {})
    login = cfg.get("login")
    password = cfg.get("password")
    server = cfg.get("server")

    if inst.get("running") and login and password and server:
        try:
            term_path = f"{manager.terminal_dst}/{uid}/terminal64.exe"
            live_logs = await asyncio.to_thread(manager.mt_logs, login, password, server, path=term_path)
            if live_logs:
                inst["logs"] = live_logs
        except Exception as e:
            logger.warning(f"Impossibile leggere log live per {uid}: {e}")

    cached_logs = inst.get("logs", {})
    if isinstance(cached_logs, dict) and ("terminal_logs" in cached_logs or "mql5_logs" in cached_logs):
        return cached_logs
    return {
        "terminal_logs": {},
        "mql5_logs": cached_logs if isinstance(cached_logs, dict) else {}
    }

