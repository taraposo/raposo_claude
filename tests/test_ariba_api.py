"""Testes do conector de API, com o Ariba simulado."""

from __future__ import annotations

import httpx
import pytest
import respx

from ariba_po.config import Settings
from ariba_po.connectors.ariba_api import AribaApiConnector
from ariba_po.errors import AuthenticationError, ConnectorError
from ariba_po.models import Requisition, RequisitionStatus

BASE = "https://openapi.ariba.test"
TOKEN_URL = f"{BASE}/v2/oauth/token"
REQUISITION_URL = f"{BASE}/procurement/requisition/v1/prod/requisitions"


@pytest.fixture
def api_settings(settings: Settings) -> Settings:
    """Configuracao apontando para o Ariba simulado."""
    settings.ariba_base_url = BASE
    settings.ariba_oauth_url = TOKEN_URL
    return settings


@respx.mock
def test_submissao_devolve_o_id(api_settings: Settings, requisition: Requisition) -> None:
    """A criacao autentica, envia o payload e devolve o identificador."""
    token_route = respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "tok-123", "expires_in": 3600})
    )
    create_route = respx.post(REQUISITION_URL).mock(
        return_value=httpx.Response(
            201, json={"uniqueName": "PR-99001", "statusString": "Submitted"}
        )
    )

    connector = AribaApiConnector(api_settings)
    result = connector.submit(requisition)

    assert result.requisition_id == "PR-99001"
    assert result.status is RequisitionStatus.SUBMITTED
    assert token_route.called
    assert create_route.called

    sent = create_route.calls.last.request
    assert sent.headers["apiKey"] == "key-teste"
    assert sent.headers["Authorization"] == "Bearer tok-123"
    assert b"realm-teste" in sent.content


@respx.mock
def test_token_e_reaproveitado(api_settings: Settings, requisition: Requisition) -> None:
    """Duas submissoes seguidas usam o mesmo token."""
    token_route = respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "tok-123", "expires_in": 3600})
    )
    respx.post(REQUISITION_URL).mock(
        return_value=httpx.Response(201, json={"uniqueName": "PR-1", "statusString": "Submitted"})
    )

    connector = AribaApiConnector(api_settings)
    connector.submit(requisition)
    connector.submit(requisition)

    assert token_route.call_count == 1


@respx.mock
def test_credencial_invalida_vira_erro_claro(
    api_settings: Settings, requisition: Requisition
) -> None:
    """Um 401 no OAuth explica onde conferir a configuracao."""
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401, text="invalid_client"))

    connector = AribaApiConnector(api_settings)
    with pytest.raises(AuthenticationError, match="recusou as credenciais"):
        connector.submit(requisition)


@respx.mock
def test_erro_do_ariba_preserva_a_mensagem(
    api_settings: Settings, requisition: Requisition
) -> None:
    """Um 400 do Ariba chega ao operador com o corpo da resposta."""
    respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "tok", "expires_in": 60})
    )
    respx.post(REQUISITION_URL).mock(
        return_value=httpx.Response(400, text="cost center CC-1042 nao existe no realm")
    )

    connector = AribaApiConnector(api_settings)
    with pytest.raises(ConnectorError, match="cost center CC-1042"):
        connector.submit(requisition)


def test_conector_exige_credenciais(settings: Settings) -> None:
    """Sem credencial o conector falha na construcao, nao no meio do lote."""
    settings.ariba_client_secret = None
    with pytest.raises(ValueError, match="ARIBA_CLIENT_SECRET"):
        AribaApiConnector(settings)
