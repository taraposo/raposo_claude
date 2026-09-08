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
Word: "Fornecedor: ACME"  ->  vendor_name  ->  #sys_display.sow.vendor  (tela)
                    ^                                    ^
            rotulos conhecidos                    sow_fields.json
```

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
# 1. uma vez so: grava a sessao SSO no perfil do navegador
snow-sow login

# 2. monta o mapa de campos a partir da captura da sua tela
snow-sow campos captura-snow.json

# 3. le o documento e mostra o que foi entendido, sem abrir navegador
snow-sow ler sow.docx

# 4. confere o documento contra os obrigatorios da tela
snow-sow conferir sow.docx

# 5. preenche no ServiceNow
snow-sow criar sow.docx --visivel --nao-enviar   # ensaio, preenche e nao envia
snow-sow criar sow.docx --anexar                 # envia e anexa o Word ao registro
```

## Decisoes que valem explicar

**O iframe `gsft_main`.** Na interface classica o formulario do ServiceNow vive
dentro desse iframe, e automacao que ignora isso nao encontra campo nenhum. Ja o
Service Portal nao usa iframe. Por isso a troca de contexto e tentada e nao imposta,
e o mapa de campos pode declarar `"frame": null`.

**Campo de referencia nao aceita texto digitado.** Fornecedor, centro de custo e
usuario sao campos de referencia: digitar o nome nao preenche nada, e preciso
escolher a sugestao que a tela oferece. O tipo `reference` no mapa cuida disso.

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
