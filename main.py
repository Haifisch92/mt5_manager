import subprocess
import uuid
from typing import Dict
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

app = FastAPI(title="MT5 Manager API", version="1.0.0")

# Mount dei file statici e dei template Jinja2
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Storage in memoria per i terminali
mt_instances: Dict[str, dict] = {
    "0001": {
        "id": "0001",
        "name": "prova",
        "path": "C:\\Program Files\\MetaTrader 5\\terminal64.exe",
        "login": 50123456,
        "password": "secretpassword123",
        "server": "MetaQuotes-Demo",
        "status": "Stopped",
        "pid": None,
        "balance": "-",
        "profit": "-",
        "equity": "-",
        "margin": "-"
    }
}

# Modello Pydantic con i 5 parametri di configurazione
class MTCreateSchema(BaseModel):
    name: str = Field(..., description="1. Nome dell'istanza (es. MetaTrader5.1)")
    path: str = Field(..., description="2. Percorso dell'eseguibile terminal64.exe")
    login: int = Field(..., description="3. Numero di conto MT5")
    password: str = Field(..., description="4. Password dell'account MT5")
    server: str = Field(..., description="5. Server Broker (es. MetaQuotes-Demo)")


@app.get("/", response_class=HTMLResponse)
async def get_dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/api/terminals")
async def list_terminals():
    return list(mt_instances.values())


# METODO 1: create_mt (Riceve 5 parametri)
@app.post("/api/terminals")
async def create_mt(data: MTCreateSchema):
    terminal_id = str(uuid.uuid4())[:8]
    instance = {
        "id": terminal_id,
        "name": data.name,
        "path": data.path,
        "login": data.login,
        "password": data.password,
        "server": data.server,
        "status": "Stopped",
        "pid": None,
        "balance": "-",
        "profit": "-",
        "equity": "-",
        "margin": "-"
    }
    mt_instances[terminal_id] = instance
    return {"status": "success", "message": f"Terminale '{data.name}' creato", "data": instance}


# METODO 2: start_mt
@app.post("/api/terminals/{terminal_id}/start")
async def start_mt(terminal_id: str):
    if terminal_id not in mt_instances:
        raise HTTPException(status_code=404, detail="Terminale non trovato")

    instance = mt_instances[terminal_id]
    if instance["status"] == "Running":
        return {"status": "warning", "message": "Il terminale è già in esecuzione"}

    try:
        # Comando per avviare MT5 con credenziali
        cmd = [
            instance["path"],
            f"/login:{instance['login']}",
            f"/server:{instance['server']}",
            f"/password:{instance['password']}"
        ]
        # In produzione: process = subprocess.Popen(cmd)
        
        instance["pid"] = 8920
        instance["status"] = "Running"
        instance["balance"] = 10000.00
        instance["profit"] = 0.00
        instance["equity"] = 10000.00
        instance["margin"] = 0.00

        return {"status": "success", "message": f"Terminale {instance['name']} avviato", "pid": instance["pid"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore durante l'avvio: {str(e)}")


# METODO 3: stop_mt
@app.post("/api/terminals/{terminal_id}/stop")
async def stop_mt(terminal_id: str):
    if terminal_id not in mt_instances:
        raise HTTPException(status_code=404, detail="Terminale non trovato")

    instance = mt_instances[terminal_id]
    if instance["status"] == "Stopped":
        return {"status": "warning", "message": "Il terminale è già fermo"}

    try:
        # In produzione: subprocess.run(["taskkill", "/F", "/PID", str(instance["pid"])])
        instance["pid"] = None
        instance["status"] = "Stopped"
        instance["balance"] = "-"
        instance["profit"] = "-"
        instance["equity"] = "-"
        instance["margin"] = "-"

        return {"status": "success", "message": f"Terminale {instance['name']} fermato"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore durante l'arresto: {str(e)}")


# METODO 4: delete_mt
@app.delete("/api/terminals/{terminal_id}")
async def delete_mt(terminal_id: str):
    if terminal_id not in mt_instances:
        raise HTTPException(status_code=404, detail="Terminale non trovato")

    if mt_instances[terminal_id]["status"] == "Running":
        await stop_mt(terminal_id)

    deleted = mt_instances.pop(terminal_id)
    return {"status": "success", "message": f"Terminale '{deleted['name']}' eliminato"}