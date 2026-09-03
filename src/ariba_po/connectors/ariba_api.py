"""Conector oficial, via API SAP Ariba.

Autenticacao OAuth 2.0 client credentials com application key no cabecalho, que e o
padrao das APIs publicadas no SAP Business Accelerator Hub. O token e cacheado ate
pouco antes da expiracao para nao pedir um novo a cada requisicao.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ariba_po.config import Settings, get_settings
from ariba_po.errors import AuthenticationError, ConnectorError
from ariba_po.models import PurchaseOrder, Requisition, RequisitionStatus, SubmissionResult
from ariba_po.payloads import build_requisition_payload

TOKEN_SAFETY_MARGIN_SECONDS = 60

STATUS_MAP = {
    "composing": RequisitionStatus.DRAFT,
    "submitted": RequisitionStatus.SUBMITTED,
    "approving": RequisitionStatus.APPROVING,
    "approved": RequisitionStatus.APPROVED,
    "ordered": RequisitionStatus.ORDERED,
    "ordering": RequisitionStatus.APPROVED,
    "denied": RequisitionStatus.DENIED,
    "rejected": RequisitionStatus.DENIED,
}


class AribaApiConnector:
    """Fala com o Ariba pelas APIs de requisicao e de ordem de compra."""

    name = "api"

    def __init__(
        self, settings: Settings | None = None, client: httpx.Client | None = None
    ) -> None:
        """Valida as credenciais e prepara o cliente HTTP."""
        self.settings = settings or get_settings()
        self.settings.require_api_credentials()
        self._client = client or httpx.Client(
            base_url=self.settings.ariba_base_url,
            timeout=self.settings.request_timeout,
        )
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    def close(self) -> None:
        """Encerra a conexao HTTP."""
        self._client.close()

    def __enter__(self) -> AribaApiConnector:
        """Permite usar o conector em um bloco with."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Fecha a conexao ao sair do bloco with."""
        self.close()

    def submit(self, requisition: Requisition) -> SubmissionResult:
        """Cria a requisicao no Ariba."""
        payload = build_requisition_payload(requisition, self.settings)
        data = self._request("POST", self.settings.requisition_path, json=payload)

        requisition_id = _first_str(data, "uniqueName", "requisitionId", "id")
        if not requisition_id:
            raise ConnectorError(f"o Ariba aceitou a requisicao mas nao devolveu o id: {data}")

        return SubmissionResult(
            requisition_id=requisition_id,
            status=_map_status(_first_str(data, "statusString", "status")),
            connector=self.name,
            message="requisicao criada, aguardando a cadeia de aprovacao",
            raw=data,
        )

    def get_status(self, requisition_id: str) -> SubmissionResult:
        """Consulta a requisicao e traz o PO quando ele ja existe."""
        path = f"{self.settings.requisition_path}/{requisition_id}"
        data = self._request("GET", path)
        status = _map_status(_first_str(data, "statusString", "status"))

        purchase_order = None
        if status in (RequisitionStatus.ORDERED, RequisitionStatus.APPROVED):
            purchase_order = self.get_purchase_order(requisition_id)

        return SubmissionResult(
            requisition_id=requisition_id,
            status=status,
            connector=self.name,
            purchase_order=purchase_order,
            raw=data,
        )

    def get_purchase_order(self, requisition_id: str) -> PurchaseOrder | None:
        """Busca a ordem de compra gerada a partir da requisicao."""
        data = self._request(
            "GET",
            self.settings.purchase_order_path,
            params={"requisitionId": requisition_id},
        )

        orders = data.get("content") or data.get("orders") or data.get("items") or []
        if isinstance(orders, dict):
            orders = [orders]
        if not orders:
            return None

        order = orders[0]
        return PurchaseOrder(
            order_number=str(_first_str(order, "orderNumber", "uniqueName", "id") or ""),
            requisition_id=requisition_id,
            status=str(_first_str(order, "statusString", "status") or "unknown"),
            supplier_name=_first_str(order, "supplierName"),
        )

    @retry(
        retry=retry_if_exception_type(httpx.TransportError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=16),
        reraise=True,
    )
    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        """Executa a chamada autenticada e normaliza o erro do Ariba."""
        params = dict(kwargs.pop("params", {}) or {})
        params.setdefault("realm", self.settings.ariba_realm)

        try:
            response = self._client.request(
                method,
                path,
                headers=self._headers(),
                params=params,
                **kwargs,
            )
        except httpx.TransportError:
            raise
        except httpx.HTTPError as exc:
            raise ConnectorError(f"falha na chamada {method} {path}: {exc}") from exc

        if response.status_code == 401:
            # Token pode ter sido revogado antes da expiracao anunciada.
            self._token = None
            raise AuthenticationError("o Ariba recusou o token. Confira client id, secret e realm")

        if response.status_code >= 400:
            raise ConnectorError(
                f"o Ariba respondeu {response.status_code} em {method} {path}: "
                f"{response.text[:500]}"
            )

        if not response.content:
            return {}

        try:
            body = response.json()
        except ValueError as exc:
            raise ConnectorError(
                f"resposta do Ariba nao e JSON valido: {response.text[:200]}"
            ) from exc

        return body if isinstance(body, dict) else {"content": body}

    def _headers(self) -> dict[str, str]:
        """Cabecalhos exigidos pelas APIs do Ariba."""
        assert self.settings.ariba_api_key is not None
        return {
            "Authorization": f"Bearer {self._access_token()}",
            "apiKey": self.settings.ariba_api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _access_token(self) -> str:
        """Devolve um token valido, renovando quando necessario."""
        if self._token and time.monotonic() < self._token_expires_at:
            return self._token

        assert self.settings.ariba_client_id is not None
        assert self.settings.ariba_client_secret is not None

        try:
            response = self._client.post(
                self.settings.ariba_oauth_url,
                auth=(self.settings.ariba_client_id, self.settings.ariba_client_secret),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "client_credentials"},
            )
        except httpx.HTTPError as exc:
            raise AuthenticationError(
                f"falha ao contatar o servidor OAuth do Ariba: {exc}"
            ) from exc

        if response.status_code >= 400:
            raise AuthenticationError(
                f"o Ariba recusou as credenciais ({response.status_code}): {response.text[:300]}"
            )

        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise AuthenticationError(f"resposta OAuth sem access_token: {payload}")

        expires_in = int(payload.get("expires_in", 3600))
        self._token = str(token)
        self._token_expires_at = time.monotonic() + max(
            expires_in - TOKEN_SAFETY_MARGIN_SECONDS, 30
        )
        return self._token


def _first_str(data: dict[str, Any], *keys: str) -> str | None:
    """Devolve o primeiro campo presente, ja que os nomes variam por versao da API."""
    for key in keys:
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
        if isinstance(value, int | float):
            return str(value)
    return None


def _map_status(raw: str | None) -> RequisitionStatus:
    """Traduz o status do Ariba para o enum do dominio."""
    if not raw:
        return RequisitionStatus.SUBMITTED
    return STATUS_MAP.get(raw.strip().lower(), RequisitionStatus.SUBMITTED)
