import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException

from state import manager,  logger

router = APIRouter(prefix="/api/terminals", tags=["Telemetry"])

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


@router.get("/{terminal_id}/candles")
def get_terminal_candles(terminal_id: str):
    """Retrieve candle history for configured charts."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    # Check if context/manager populated candles in mt_instances
    if "candles" in inst and inst["candles"]:
        return {"candles": inst["candles"]}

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
        "configured_charts": chart_info,
        "candles": inst.get("candles", {})
    }


@router.get("/{terminal_id}/logs")
async def get_terminal_logs(terminal_id: str):
    """Retrieve terminal and MQL5 logs for the terminal."""
    user, acc_id, uid, inst = find_terminal(terminal_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Terminale '{terminal_id}' non trovato")

    logs_data = {"terminal_logs": {}, "mql5_logs": {}}

    # Try file system scanning of portable terminal folder directly
    terminal_path = Path(f"{manager.terminal_dst}/{uid}")
    term_logs_dir = terminal_path / "logs"
    mql5_logs_dir = terminal_path / "MQL5" / "logs"

    def read_log_dir(dir_path: Path) -> dict:
        result = {}
        if dir_path.exists():
            for f in sorted(dir_path.glob("*.log"), reverse=True)[:5]:
                try:
                    text = f.read_text(encoding="utf-16", errors="ignore")
                    result[f.name] = text.splitlines()[-200:]
                except Exception:
                    try:
                        text = f.read_text(encoding="utf-8", errors="ignore")
                        result[f.name] = text.splitlines()[-200:]
                    except Exception as e:
                        result[f.name] = [f"Errore lettura file log: {e}"]
        return result

    logs_data["terminal_logs"] = await asyncio.to_thread(read_log_dir, term_logs_dir)
    logs_data["mql5_logs"] = await asyncio.to_thread(read_log_dir, mql5_logs_dir)

    # If empty, merge cached inst["logs"]
    if not logs_data["terminal_logs"] and not logs_data["mql5_logs"]:
        cached_logs = inst.get("logs", {})
        if cached_logs:
            logs_data["mql5_logs"] = cached_logs

    return logs_data

