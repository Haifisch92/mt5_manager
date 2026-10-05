import asyncio
import time
from state import logger, worker_state, manager, save_instances_to_disk


async def update_worker_loop():
    """
    Background worker that runs periodically (every 15s) and calls
    manager.update_instances() in a separate thread.
    """
    worker_state["is_running"] = True
    logger.info("Worker di aggiornamento istanze MT5 avviato.")

    # Initial delay so FastAPI startup completes immediately
    await asyncio.sleep(5)

    while worker_state["is_running"]:
        try:
            # Check if any instance is running before invoking MT5 update
            has_running = any(
                inst.get("running")
                for u in manager.mt_instances.values()
                for inst in u.values()
            )

            if has_running:
                await asyncio.to_thread(manager.update_instances)
                save_instances_to_disk()

            worker_state["run_count"] += 1
            worker_state["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            worker_state["errors_count"] += 1
            worker_state["last_error"] = str(e)
            logger.warning(f"Errore durante update_instances nel worker: {e}")

        await asyncio.sleep(15)
