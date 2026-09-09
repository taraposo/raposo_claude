"""Interface de linha de comando."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from snow_sow.config import get_settings
from snow_sow.errors import SowError
from snow_sow.fieldmap import load_field_map
from snow_sow.ingest import extract_sow, read_docx
from snow_sow.models import StatementOfWork

app = typer.Typer(
    help="Le um SOW em Word e cria o registro correspondente no ServiceNow.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

DocumentArg = Annotated[Path, typer.Argument(help="Documento .docx com o SOW")]


def _read(document: Path) -> StatementOfWork:
    """Le o documento aplicando os padroes de configuracao."""
    settings = get_settings()
    return extract_sow(
        read_docx(document),
        default_owner=settings.default_owner,
        default_currency=settings.default_currency,
    )


def _show(sow: StatementOfWork) -> None:
    """Mostra em tabela o que foi lido do documento."""
    tabela = Table(title=f"SOW lido de {sow.source.path if sow.source else ''}")
    tabela.add_column("Campo")
    tabela.add_column("Valor", overflow="fold")

    for nome, valor in sow.form_values(date_format=get_settings().date_format).items():
        tabela.add_row(nome, escape(valor if len(valor) < 300 else valor[:297] + "..."))
    console.print(tabela)

    if sow.notes:
        console.print("\n[yellow]observacoes da leitura:[/yellow]")
        for nota in sow.notes:
            console.print(f"  {escape(nota)}")


@app.command()
def ler(
    document: DocumentArg, output: Annotated[Path | None, typer.Option("--output", "-o")] = None
) -> None:
    """Le o documento e mostra os campos encontrados, sem abrir o navegador."""
    try:
        sow = _read(document)
    except SowError as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(code=1) from exc

    _show(sow)
    if output:
        output.write_text(
            json.dumps(sow.model_dump(mode="json"), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        console.print(f"[green]gravado em {output}[/green]")


@app.command()
def conferir(document: DocumentArg) -> None:
    """Confere o documento contra os campos obrigatorios da tela mapeada."""
    settings = get_settings()
    try:
        sow = _read(document)
        field_map = load_field_map(settings.field_map_path)
    except SowError as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(code=1) from exc

    valores = sow.form_values(date_format=settings.date_format)
    faltando = field_map.missing_required(valores)
    nao_mapeados = [nome for nome in valores if nome not in field_map.by_canonical]

    _show(sow)

    if faltando:
        console.print("\n[red]obrigatorios da tela sem valor no documento:[/red]")
        for nome in faltando:
            console.print(f"  {escape(field_map.label_for(nome))} ({nome})")
    else:
        console.print("\n[green]todos os campos obrigatorios da tela foram encontrados[/green]")

    if nao_mapeados:
        console.print(
            "\n[yellow]lidos do documento mas sem lugar na tela:[/yellow] "
            + escape(", ".join(nao_mapeados))
        )

    if faltando:
        raise typer.Exit(code=1)


@app.command()
def criar(
    document: DocumentArg,
    gravar: Annotated[
        bool, typer.Option("--gravar/--nao-gravar", help="Clica o botao que grava o registro")
    ] = True,
    enviar_para_revisao: Annotated[
        bool,
        typer.Option(
            "--enviar-para-revisao",
            help="Dispara a cadeia de aprovacao. Desligado por padrao, de proposito",
        ),
    ] = False,
    anexar: Annotated[bool | None, typer.Option("--anexar/--sem-anexo")] = None,
    visivel: Annotated[bool, typer.Option("--visivel", help="Mostra o navegador")] = False,
) -> None:
    """Preenche o formulario do SOW no ServiceNow.

    Por padrao grava e para por ai. Enviar para revisao dispara a cadeia de
    aprovacao, entao exige pedido explicito.
    """
    from snow_sow.driver import build_driver, session_looks_valid
    from snow_sow.snow import SowForm

    settings = get_settings()
    try:
        sow = _read(document)
        field_map = load_field_map(settings.field_map_path)
        url = settings.resolved_form_url(field_map.form_url)
    except (SowError, ValueError) as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(code=1) from exc

    valores = sow.form_values(date_format=settings.date_format)
    driver = build_driver(settings, headless=False if visivel else None)

    try:
        form = SowForm(driver, field_map, settings)
        form.open(url)

        if not session_looks_valid(driver, url):
            console.print(
                "[red]a instancia pediu login.[/red] Rode 'snow-sow login' uma vez "
                "para gravar a sessao SSO no perfil do navegador."
            )
            raise typer.Exit(code=1)

        report = form.fill(valores)

        if anexar if anexar is not None else settings.attach_source:
            report.attached = form.attach(document)

        if gravar and report.ok:
            report.record_number = form.save()

        if enviar_para_revisao and report.ok:
            form.submit_for_review()
            report.sent_for_review = True
    except SowError as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(code=1) from exc
    finally:
        driver.quit()

    console.print(
        f"preenchidos: [green]{len(report.filled)}[/green], "
        f"sem valor no documento: {len(report.skipped)}"
    )
    if report.attached:
        console.print(f"anexado: {document.name}")
    for nome, erro in report.failed.items():
        console.print(f"[red]falhou {nome}:[/red] {escape(erro)}")
    if report.record_number:
        console.print(f"[bold green]registro gravado: {escape(report.record_number)}[/bold green]")
    elif gravar and report.ok:
        console.print("[yellow]gravado, mas a tela nao mostrou o numero do registro[/yellow]")
    else:
        console.print("[yellow]formulario preenchido e nao gravado, a seu pedido[/yellow]")

    if report.sent_for_review:
        console.print("[bold]enviado para revisao, a aprovacao foi disparada[/bold]")

    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def login() -> None:
    """Abre o navegador para o login SSO manual e grava a sessao no perfil."""
    from snow_sow.driver import build_driver

    settings = get_settings()
    alvo = settings.form_url or settings.instance_url
    if not alvo:
        console.print("[red]defina SNOW_INSTANCE_URL ou SNOW_FORM_URL no .env[/red]")
        raise typer.Exit(code=1)

    driver = build_driver(settings, headless=False)
    try:
        driver.get(alvo)
        console.print(
            f"navegador aberto em {escape(alvo)}.\nFaca o login normalmente e volte aqui."
        )
        typer.prompt(
            "Pressione Enter quando estiver dentro do ServiceNow", default="", show_default=False
        )
        console.print(f"[green]sessao gravada em {settings.profile_dir}[/green]")
    finally:
        driver.quit()


@app.command()
def campos(
    capture: Annotated[
        Path, typer.Argument(help="captura-snow.json gerado no console do navegador")
    ],
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("sow_fields.json"),
) -> None:
    """Monta um rascunho do mapa de campos a partir da captura da tela."""
    from snow_sow.capture import build_field_map_draft

    try:
        dados = json.loads(capture.read_text(encoding="utf-8"))
        rascunho = build_field_map_draft(dados)
    except (OSError, ValueError, SowError) as exc:
        console.print(f"[red]nao foi possivel ler {capture}:[/red] {escape(str(exc))}")
        raise typer.Exit(code=1) from exc

    tabela = Table(title=f"Campos reconhecidos em {escape(str(dados.get('url', capture.name)))}")
    tabela.add_column("Canonico")
    tabela.add_column("Seletor", overflow="fold")
    tabela.add_column("Tipo")
    tabela.add_column("Obrigatorio")
    for campo in rascunho["fields"]:
        tabela.add_row(
            campo["canonical"],
            escape(campo["selector"]),
            campo["widget"],
            "sim" if campo.get("required") else "",
        )
    console.print(tabela)

    output.write_text(json.dumps(rascunho, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(f"[green]{len(rascunho['fields'])} campo(s) gravado(s) em {output}[/green]")
    console.print(
        "\nRevise os nomes canonicos: eles precisam bater com os nomes que o leitor "
        "do Word produz. Rode 'snow-sow ler' no seu documento para ver a lista."
    )


if __name__ == "__main__":
    app()
