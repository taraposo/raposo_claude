"""Configuracao lida do ambiente ou de um arquivo .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parametros de execucao.

    Nenhum segredo tem valor padrao. Com SSO o projeto nao guarda senha nenhuma:
    a sessao vive no perfil do navegador, gerado uma vez com login manual.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    instance_url: str | None = Field(
        default=None,
        alias="SNOW_INSTANCE_URL",
        description="Endereco base da instancia, por exemplo https://empresa.service-now.com",
    )
    form_url: str | None = Field(
        default=None,
        alias="SNOW_FORM_URL",
        description="Endereco da tela de criacao do SOW. Tem precedencia sobre o mapa de campos",
    )

    field_map_path: Path = Field(default=Path("sow_fields.json"), alias="SNOW_FIELD_MAP")
    label_map_path: Path | None = Field(default=None, alias="SNOW_LABEL_MAP")

    profile_dir: Path = Field(
        default=Path("chrome-profile"),
        alias="SNOW_PROFILE_DIR",
        description="Perfil do Chrome onde a sessao SSO fica guardada entre execucoes",
    )
    chrome_binary: Path | None = Field(default=None, alias="SNOW_CHROME_BINARY")
    chromedriver: Path | None = Field(default=None, alias="SNOW_CHROMEDRIVER")

    headless: bool = Field(default=False, alias="SNOW_HEADLESS")
    wait_seconds: float = Field(default=20.0, alias="SNOW_WAIT_SECONDS")
    window_size: str = Field(default="1600,1200", alias="SNOW_WINDOW_SIZE")

    attach_source: bool = Field(
        default=True,
        alias="SNOW_ATTACH_SOURCE",
        description=(
            "Anexa o documento Word ao registro. A propria tela avisa que o "
            "documento do SOW e obrigatorio antes do envio para revisao"
        ),
    )
    # A tela do ServiceNow usa o formato do usuario, publicado na propria pagina
    # em g_user_date_format. Nesta instancia e yyyy-MM-dd.
    date_format: str = Field(default="%Y-%m-%d", alias="SNOW_DATE_FORMAT")

    default_owner: str | None = Field(default=None, alias="SNOW_DEFAULT_OWNER")
    default_currency: str | None = Field(default=None, alias="SNOW_DEFAULT_CURRENCY")

    def resolved_form_url(self, from_map: str | None) -> str:
        """Decide qual endereco abrir, com o ambiente tendo a ultima palavra."""
        url = self.form_url or from_map
        if not url:
            raise ValueError(
                "endereco do formulario nao definido. Informe SNOW_FORM_URL no .env "
                "ou o campo form_url no mapa de campos"
            )
        if url.startswith(("http://", "https://", "file://")):
            return url
        if not self.instance_url:
            raise ValueError(f"o endereco '{url}' e relativo e SNOW_INSTANCE_URL nao esta definido")
        return f"{self.instance_url.rstrip('/')}/{url.lstrip('/')}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Instancia unica de configuracao."""
    return Settings()
