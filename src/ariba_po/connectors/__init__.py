"""Conectores que levam a requisicao ate o Ariba."""

from ariba_po.config import ConnectorKind, Settings, get_settings
from ariba_po.connectors.base import ProcurementConnector
from ariba_po.connectors.dry_run import DryRunConnector


def build_connector(
    kind: ConnectorKind | None = None, settings: Settings | None = None
) -> ProcurementConnector:
    """Devolve o conector configurado.

    A importacao e feita aqui dentro para que o projeto rode sem o Playwright
    instalado enquanto o caminho de API estiver em uso.
    """
    config = settings or get_settings()
    chosen = kind or config.connector

    if chosen is ConnectorKind.API:
        from ariba_po.connectors.ariba_api import AribaApiConnector

        return AribaApiConnector(config)

    if chosen is ConnectorKind.UI:
        from ariba_po.connectors.ui_playwright import PlaywrightConnector

        return PlaywrightConnector(config)

    return DryRunConnector(config)


__all__ = ["DryRunConnector", "ProcurementConnector", "build_connector"]
