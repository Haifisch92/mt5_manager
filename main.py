from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
import json
import asyncio

from manager import MTmanager
from contextlib import asynccontextmanager



# Initialize central MTmanager instance
manager = MTmanager(
    terminal_src="C:/Terminal",
    expert_path="C:/TerminalExperts",
    indicator_path="C:/TerminalIndicators"
    )

@asynccontextmanager
async def lifespan(app: FastAPI):
    # codice startup
    with open("config.json", "r") as file:
        data = json.load(file)


    manager.user = "gabriel"
    manager.account = 37411221
    await manager.create_mt()
    manager.set_config(data)

    yield
    #codice a termine 

app = FastAPI(title="MT5 Manager API", version="2.0.0", lifespan = lifespan)




@app.post("/api/start")
async def start_terminal():

    print("sono in start")
    await manager.start_mt()
    print("fine start")
    return {
            "status": "success"
        }

