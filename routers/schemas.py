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


class MTPasswordSchema(BaseModel):
    password: Optional[str] = Field(None, description="Password account MT5")


class MTUpdateConfigSchema(BaseModel):
    config: dict = Field(..., description="Nuova configurazione JSON per il terminale")


class MTRestoreSchema(BaseModel):
    backup: dict = Field(..., description="Oggetto JSON di backup")


class MTSettingsSchema(BaseModel):
    manual_close_policy: str = Field(
        "keep_stopped",
        description="Policy chiusura imprevista/manuale: 'keep_stopped' oppure 'auto_restart'"
    )


class MTClearInstancesSchema(BaseModel):
    instance_ids: list[str] = Field(
        default_factory=list,
        description="Lista di unique_id (es. 'gabriel.12345') da rimuovere. Ignorata se clear_all=True."
    )
    clear_all: bool = Field(
        False,
        description="Se True svuota completamente il dizionario mt_instances e riscrive instances.json come {}"
    )
    delete_files: bool = Field(
        False,
        description="Se True elimina anche le cartelle su disco dei terminali rimossi"
    )


