"""Interface de linha de comando."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from ariba_po.config import ConnectorKind, get_settings
from ariba_po.connectors import build_connector
from ariba_po.errors import AribaPOError
from ariba_po.ingest.base import Extractor
from ariba_po.ingest.heuristic_extractor import HeuristicExtractor
from ariba_po.ingest.llm_extractor import ClaudeExtractor
from ariba_po.pipeline import ProcessOutcome, collect_documents, process_batch
from ariba_po.ui_capture import Capture, build_selector_map
from ariba_po.validation import Severity

app = typer.Typer(
    help="Automacao de requisicoes e ordens de compra no SAP Ariba Buying.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

ExtractorOption = Annotated[str, typer.Option("--extractor", "-e", help="claude ou heuristic")]
ConnectorOption = Annotated[
    str | None, typer.Option("--connector", "-c", help="api, ui ou dry_run")
]


def _build_extractor(name: str) -> Extractor:
    """Escolhe o extrator pelo nome informado."""
    settings = get_settings()
    if name == "claude":
        return ClaudeExtractor(settings)
    if name == "heuristic":
        return HeuristicExtractor(settings)
    raise typer.BadParameter(f"extrator desconhecido: {name}. Use claude ou heuristic")


def _print_outcomes(outcomes: list[ProcessOutcome]) -> None:
    """Mostra o resumo do lote em tabela."""
    table = Table(title="Resultado do processamento", show_lines=False)
    table.add_column("Documento", overflow="fold")
    table.add_column("Fornecedor", overflow="fold")
    table.add_column("Total", justify="right")
    table.add_column("Situacao")
    table.add_column("Observacao", overflow="fold")

    for outcome in outcomes:
        requisition = outcome.requisition
        table.add_row(
            outcome.path.name,
            requisition.supplier.name if requisition else "",
            f"{requisition.total:,.2f} {requisition.currency}" if requisition else "",
            outcome.status_label,
            escape(
                outcome.error
                or outcome.skipped_reason
                or (outcome.result.message if outcome.result else "")
                or ""
            ),
        )

    console.print(table)


@app.command()
def extract(
    documents: Annotated[list[Path], typer.Argument(help="Arquivos PDF ou Word, ou pastas")],
    extractor: ExtractorOption = "claude",
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Grava as requisicoes em um JSON")
    ] = None,
) -> None:
    """Le os documentos e mostra as requisicoes encontradas, sem enviar nada."""
    paths = collect_documents(documents)
    outcomes = process_batch(paths, extractor=_build_extractor(extractor), submit=False)
    _print_outcomes(outcomes)

    payload = [
        outcome.requisition.model_dump(mode="json") for outcome in outcomes if outcome.requisition
    ]

    if output:
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        console.print(f"[green]{len(payload)} requisicao(oes) gravada(s) em {output}[/green]")
    elif payload:
        console.print_json(json.dumps(payload, ensure_ascii=False))

    if any(outcome.error for outcome in outcomes):
        raise typer.Exit(code=1)


@app.command()
def check(
    documents: Annotated[list[Path], typer.Argument(help="Arquivos PDF ou Word, ou pastas")],
    extractor: ExtractorOption = "claude",
) -> None:
    """Roda extracao e validacao e lista tudo que precisa de atencao."""
    paths = collect_documents(documents)
    outcomes = process_batch(paths, extractor=_build_extractor(extractor), submit=False)

    blocking = 0
    for outcome in outcomes:
        console.rule(outcome.path.name)
        if outcome.error:
            console.print(f"[red]erro:[/red] {escape(outcome.error)}")
            blocking += 1
            continue
        if outcome.report is None:
            continue
        if not outcome.report.issues:
            console.print("[green]nenhum problema encontrado[/green]")
        for issue in outcome.report.issues:
            color = "red" if issue.severity is Severity.ERROR else "yellow"
            console.print(
                f"[{color}]{issue.severity}[/{color}] {issue.field}: {escape(issue.message)}"
            )
        blocking += len(outcome.report.errors)

    if blocking:
        raise typer.Exit(code=1)


@app.command()
def submit(
    documents: Annotated[list[Path], typer.Argument(help="Arquivos PDF ou Word, ou pastas")],
    extractor: ExtractorOption = "claude",
    connector: ConnectorOption = None,
    force: Annotated[
        bool, typer.Option("--force", help="Envia mesmo com confianca abaixo do minimo")
    ] = False,
) -> None:
    """Cria as requisicoes no Ariba. O PO sai depois da aprovacao."""
    settings = get_settings()
    kind = ConnectorKind(connector) if connector else settings.connector

    try:
        active = build_connector(kind, settings)
    except (AribaPOError, ValueError) as exc:
        console.print(f"[red]nao foi possivel iniciar o conector {kind}:[/red] {escape(str(exc))}")
        raise typer.Exit(code=1) from exc

    paths = collect_documents(documents)
    outcomes = process_batch(
        paths,
        extractor=_build_extractor(extractor),
        connector=active,
        force=force,
    )
    _print_outcomes(outcomes)

    sent = sum(1 for outcome in outcomes if outcome.submitted)
    console.print(f"[bold]{sent} de {len(outcomes)} documento(s) enviado(s) via {kind}[/bold]")

    if sent < len(outcomes):
        raise typer.Exit(code=1)


@app.command()
def status(
    requisition_id: Annotated[str, typer.Argument(help="Id da requisicao no Ariba")],
    connector: ConnectorOption = None,
) -> None:
    """Consulta a requisicao e mostra o PO quando ele ja foi emitido."""
    settings = get_settings()
    kind = ConnectorKind(connector) if connector else settings.connector

    try:
        active = build_connector(kind, settings)
        result = active.get_status(requisition_id)
    except (AribaPOError, ValueError) as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(code=1) from exc

    console.print(f"requisicao [bold]{result.requisition_id}[/bold]: {result.status}")
    if result.purchase_order:
        console.print(
            f"ordem de compra [bold]{result.purchase_order.order_number}[/bold]: "
            f"{result.purchase_order.status}"
        )
    elif result.message:
        console.print(result.message)


@app.command()
def seletores(
    capture: Annotated[
        Path, typer.Argument(help="Arquivo captura-ariba.json gerado no console do navegador")
    ],
    output: Annotated[
        Path, typer.Option("--output", "-o", help="Onde gravar o mapa de seletores")
    ] = Path("ui_selectors.json"),
) -> None:
    """Monta o mapa de seletores do conector de UI a partir da captura da tela."""
    try:
        data = json.loads(capture.read_text(encoding="utf-8"))
        parsed = Capture.model_validate(data)
    except (OSError, ValueError) as exc:
        console.print(f"[red]nao foi possivel ler {capture}:[/red] {escape(str(exc))}")
        raise typer.Exit(code=1) from exc

    draft = build_selector_map(parsed)

    table = Table(title=f"Seletores encontrados em {parsed.url or capture.name}")
    table.add_column("Papel")
    table.add_column("Seletor", overflow="fold")
    table.add_column("Casou por")

    for role, selector in draft.mapping.items():
        table.add_row(role, escape(selector), draft.matched_by.get(role, ""))
    console.print(table)

    existing = {}
    if output.is_file():
        existing = json.loads(output.read_text(encoding="utf-8"))
    merged = {**existing, **draft.mapping}
    output.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(f"[green]{len(draft.mapping)} seletor(es) gravado(s) em {output}[/green]")

    if draft.unmatched:
        console.print(
            "\n[yellow]faltando:[/yellow] " + ", ".join(draft.unmatched) + "\n"
            "Papeis que so aparecem em outra tela precisam de uma segunda captura. "
            "requisition_id, por exemplo, so existe na tela de confirmacao, depois do envio. "
            f"Capture aquela tela e rode este comando de novo, que o {output} e complementado."
        )


if __name__ == "__main__":
    app()
