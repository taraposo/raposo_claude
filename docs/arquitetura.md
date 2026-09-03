# Arquitetura

## Camadas

```
cli.py                interface de linha de comando
   |
pipeline.py           orquestra documento, extracao, validacao e submissao
   |
   +-- ingest/        le PDF e Word e devolve uma Requisition
   |     loaders.py           PDF, DOCX e texto, com hash de rastreabilidade
   |     schema.py            esquema plano da extracao e conversao para o dominio
   |     llm_extractor.py     extracao com Claude, PDF enviado no formato nativo
   |     heuristic_extractor.py  extracao por rotulos, sem chamada de API
   |
   +-- validation.py  regras de compras, com erros e avisos separados
   |
   +-- payloads.py    traducao do dominio para o JSON do Ariba
   |
   +-- connectors/    caminhos ate o Ariba
         base.py             interface ProcurementConnector
         ariba_api.py        OAuth client credentials e chamadas REST
         ui_playwright.py    esqueleto da automacao por navegador
         dry_run.py          grava o payload em disco
```

`models.py` guarda o dominio e nao depende de nenhuma camada. `config.py` le o
ambiente. `errors.py` concentra as excecoes.

## Por que os contratos estao onde estao

**A regra de negocio nao conhece o Ariba.** `pipeline.py` fala com
`ProcurementConnector`, um Protocol de tres metodos. Quem implementa esses tres
metodos serve, seja API, navegador ou arquivo em disco. Foi essa separacao que
permitiu comecar sem credencial: o `dry_run` implementa a mesma interface.

**A extracao tambem e um contrato.** `Extractor` tem um metodo, `extract`, que recebe
um `LoadedDocument` e devolve uma `Requisition`. Um extrator novo, por exemplo um que
consulte um ERP em vez de ler um arquivo, entra sem tocar em nada mais.

**O esquema da extracao e plano de proposito.** Modelo de linguagem e formulario livre
entregam numero e data como texto. `ingest/schema.py` recebe esse material cru e faz a
conversao para `Decimal` e `date` em um lugar so, na fronteira com o dominio, onde o
erro pode ser reportado com o nome do item que causou o problema.

**Erro e aviso sao coisas diferentes.** `validation.py` devolve um relatorio com as
duas categorias. Erro impede a submissao porque o Ariba rejeitaria de qualquer forma.
Aviso segue adiante mas fica registrado no resultado, e a confianca baixa da extracao
segura o envio ate alguem conferir.

## Como adicionar um conector

1. Crie a classe em `connectors/` com `name`, `submit`, `get_status` e
   `get_purchase_order`.
2. Registre em `connectors/__init__.py`, dentro de `build_connector`.
3. Adicione o valor em `ConnectorKind`, em `config.py`.

Nada mais precisa mudar. O CLI e o pipeline passam a aceitar o conector novo.

## Como adicionar uma regra de negocio

Regras ficam em `validation.py`, como funcoes que produzem `Issue`. Use `ERROR` quando
o Ariba rejeitaria a requisicao, e `WARNING` quando o dado merece conferencia mas nao
impede o envio.

## Limites conhecidos

- PDF escaneado sem camada de texto so funciona pelo extrator `claude`, que le a
  imagem da pagina. O extrator heuristico depende de texto.
- O conector de UI tem o fluxo escrito, mas depende do mapa de seletores da instancia.
  Veja `docs/conector-ui.md`.
- Os caminhos dos endpoints do Ariba tem valores padrao no `.env.example` que precisam
  ser confirmados contra a documentacao publicada para o seu realm.
