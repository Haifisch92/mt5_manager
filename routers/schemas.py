from pydantic import BaseModel, Field
from typing import Optional, Dict


class MTCreateSchema(BaseModel):
    user: str = Field(..., description="Nome utente o proprietario (es. gabriel)")
    account_id: int = Field(..., description="ID conto MT5 / Login numerico")
    password: Optional[str] = Field(None, description="Password account MT5")
    name: Optional[str] = Field(None, description="Nome personalizzato per il terminale")
    server_name: Optional[str] = Field(None, description="Nome Broker / Server (es. FTMO, MetaQuotes-Demo)")
    servers_dat: Optional[str] = Field(None, description="Contenuto file servers.dat in formato Base64")
    config: Optional[dict] = Field(None, description="Dizionario configurazione JSON MT5")


class MTRenameSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Nuovo nome del terminale")


class MTUpdateConfigSchema(BaseModel):
    config: dict = Field(..., description="Nuova configurazione JSON per il terminale")


class MTRestoreSchema(BaseModel):
    backup: dict = Field(..., description="Oggetto JSON di backup sanitizzato")
    passwords: Dict[str, str] = Field(..., description="Mappa unique_id -> password per ciascun conto")
    auto_start: bool = Field(True, description="Se True, avvia automaticamente i terminali dopo il ripristino")


class MTSettingsSchema(BaseModel):
    manual_close_policy: str = Field(
        "keep_stopped",
        description="Policy chiusura imprevista/manuale: 'keep_stopped' oppure 'auto_restart'"
    )

