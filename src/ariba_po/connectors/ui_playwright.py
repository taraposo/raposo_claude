"""Conector de contingencia, dirigindo o Guided Buying pelo navegador.

Existe para o cenario em que a TI nao libera a API. O fluxo de sessao e de
preenchimento esta escrito. O que falta e o mapa de seletores da tela, que muda de
realm para realm e nao pode ser adivinhado. Preencha ui_selectors.json a partir da
sua instancia e o conector passa a funcionar sem alterar nenhuma outra parte do
projeto.

Instalacao: pip install -e ".[ui]" e depois playwright install chromium
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ariba_po.config import Settings, get_settings
from ariba_po.errors import ConnectorError
from ariba_po.models import PurchaseOrder, Requisition, RequisitionStatus, SubmissionResult

DEFAULT_SELECTORS_FILE = Path("ui_selectors.json")

REQUIRED_SELECTORS = (
    "login_user",
    "login_password",
    "login_submit",
    "create_requisition",
    "item_description",
    "item_quantity",
    "item_price",
    "supplier",
    "cost_center",
    "add_item",
    "submit_requisition",
    "requisition_id",
)


@dataclass(frozen=True, slots=True)
class UiSelectors:
    """Seletores CSS ou XPath da tela do Guided Buying."""

    values: dict[str, str]

    @classmethod
    def load(cls, path: Path = DEFAULT_SELECTORS_FILE) -> UiSelectors:
        """Le o mapa de seletores e recusa arquivos incompletos."""
        if not path.is_file():
            raise ConnectorError(
                f"{path} nao encontrado. O conector de UI precisa do mapa de seletores da sua "
                "instancia do Ariba. Veja docs/conector-ui.md"
            )

        data = json.loads(path.read_text(encoding="utf-8"))
        missing = [key for key in REQUIRED_SELECTORS if not data.get(key)]
        if missing:
            raise ConnectorError(f"seletores ausentes em {path}: {', '.join(missing)}")

        return cls(values={key: str(data[key]) for key in data})

    def __getitem__(self, key: str) -> str:
        """Acesso direto ao seletor."""
        return self.values[key]


class PlaywrightConnector:
    """Preenche a tela de requisicao do Ariba com um navegador controlado."""

    name = "ui"

    def __init__(
        self,
        settings: Settings | None = None,
        selectors_path: Path = DEFAULT_SELECTORS_FILE,
        headless: bool = True,
    ) -> None:
        """Guarda a configuracao. O navegador so sobe na hora da submissao."""
        self.settings = settings or get_settings()
        self.selectors_path = selectors_path
        self.headless = headless

    def submit(self, requisition: Requisition) -> SubmissionResult:
        """Cria a requisicao preenchendo o formulario da tela."""
        selectors = UiSelectors.load(self.selectors_path)

        with self._open_session(selectors) as page:
            page.click(selectors["create_requisition"])
            page.fill(selectors["supplier"], requisition.supplier.name)

            if requisition.accounting.cost_center:
                page.fill(selectors["cost_center"], requisition.accounting.cost_center)

            for item in requisition.line_items:
                page.fill(selectors["item_description"], item.description)
                page.fill(selectors["item_quantity"], str(item.quantity))
                page.fill(selectors["item_price"], str(item.unit_price))
                page.click(selectors["add_item"])

            page.click(selectors["submit_requisition"])
            page.wait_for_selector(selectors["requisition_id"])
            requisition_id = page.inner_text(selectors["requisition_id"]).strip()

        return SubmissionResult(
            requisition_id=requisition_id,
            status=RequisitionStatus.SUBMITTED,
            connector=self.name,
            message="requisicao criada pela tela do Guided Buying",
        )

    def get_status(self, requisition_id: str) -> SubmissionResult:
        """A consulta por tela ainda nao foi implementada."""
        raise ConnectorError(
            "consulta de status pela tela ainda nao implementada. "
            "Use o relatorio operacional do Ariba ou o conector de API"
        )

    def get_purchase_order(self, requisition_id: str) -> PurchaseOrder | None:
        """A busca de PO por tela ainda nao foi implementada."""
        raise ConnectorError("busca de PO pela tela ainda nao implementada")

    @contextmanager
    def _open_session(self, selectors: UiSelectors) -> Iterator[Any]:
        """Sobe o navegador, reaproveita a sessao salva e garante o login."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover - depende do extra opcional
            raise ConnectorError(
                "playwright nao instalado. Rode: "
                'pip install -e ".[ui]" e depois playwright install chromium'
            ) from exc

        if not self.settings.ui_url:
            raise ConnectorError(
                "ARIBA_UI_URL nao definido. Informe o endereco de entrada do Guided Buying, "
                "incluindo o realm na query string"
            )

        state_path = self.settings.ui_storage_state
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            context = browser.new_context(
                storage_state=str(state_path) if state_path.is_file() else None
            )
            page = context.new_page()
            try:
                page.goto(self.settings.ui_url, wait_until="domcontentloaded")
                if page.locator(selectors["login_user"]).count():
                    self._login(page, selectors)
                    # Guarda a sessao para que a proxima execucao pule o login.
                    context.storage_state(path=str(state_path))
                yield page
            finally:
                context.close()
                browser.close()

    def _login(self, page: Any, selectors: UiSelectors) -> None:
        """Preenche usuario e senha quando o realm aceita esse metodo."""
        if not self.settings.ui_user or not self.settings.ui_password:
            raise ConnectorError(
                "a tela de login apareceu e ARIBA_UI_USER ou ARIBA_UI_PASSWORD nao estao "
                f"definidos. Com SSO, gere {self.settings.ui_storage_state} uma vez com login "
                "manual. Veja docs/conector-ui.md"
            )

        page.fill(selectors["login_user"], self.settings.ui_user)
        page.fill(selectors["login_password"], self.settings.ui_password)
        page.click(selectors["login_submit"])
        page.wait_for_load_state("networkidle")
