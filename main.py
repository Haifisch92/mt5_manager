import sys
import json
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from contextlib import asynccontextmanager
from manager import MTmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # codice startup
    with open("config.json", "r") as file:
        data = json.load(file)


    manager.user = "gabriel"
    manager.account = 37411221
    await manager.create_mt()
    manager.set_config(data)
    print("start fastapi")
    yield
    #codice a termine 
    print("stop fastapi")

app = FastAPI(title="MT5 Manager API", version="2.0.0", lifespan = lifespan)


# Mount static files and Jinja2 templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize central MTmanager instance
manager = MTmanager(
    terminal_src="C:/Terminal",
    expert_path="C:/TerminalExperts",
    indicator_path="C:/TerminalIndicators"
)

# da lasciare solo user e config?
class MTCreateSchema(BaseModel):
    user: str = Field(..., description="Nome utente o proprietario (es. gabriel)")
    account_id: int = Field(..., description="ID conto MT5 / Login numerico")
    server_name: Optional[str] = Field(None, description="Nome Broker / Server (es. FTMO, MetaQuotes-Demo)")
    servers_dat: Optional[str] = Field(None, description="Contenuto file servers.dat in formato Base64")
    config: Optional[dict] = Field(None, description="Dizionario configurazione JSON MT5")


class MTUpdateConfigSchema(BaseModel):
    config: dict = Field(..., description="Nuova configurazione JSON per il terminale")


@app.get("/", response_class=HTMLResponse)
def get_dashboard(request: Request):
    """Serve the main dashboard page."""
    response = templates.TemplateResponse(request=request, name="index.html")
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/api/terminals")
def list_terminals():
    """List all managed MT5 instances with their current status."""
    return {
            "id": "001"
        }
    """
    return JSONResponse(
        content=manager.get_status(),
        headers={"Cache-Control": "no-cache, no-store, must-revalidate, max-age=0"}
    )
    """


@app.post("/api/terminals")
async def create_terminal(data: MTCreateSchema):
    """
    Create a new MT5 terminal instance folder with portable setup,
    servers.dat and initial config.
    """
    try:
        manager.user = data.user.strip()
        manager.account = data.account_id
        
        manager.create_mt()
        if data.config:
            manager.set_config(data.config)
            
        return {
            "status": "success"
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore durante la creazione: {str(e)}")


@app.post("/api/terminals/{terminal_id}/start")
async def start_terminal(terminal_id: int):
    """
    Start the specified MT5 terminal in portable mode using its stored configuration.
    No popup needed.
    """
    try:
        # manager.user = data.user.strip()
        manager.account = terminal_id
        await manager.start_mt()
        return {
            "status": "success"
        }
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Errore durante l'avvio: {str(e)}")


@app.post("/api/terminals/{terminal_id}/stop")
async def stop_terminal(terminal_id: int):
    """Stop the specified MT5 terminal process."""
    try:
        # manager.user = data.user.strip()
        manager.account = terminal_id
        manager.stop_mt()
        return {
            "status": "success"
        }
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore durante l'arresto: {str(e)}")


@app.delete("/api/terminals/{terminal_id}")
async def delete_terminal(terminal_id: int):
    """Delete the terminal folder and remove it from manager state."""
    try:
        # manager.user = data.user.strip()
        manager.account = terminal_id
        manager.delete_mt()
        return {
            "status": "success"
        }
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore durante l'eliminazione: {str(e)}")


@app.get("/api/terminals/{terminal_id}/config")
def get_terminal_config(terminal_id: int):
    """Retrieve the stored JSON configuration for a terminal."""
    try:
        # manager.user = data.user.strip()
        manager.account = terminal_id
        config = manager.mt_instances[manager.user][f"{manager.user}.{manager.account}"]["config"]
        return config
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/terminals/{terminal_id}/config")
def update_terminal_config(terminal_id: int, payload: MTUpdateConfigSchema):
    """Update the stored JSON configuration for a terminal."""
    try:
        # manager.user = data.user.strip()
        manager.account = terminal_id
        result = manager.set_config(payload.config)
        return result
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/config-template")
def get_config_template():
    """Return default config template to pre-populate the UI create form."""
    return 


@app.get("/api/status")
def get_system_status():
    """
    Return VM license status and terminals summary.
    """
    return {
            "status": "success"
        }




@app.get("/api/status/export")
def export_system_status():
    """
    Return sanitized snapshot of all terminal configurations
    ready for VM rebuild without sensitive cleartext passwords.
    """
    return {
            "status": "success"
        }

    """
    return manager.get_status()
    """









