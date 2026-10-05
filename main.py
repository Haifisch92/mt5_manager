import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from state import (
    load_instances_from_disk,
    save_instances_to_disk,
    worker_state,
    logger
)
from worker import update_worker_loop
from routers import pages, terminals, telemetry, system


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager to handle startup and shutdown tasks."""
    load_instances_from_disk()
    worker_task = asyncio.create_task(update_worker_loop())
    yield
    worker_state["is_running"] = False
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass
    save_instances_to_disk()
    logger.info("Applicazione MT5 Manager arrestata.")


app = FastAPI(
    title="MT5 Manager API",
    version="2.0.0",
    lifespan=lifespan
)

# Mount static assets
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register feature routers
app.include_router(pages.router)
app.include_router(terminals.router)
app.include_router(telemetry.router)
app.include_router(system.router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)