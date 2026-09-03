"""Configuracao lida do ambiente ou de um arquivo .env."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConnectorKind(StrEnum):
    """Conectores disponiveis para falar com o Ariba."""

    API = "api"
    UI = "ui"
    DRY_RUN = "dry_run"


class Settings(BaseSettings):
    """Parametros de execucao.

    Nenhum segredo tem valor padrao. O conector dry_run roda sem credencial
    nenhuma, o que permite testar extracao e validacao antes da liberacao da TI.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    connector: ConnectorKind = Field(default=ConnectorKind.DRY_RUN, alias="ARIBA_CONNECTOR")

    ariba_base_url: str = Field(default="https://openapi.ariba.com", alias="ARIBA_BASE_URL")
    ariba_oauth_url: str = Field(
        default="https://api.ariba.com/v2/oauth/token", alias="ARIBA_OAUTH_URL"
    )
    ariba_api_key: str | None = Field(default=None, alias="ARIBA_API_KEY")
    ariba_client_id: str | None = Field(default=None, alias="ARIBA_CLIENT_ID")
    ariba_client_secret: str | None = Field(default=None, alias="ARIBA_CLIENT_SECRET")
    ariba_realm: str | None = Field(default=None, alias="ARIBA_REALM")
    ariba_environment: str = Field(default="test", alias="ARIBA_ENVIRONMENT")

    requisition_path: str = Field(
        default="/procurement/requisition/v1/prod/requisitions",
        alias="ARIBA_REQUISITION_PATH",
        description="Confirme o caminho publicado para o seu realm antes de usar em producao",
    )
    purchase_order_path: str = Field(
        default="/procurement/purchaseorder/v1/prod/orders",
        alias="ARIBA_PURCHASE_ORDER_PATH",
    )

    request_timeout: float = Field(default=30.0, alias="ARIBA_REQUEST_TIMEOUT")

    ui_url: str | None = Field(
        default=None,
        alias="ARIBA_UI_URL",
        description="Endereco de entrada do Guided Buying, com o realm na query string",
    )
    ui_user: str | None = Field(default=None, alias="ARIBA_UI_USER")
    ui_password: str | None = Field(default=None, alias="ARIBA_UI_PASSWORD")
    ui_storage_state: Path = Field(
        default=Path("ui_state.json"),
        alias="ARIBA_UI_STORAGE_STATE",
        description="Sessao do navegador reaproveitada entre execucoes, util com SSO",
    )

    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    extraction_model: str = Field(default="claude-opus-5", alias="ARIBA_EXTRACTION_MODEL")

    default_requester_email: str | None = Field(default=None, alias="ARIBA_DEFAULT_REQUESTER")
    default_cost_center: str | None = Field(default=None, alias="ARIBA_DEFAULT_COST_CENTER")
    default_company_code: str | None = Field(default=None, alias="ARIBA_DEFAULT_COMPANY_CODE")

    approval_threshold: float = Field(
        default=0.75,
        alias="ARIBA_APPROVAL_THRESHOLD",
        description="Confianca minima da extracao para submeter sem revisao humana",
    )

    def require_api_credentials(self) -> None:
        """Falha cedo quando o conector de API roda sem credencial."""
        missing = [
            name
            for name, value in (
                ("ARIBA_API_KEY", self.ariba_api_key),
                ("ARIBA_CLIENT_ID", self.ariba_client_id),
                ("ARIBA_CLIENT_SECRET", self.ariba_client_secret),
                ("ARIBA_REALM", self.ariba_realm),
            )
            if not value
        ]
        if missing:
            raise ValueError("credenciais ausentes para o conector de API: " + ", ".join(missing))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Instancia unica de configuracao."""
    return Settings()
