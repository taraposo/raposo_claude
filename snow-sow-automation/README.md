# snow-sow-automation

Le um SOW em Word e cria o registro correspondente no ServiceNow, dirigindo a tela
com Selenium.

## Como o fluxo funciona

```
documento .docx
      |
      v
leitura  ->  SOW estruturado  ->  checagem dos obrigatorios  ->  navegador preenche
                                          |                            |
                                   falha aqui e barata          ServiceNow gera
                                   (nem abre o navegador)       o numero do registro
```

## O elo entre os dois lados

O documento e a tela nao se conhecem. Entre eles existe o **nome canonico** do campo:

```
Word: "Vendor: ACME"  ->  vendor  ->  #sys_display.u_sow_contracts.u_vendor  (tela)
                ^                                    ^
        rotulos conhecidos                    sow_fields.json
```

O nome canonico e o rotulo da tela normalizado: `SOW Name` vira `sow_name`,
`SOW Total Value` vira `sow_total_value`. Assim o mapa fica legivel do lado de quem
conhece o ServiceNow, e o leitor do Word aceita o rotulo em ingles ou em portugues.

Trocar de instancia, de item de catalogo ou de tabela e trocar o `sow_fields.json`.
Mudar o modelo do documento e ajustar a lista de rotulos. Um lado nunca quebra o outro.

## Instalacao

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # preencha o endereco da instancia
```

## Uso

```bash
# 0. mapa de campos: comece pelo rascunho da tela SOW Contracts
cp sow_fields.u_sow_contracts.json sow_fields.json

# 1. uma vez so: grava a sessao SSO no perfil do navegador
snow-sow login

# 2. confirma os seletores com a captura da sua tela
snow-sow campos captura-snow.json

# 3. le o documento e mostra o que foi entendido, sem abrir navegador
snow-sow ler sow.docx

# 4. confere o documento contra os obrigatorios da tela
snow-sow conferir sow.docx

# 5. preenche no ServiceNow
snow-sow criar sow.docx --visivel --nao-gravar   # ensaio: preenche e nao grava
snow-sow criar sow.docx                          # preenche, anexa o Word e grava
snow-sow criar sow.docx --enviar-para-revisao    # tambem dispara a aprovacao
```

## Decisoes que valem explicar

**O iframe `gsft_main`.** Na interface classica o formulario do ServiceNow vive
dentro desse iframe, e automacao que ignora isso nao encontra campo nenhum. Ja o
Service Portal nao usa iframe. Por isso a troca de contexto e tentada e nao imposta,
e o mapa de campos pode declarar `"frame": null`.

**Campo de referencia nao aceita texto digitado.** Vendor, Budget e Commercial
Approver sao campos de referencia: digitar o nome nao preenche nada, e preciso
escolher a sugestao que a tela oferece. O tipo `reference` no mapa cuida disso.

**Campo em aba existe no DOM e mesmo assim nao aceita texto.** A tela do SOW usa
formulario em abas: a descricao esta na aba `SOW Description` e fica escondida ate
alguem clicar nela. Por isso o mapa tem `activate`, o elemento que a automacao
clica antes de preencher aquele campo.

**Gravar e enviar para revisao sao duas coisas.** Gravar deixa o SOW em rascunho.
Enviar para revisao dispara a cadeia de aprovacao e envolve outras pessoas, entao
so acontece com `--enviar-para-revisao`, nunca por padrao.

**O formato de data vem da configuracao.** A tela usa a preferencia do usuario no
ServiceNow, que ela mesma publica em `g_user_date_format`. Nesta instancia e
`yyyy-MM-dd`, ou seja `SNOW_DATE_FORMAT=%Y-%m-%d`. O campo de valor recusa
separador de milhar, entao o numero vai cru: `480000.00`.

**Obrigatorio e conferido antes de abrir o navegador.** Um documento incompleto
falha em um segundo, com o nome do campo que falta, em vez de falhar no meio do
preenchimento com meio formulario sujo.

**Nenhuma senha no projeto.** Com SSO o robo nunca digita credencial. A sessao vive
no perfil do Chrome, gerado uma vez com login manual. A pasta do perfil esta no
`.gitignore` porque guarda cookies de autenticacao.

## Documentacao

- [`docs/arquitetura.md`](docs/arquitetura.md): camadas, contratos e como estender
- [`docs/mapear-campos.md`](docs/mapear-campos.md): capturar os campos da sua tela
- [`docs/sessao-sso.md`](docs/sessao-sso.md): como a sessao e gravada e reaproveitada

## Desenvolvimento

```bash
pytest                  # testes, inclusive contra um ServiceNow de mentira local
pytest -m "not navegador"   # so os testes que nao sobem navegador
ruff check src tests
mypy
```
