"""Traducao do dominio para o formato que o Ariba espera.

Este e o unico arquivo que conhece nomes de campos do Ariba. Realms diferentes
publicam versoes diferentes da API de requisicao, entao ajuste aqui, e so aqui,
depois de confirmar o contrato no SAP Business Accelerator Hub para o seu realm.
"""

from __future__ import annotations

from typing import Any

from ariba_po.config import Settings, get_settings
from ariba_po.models import Requisition


def build_requisition_payload(
    requisition: Requisition, settings: Settings | None = None
) -> dict[str, Any]:
    """Monta o corpo JSON da criacao de requisicao."""
    config = settings or get_settings()

    payload: dict[str, Any] = {
        "name": requisition.title,
        "realm": config.ariba_realm,
        "preparer": {"uniqueName": requisition.requester_email},
        "requester": {"uniqueName": requisition.requester_email},
        "currency": {"uniqueName": requisition.currency},
        "lineItems": [
            _build_line_item(requisition, index) for index in range(len(requisition.line_items))
        ],
    }

    if requisition.justification:
        payload["comment"] = requisition.justification
    if requisition.external_reference:
        payload["externalReference"] = requisition.external_reference
    if requisition.source:
        payload["externalDocument"] = {
            "fileName": requisition.source.path,
            "checksum": requisition.source.sha256,
        }

    return payload


def _build_line_item(requisition: Requisition, index: int) -> dict[str, Any]:
    """Monta um item de linha com fornecedor e contabilizacao."""
    item = requisition.line_items[index]
    supplier = requisition.supplier
    accounting = requisition.accounting

    line: dict[str, Any] = {
        "numberInCollection": index + 1,
        "description": {
            "description": item.description,
            "unitOfMeasure": item.unit_of_measure,
            "price": {
                "amount": float(item.unit_price),
                "currency": {"uniqueName": item.currency},
            },
        },
        "quantity": float(item.quantity),
        "supplier": _build_supplier(supplier),
    }

    if item.commodity_code:
        line["description"]["commodityCode"] = {"uniqueName": item.commodity_code}
    if item.supplier_part_number:
        line["description"]["supplierPartId"] = item.supplier_part_number
    if item.need_by:
        line["needBy"] = item.need_by.isoformat()

    splits: dict[str, Any] = {}
    if accounting.cost_center:
        splits["costCenter"] = {"uniqueName": accounting.cost_center}
    if accounting.company_code:
        splits["companyCode"] = {"uniqueName": accounting.company_code}
    if accounting.gl_account:
        splits["generalLedger"] = {"uniqueName": accounting.gl_account}
    if accounting.internal_order:
        splits["internalOrder"] = {"uniqueName": accounting.internal_order}
    if accounting.wbs_element:
        splits["wbsElement"] = {"uniqueName": accounting.wbs_element}
    if splits:
        line["accountings"] = [{"percentage": 100, **splits}]

    return line


def _build_supplier(supplier: Any) -> dict[str, Any]:
    """Prefere o ID do Ariba e cai para o nome quando ele nao existe."""
    if supplier.ariba_supplier_id:
        return {"uniqueName": supplier.ariba_supplier_id, "name": supplier.name}
    return {"name": supplier.name}
