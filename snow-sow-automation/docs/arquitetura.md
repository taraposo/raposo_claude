# Arquitetura

## Camadas

```
cli.py                    interface de linha de comando
   |
   +-- ingest/            le o Word e devolve um SOW estruturado
   |     docx_reader.py       paragrafos e tabelas na ordem original, com hash
   |     extractor.py         rotulos conhecidos viram campos do nucleo
   |
   +-- models.py          o SOW: nucleo tipado mais extras
   |
   +-- fieldmap.py        nomes canonicos ate os seletores da tela
   +-- capture.py         rascunho do mapa a partir da captura da tela
   |
   +-- driver.py          navegador com perfil persistente da sessao SSO
   +-- snow.py            preenchimento, anexo e envio do formulario
```

`config.py` le o ambiente. `errors.py` concentra as excecoes.

## Por que os contratos estao onde estao

**O nome canonico e o unico acordo entre as pontas.** O leitor do Word nao sabe
que existe ServiceNow, e o preenchedor nao sabe que existe Word. Os dois falam
`sow_name`, `vendor`, `start_date`, `description`. Sao os rotulos da tela
normalizados, escolha proposital: um nome inventado exigiria uma tabela de
traducao que so serviria para esconder erro de digitacao. Isso permite trocar o
modelo do documento sem mexer na tela, e trocar de instancia sem mexer na leitura.

**O nucleo e tipado, o resto e preservado.** Campos que toda empresa tem viram
atributos com data e Decimal de verdade, e passam por validacao, como a vigencia
que nao pode terminar antes de comecar. Rotulos fora do previsto nao sao
descartados: viram `extras`, e o mapa de campos decide se alguma coisa na tela os
recebe. Isso evita que cada empresa precise de um fork do projeto.

**A ordem do documento e preservada.** A descricao de um SOW raramente tem rotulo
proprio, ela e o texto que vem depois do titulo "Description". Sem a ordem original
nao ha como saber o que pertence a qual secao, por isso o leitor percorre o corpo
do arquivo em vez de ler paragrafos e tabelas em listas separadas.

**A divisao por tipo de valor e conferida no dominio.** A tela pede o valor total
ou a divisao entre opex, capex e transformacao. Quando o documento traz as duas
coisas e a soma nao fecha, o modelo recusa: registro com numeros que se contradizem
volta como retrabalho depois da aprovacao, quando sai caro.

**Obrigatorio e conferido antes de abrir o navegador.** A tela e a fonte da
verdade sobre o que e obrigatorio, e isso vive no mapa de campos. O pipeline
confere primeiro e so entao sobe o Chrome, para que um documento incompleto falhe
em um segundo, com o nome do campo, e nao no meio do preenchimento.

## O iframe do ServiceNow

Na interface classica o formulario vive dentro do iframe `gsft_main`, e nada dele
existe no documento principal. No Service Portal nao ha iframe. `snow.py` tenta a
troca de contexto e segue sem ela se o iframe nao estiver presente, e o mapa pode
declarar `"frame": null` para nem tentar.

Esse comportamento tem teste: `test_entra_no_iframe_do_formulario` prova que os
campos nao existem antes da troca e existem depois.

## Formulario em abas

A tela do SOW roda com `tabbed.forms` ligado: os campos das outras abas existem no
DOM desde o inicio, porem escondidos, e o Selenium recusa digitar em elemento
invisivel. Cada campo do mapa pode declarar `activate`, o elemento clicado antes
do preenchimento, e e assim que a descricao e alcancada.

Vale a mesma logica do iframe: a automacao nao adivinha a aba, quem sabe e o mapa.

## Gravar e enviar para revisao

Sao dois botoes e dois metodos. `save()` grava o rascunho e le o numero do
registro. `submit_for_review()` dispara a cadeia de aprovacao, envolve outras
pessoas e nao se desfaz sozinho, por isso a CLI so o chama com
`--enviar-para-revisao` e nunca por padrao.

## Tipos de campo

| Tipo | Comportamento |
| --- | --- |
| `text`, `textarea` | limpa e digita |
| `date` | digita a data ja formatada pelo dominio |
| `select` | escolhe pela opcao visivel |
| `checkbox` | clica somente se o estado atual for diferente do desejado |
| `reference` | digita, espera a sugestao e escolhe. Digitar sozinho nao preenche |

Campo de referencia e a principal fonte de automacao que parece funcionar e nao
funciona: a tela aceita o texto, o registro salva vazio. Por isso o tipo existe
separado, e tem teste proprio.

## Como estender

**Um campo novo na tela.** Acrescente a entrada no `sow_fields.json` com o nome
canonico. Se o documento ja traz esse dado com outro rotulo, inclua o rotulo em
`LABELS`, em `ingest/extractor.py`.

**Um tipo de campo novo.** Adicione o valor em `Widget` e o tratamento em
`SowForm._fill_one`. O resto do projeto nao muda.

**Outra fonte de entrada.** Basta produzir um `StatementOfWork`. O preenchimento
consome `form_values()` e nao conhece a origem.

## Limites conhecidos

- Documento `.doc` antigo nao e lido. Salve como `.docx`.
- PDF escaneado nao entra: o projeto le Word, nao imagem.
- A consulta de um SOW ja criado nao foi implementada, so a criacao.
- O teste de navegador roda contra um formulario local que imita o ServiceNow.
  Ele prova a mecanica, nao que os seletores da sua instancia estao certos.
- O `sow_fields.u_sow_contracts.json` tem os rotulos, os obrigatorios e as abas da
  tela real, mas os nomes de coluna seguem a convencao do ServiceNow e ainda
  precisam da confirmacao de uma captura feita dentro do `gsft_main`.
