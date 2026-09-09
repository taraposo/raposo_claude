# Mapear os campos da sua tela

O projeto precisa saber onde ficam os campos na sua instancia. Esse mapa nao pode
ser adivinhado: muda por instancia, por item de catalogo e por tabela.

## Comece pelo rascunho pronto

A tela `SOW Contracts`, da tabela `u_sow_contracts`, ja tem um rascunho no
repositorio:

```bash
cp sow_fields.u_sow_contracts.json sow_fields.json
```

Dele, tres coisas vieram da tela e podem ser confiadas: os rotulos, quais campos
tem o asterisco de obrigatorio e em qual aba cada campo mora. Uma coisa e chute
informado: o nome da coluna. `u_sow_contracts.u_sow_name` e a convencao do
ServiceNow, nao uma leitura da pagina, e a captura abaixo e o que transforma isso
em certeza. Rodar valendo sem conferir gasta uma execucao para descobrir que um
campo nao foi encontrado.

## Passo a passo

1. Abra no ServiceNow a tela de criacao do SOW, com os campos visiveis.
2. Pressione `F12` e abra a aba **Console**.
3. Se a tela for a interface classica, troque o contexto do console para
   `gsft_main`, no seletor de frame no topo do Console. Sem isso o console
   enxerga so a casca da pagina e a captura sai vazia.
4. Abra `tools/capturar-campos-snow.js`, copie o arquivo inteiro, cole no console
   e pressione Enter.
5. O navegador baixa `captura-snow.json`.

```bash
snow-sow campos captura-snow.json
```

O comando mostra o que reconheceu e grava `sow_fields.json`.

## Revisar o rascunho

Duas conferencias valem o tempo:

**Os nomes canonicos batem com o documento?** Rode `snow-sow ler seu-sow.docx` e
compare a coluna de campos com os `canonical` do mapa. O que nao bater nunca sera
preenchido, em silencio.

**Os obrigatorios estao marcados?** A captura tenta deduzir pelo `aria-required` e
pelas classes de campo obrigatorio do ServiceNow, mas nem toda instancia marca do
mesmo jeito. Ajuste `"required": true` a mao onde faltar. E isso que faz um
documento incompleto falhar antes de abrir o navegador.

## Campo que mora em outra aba

Com formulario em abas o campo existe no DOM desde que a pagina abre, so que
escondido, e digitar em elemento escondido falha. A captura traz esses campos
tambem, marcados como escondidos e com a aba onde moram, e o console diz quantos
vieram de aba fechada. Com isso o `snow-sow campos` ja escreve o `activate`:

```json
{
  "canonical": "description",
  "selector": "#u_sow_contracts\\.u_description",
  "widget": "textarea",
  "required": true,
  "label": "SOW Description",
  "activate": {
    "selector": "//span[contains(@class,'tab_caption_text') and normalize-space()='SOW Description']",
    "by": "xpath"
  }
}
```

Se o xpath do titulo da aba nao pegar na sua instancia, clique na aba com o
inspetor aberto e use o `id` do elemento clicado, que e mais estavel do que
classe. Quando a captura nao consegue dizer de qual aba o campo veio, ela deixa
o campo sem `activate`, para nao inventar um clique que erra a aba.

## Formato de data e de valor

A tela usa o formato de data do usuario, e ela mesma publica esse formato no
codigo da pagina, em `g_user_date_format`. Procure por ele no fonte da tela e
traduza para o Python: `yyyy-MM-dd` vira `SNOW_DATE_FORMAT=%Y-%m-%d`,
`dd/MM/yyyy` vira `%d/%m/%Y`.

O campo de valor recusa separador de milhar, entao o projeto escreve `480000.00`.
Digitar `480,000.00` faz a tela reclamar de numero invalido.

## Descobrir o tipo da tela

Se voce nao sabe se o SOW e item de catalogo ou formulario de tabela, o proprio
endereco responde:

| Padrao no endereco | O que e | `frame` |
| --- | --- | --- |
| `/sp?id=sc_cat_item` ou `com.glideapp.servicecatalog` | Item de catalogo no Service Portal | `null` |
| `nav_to.do?uri=` ou `<tabela>.do` | Formulario de tabela, interface classica | `gsft_main` |
| `/now/nav/ui/classic/params/target/` | Interface classica dentro do shell novo | `gsft_main` |

## Quando o console estiver bloqueado

Se a politica da empresa desabilitar o console do navegador, da para escrever o
mapa a mao. O que interessa de cada campo e o `id`, que no ServiceNow costuma ser
estavel: campos de tabela aparecem como `<tabela>.<campo>` e campos de referencia
como `sys_display.<tabela>.<campo>`. Classes CSS mudam a cada atualizacao, entao
prefira `id` a classe sempre que houver escolha.

## Um aviso que vale repetir

Mapear campo e leitura de tela. Ja colocar um robo logado com credencial
corporativa criando registro costuma exigir aval da area de seguranca da
informacao. Confirme antes de subir para producao.
