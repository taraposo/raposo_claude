"""Extracao de requisicoes com Claude.

PDF vai para a API no formato nativo, o que preserva tabelas e layout de colunas.
Word e texto vao como texto puro, ja extraido pelo loader.
"""

from __future__ import annotations

import base64
from typing import Any

from ariba_po.config import Settings, get_settings
from ariba_po.errors import ExtractionError
from ariba_po.ingest.base import LoadedDocument
from ariba_po.ingest.schema import DraftRequisition
from ariba_po.models import Requisition, SourceDocument

SYSTEM_PROMPT = """Voce extrai dados de compras de documentos corporativos brasileiros \
para criar requisicoes no SAP Ariba Buying.

Regras:
1. Copie os valores exatamente como aparecem no documento. Nunca invente fornecedor, \
centro de custo, conta contabil ou preco.
2. Numeros brasileiros usam ponto como separador de milhar e virgula como decimal. \
"1.234,56" vale 1234.56.
3. Quando um campo nao aparecer no documento, deixe nulo e registre o motivo em notes.
4. Cada produto ou servico vira um item de linha. Se a quantidade nao aparecer, use 1 \
e registre isso em notes.
5. Se o documento trouxer valor total mas nao o unitario, divida o total pela quantidade \
e registre a inferencia em notes.
6. confidence reflete a leitura como um todo. Use abaixo de 0.7 quando campos criticos \
como fornecedor, preco ou centro de custo estiverem ausentes ou ambiguos."""

USER_INSTRUCTION = """Extraia a requisicao de compra deste documento.

Contexto do arquivo: {filename}

Preencha todos os campos que o documento permitir e liste em notes tudo que ficou \
ambiguo ou ausente."""


class ClaudeExtractor:
    """Extrator baseado no modelo Claude."""

    name = "claude"

    def __init__(self, settings: Settings | None = None, client: Any | None = None) -> None:
        """Recebe o cliente pronto nos testes e cria um a partir do ambiente em producao."""
        self.settings = settings or get_settings()
        self._client = client

    @property
    def client(self) -> Any:
        """Cliente Anthropic criado sob demanda."""
        if self._client is None:
            import anthropic

            if not self.settings.anthropic_api_key:
                raise ExtractionError(
                    "ANTHROPIC_API_KEY nao definido. "
                    "Configure a chave ou use o extrator heuristico."
                )
            self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        return self._client

    def extract(self, document: LoadedDocument) -> Requisition:
        """Le o documento e devolve a requisicao correspondente."""
        response = self.client.messages.parse(
            model=self.settings.extraction_model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            thinking={"type": "adaptive"},
            messages=[{"role": "user", "content": self._build_content(document)}],
            output_format=DraftRequisition,
        )

        if getattr(response, "stop_reason", None) == "refusal":
            raise ExtractionError(
                "o modelo recusou a extracao deste documento. "
                "Revise o conteudo do arquivo ou use o extrator heuristico."
            )

        draft: DraftRequisition | None = getattr(response, "parsed_output", None)
        if draft is None:
            raise ExtractionError("o modelo nao devolveu uma requisicao estruturada")

        requisition = draft.to_domain(
            default_requester=self.settings.default_requester_email,
            default_cost_center=self.settings.default_cost_center,
            default_company_code=self.settings.default_company_code,
        )
        requisition.source = SourceDocument(
            path=str(document.path),
            media_type=document.media_type,
            sha256=document.sha256,
            page_count=document.page_count,
        )
        return requisition

    def _build_content(self, document: LoadedDocument) -> list[dict[str, Any]]:
        """Monta os blocos de conteudo conforme o tipo do arquivo."""
        instruction = {
            "type": "text",
            "text": USER_INSTRUCTION.format(filename=document.path.name),
        }

        if document.is_pdf:
            assert document.pdf_bytes is not None
            encoded = base64.standard_b64encode(document.pdf_bytes).decode("utf-8")
            return [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": encoded,
                    },
                },
                instruction,
            ]

        if not document.text:
            raise ExtractionError(
                f"o documento {document.path.name} nao tem texto legivel. "
                "Se for um PDF escaneado, gere um PDF pesquisavel antes de processar."
            )

        return [
            {"type": "text", "text": f"<documento>\n{document.text}\n</documento>"},
            instruction,
        ]
