"""Preenchimento do formulario de SOW no ServiceNow.

Um detalhe do ServiceNow domina este arquivo: na interface classica o formulario
vive dentro do iframe gsft_main, e quem nao troca de contexto nao encontra campo
nenhum. Ja no Service Portal nao existe iframe. Por isso a troca e tentada e nao
imposta, e o mapa de campos pode dizer que nao ha iframe algum.
"""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from snow_sow.config import Settings
from snow_sow.errors import AutomationError, MissingRequiredField
from snow_sow.fieldmap import FieldMap, FieldSpec, Locator, Widget

if TYPE_CHECKING:  # pragma: no cover - apenas para tipagem
    from selenium.webdriver.chrome.webdriver import WebDriver


@dataclass(slots=True)
class FillReport:
    """O que aconteceu no preenchimento."""

    filled: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    record_number: str | None = None
    attached: bool = False
    sent_for_review: bool = False

    @property
    def ok(self) -> bool:
        """Nenhum campo falhou."""
        return not self.failed


class SowForm:
    """Dirige a tela de criacao de SOW."""

    def __init__(
        self,
        driver: WebDriver,
        field_map: FieldMap,
        settings: Settings | None = None,
    ) -> None:
        """Guarda navegador, mapa de campos e configuracao."""
        from snow_sow.config import get_settings

        self.driver = driver
        self.field_map = field_map
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------ navegacao

    def open(self, url: str) -> None:
        """Abre a tela e entra no contexto do formulario."""
        self.driver.get(url)
        self.enter_form_context()

    def enter_form_context(self) -> bool:
        """Entra no iframe do formulario, quando a instancia usa um.

        Devolve True se trocou de contexto. Sem iframe configurado, ou sem o
        iframe presente na pagina, segue no documento principal.
        """
        from selenium.webdriver.common.by import By

        self.driver.switch_to.default_content()
        frame_name = self.field_map.frame
        if not frame_name:
            return False

        frames = self.driver.find_elements(By.CSS_SELECTOR, f"iframe#{frame_name}")
        if not frames:
            frames = self.driver.find_elements(By.NAME, frame_name)
        if not frames:
            return False

        self.driver.switch_to.frame(frames[0])
        return True

    # ---------------------------------------------------------------- preenchimento

    def fill(self, values: dict[str, str]) -> FillReport:
        """Preenche na tela todos os campos mapeados que o documento forneceu."""
        faltando = self.field_map.missing_required(values)
        if faltando:
            rotulos = ", ".join(self.field_map.label_for(name) for name in faltando)
            raise MissingRequiredField(
                f"o documento nao trouxe os campos obrigatorios da tela: {rotulos}"
            )

        report = FillReport()
        for spec in self.field_map.fields:
            valor = values.get(spec.canonical)
            if not valor:
                report.skipped.append(spec.canonical)
                continue
            try:
                self._fill_one(spec, valor)
                report.filled.append(spec.canonical)
            except AutomationError as exc:
                report.failed[spec.canonical] = str(exc)
        return report

    def _fill_one(self, spec: FieldSpec, value: str) -> None:
        """Preenche um campo conforme o tipo declarado no mapa."""
        if spec.activate:
            # Formulario em abas esconde o campo ate a aba certa ser aberta.
            self._find(spec.activate).click()

        element = self._find(spec)

        if spec.widget is Widget.CHECKBOX:
            desejado = value.strip().lower() in {"1", "true", "sim", "yes", "y", "x"}
            if element.is_selected() != desejado:
                element.click()
            return

        if spec.widget is Widget.SELECT:
            from selenium.webdriver.support.ui import Select

            try:
                Select(element).select_by_visible_text(value)
            except Exception as exc:
                raise AutomationError(f"opcao '{value}' nao existe na lista") from exc
            return

        self._type_into(element, value)

        if spec.widget is Widget.REFERENCE:
            self._confirm_reference(spec)

    def _type_into(self, element: Any, value: str) -> None:
        """Limpa e digita, tolerando campos que recusam clear."""
        try:
            element.clear()
        except Exception:  # pragma: no cover - campo somente leitura ate receber foco
            self.driver.execute_script("arguments[0].value = '';", element)
        element.send_keys(value)

    def _confirm_reference(self, spec: FieldSpec) -> None:
        """Escolhe a sugestao de um campo de referencia.

        Com option_selector no mapa, clica na primeira sugestao. Sem ele, confirma
        com Enter, que e o comportamento padrao do completar do ServiceNow.
        """
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        if spec.option_selector:
            try:
                sugestao = WebDriverWait(self.driver, self.settings.wait_seconds).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, spec.option_selector))
                )
            except Exception as exc:
                raise AutomationError(
                    f"a lista de sugestoes de {spec.canonical} nao apareceu"
                ) from exc
            sugestao.click()
            return

        self._find(spec).send_keys(Keys.ENTER)

    def _find(self, locator: Locator) -> Any:
        """Espera o elemento aparecer e devolve, com erro legivel se nao vier."""
        from selenium.common.exceptions import TimeoutException
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        by, selector = _as_by(locator)
        try:
            return WebDriverWait(self.driver, self.settings.wait_seconds).until(
                EC.presence_of_element_located((by, selector))
            )
        except TimeoutException as exc:
            nome = getattr(locator, "canonical", selector)
            raise AutomationError(
                f"campo '{nome}' nao encontrado por {locator.by}='{selector}'. "
                "Confira o mapa de campos e se a tela e a mesma que foi mapeada"
            ) from exc

    # -------------------------------------------------------------------- acoes

    def attach(self, path: str | Path) -> bool:
        """Anexa o documento de origem ao registro.

        O input de arquivo do ServiceNow costuma ficar escondido, entao o caminho
        vai direto para o input em vez de passar por uma janela do sistema.
        """
        entrada = self.field_map.attachment_input
        if not entrada:
            return False

        arquivo = Path(path).expanduser().resolve()
        if not arquivo.is_file():
            raise AutomationError(f"arquivo para anexar nao encontrado: {arquivo}")

        if self.field_map.attachment_button:
            # Em varias telas o input de arquivo ja existe sem abrir o painel de
            # anexos, entao nao achar o botao nao impede o upload.
            with suppress(AutomationError):
                self._find(self.field_map.attachment_button).click()

        campo = self._find(entrada)
        self.driver.execute_script(
            "arguments[0].style.display='block';arguments[0].style.visibility='visible';", campo
        )
        campo.send_keys(str(arquivo))
        return True

    def save(self) -> str | None:
        """Grava o registro e devolve o numero, quando a tela mostra.

        Gravar nao dispara a cadeia de aprovacao. Para isso existe
        submit_for_review, que so roda quando o operador pede.
        """
        if not self.field_map.save:
            raise AutomationError("o mapa de campos nao declara o botao de gravar")

        self._find(self.field_map.save).click()

        if not self.field_map.record_number:
            return None

        try:
            elemento = self._find(self.field_map.record_number)
        except AutomationError as exc:
            raise AutomationError(
                "o formulario foi gravado mas o numero do registro nao apareceu. "
                "Confira no ServiceNow antes de repetir, para nao duplicar"
            ) from exc

        return (elemento.get_attribute("value") or elemento.text or "").strip() or None

    def submit_for_review(self) -> None:
        """Envia o SOW para revisao, o que dispara a cadeia de aprovacao."""
        if not self.field_map.submit_for_review:
            raise AutomationError("o mapa de campos nao declara o botao de enviar para revisao")
        self._find(self.field_map.submit_for_review).click()


def _as_by(locator: Locator) -> tuple[str, str]:
    """Traduz o tipo de seletor do mapa para o vocabulario do Selenium."""
    from selenium.webdriver.common.by import By

    tabela = {"css": By.CSS_SELECTOR, "xpath": By.XPATH, "id": By.ID, "name": By.NAME}
    return tabela[locator.by], locator.selector
